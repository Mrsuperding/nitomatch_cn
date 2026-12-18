"""性能监控（perf.py）与解码缓存（frames.py）：各阶段的耗时、帧率与实时处理倍速；缩略图与背景帧和
原来各自解码得到的一模一样；ffmpeg 报告的编码速度。不需要显卡与模型。"""

import time
from pathlib import Path

import cv2
import numpy as np
import pytest

from nitomatch.core import frames
from nitomatch.core import perf as perf_module
from nitomatch.core.perf import Perf, realtime_factor
from nitomatch.core.video import TimedFrames, VideoWriter, iter_frames
from nitomatch.sports.badminton import takes
from nitomatch.sports.badminton.camera import background_image


def test_the_real_time_factor_is_the_video_rate_over_the_processing_rate():
    assert realtime_factor(60, 30) == 2.0  # two seconds to process one second of video
    assert realtime_factor(60, 120) == 0.5  # twice as fast as the video
    assert realtime_factor(60, None) is None
    assert realtime_factor(60, 1) is None  # too few frames a second for the figure to mean anything


def test_each_stage_keeps_its_time_its_frames_and_its_speed():
    p = Perf(60, 600)
    with p.stage("detect", frames=600):
        time.sleep(0.01)
    p.add("render", 3.0, 600)  # the whole of the rendering, during which its three jobs went on
    p.add("render.decode", 2.0, 600)
    p.add("render.encode", 1.0, 600, fps=300.0)
    rep = p.report()
    by = {s["name"]: s for s in rep["stages"]}
    assert by["detect"]["frames"] == 600 and by["detect"]["seconds"] >= 0.01 and by["detect"]["fps"] > 0
    assert by["render.decode"]["fps"] == 300.0 and by["render.decode"]["realtime_factor"] == 0.2
    # the encoder's own figure is kept, not one computed from the time the frames were handed to it
    assert by["render.encode"]["fps"] == 300.0 and by["render.encode"]["seconds"] == 1.0
    # the parts of the rendering (a dot in their name) are not added to the whole
    assert rep["total"]["stage_seconds"] == pytest.approx(3.0 + by["detect"]["seconds"], abs=0.02)
    assert rep["frames"] == 600 and rep["duration_s"] == 10.0


def test_a_stage_met_twice_is_one_line_and_a_nested_one_is_counted_once():
    p = Perf(30, 300)
    with p.stage("detect", frames=100):
        time.sleep(0.005)
    with p.stage("detect", frames=200):
        time.sleep(0.005)
    with p.stage("render"):
        with p.stage("render"):
            time.sleep(0.01)
    stages = p.report()["stages"]
    assert [s["name"] for s in stages] == ["detect", "render"]
    assert stages[0]["frames"] == 300 and stages[0]["seconds"] >= 0.01
    assert stages[1]["seconds"] == pytest.approx(0.01, abs=0.01)


def test_the_resources_are_summarised_even_without_a_graphics_card(monkeypatch):
    monkeypatch.setattr(perf_module, "_nvidia", lambda query: None)  # no nvidia-smi here
    p = Perf(60, 600, sample_s=0.05)
    p.start()
    time.sleep(0.25)
    p.stop()
    res = p.resources()
    assert res["gpu_util_pct"] is None and res["gpu_mem_mb"] is None
    assert res["samples"] >= 2
    assert res["cpu_pct"]["max"] >= 0 and res["ram_mb"]["max"] > 0 and res["system_ram_pct"]["avg"] > 0
    assert p.wall_seconds >= 0.2
    summary = p.summary()
    assert "timeline" not in summary["resources"] and "timeline" in p.report()["resources"]
    lines = p.lines()
    assert lines[0].startswith("阶段") and any("合计" in line for line in lines)


def test_what_nvidia_smi_says_is_read(monkeypatch):
    answers = iter([[["73", "1823", "8192"]], [["GeForce RTX 5060"]]])  # a row per call
    monkeypatch.setattr(perf_module, "_nvidia", lambda query: next(answers))
    sample = Perf(60, 600).sample()
    assert sample["gpu_util"] == 73 and sample["gpu_mem_mb"] == 1823
    assert perf_module.gpu_in_use() == "GeForce RTX 5060"


def test_the_thumbnails_are_kept_for_every_frame_and_then_deleted(tmp_path):
    cache = frames.FrameCache(tmp_path / "frames", 10, (160, 90))
    for i in range(10):
        cache.put(i, np.full((90, 160), i, np.uint8))
    cache.finish()
    again = frames.load(tmp_path / "frames")
    assert again is not None and again.written == 10
    assert int(again.thumbs[7].mean()) == 7
    view = again.thumbs[3]  # a view left somewhere does not keep the file undeletable
    again.release()
    del view
    cache.release()  # the first mapping of the same file has to go too (one cache at a time, as in the analysis)
    assert not (tmp_path / "frames").exists()


def test_an_incomplete_cache_is_not_reused(tmp_path):
    cache = frames.FrameCache(tmp_path / "frames", 5, (160, 90))
    cache.put(0, np.zeros((90, 160), np.uint8))
    assert frames.load(tmp_path / "frames") is None
    cache.release()


