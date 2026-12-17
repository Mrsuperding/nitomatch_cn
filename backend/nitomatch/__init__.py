"""NitoMatch 的 Python 包：与运动无关的核心（`core/`）与各运动的实现（`sports/`）。

- `nitomatch.core`：配置、设备与显存、视频读写、取消、渲染进程池、人员姿态检测、任务存储、HTTP 接口中
  与运动无关的部分。
- `nitomatch.sports.badminton`：羽毛球引擎（球场、球员与羽毛球跟踪、击球与回合、比分、教练建议、HUD
  视频、三维回放）和它自己的接口路由。`nitomatch.sports` 是运动的注册表。
- `exchange.py`：比赛数据包的读写，各运动共用。

入口：`uvicorn nitomatch.core.api:app`（接口与界面）、`python -m nitomatch.cli`（命令行）、
`python -m nitomatch.worker`（远程 worker）。

旧的包名 `nitobad` 保留为兼容层（`backend/nitobad/`）：重新导出原来的全部名字，已有脚本、缓存的分析结果
（pickle）和 `uvicorn nitobad.api:app` 继续可用；新代码请从 `nitomatch` 导入。
迁移的步骤与各模块的去向见 docs/architecture.md。
"""
