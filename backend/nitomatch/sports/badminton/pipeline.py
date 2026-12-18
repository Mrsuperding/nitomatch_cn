"""End-to-end processing: detect -> track -> analyse -> render HUD video."""

from __future__ import annotations

import copy
import json
import pickle
import time
from contextlib import closing, nullcontext
from dataclasses import asdict, dataclass, field
from functools import partial
from pathlib import Path
from typing import Callable

import cv2
import numpy as np

from .analysis import Analysis, PlayerTrack, clean_trajectory, ground_contact
from . import replay
from .camera import Camera, background_image
from nitomatch.core import frames
from nitomatch.core.cancel import Background, Cancelled, checkpoint, run_process
from nitomatch.core.outputs import StagedResult
from nitomatch.core.perf import Perf
from nitomatch.core.render_pool import RenderPool, fit_shared_memory, shared_memory_room, workers_for
from .scoring import parse_scores
from .coach import coach_report
from nitomatch.core.config import settings
from .court import COURT_LENGTH, COURT_WIDTH, NET_Y, Court
from nitomatch.core.pose import Detection, PoseDetector, foot_point
from .events import analyze_events, events_stats
from .hud import HudOptions, HudRenderer, player_colors
from .i18n import strings
from nitomatch.core.memory import free_gpu, is_out_of_memory
from .shuttle import ShuttleTracker
from .takes import THUMB, Takes, find_takes
from .takes import thumb_bytes as takes_thumb
from .takes import scan as scan_takes
from .tracker import (
    TrackerConfig,
    _drop_hidden_feet,
    _iou,
    _on_side,
    chosen_players,
    find_init_frame,
    initial_players,
    merge_detections,
    pick_players,
    player_motion,
    track,
    tracked_side,
    unclear_pick,
)
from nitomatch.core.video import TimedFrames, VideoWriter, ffmpeg_bin, iter_frames, prefetch, probe, read_frame

Progress = Callable[[str, float], None]
# TrackNet batch sizes tried in turn when the GPU runs out of memory
SHUTTLE_BATCHES = (16, 8, 4, 2)
# Zoomed detection (zoom_detect): a crop must be seen at least this much bigger than in the
# full frame to be worth a pass; players lower than SMALL_PLAYER_PX for the detector get the
# pass on every frame (finer keypoints), the others only where one of them was lost.
ZOOM_MIN_GAIN = 1.3
SMALL_PLAYER_PX = 90
# Full-frame pose detection at 1280 misses far players too small in a low camera or a low
# resolution video. When no frame shows every player, detection is run once more at this
# size; on a 480x360 clip the far pair is only 30-40 px high and becomes detectable at 1920.
FALLBACK_IMGSZ = 1920


def _noop(stage: str, frac: float) -> None:
    pass


def stage(perf: Perf | None, name: str, frames: int | None = None):
    """Times a stage of the analysis when a `Perf` keeps the times; nothing to do without one."""
    return perf.stage(name, frames) if perf is not None else nullcontext()


@dataclass
class JobSettings:
    corners: list[list[float]]
    mode: str = "doubles"  # "singles" | "doubles"
    init_time: float = 0.0  # a moment where every player is visible
    team_names: list[str] = field(default_factory=lambda: ["", ""])
    player_names: list[str] = field(default_factory=list)  # slot order: side A by x, then side B by x
    hud: dict = field(default_factory=dict)
    shuttle: bool = True  # track the shuttle (TrackNetV3): rallies, shots, score
    score_start: list[int] = field(default_factory=lambda: [0, 0])  # score at the start of the video
    rally_overrides: dict = field(default_factory=dict)  # {rally key: winner side} manual corrections
    hit_overrides: dict = field(default_factory=dict)  # {hit frame: {"shot": name, "pid": player}} corrections
    focal: float | None = None  # camera focal length (px); None = automatic (net tape)
    trim: list | None = None  # [start, end] seconds of the video to analyse (None: all of it)
    score_final: list | None = None  # optional final score [A, B]: the decoding has to reach it
    score_sequence: str = ""  # optional: every score of the game ("1-0 1-1 2-1 ...")
    handed: dict = field(default_factory=dict)  # {pid: "left" | "right"} racket hands chosen by the user
    # the players as chosen at setup on the frame at init_time: a box [x1, y1, x2, y2] (video
    # pixels) per player in slot order; empty: they are found automatically
    player_boxes: list = field(default_factory=list)

    @property
    def players_per_side(self) -> int:
        return 1 if self.mode == "singles" else 2

    def names(self) -> list[str]:
        n = self.players_per_side
        default = [f"A{k + 1}" for k in range(n)] + [f"B{k + 1}" for k in range(n)]
        given = list(self.player_names or [])
        return [
            (given[k].strip() if k < len(given) and given[k] and given[k].strip() else default[k]) for k in range(2 * n)
        ]

    @classmethod
    def from_dict(cls, d: dict) -> "JobSettings":
        return cls(**{k: v for k, v in d.items() if k in cls.__dataclass_fields__})


