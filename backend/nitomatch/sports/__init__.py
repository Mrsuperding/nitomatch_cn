"""各运动：注册表与默认运动。

`core/` 只通过这里找某个运动的部件，不直接 import 具体运动的子包；每个运动是 `sports/` 下的一个
子包（本分支只有 `badminton/`）。一个运动子包向核心提供：

    NAME          三语名称（`/api/sports` 用）
    engine()      任务存储用的分析引擎：`validate(settings)` 与 `run(video, out_dir, settings, progress, render)`
    router()      这个运动自己的 HTTP 路由（FastAPI `APIRouter`），挂在 `/api/<运动>` 下
    health()      `/api/health` 里属于这个运动的字段（模型是否就绪）
    cli_module()  命令行模块（`main(argv)`），`python -m nitomatch.cli` 转到这里
    worker_module() 远程 worker 模块（`main(argv)`），`python -m nitomatch.worker` 转到这里

下一步（docs/architecture.md 第 4、5 节）把这些收敛成 `Sport` 协议：由流水线向协议索取球场、球跟踪、
击球规则、比分解码等部件，届时这里就是 `SPORTS = {"badminton": Badminton()}`。
"""

from __future__ import annotations

from importlib import import_module
from types import ModuleType

SPORTS = ("badminton",)  # 本分支（_cn）只保留羽毛球
DEFAULT = "badminton"  # 没写运动的地方都用它：迁移前建立的旧任务、不带运动前缀的接口、命令行


def package(sport: str) -> ModuleType:
    """运动 `sport` 的子包；不认识的运动抛 `KeyError`（接口层转成 404）。"""
    if sport not in SPORTS:
        raise KeyError(sport)
    return import_module(f"{__name__}.{sport}")
