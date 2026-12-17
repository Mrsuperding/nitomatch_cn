"""架构的守卫（docs/architecture.md）：

- 核心不依赖具体运动：`nitomatch/core` 只能经 `nitomatch.sports` 注册表找运动的部件；
- 旧包名 `nitobad` 是完整的兼容层：旧路径上的名字就是新路径上的同一个对象，迁移前写的 pickle 还能读；
- 任务知道自己属于哪项运动，迁移前建立的任务按默认运动（羽毛球）算；
- 接口既能用 `/api/<运动>/...` 访问，也保留不带前缀的 `/api/...`。
"""

from __future__ import annotations

import ast
import importlib
import json
import pickle
import runpy
import sys
from pathlib import Path

import numpy as np
import pytest

BACKEND = Path(__file__).resolve().parents[1]
REGISTRY = {"DEFAULT", "SPORTS", "package"}  # nitomatch.sports 对外提供的名字：core 只可以用这些

# 旧包名 -> (新模块, 名字)。只列各模块最有代表性的；"旧模块的每个导出都能导入"由下一个测试保证
LEGACY = {
    "api": ("nitomatch.core.api", "app"),
    "jobs": ("nitomatch.core.jobs", "JobStore"),
    "detect": ("nitomatch.core.pose", "Detection"),
    "video": ("nitomatch.core.video", "VideoWriter"),
    "scoring": ("nitomatch.sports.badminton.scoring", "decode"),
    "events": ("nitomatch.sports.badminton.events", "EventAnalyzer"),
    "hud": ("nitomatch.sports.badminton.hud", "HudRenderer"),
    "pipeline": ("nitomatch.sports.badminton.pipeline", "run"),
    "shuttle": ("nitomatch.sports.badminton.shuttle", "ShuttleTracker"),
    "exchange": ("nitomatch.sports.badminton.exchange", "export_job"),
}


def test_core_never_imports_a_sport():
    """core/ 只认识 `nitomatch.sports`（注册表）这个模块本身，不认识某个具体运动。"""
    offenders = []
    for path in sorted((BACKEND / "nitomatch" / "core").glob("*.py")):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.ImportFrom) and node.module and node.module.startswith("nitomatch.sports"):
                if node.module != "nitomatch.sports" or not {a.name for a in node.names} <= REGISTRY:
                    offenders.append(f"{path.name}: from {node.module} import {', '.join(a.name for a in node.names)}")
            elif isinstance(node, ast.Import):
                offenders += [
                    f"{path.name}: import {a.name}" for a in node.names if a.name.startswith("nitomatch.sports.")
                ]
    assert not offenders, "\n".join(offenders)


@pytest.mark.parametrize("old", sorted(LEGACY))
def test_old_names_are_the_new_objects(old):
    pytest.importorskip("torch")  # 其中一些模块会加载流水线
    module, name = LEGACY[old]
    assert getattr(importlib.import_module(f"nitobad.{old}"), name) is getattr(importlib.import_module(module), name)


def test_the_old_engine_is_the_badminton_engine_and_the_store_fits_the_protocol(tmp_path):
    from nitobad.jobs import Engine as OldEngine
    from nitomatch.core.jobs import EngineProtocol, JobStore
    from nitomatch.sports.badminton.engine import Engine

    assert OldEngine is Engine  # nitobad.jobs.Engine 仍是能直接实例化的那个类
    assert isinstance(Engine(), EngineProtocol)
    assert isinstance(JobStore(tmp_path / "jobs", engine=Engine()).engine, EngineProtocol)


def test_a_pickle_written_before_the_move_still_loads():
    """迁移前缓存的 detections.pkl 记录的是 `nitobad.detect.Detection`：兼容层必须让这个路径仍指向同一个类。"""
    from nitobad.detect import Detection as OldDetection
    from nitomatch.core.pose import Detection

    detection = Detection(bbox=np.zeros(4), conf=0.9, kpts=np.zeros((17, 3), np.float32))
    # 协议 2 把类名写成明文，长度不进数据：可以把路径改写成迁移前程序写出的样子
    data = pickle.dumps(detection, protocol=2)
    assert b"nitomatch.core.pose" in data  # 新代码写出的缓存用新路径
    old_style = data.replace(b"nitomatch.core.pose", b"nitobad.detect")  # 迁移前的程序写出的样子
    loaded = pickle.loads(old_style)
    assert type(loaded) is Detection and loaded.conf == pytest.approx(0.9)
    assert OldDetection is Detection