# ------------------------------------------------------------------ detection
def detect_all(
    video: Path,
    cache: Path | None,
    progress: Progress = _noop,
    imgsz: int | None = None,
    conf: float | None = None,
    on_frame=None,
    perf: Perf | None = None,
) -> list[list[Detection]]:
    """Pose detection on every frame, cached in `cache`.

    `on_frame(frame number, frame)` sees each decoded frame in the decoding thread, which has
    time to spare while the network works: the thumbnails of the court scan and the frames of the
    background image are made there instead of decoding the video again for them."""
    if cache and cache.exists():
        with open(cache, "rb") as fh:
            progress("detect", 1.0)
            return pickle.load(fh)
    meta = probe(video)
    total = max(1, meta["n_frames"])
    det = PoseDetector.shared(imgsz=imgsz, conf=conf)
    out: list[list[Detection]] = []
    batch: list[np.ndarray] = []
    t0 = time.time()
    # decoding the next frames in a thread while the card works on these ones
    reader = TimedFrames(iter_frames(video))
    with closing(prefetch(_keeping(reader, on_frame), depth=2 * settings.batch_size)) as frames:
        for frame in frames:
            batch.append(frame)
            if len(batch) == settings.batch_size:
                checkpoint()
                out += _detect_batch(det, batch)
                batch = []
                progress("detect", min(0.999, len(out) / total))
    if batch:
        out += _detect_batch(det, batch)
    progress("detect", 1.0)
    print(f"[nitobad] detection: {len(out)} frames in {time.time() - t0:.1f}s (imgsz {det.imgsz})")
    if perf is not None:
        perf.add("detect.decode", reader.seconds, reader.frames)
    if cache:
        with open(cache, "wb") as fh:
            pickle.dump(out, fh)
    return out


def _keeping(reader: TimedFrames, on_frame):
    """The frames of `reader`, each shown to `on_frame` first (in the decoding thread). Closing
    this generator closes the decoding, so that the video file can be deleted on Windows."""
    try:
        for i, frame in enumerate(reader):
            if on_frame:
                on_frame(i, frame)
            yield frame
    finally:
        reader.close()


def _detect_batch(det: PoseDetector, frames: list[np.ndarray]) -> list[list[Detection]]:
    """Detect on a batch; when the GPU runs out of memory, free it and split the batch in two."""
    try:
        return det.detect(frames)
    except RuntimeError as exc:
        if len(frames) == 1 or not is_out_of_memory(exc):
            raise
    free_gpu()  # outside the except block: the traceback no longer holds the tensors
    mid = len(frames) // 2
    return _detect_batch(det, frames[:mid]) + _detect_batch(det, frames[mid:])


def project_detections(all_dets: list[list[Detection]], court: Court) -> None:
    """Where every detected person stands on the court. The foot point is worked out again
    from the box and the keypoints, so cached detections follow the current rule."""
    for dets in all_dets:
        if not dets:
            continue
        for d in dets:
            d.foot_img = foot_point(d.bbox, d.kpts)
        pts = court.to_court(np.array([d.foot_img for d in dets]))
        for d, p in zip(dets, pts):
            d.court = p


# ---------------------------------------------------------- zoomed detection
def _side_roi(analysis: Analysis, side: int) -> tuple[int, int, int, int] | None:
    """Image box around one half of the court and the players standing on it."""
    members = [p for p in analysis.players if p.side == side and p.observed.any()]
    if not members:
        return None
    ys = (-1.5, NET_Y + 0.3) if side == 0 else (NET_Y - 0.3, COURT_LENGTH + 1.5)
    pts = analysis.court.to_image(np.array([[x, y] for x in (-0.8, COURT_WIDTH + 0.8) for y in ys]))
    h = float(np.percentile(np.concatenate([p.height_px[p.observed] for p in members]), 95))
    x0, x1 = pts[:, 0].min() - 0.3 * h, pts[:, 0].max() + 0.3 * h
    y0, y1 = pts[:, 1].min() - 1.25 * h, pts[:, 1].max() + 0.1 * h  # head room for a raised racket arm
    x0, y0 = int(max(0, x0)), int(max(0, y0))
    x1, y1 = int(min(analysis.width, x1)), int(min(analysis.height, y1))
    return (x0, y0, x1, y1) if x1 - x0 >= 32 and y1 - y0 >= 32 else None


