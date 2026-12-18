"""Video reading (OpenCV) and writing (ffmpeg pipe, keeps the source audio)."""

from __future__ import annotations

import functools
import queue
import shutil
import subprocess
import threading
import time
from pathlib import Path

import cv2
import numpy as np

from . import encoders
from .config import settings


def probe(path: str | Path) -> dict:
    cap = cv2.VideoCapture(str(path))
    if not cap.isOpened():
        raise ValueError(f"cannot open video: {path}")
    fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
    n = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    ok, frame = cap.read()
    cap.release()
    if not ok:
        raise ValueError(f"cannot decode video: {path}")
    h, w = frame.shape[:2]
    return {"fps": float(fps), "n_frames": n, "width": w, "height": h, "duration_s": n / fps if fps else 0}


def read_frame(path: str | Path, t: float) -> np.ndarray:
    cap = cv2.VideoCapture(str(path))
    cap.set(cv2.CAP_PROP_POS_MSEC, max(0.0, t) * 1000)
    ok, frame = cap.read()
    if not ok:
        cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
        ok, frame = cap.read()
    cap.release()
    if not ok:
        raise ValueError("cannot read frame")
    return frame


def iter_frames(path: str | Path):
    cap = cv2.VideoCapture(str(path))
    try:
        while True:
            ok, frame = cap.read()
            if not ok:
                break
            yield frame
    finally:
        cap.release()


def prefetch(frames, depth: int = 8):
    """Decode the next frames in a background thread (OpenCV releases the GIL while
    decoding), so that decoding overlaps with drawing the HUD.

    Closing the generator stops the thread and closes `frames`. Without it, a render that
    stops early (cancelled, failed) left the thread waiting for room in the queue for ever,
    with the video file open: on Windows the job could then not be deleted."""
    q: queue.Queue = queue.Queue(maxsize=depth)
    done = object()
    stop = threading.Event()

    def put(item) -> bool:
        while not stop.is_set():
            try:
                q.put(item, timeout=0.1)
                return True
            except queue.Full:
                pass
        return False

    def worker():
        try:
            for f in frames:
                if not put(f):
                    break
        finally:
            close = getattr(frames, "close", None)
            if close:
                close()
            put(done)

    th = threading.Thread(target=worker, daemon=True)
    th.start()
    try:
        while True:
            f = q.get()
            if f is done:
                break
            yield f
    finally:
        stop.set()
        th.join(timeout=5)


@functools.lru_cache(maxsize=1)
def ffmpeg_bin() -> str:
    exe = shutil.which("ffmpeg")
    if not exe:
        raise RuntimeError("ffmpeg not found in PATH")
    return exe


class TimedFrames:
    """The frames of a generator, with the time spent getting each one kept in `seconds`: the
    decoding itself, whether or not it went on while something else was computed. `frames` is
    how many were read."""

    def __init__(self, frames) -> None:
        self.source = frames
        self.frames = 0
        self.seconds = 0.0

    def __iter__(self):
        it = iter(self.source)
        while True:
            start = time.perf_counter()
            try:
                frame = next(it)
            except StopIteration:
                break
            self.seconds += time.perf_counter() - start
            self.frames += 1
            yield frame

    def close(self) -> None:
        """Stops the decoding (the source generator releases the video)."""
        close = getattr(self.source, "close", None)
        if close:
            close()


class VideoWriter:
    """Pipes BGR frames to ffmpeg; muxes the audio of `audio_from` if it has any.

    ffmpeg reports its progress on its standard output (`-progress`): `encoded_frames` and
    `encode_seconds` say how fast it really encoded, whatever the rate the frames arrived at."""

    def __init__(self, path: str | Path, width: int, height: int, fps: float, audio_from: str | Path | None = None):
        # the graphics card's encoder when one works here (NVIDIA, AMD, Intel, Apple), else the CPU
        enc = encoders.pick(ffmpeg_bin(), settings.encoder, settings.crf)
        cmd = [
            ffmpeg_bin(),
            "-hide_banner",
            "-loglevel",
            "error",
            "-nostats",
            "-progress",
            "pipe:1",
            "-y",
            "-f",
            "rawvideo",
            "-pix_fmt",
            "bgr24",
            "-s",
            f"{width}x{height}",
            "-r",
            f"{fps:.6f}",
            "-i",
            "-",
        ]
        if audio_from:
            cmd += [
                "-i",
                str(audio_from),
                "-map",
                "0:v:0",
                "-map",
                "1:a:0?",
                "-c:a",
                "aac",
                "-b:a",
                "160k",
                "-shortest",
            ]
        cmd += encoders.quality_args(enc, settings.crf)
        cmd += ["-pix_fmt", "yuv420p", "-movflags", "+faststart", str(path)]
        self.proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        self.encoder = enc
        self.closed = False
        # what ffmpeg says it has encoded so far (read from its progress output by a thread of its own)
        self.encoded_frames = 0
        self.encode_seconds = 0.0
        self._progress = threading.Thread(target=self._read_progress, name="ffmpeg-progress", daemon=True)
        self._progress.start()

    def _read_progress(self) -> None:
        stdout = self.proc.stdout
        if stdout is None:
            return
        for line in stdout:
            key, _, value = line.decode(errors="replace").strip().partition("=")
            if key == "frame":
                try:
                    self.encoded_frames = max(self.encoded_frames, int(value))
                except ValueError:
                    pass
            elif key == "out_time_us":
                try:
                    self.encode_seconds = max(self.encode_seconds, int(value) / 1e6)
                except ValueError:
                    pass

    @property
    def encode_fps(self) -> float | None:
        """ffmpeg's own encoding speed: frames it encoded per second of video it produced."""
        return round(self.encoded_frames / self.encode_seconds, 1) if self.encode_seconds > 0 else None

    def write(self, frame: np.ndarray) -> None:
        self.proc.stdin.write(np.ascontiguousarray(frame).data)  # the buffer itself: no copy of the frame

    def abort(self) -> None:
        """Stop now, without letting ffmpeg finish the file (the analysis was cancelled): what
        it wrote so far is not a playable video and is the caller's to delete."""
        if self.closed:
            return
        self.closed = True
        self.proc.kill()
        for pipe in (self.proc.stdin, self.proc.stderr):
            try:
                pipe.close()
            except OSError:
                pass  # frames still in the pipe of a process that is gone
        self.proc.wait()
        self._progress.join(timeout=5)

    def close(self) -> None:
        if self.closed:
            return
        self.closed = True
        self.proc.stdin.close()
        err = self.proc.stderr.read().decode(errors="replace")
        code = self.proc.wait()
        self._progress.join(timeout=5)
        if code != 0:
            raise RuntimeError(f"ffmpeg failed ({code}): {err[-800:]}")
