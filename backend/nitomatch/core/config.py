"""Paths and tunable settings (override with NITOMATCH_* environment variables)."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

ENV_PREFIX = "NITOMATCH_"


def env_raw(name: str) -> str | None:
    """Value of the environment variable NITOMATCH_<name>, or None when it is not set."""
    return os.environ.get(ENV_PREFIX + name) or None


# this file is backend/nitomatch/core/config.py: two levels up is backend/, one more the repository root
BACKEND_DIR = Path(__file__).resolve().parents[2]
ROOT_DIR = BACKEND_DIR.parent
DATA_DIR = Path(env_raw("DATA_DIR") or ROOT_DIR / "data")
JOBS_DIR = DATA_DIR / "jobs"
MODELS_DIR = Path(env_raw("MODELS_DIR") or BACKEND_DIR / "models")
KNOWLEDGE_DIR = ROOT_DIR / "knowledge"


def _env(name: str, default):
    raw = env_raw(name)
    if raw is None:
        return default
    return type(default)(raw)


def _cors_origins() -> tuple[str, ...]:
    raw = env_raw("CORS_ORIGINS") or "http://localhost:5173,http://127.0.0.1:5173"
    return tuple(origin.strip() for origin in raw.split(",") if origin.strip())


@dataclass
class Settings:
    """Values read from the environment.

    Every field is a `default_factory`, so a new `Settings()` reads the environment
    again (tests and the `--set` options rely on it); the module-level `settings` below
    is read once, when the app starts.
    """

    pose_model: str = field(default_factory=lambda: _env("POSE_MODEL", "yolo11m-pose.pt"))
    pose_imgsz: int = field(default_factory=lambda: _env("POSE_IMGSZ", 1280))
    pose_conf: float = field(default_factory=lambda: _env("POSE_CONF", 0.25))
    batch_size: int = field(default_factory=lambda: _env("BATCH_SIZE", 8))
    # video encoder: "auto" picks the graphics card's one when it works (encoders.py), else libx264
    encoder: str = field(default_factory=lambda: _env("ENCODER", "auto"))
    crf: int = field(default_factory=lambda: _env("CRF", 20))
    # processes drawing the HUD of the video (render_pool.py): 0 = one per free core, at most 4
    render_workers: int = field(default_factory=lambda: _env("RENDER_WORKERS", 0))
    # 单个上传文件的大小上限（MB）。局域网里手机传视频、公网暴露时都要有个上限：
    # 0 表示不限制（只应在完全可信的环境里用）
    max_upload_mb: int = field(default_factory=lambda: _env("MAX_UPLOAD_MB", 4096))
    # 允许访问接口的浏览器来源，逗号分隔。默认只允许本机 Vite 开发服务器；
    # 用 start.ps1 在 8000 端口同时提供界面时同源，不需要跨域
    cors_origins: tuple[str, ...] = field(default_factory=_cors_origins)

    @property
    def max_upload_bytes(self) -> int:
        return self.max_upload_mb * 1024 * 1024


settings = Settings()