def zoom_detect(
    video: Path,
    cache: Path | None,
    analysis: Analysis,
    job: JobSettings,
    progress: Progress = _noop,
    perf: Perf | None = None,
) -> dict[int, list[Detection]]:
    """Second detection pass, zoomed on a half court whose players are small or were lost.

    The first pass sees the whole picture scaled to the detector's input size: players far
    from the camera (the far pair of a video shot from the side, a wide-angle camera) come
    out a few dozen pixels high, are missed half of the time and get rough keypoints. A crop
    of their half court shows them much bigger. `analysis` is the first tracking: it tells
    where the half courts are, how big the players look and when one of them was lost.
    Returns {frame: detections in full-frame pixels}; empty when no crop is worth it.
    """
    W, H, n = analysis.width, analysis.height, analysis.n_frames
    seen = min(1.0, settings.pose_imgsz / max(W, H))  # the scale of the first pass
    cfg = TrackerConfig(players_per_side=job.players_per_side, fps=analysis.fps)
    plans = []
    for side in (0, 1):
        roi = _side_roi(analysis, side)
        if roi is None or max(W, H) / max(roi[2] - roi[0], roi[3] - roi[1]) < ZOOM_MIN_GAIN:
            continue
        members = [p for p in analysis.players if p.side == side]
        heights = np.concatenate([p.height_px[p.observed] for p in members])
        small = float(np.median(heights)) * seen < SMALL_PLAYER_PX
        need = np.ones(n, bool) if small else ~np.all([p.observed for p in members], axis=0)
        if need.any():
            plans.append((side, roi, need))
    if not plans:
        return {}
    key = {
        "corners": np.round(np.array(job.corners, dtype=float), 1).tolist(),
        "mode": job.mode,
        "n": n,
        "imgsz": settings.pose_imgsz,
        "rois": [[side, *roi] for side, roi, _ in plans],
    }
    if cache and cache.exists():
        with open(cache, "rb") as fh:
            data = pickle.load(fh)
        if data.get("key") == key:
            return data["dets"]
    det = PoseDetector.shared()
    # one batch per half court: crops of one size make a batch the detector letterboxes to
    # the smallest rectangle, where a mixed batch is padded to a square (half of it empty)
    batches: dict[int, list[np.ndarray]] = {side: [] for side, _, _ in plans}
    metas: dict[int, list[tuple[int, tuple[int, int, int, int]]]] = {side: [] for side, _, _ in plans}
    found: dict[int, dict[int, list[Detection]]] = {side: {} for side, _, _ in plans}
    t0 = time.time()

    def flush(side: int) -> None:
        batch, meta = batches[side], metas[side]
        for (f, (x0, y0, x1, y1)), dets in zip(meta, _detect_batch(det, batch)):
            for d in dets:
                bx0, _, bx1, by1 = d.bbox
                # a body cut by the edge of the crop is somebody standing outside it
                if (bx0 <= 2 and x0 > 0) or (bx1 >= x1 - x0 - 2 and x1 < W) or (by1 >= y1 - y0 - 2 and y1 < H):
                    continue
                shift = np.array([x0, y0], dtype=np.float64)
                d.bbox = d.bbox + np.concatenate([shift, shift])
                d.kpts[:, :2] += shift.astype(np.float32)
                d.foot_img = d.foot_img + shift
                d.court = analysis.court.to_court(d.foot_img[None])[0]
                if _on_side(d, side, cfg):
                    found[side].setdefault(f, []).append(d)
        batch.clear()
        meta.clear()

    total = sum(int(need.sum()) for _, _, need in plans)
    done = 0
    reader = TimedFrames(iter_frames(video))
    with closing(prefetch(reader, depth=2 * settings.batch_size)) as frames:
        for f, frame in enumerate(frames):
            if f >= n:
                break
            checkpoint()
            for side, roi, need in plans:
                if need[f]:
                    batches[side].append(frame[roi[1] : roi[3], roi[0] : roi[2]])
                    metas[side].append((f, roi))
                    done += 1
                    if len(batches[side]) >= settings.batch_size:
                        flush(side)
                        progress("track", 0.05 + 0.85 * done / max(1, total))
    for side in batches:
        if batches[side]:
            flush(side)
    if perf is not None:
        perf.add("zoom.decode", reader.seconds, reader.frames)
    out: dict[int, list[Detection]] = {}  # frame by frame, side 0 first: the order a single batch gave
    for f in sorted(set().union(*(found[side] for side in found))):
        out[f] = [d for side in sorted(found) for d in found[side].get(f, [])]
    print(
        f"[nitobad] zoomed detection: {total} crops in {time.time() - t0:.1f}s, "
        f"{sum(len(v) for v in out.values())} players seen on {len(out)} frames"
    )
    if cache:
        with open(cache, "wb") as fh:
            pickle.dump({"key": key, "dets": out}, fh)
    return out


# ------------------------------------------------------------------- preview
def preview_players(video: Path, corners, mode: str, t: float) -> dict:
    """Detect players on a single frame so the user can name them before processing.

    `detections` holds everybody seen, with `side`: the side whose player they could be
    (None: too far from the court to be followed), so that the user can point at the right
    person when the pick is wrong; the boxes chosen go back as JobSettings.player_boxes."""
    court = Court(np.array(corners))
    frame = read_frame(video, t)
    pps = 1 if mode == "singles" else 2

    def on_frame(detector: PoseDetector) -> tuple[list[Detection], list[tuple[int, int]] | None]:
        found = detector.detect([frame])[0]
        project_detections([found], court)
        motion = None
        if unclear_pick(found, pps):
            # people around the court that the lines do not sort out: who moves, half a second
            # before and after, is more likely to play
            around = detector.detect([read_frame(video, max(0.0, t - 0.5)), read_frame(video, t + 0.5)])
            project_detections(around, court)
            motion = player_motion(found, around)
        return found, initial_players(found, pps, court.mirrored, motion=motion)

    dets, init = on_frame(PoseDetector.shared())
    if init is None and settings.pose_imgsz < FALLBACK_IMGSZ:
        # low camera or low-resolution video: the far players are a few dozen pixels high
        # and only come out at a larger detection size
        hi_dets, hi_init = on_frame(PoseDetector.shared(imgsz=FALLBACK_IMGSZ))
        if hi_init is not None:
            dets, init = hi_dets, hi_init
        elif len(hi_dets) > len(dets):
            dets = hi_dets
    cfg = TrackerConfig(players_per_side=pps)
    people = [
        {
            "bbox": d.to_json()["bbox"],
            "court": d.to_json()["court"],
            "conf": round(d.conf, 3),
            "side": tracked_side(d, cfg),
        }
        for d in dets
    ]
    if init is None:
        return {"ok": False, "players": [], "detections": people}
    players = []
    for pid, (side, i) in enumerate(init):
        players.append({"pid": pid, "side": side, **dets[i].to_json()})
    return {"ok": True, "players": players, "detections": people}


