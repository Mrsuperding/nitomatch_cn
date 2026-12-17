"""上传大小上限（NITOMATCH_MAX_UPLOAD_MB）。

两处防线：接口层按浏览器报的大小先拒绝（4xx 而不是先传完），
jobs.new_job 边写边计数，超限立即中止并删掉半个文件——一个 4 GB 的上传
不能因为超限而在磁盘上留下残留。
"""

import io

import pytest

from nitomatch.core import jobs
from nitomatch.core.config import Settings


def _stream(size: int) -> io.BytesIO:
    return io.BytesIO(b"x" * size)


def test_settings_reads_the_limit_in_megabytes(monkeypatch):
    monkeypatch.setenv("NITOMATCH_MAX_UPLOAD_MB", "8")
    settings = Settings()
    assert settings.max_upload_mb == 8
    assert settings.max_upload_bytes == 8 * 1024 * 1024


def test_the_limit_defaults_to_four_gigabytes(monkeypatch):
    monkeypatch.delenv("NITOMATCH_MAX_UPLOAD_MB", raising=False)
    assert Settings().max_upload_mb == 4096


def test_cors_origins_come_from_the_environment(monkeypatch):
    monkeypatch.setenv("NITOMATCH_CORS_ORIGINS", "http://localhost:5173, http://192.168.1.7:8000")
    assert Settings().cors_origins == ("http://localhost:5173", "http://192.168.1.7:8000")


def test_cors_origins_default_to_the_vite_dev_server(monkeypatch):
    monkeypatch.delenv("NITOMATCH_CORS_ORIGINS", raising=False)
    assert "http://localhost:5173" in Settings().cors_origins


def _registered(root):
    """登记过的任务（有 job.json 才算）——一次失败的上传绝不能变成任务。"""
    return [p.name for p in root.rglob("job.json")]


def test_an_upload_over_the_limit_leaves_no_job_behind(tmp_path):
    with pytest.raises(ValueError, match="too large"):
        jobs.new_job(tmp_path, "match.mp4", _stream(2048), max_bytes=1024)
    assert _registered(tmp_path) == []


def test_an_upload_under_the_limit_is_not_refused_by_the_limit(tmp_path):
    # 内容不是真视频，probe 会失败并抛错；这里只验证"不是被大小限制拦下的"
    with pytest.raises(Exception) as excinfo:
        jobs.new_job(tmp_path, "match.mp4", _stream(512), max_bytes=1024)
    assert "too large" not in str(excinfo.value)


def test_an_empty_upload_is_refused(tmp_path):
    with pytest.raises(ValueError, match="empty"):
        jobs.new_job(tmp_path, "match.mp4", _stream(0))
    assert _registered(tmp_path) == []