def a_video(path: Path, n: int = 30) -> Path:
    writer = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"mp4v"), 30, (320, 180))
    for i in range(n):
        frame = np.full((180, 320, 3), 60, np.uint8)
        cv2.rectangle(frame, (40 + i, 30), (120 + i, 150), (200, 120, 40), -1)
        cv2.circle(frame, (250, 90 + (i % 5) * 8), 12, (230, 230, 230), -1)
        writer.write(frame)
    writer.release()
    return path


def test_the_scan_from_cached_thumbnails_is_the_scan_from_the_video(tmp_path):
    video = a_video(tmp_path / "clip.mp4")
    decoded = [f for f in iter_frames(video)]
    background = background_image(video, n=5)
    reference = takes.scan(video, background)
    thumbs = [takes.thumb_bytes(f) for f in decoded]
    from_cache = takes.scan(video, background, thumbs=thumbs)
    assert len(from_cache[0]) == len(decoded) == len(reference[0])
    assert np.array_equal(from_cache[0], reference[0]) and np.array_equal(from_cache[1], reference[1])


def test_the_background_from_kept_frames_is_the_background_from_seeks(tmp_path):
    video = a_video(tmp_path / "clip.mp4")
    decoded = [f for f in iter_frames(video)]
    total = len(decoded)
    kept = [decoded[i] for i in np.linspace(0, max(0, total - 2), 25).astype(int)]
    assert np.array_equal(background_image(video, frames=kept), background_image(video))


def test_the_decoding_time_is_kept_apart_from_the_work_done_meanwhile(tmp_path):
    video = a_video(tmp_path / "clip.mp4")
    reader = TimedFrames(iter_frames(video))
    for frame in reader:
        time.sleep(0.002)  # some work on each frame, after it was decoded
    assert reader.frames == 30 and 0 < reader.seconds < 30 * 0.002


def test_ffmpeg_reports_how_fast_it_encoded(tmp_path):
    out = tmp_path / "out.mp4"
    writer = VideoWriter(out, 320, 180, 30)
    for i in range(30):
        writer.write(np.full((180, 320, 3), i * 8 % 255, np.uint8))
        time.sleep(0.005)
    writer.close()
    assert writer.encoded_frames == 30 and writer.encode_seconds > 0.5
    assert writer.encode_fps is not None and writer.encode_fps > 30  # faster than the frames arrived
    assert out.exists()


# ---- in the pipeline
def test_the_detection_s_decoding_makes_the_thumbnails_of_every_frame(monkeypatch, tmp_path):
    from types import SimpleNamespace

    from nitomatch.sports.badminton import pipeline

    video = a_video(tmp_path / "clip.mp4")
    monkeypatch.setattr(pipeline, "PoseDetector", SimpleNamespace(shared=lambda **kwargs: SimpleNamespace(imgsz=1280)))
    monkeypatch.setattr(pipeline, "_detect_batch", lambda det, batch: [[] for _ in batch])  # no model here
    thumbs = frames.FrameCache(tmp_path / "frames", 30, takes.THUMB)
    seen = []
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(pipeline.settings, "batch_size", 4)
        p = Perf(30, 30)
        dets = pipeline.detect_all(
            video, None, on_frame=lambda i, frame: (thumbs.put(i, takes.thumb_bytes(frame)), seen.append(i)), perf=p
        )
    assert len(dets) == 30 and seen == list(range(30)) and thumbs.written == 30
    for i, frame in enumerate(iter_frames(video)):
        assert np.array_equal(thumbs.thumbs[i], takes.thumb_bytes(frame))
    stage = next(s for s in p.report()["stages"] if s["name"] == "detect.decode")
    assert stage["frames"] == 30 and stage["fps"] is not None
    thumbs.release()


def test_a_run_reports_where_its_time_went(monkeypatch, tmp_path, capsys):
    import json
    from types import SimpleNamespace

    from nitomatch.sports.badminton import pipeline
    from nitomatch.sports.badminton.pipeline import JobSettings

    video = a_video(tmp_path / "clip.mp4")
    analysis = SimpleNamespace(
        stats=lambda: {"players": []},
        save_arrays=lambda path: None,
        team_names=["A", "B"],
        takes=None,
        coach=None,
        rallies=None,
        camera=None,
    )

    def analyse(video, out_dir, job, progress, zoom=True, perf=None):
        with perf.stage("detect", 30):
            time.sleep(0.02)
        return analysis, None, video

    monkeypatch.setattr(pipeline, "analyse", analyse)
    out_dir = tmp_path / "job"
    job = JobSettings(corners=[[0, 0], [1, 0], [1, 1], [0, 1]], mode="doubles", hud={"lang": "zh"})
    stats = pipeline.run(video, out_dir, job, render=False)
    stage = stats["perf"]["stages"][0]
    assert stage["name"] == "detect" and stage["frames"] == 30 and stage["fps"] > 0
    assert stats["perf"]["total"]["seconds"] >= 0.02 and "timeline" not in stats["perf"]["resources"]
    whole = json.loads((out_dir / "perf.json").read_text(encoding="utf-8"))
    assert whole["video_fps"] == 30 and len(whole["resources"]["timeline"]) >= 1
    assert any("detect" in line for line in capsys.readouterr().out.splitlines() if "perf" in line)