# ------------------------------------------------------------------- analysis
def build_analysis(
    video: Path, all_dets: list[list[Detection]], job: JobSettings, keep: Analysis | None = None
) -> Analysis:
    """`keep`: a first analysis of the same video whose names must stay on the same players
    (same initialisation frame, same player in each slot), when tracking again with more
    detections."""
    meta = probe(video)
    fps = meta["fps"]
    n = len(all_dets)
    court = Court(np.array(job.corners))
    project_detections(all_dets, court)
    pps = job.players_per_side
    cfg = TrackerConfig(players_per_side=pps, fps=fps, flip_x=court.mirrored)
    known = None
    if keep is not None:
        # each player of the first tracking, found again among the detections of that frame
        init = keep.init_frame
        dets = all_dets[init]
        known = []
        for p in keep.players:
            ious = [_iou(p.bbox[init], d.bbox) for d in dets]
            k = int(np.argmax(ious)) if ious else -1
            if k < 0 or ious[k] < 0.3 or any(k == j for _, j in known):
                known = None
                break
            known.append((p.side, k))
    preferred = min(max(int(round(job.init_time * fps)), 0), n - 1)
    if known is None and job.player_boxes:
        # the people the user pointed at during the setup, on the frame they looked at
        known = chosen_players(all_dets[preferred], job.player_boxes, pps, cfg)
        if known is not None:
            init = preferred
        else:
            print("[nitobad] tracking: the players chosen at setup are not found on their frame, picked automatically")
    if known is None:
        gap = max(1, int(round(0.5 * fps)))
        init = find_init_frame(all_dets, pps, preferred=preferred, flip_x=court.mirrored, gap=gap)
        if init is not None:
            known = pick_players(all_dets, init, pps, court.mirrored, gap=gap)
    if init is None:
        raise RuntimeError(
            "Could not find a frame where every player is visible on the court. "
            "Check the court corners and the singles/doubles mode."
        )
    assign = track(all_dets, cfg, init, known)
    names = job.names()
    hud_opts = HudOptions.from_dict(job.hud)
    colors = player_colors(hud_opts, job.mode)
    hud_txt = strings(hud_opts.lang)
    given = list(job.team_names or []) + ["", ""]
    team_names = [(given[0] or "").strip() or hud_txt["team_a"], (given[1] or "").strip() or hud_txt["team_b"]]
    players = []
    for pid in range(2 * pps):
        side = 0 if pid < pps else 1
        foot = np.full((n, 2), np.nan)
        bbox = np.full((n, 4), np.nan)
        kpts = np.full((n, 17, 3), np.nan, dtype=np.float32)
        for f in range(n):
            i = assign[pid, f]
            if i >= 0:
                d = all_dets[f][i]
                foot[f] = d.foot_img
                bbox[f] = d.bbox
                kpts[f] = d.kpts
        observed = assign[pid] >= 0
        foot = ground_contact(_drop_hidden_feet(foot, kpts, fps), fps)
        pos = np.full((n, 2), np.nan)
        placed = observed & np.isfinite(foot[:, 0])
        pos[placed] = court.to_court(foot[placed])
        pos_s = clean_trajectory(pos, fps)
        players.append(
            PlayerTrack(
                pid=pid,
                side=side,
                name=names[pid],
                team=team_names[side],
                color=colors[pid],
                pos=pos_s,
                observed=observed,
                bbox=bbox,
                kpts=kpts,
            )
        )
    for p in players:
        p.finalize(court, fps)
    a = Analysis(
        fps=fps,
        n_frames=n,
        width=meta["width"],
        height=meta["height"],
        mode=job.mode,
        court=court,
        players=players,
        team_names=team_names,
        init_frame=init,
    )
    a.compute_formations()
    return a


