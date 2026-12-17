"""羽毛球引擎：球场标定、球员跟踪、羽毛球跟踪、击球与回合、比分、教练建议、HUD 视频与三维回放。

各模块的职责见 docs/architecture.md 第 2 节。这里只有惰性入口：导入这个子包不会加载 PyTorch、模型
或整套接口，任务存储只要引擎时（`nitomatch.core.jobs`）不必连带导入其余部分。对外提供什么，
见 `nitomatch/sports/__init__.py` 的说明。
"""

from __future__ import annotations

NAME = {"zh": "羽毛球", "en": "Badminton", "fr": "Badminton"}


def engine():
    """任务存储使用的引擎（`Engine`：校验设置、运行流水线）。"""
    from .engine import Engine

    return Engine()


def router():
    """这个运动的 HTTP 路由，由 `nitomatch.core.api` 挂到 `/api/badminton`（以及兼容用的 `/api`）。"""
    from .api import router

    return router


def health() -> dict:
    """`/api/health` 里属于羽毛球的字段：羽毛球跟踪模型是否就绪。"""
    from .shuttle import ShuttleTracker

    return {"shuttle_model": ShuttleTracker.available()}


def cli_module():
    """命令行模块（`main(argv)`）。名字里带 module：`cli` 这个名字要留给同名的子模块。"""
    from . import cli

    return cli


def worker_module():
    """远程 worker 模块（`main(argv)`）。"""
    from . import worker

    return worker