def test_jobs_say_which_sport_they_are(tmp_path):
    import cv2

    from nitomatch.core.jobs import JobStore
    from nitomatch.sports import DEFAULT
    from nitomatch.sports.badminton.engine import Engine

    store = JobStore(tmp_path / "jobs", engine=Engine())
    # 迁移前建立的任务：job.json 里没有 sport
    (tmp_path / "jobs" / "abc123def456").mkdir()
    (tmp_path / "jobs" / "abc123def456" / "job.json").write_text(
        json.dumps({"id": "abc123def456", "status": "uploaded"})
    )
    assert store.get("abc123def456")["sport"] == DEFAULT == "badminton"
    assert [job["sport"] for job in store.list()] == ["badminton"]
    # 新建的任务记下运动：OpenCV 读网页链接就像读文件一样，这里借用本地的一段视频
    video = tmp_path / "match.avi"
    writer = cv2.VideoWriter(str(video), cv2.VideoWriter_fourcc(*"MJPG"), 25, (320, 180))
    for i in range(50):
        writer.write(np.full((180, 320, 3), i * 4 % 255, np.uint8))
    writer.release()
    new = store.create_remote("match.mp4", str(video))
    assert new["sport"] == "badminton"
    assert json.loads((store.dir(new["id"]) / "job.json").read_text(encoding="utf-8"))["sport"] == "badminton"


def test_the_api_serves_the_sport_under_its_own_prefix():
    pytest.importorskip("torch")
    from fastapi.testclient import TestClient

    from nitomatch.core import api

    client = TestClient(api.app)
    sports = client.get("/api/sports")
    assert sports.status_code == 200 and [s["id"] for s in sports.json()] == ["badminton"]
    assert sports.json()[0]["name"]["zh"] == "羽毛球"
    assert set(client.get("/api/health").json()) == {
        "ok",
        "gpu",
        "device",
        "accelerator",
        "pose_model",
        "shuttle_model",
    }
    # 同一批处理函数，两种地址：任务不存在时的回答一样
    for path in ("/api/jobs/ffff", "/api/badminton/jobs/ffff"):
        answer = client.get(path)
        assert answer.status_code == 404 and answer.json()["detail"] == "job not found", path
    assert client.get("/api/jobs").status_code == client.get("/api/badminton/jobs").status_code == 200
    unknown = client.get("/api/tennis/jobs/ffff")  # 不认识的运动没有挂任何路由：不会走到任务的处理函数
    assert not (unknown.status_code == 404 and unknown.json() == {"detail": "job not found"})
    assert client.get("/api/network").status_code == 200  # 与运动无关的地址
    # 接口文档里每个地址只出现一次：带运动前缀的是正式地址，不带前缀的那一份是兼容副本
    paths = client.get("/openapi.json").json()["paths"]
    assert "/api/badminton/jobs/{job_id}/start" in paths and "/api/badminton/jobs" in paths
    assert "/api/jobs/{job_id}/start" not in paths and "/api/jobs" in paths


@pytest.mark.parametrize("entry", ["nitomatch.cli", "nitobad.cli", "nitomatch.worker", "nitobad.worker"])
def test_the_command_line_entries_answer_help(entry, monkeypatch, capsys):
    """`python -m <入口> --help`：新旧两个入口都通（参数由运动的命令行定义）。"""
    monkeypatch.setattr(sys, "argv", [entry, "--help"])
    with pytest.raises(SystemExit) as stop:
        runpy.run_module(entry, run_name="__main__")
    assert stop.value.code == 0
    assert capsys.readouterr().out.strip()