# ------------------------------------------------------------------ rendering
def render_video(
    video: Path,
    analysis: Analysis,
    out_path: Path,
    hud: HudOptions,
    progress: Progress = _noop,
    perf: Perf | None = None,
) -> None:
    """Draws the HUD on every frame and writes the video. With a `Perf`, the time is split
    between its three jobs, which go on at the same time: the decoding (in a thread), the drawing
    (in worker processes) and the encoding (ffmpeg): what the main thread waited for each of them,
    and the speed ffmpeg reports for itself."""
    workers = workers_for(settings.render_workers)
    room = shared_memory_room()
    fitted = fit_shared_memory(workers, analysis.height * analysis.width * 3, room)
    if fitted < workers:
        print(
            f"[nitobad] render: {fitted} drawing process(es) instead of {workers}, the shared memory "
            f"left being {room / 2**20:.0f} MB (in Docker, raise shm_size)"
        )
        workers = fitted
    writer = VideoWriter(out_path, analysis.width, analysis.height, analysis.fps, audio_from=video)
    t0 = time.time()
    reader = TimedFrames(iter_frames(video))
    frames = prefetch(reader)
    waited = {"render.draw": 0.0, "render.encode": 0.0}
    pool = None

    def write(img) -> None:
        start = time.perf_counter()
        writer.write(img)
        waited["render.encode"] += time.perf_counter() - start

    def drain(images) -> None:
        """Writes the frames as they come out of the pool; waiting for one is waiting for a drawing."""
        while True:
            start = time.perf_counter()
            try:
                img = next(images)
            except StopIteration:
                return
            waited["render.draw"] += time.perf_counter() - start
            write(img)

    try:
        if workers > 1:
            pool = RenderPool(partial(HudRenderer, analysis, hud), (analysis.height, analysis.width, 3), workers)
            for i, frame in enumerate(frames):
                if i >= analysis.n_frames:
                    break
                checkpoint()
                drain(pool.draw(frame, i))
                if i % 15 == 0:
                    progress("render", i / analysis.n_frames)
            drain(pool.finished())
        else:
            renderer = HudRenderer(analysis, hud)
            for i, frame in enumerate(frames):
                if i >= analysis.n_frames:
                    break
                checkpoint()
                start = time.perf_counter()
                img = renderer.render(frame, i)
                waited["render.draw"] += time.perf_counter() - start
                write(img)
                if i % 15 == 0:
                    progress("render", i / analysis.n_frames)
    except (Cancelled, KeyboardInterrupt):  # cancelled in the app, Ctrl+C on the command line
        writer.abort()  # nobody wants the rest of this file: do not wait for ffmpeg to write it
        raise
    finally:
        if pool is not None:
            pool.close()
        frames.close()
        writer.close()
    progress("render", 1.0)
    print(
        f"[nitobad] render ({writer.encoder}, {workers} drawing process{'es' if workers > 1 else ''}): "
        f"{analysis.n_frames} frames in {time.time() - t0:.1f}s"
    )
    if perf is not None:
        n = analysis.n_frames
        perf.add("render.decode", reader.seconds, reader.frames)
        perf.add("render.draw", waited["render.draw"], n)
        perf.add("render.encode", waited["render.encode"], n, fps=writer.encode_fps)


def track_shuttle(video: Path, cache: Path | None, progress: Progress = _noop) -> np.ndarray | None:
    if cache and cache.exists():
        progress("shuttle", 1.0)
        return np.load(cache)
    if not ShuttleTracker.available():
        print("[nitobad] TrackNetV3 checkpoints not found: shuttle analysis skipped")
        return None
    tracker = ShuttleTracker.shared()
    for batch in SHUTTLE_BATCHES:
        try:
            res = tracker.track(video, progress=lambda f: progress("shuttle", f), batch=batch)
            break
        except RuntimeError as exc:
            if batch == SHUTTLE_BATCHES[-1] or not is_out_of_memory(exc):
                raise
            print(f"[nitobad] shuttle: GPU out of memory with batches of {batch}, trying smaller ones")
        free_gpu()  # outside the except block: the traceback no longer holds the tensors
    if cache:
        np.save(cache, res)
    progress("shuttle", 1.0)
    return res


def background(video: Path, cache: Path | None, frames: list[np.ndarray] | None = None) -> np.ndarray:
    """Median background image of the video (players removed), cached as JPEG. `frames`: frames
    spread over the video that the detection's decoding kept, when there are any."""
    if cache and cache.exists():
        img = cv2.imread(str(cache))
        if img is not None:
            return img
    img = background_image(video, frames=frames)
    if cache:
        cv2.imwrite(str(cache), img, [cv2.IMWRITE_JPEG_QUALITY, 92])
    return img


def calibrate_camera(
    video: Path, corners, width: int, height: int, focal: float | None, cache_dir: Path | None
) -> Camera:
    bg = background(video, cache_dir / "background.jpg" if cache_dir else None)
    return Camera.calibrate(Court(np.asarray(corners, dtype=np.float64)), width, height, bg, focal)


def trim_bounds(job: JobSettings, duration: float) -> tuple[float, float] | None:
    """(start, end) in seconds, or None when the whole video is analysed."""
    if not job.trim:
        return None
    start = max(0.0, float(job.trim[0] or 0.0))
    end = float(job.trim[1]) if len(job.trim) > 1 and job.trim[1] else duration
    end = min(end, duration)
    if end - start < 1.0 or (start < 0.05 and end > duration - 0.05):
        return None
    return start, end


def trimmed_video(video: Path, out_dir: Path, start: float, end: float, progress: Progress = _noop) -> Path:
    """Accurate cut of [start, end] (re-encoded at high quality, audio kept), cached."""
    path = out_dir / f"trim_{start:.2f}_{end:.2f}.mp4"
    if path.exists() and path.stat().st_size > 0:
        return path
    for old in out_dir.glob("trim_*.mp4"):
        old.unlink(missing_ok=True)
    progress("detect", 0.0)
    tmp = path.with_suffix(".tmp.mp4")
    try:
        run_process(
            [
                ffmpeg_bin(),
                "-hide_banner",
                "-loglevel",
                "error",
                "-y",
                "-ss",
                f"{start:.3f}",
                "-i",
                str(video),
                "-t",
                f"{end - start:.3f}",
                "-map",
                "0:v:0",
                "-map",
                "0:a:0?",
                "-c:v",
                "libx264",
                "-preset",
                "veryfast",
                "-crf",
                "14",
                "-pix_fmt",
                "yuv420p",
                "-c:a",
                "aac",
                "-b:a",
                "160k",
                "-movflags",
                "+faststart",
                str(tmp),
            ]
        )
    except BaseException:
        tmp.unlink(missing_ok=True)  # half a cut (cancelled, or ffmpeg failed)
        raise
    tmp.replace(path)
    return path


