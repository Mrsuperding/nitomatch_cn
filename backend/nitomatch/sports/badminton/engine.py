"""羽毛球分析在任务存储眼里的样子（`nitomatch.core.jobs` 的 `EngineProtocol`）。

流水线会加载 PyTorch 与模型：它推迟到第一次用到时才导入，这样任务存储（队列、取消、任务文件）可以
在没有它们的情况下使用和测试。任务存储默认用的引擎就是它（经 `nitomatch.sports` 注册表取得）。
"""

from __future__ import annotations

from pathlib import Path
from typing import Callable

Progress = Callable[[str, float], None]


class Engine:
    def validate(self, settings: dict) -> None:
        from .pipeline import JobSettings

        JobSettings.from_dict(settings)

    def run(self, video: Path, out_dir: Path, settings: dict, progress: Progress, render: bool = True) -> None:
        from .pipeline import JobSettings, run

        run(video, out_dir, JobSettings.from_dict(settings), progress, render=render)
