"""Finding every player when the default detection is too small or an edit split is wrong."""

from pathlib import Path
from types import SimpleNamespace

from nitomatch.sports.badminton import pipeline
from nitomatch.sports.badminton.takes import Takes


def _no_players():
    return RuntimeError(pipeline.NO_PLAYERS + ". Check the court corners.")


def _run(monkeypatch, tmp_path, build, plans, detect):
    """Call _start_analysis with fake plans and detection; returns (result, calls)."""
    calls = {"detect": []}
    job = SimpleNamespace(init_time=0.0)
    monkeypatch.setattr(pipeline, "probe", lambda video: {"fps": 25.0})
    monkeypatch.setattr(pipeline, "_analysis_plan", lambda video, out, all_dets, j, scanned, shuttle: plans(all_dets))
    monkeypatch.setattr(pipeline, "build_analysis", build)

    def fake_detect(video, cache, progress, **kwargs):
        calls["detect"].append((cache, kwargs))
        return detect()

    monkeypatch.setattr(pipeline, "detect_all", fake_detect)
    result = pipeline._start_analysis(Path("video.mp4"), tmp_path, [["default"]], job, None, None, lambda *_: None)
    return result, calls


def test_the_normal_plan_is_used_when_every_player_is_found(monkeypatch, tmp_path):
    takes = SimpleNamespace(edited=False)

    def plans(dets):
        return takes, "run", dets, "shuttle"

    def build(video, dets, run):
        return "analysis"

    (analysis, all_dets, got_takes, run, dets, shuttle), calls = _run(monkeypatch, tmp_path, build, plans, lambda: [])
    assert analysis == "analysis" and got_takes is takes and dets == [["default"]]
    assert calls["detect"] == []


def test_a_higher_resolution_detection_is_tried_when_no_frame_has_all_players(monkeypatch, tmp_path):
    monkeypatch.setattr(pipeline.settings, "pose_imgsz", 1280)
    takes = SimpleNamespace(edited=True)
    hi = [["hi"]]
    calls = {"n": 0}

    def plans(dets):
        return takes, "run", dets, "shuttle"

    def build(video, dets, run):
        calls["n"] += 1
        if calls["n"] == 1:
            raise _no_players()
        assert dets is hi
        return "analysis"

    (analysis, all_dets, got_takes, run, dets, shuttle), call = _run(monkeypatch, tmp_path, build, plans, lambda: hi)
    assert analysis == "analysis" and all_dets is hi
    assert got_takes is takes and dets is hi
    cache, kwargs = call["detect"][0]
    assert cache == tmp_path / "detections_hires.pkl"
    assert kwargs == {"imgsz": pipeline.FALLBACK_IMGSZ}


def test_a_false_edit_split_is_ignored_when_even_the_higher_resolution_pass_fails(monkeypatch, tmp_path):
    monkeypatch.setattr(pipeline.settings, "pose_imgsz", 1280)
    job = SimpleNamespace(init_time=0.0)
    edited = SimpleNamespace(edited=True)
    monkeypatch.setattr(pipeline, "probe", lambda video: {"fps": 25.0})
    monkeypatch.setattr(
        pipeline, "_analysis_plan", lambda video, out, all_dets, j, scanned, shuttle: (edited, "padded", all_dets, None)
    )

    # build called with the job itself (not the padded plan) means the raw-video fallback
    def build(video, dets, run):
        if run is job:
            return "raw-analysis"
        raise _no_players()

    monkeypatch.setattr(pipeline, "build_analysis", build)
    monkeypatch.setattr(pipeline, "detect_all", lambda *args, **kwargs: [["hi"]])
    analysis, all_dets, takes, run, dets, shuttle = pipeline._start_analysis(
        Path("video.mp4"), tmp_path, [["default"]], job, None, None, lambda *_: None
    )
    assert analysis == "raw-analysis"
    assert isinstance(takes, Takes) and not takes.edited
    assert takes.on_air.tolist() == [True]
    assert run is job and all_dets == [["hi"]] and dets == [["hi"]]