def _reset_caches(out_dir: Path, key: dict) -> None:
    """Detections, shuttle track and background depend on the part of the video analysed."""
    kfile = out_dir / "cache_key.json"
    old = json.loads(kfile.read_text(encoding="utf-8")) if kfile.exists() else {}
    if old != key:
        for name in (
            "detections.pkl",
            "detections_hires.pkl",
            "detections_zoom.pkl",
            "shuttle.npy",
            "background.jpg",
            "takes.npz",
        ):
            (out_dir / name).unlink(missing_ok=True)
        frames.remove(out_dir / "frames")
        kfile.write_text(json.dumps(key), encoding="utf-8")


NO_PLAYERS = "Could not find a frame where every player is visible"


def _analysis_plan(video: Path, out_dir: Path, all_dets, job: JobSettings, scanned, shuttle_raw):
    """The takes of the video and the job/detections on the padded timeline they need."""
    takes = video_takes(video, out_dir, all_dets, job, scanned)
    run, dets, shuttle = job, all_dets, shuttle_raw
    if takes.edited:
        fps = probe(video)["fps"]
        dets = takes.pad_dets(all_dets)
        shuttle = takes.pad_shuttle(shuttle_raw) if shuttle_raw is not None else None
        run = JobSettings.from_dict(
            {
                **asdict(job),
                "init_time": takes.padded(int(round(job.init_time * fps))) / fps,
                "rally_overrides": {str(takes.padded(int(k))): v for k, v in job.rally_overrides.items()},
                "hit_overrides": {str(takes.padded(int(k))): v for k, v in job.hit_overrides.items()},
            }
        )
    return takes, run, dets, shuttle


def _start_analysis(video, out_dir, all_dets, job, scanned, shuttle_raw, progress):
    """First tracking. Low-angle and low-resolution videos often miss the far players at the
    default detection size: retry at a larger size, then ignore an edit/off-air split that
    would have thrown away the frames where all of them are visible."""
    fps = probe(video)["fps"]
    takes, run, dets, shuttle = _analysis_plan(video, out_dir, all_dets, job, scanned, shuttle_raw)
    try:
        return build_analysis(video, dets, run), all_dets, takes, run, dets, shuttle
    except RuntimeError as exc:
        if NO_PLAYERS not in str(exc):
            raise
        last_error = exc

    if settings.pose_imgsz < FALLBACK_IMGSZ:
        print(f"[nitobad] no frame with every player at {settings.pose_imgsz} px: retrying at {FALLBACK_IMGSZ} px")
        hires = None
        try:
            hires = detect_all(video, out_dir / "detections_hires.pkl", progress, imgsz=FALLBACK_IMGSZ)
        except RuntimeError as exc:
            print(f"[nitobad] higher-resolution detection failed: {exc}")
        if hires is not None:
            all_dets = hires
            takes, run, dets, shuttle = _analysis_plan(video, out_dir, hires, job, scanned, shuttle_raw)
            try:
                analysis = build_analysis(video, dets, run)
                progress("track", 0.0)
                return analysis, all_dets, takes, run, dets, shuttle
            except RuntimeError as exc:
                if NO_PLAYERS not in str(exc):
                    raise
                last_error = exc

    if takes.edited:
        # A handheld start, a pan or a bump can look like another camera for the take detector.
        # If that split left no frame with all the players, analyse the video as one take.
        print("[nitobad] still no frame with every player: trying the video without its take/off-air split")
        take = Takes(on_air=np.ones(len(all_dets), bool), cuts=[], fps=fps)
        try:
            analysis = build_analysis(video, all_dets, job)
            progress("track", 0.0)
            return analysis, all_dets, take, job, all_dets, shuttle_raw
        except RuntimeError as exc:
            if NO_PLAYERS not in str(exc):
                raise
            last_error = exc
    raise last_error


def analyse(
    video: Path,
    out_dir: Path,
    job: JobSettings,
    progress: Progress = _noop,
    zoom: bool = True,
    perf: Perf | None = None,
):
    """Detection (cached) -> tracking -> events -> coaching. Returns (analysis, ev, video used).

    `zoom=False` skips the zoomed second detection pass (to rebuild something from the
    caches of an analysis made without it, exactly as it was). `perf` times each stage (perf.py).

    A cancelled analysis leaves from here by `Cancelled` (see cancel.py): the loops over the
    frames of the video and the score decoding stop where they are, the shorter steps
    (tracking, coaching) are followed by a checkpoint. What a finished step cached
    (detections, shuttle track) stays, so the next run starts from there."""
    out_dir.mkdir(parents=True, exist_ok=True)
    bounds = trim_bounds(job, probe(video)["duration_s"])
    _reset_caches(out_dir, {"trim": [round(v, 2) for v in bounds] if bounds else None})
    if bounds is not None:
        video = trimmed_video(video, out_dir, *bounds, progress)
        # times chosen on the original video (reference frame) move with the cut
        job = JobSettings.from_dict({**asdict(job), "init_time": max(0.0, job.init_time - bounds[0])})
    meta = probe(video)
    fps, n = meta["fps"], max(1, meta["n_frames"])
    if perf is not None:
        perf.set_video(fps, n)
    # The video is decoded once for the detection, and that decoding gives the court scan its
    # thumbnails and the camera its background frames as well (frames.py): neither decodes again.
    # A run that resumes from the cached detections keeps the thumbnails of the interrupted run,
    # or makes them with one decoding, as the scan used to.
    thumbs = frames.load(out_dir / "frames")
    det_file, bg_file = out_dir / "detections.pkl", out_dir / "background.jpg"
    if thumbs is None:
        thumbs = frames.FrameCache(out_dir / "frames", n, THUMB)
    making = not det_file.exists()
    bg_frames: list[np.ndarray] = []
    bg_at = set(np.linspace(0, max(0, n - 2), 25).astype(int).tolist()) if not bg_file.exists() else set()

    def on_frame(i: int, frame: np.ndarray) -> None:
        if making:
            thumbs.put(i, takes_thumb(frame))
        if i in bg_at:
            bg_frames.append(frame.copy())

    try:
        with stage(perf, "detect", n):
            all_dets = detect_all(video, det_file, progress, on_frame=on_frame, perf=perf)
        # as many thumbnails as frames were really decoded (the frame count of the file's header
        # is an estimate); the detections of an interrupted run may have come without any
        found = len(all_dets)
        if thumbs.written < found:
            with stage(perf, "scan.decode", found):
                for i, frame in enumerate(iter_frames(video)):
                    checkpoint()
                    if i < found:
                        thumbs.put(i, takes_thumb(frame))
        thumbs.finish()
        bg = background(video, bg_file, bg_frames or None)
        # the scan for cuts (takes.py) compares the thumbnails on the processor: it runs while
        # the graphics card follows the shuttle
        thumb_rows = thumbs.thumbs
        scan = Background(
            scan_video,
            video,
            out_dir,
            thumbs=thumb_rows[:found] if thumb_rows is not None else None,
            bg_image=bg,
            perf=perf,
        )
        try:
            free_gpu()
            with stage(perf, "shuttle", found if job.shuttle else None):
                shuttle_raw = track_shuttle(video, out_dir / "shuttle.npy", progress) if job.shuttle else None
            free_gpu()
            progress("track", 0.0)
            with stage(perf, "scan.wait"):
                scanned = scan.result()
        finally:
            scan.stop()
    except Cancelled:
        raise  # the thumbnails stay: the next run resumes from the cached detections
    except BaseException:
        del scan
        thumbs.release()
        raise
    else:
        del scan  # it holds a view of the thumbnails: gone before their file is deleted
        thumbs.release()
    # an edited video (other cameras, jump cuts between rallies) is analysed take by take, on
    # a timeline with a pause between two takes (see takes.py); `run` is the job on that timeline
    with stage(perf, "track"):
        analysis, all_dets, takes, run, dets, shuttle = _start_analysis(
            video, out_dir, all_dets, job, scanned, shuttle_raw, progress
        )
    if takes.edited:
        print(
            f"[nitobad] edited video: {len(takes.cuts) + 1} takes, "
            f"{(~takes.on_air).sum() / probe(video)['fps']:.0f} s shot by another camera"
        )
    checkpoint()
    # players too small or lost in the full picture: a second look, zoomed on their half court
    zoomed: dict[int, list[Detection]] = {}
    with stage(perf, "zoom"):
        if zoom:
            zoomed = zoom_detect(
                video, out_dir / "detections_zoom.pkl", _on_video(analysis, takes), job, progress, perf=perf
            )
    if zoomed:
        free_gpu()
        if takes.edited:
            zoomed = takes.pad_frames(zoomed)
        with stage(perf, "track.zoomed"):
            analysis = build_analysis(video, merge_detections(dets, zoomed), run, keep=analysis)
        checkpoint()
    cam = None
    with stage(perf, "camera"):
        if shuttle is not None or takes.edited:
            cam = calibrate_camera(video, job.corners, analysis.width, analysis.height, job.focal, out_dir)
    if takes.edited:
        swapped = takes.settle_partners(analysis, cam)
        if swapped:
            print(f"[nitobad] edited video: partners' names put back in {swapped} takes (from how tall they stand)")
    ev = None
    with stage(perf, "events"):
        if shuttle is not None:
            analysis.camera = cam
            ev, rallies, timeline = analyze_events(
                analysis,
                shuttle,
                run.score_start,
                run.rally_overrides,
                cam,
                run.score_final,
                parse_scores(run.score_sequence) or None,
                run.hit_overrides,
                run.handed,
            )
            analysis.shuttle_xy, analysis.rallies, analysis.timeline = ev.xy, rallies, timeline
        if takes.edited:
            takes.unpad(analysis, ev)
            analysis.on_air, analysis.takes = takes.on_air, takes.to_json()
    with stage(perf, "coach"):
        analysis.coach = coach_report(analysis, analysis.rallies, analysis.camera)
    checkpoint()
    return analysis, ev, video


def scan_video(
    video: Path,
    out_dir: Path,
    thumbs=None,
    bg_image: np.ndarray | None = None,
    perf: Perf | None = None,
) -> tuple[np.ndarray, np.ndarray]:
    """Per frame, likeness to the background view and change from the previous frame (takes.scan),
    cached. `thumbs`: the thumbnails the detection's decoding made (no decoding here then);
    `bg_image`: the background image, when it was computed already."""
    bg = bg_image if bg_image is not None else background(video, out_dir / "background.jpg")
    with stage(perf, "scan.work"):
        return scan_takes(video, bg, out_dir / "takes.npz", thumbs=thumbs)


def video_takes(
    video: Path,
    out_dir: Path,
    all_dets: list[list[Detection]],
    job: JobSettings,
    scanned: tuple[np.ndarray, np.ndarray] | None = None,
) -> Takes:
    """The takes of the video (one, unless it was edited): see takes.py. `scanned`: what
    `scan_video` gave, when it was run already."""
    project_detections(all_dets, Court(np.array(job.corners)))
    sim, diff = scanned if scanned is not None else scan_video(video, out_dir)
    return find_takes(sim, diff, all_dets, probe(video)["fps"])


def _on_video(analysis: Analysis, takes: Takes) -> Analysis:
    """What the zoomed detection needs of an analysis made on the padded timeline of an edited
    video, on the frames of the video: when each player was seen (always, as far as it is
    concerned, while another camera is on) and how big."""
    if not takes.edited:
        return analysis
    view = copy.copy(analysis)
    view.n_frames = len(takes.index)
    view.players = [copy.copy(p) for p in analysis.players]
    for p in view.players:
        p.observed = p.observed[takes.index] | ~takes.on_air
        p.height_px = p.height_px[takes.index]
    return view


def save_scene(path: Path, analysis: Analysis, ev) -> None:
    """3D replay data (camera + shuttle in 3D), see replay.py."""
    if ev is not None and analysis.camera is not None:
        replay.save_scene(path, analysis, ev, analysis.rallies, analysis.camera)


def ensure_scene(video: Path, out_dir: Path, job: JobSettings) -> bool:
    """Builds scene.npz for a job analysed before the 3D replay existed (from the caches,
    without touching its results). False when the caches are gone."""
    if (out_dir / "scene.npz").exists():
        return True
    if not (out_dir / "detections.pkl").exists() or not (out_dir / "shuttle.npy").exists():
        return False
    analysis, ev, _ = analyse(video, out_dir, job, zoom=(out_dir / "detections_zoom.pkl").exists())
    save_scene(out_dir / "scene.npz", analysis, ev)
    return (out_dir / "scene.npz").exists()


def last_timings(out_dir: Path) -> dict:
    """How long the last run took (stats.json, `timings`): {} when nothing says."""
    try:
        return json.loads((out_dir / "stats.json").read_text(encoding="utf-8")).get("timings") or {}
    except (OSError, ValueError):
        return {}


def run(video: Path, out_dir: Path, job: JobSettings, progress: Progress = _noop, render: bool = True) -> dict:
    """The whole analysis. `render=False`: everything but the HUD video, which stays as the previous run drew
    it. With the detections and the shuttle track in their caches, that is how a correction of the results
    (a winner, a shot, a name, the score) is computed: seconds instead of the minutes the video takes.

    `timings` in the statistics: how long the analysis took (`analyse_s`), whether it came from the caches
    (`from_cache`: then it is what a correction costs on this computer) and how long the video took to draw
    (`render_s`, of the last run that drew it).

    `perf` (perf.py): where that time went, stage by stage, with the frames per second and the
    real-time factor of each (the video's frame rate over the stage's: 2 means twice as slow as
    the video), and what the graphics card, the processor and the memory were used for. The whole
    of it, samples included, is written to `perf.json`; the summary without the samples is
    `perf` in the statistics, and the table is printed for the console."""
    worked = [False]  # something was detected again: the caches did not hold it all

    def watched(stage: str, frac: float) -> None:
        if frac < 1.0 and (stage in ("detect", "shuttle") or (stage == "track" and frac > 0.0)):
            worked[0] = True
        progress(stage, frac)

    before = last_timings(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    meta = probe(video)
    perf = Perf(meta["fps"], meta["n_frames"])
    perf.start()
    t0 = time.time()
    analysis, ev, video = analyse(video, out_dir, job, watched, perf=perf)
    with stage(perf, "results"):
        events = events_stats(analysis, ev, analysis.rallies) if ev is not None else None
        stats = analysis.stats()
    stats["events"] = events
    stats["coach"] = analysis.coach
    stats["team_names"] = analysis.team_names
    stats["takes"] = analysis.takes
    stats["settings"] = asdict(job)
    stats["timings"] = {
        "analyse_s": round(time.time() - t0, 1),
        "from_cache": not worked[0],
        "render_s": before.get("render_s"),
    }
    # the statistics, the tracks, the 3D scene and the video replace those of the previous
    # run together, once the video is complete: a run cancelled during the render (or one
    # that fails) leaves the previous result as it was
    with StagedResult(out_dir, keep=() if render else ("output.mp4",)) as staged:
        analysis.save_arrays(staged.path("tracks.npz"))
        save_scene(staged.path("scene.npz"), analysis, ev)
        progress("track", 1.0)
        if render:
            with stage(perf, "render", analysis.n_frames):
                t1 = time.time()
                render_video(video, analysis, staged.path("output.mp4"), HudOptions.from_dict(job.hud), progress, perf)
                stats["timings"]["render_s"] = round(time.time() - t1, 1)
        perf.stop()
        stats["perf"] = perf.summary()
        staged.path("stats.json").write_text(json.dumps(stats), encoding="utf-8")
    (out_dir / "perf.json").write_text(json.dumps(perf.report(), ensure_ascii=False), encoding="utf-8")
    for line in perf.lines():
        print(f"[nitobad] perf  {line}")
    return stats
