# 代码架构

本文说明当前代码如何组织、各模块的职责边界，以及尚未完成的拆分路径。原则：**结构可以变，行为不能变**——任何搬迁都必须以"同一批测试视频跑出同样结果"作为通过条件。

## 1. 数据流

整条流水线对羽毛球是固定的：

```
视频 → 球场标定 → 球员（姿态 + 跟踪）→ 羽毛球 → 击球 / 落地 / 回合
     → 比分 → 统计 + 教练建议 → HUD 视频
```

每个环节对应一到两个模块，模块之间只通过 dataclass 和 NumPy 数组传递数据，不共享全局状态。

## 2. 当前结构

Python 包已经从 `nitobad` 迁到 `nitomatch`（迁移步骤见第 5 节）：

```
backend/
  nitomatch/                  Python 包
    core/                     与运动无关的核心（不依赖任何一项运动）
    sports/                   各运动；sports/__init__.py 是注册表（SPORTS、DEFAULT、package()）
      badminton/              羽毛球引擎 + 它自己的接口路由
    exchange.py               比赛数据包的公共读写
    cli.py / worker.py        命令行与远程 worker 的入口：转到默认运动（羽毛球）
  nitobad/                    旧包名的兼容层：每个模块只重新导出 nitomatch 里的同名名字
  tests/                      不依赖模型与 GPU 的测试
  models/                     模型权重（不入库）
  requirements.txt
```

入口：`uvicorn nitomatch.core.api:app`（接口与界面）、`python -m nitomatch.cli`、`python -m nitomatch.worker`。

### `nitomatch/core/`：与运动无关

| 模块 | 行数 | 职责 |
|---|---|---|
| `api.py` | 291 | FastAPI 应用：跨域、服务模式令牌、健康检查、网络地址、`/api/sports`、任务的管理（上传、列表、删除、取消、缩略图、帧、视频）、图片资源、界面文件；把各运动的路由挂到 `/api/<运动>` |
| `http.py` | 28 | 接口层共用的辅助：取任务存储、按 id 取任务、校验借来的视频链接、输出 JPEG |
| `perf.py` | 250 | 性能监控：各阶段的耗时、帧数与实时处理倍速，显卡/处理器/内存的逐秒采样，汇总成 `perf.json` |
| `frames.py` | 90 | 解码缓存：机位扫描用的缩略图由球员检测那一遍解码顺手生成（任务目录的 `frames/`，用完即删） |
| `jobs.py` | 429 | 任务存储、队列、状态机；`EngineProtocol` 是流水线在存储眼里的样子 || `pose.py` | 205 | YOLO 姿态检测（人员检测、关键点、落地点、外观描述） |
| `render_pool.py` | 172 | 多进程渲染结果视频 |
| `video.py` | 154 | 解码、取帧、ffmpeg 封装 |
| `device.py` | 110 | 计算设备探测 |
| `cancel.py` | 95 | 任务取消 |
| `encoders.py` | 78 | 视频编码器选择 |
| `memory.py` | 74 | 显存/内存预算 |
| `service.py` | 62 | 服务模式（Bearer 鉴权、借来的文件） |
| `outputs.py` | 61 | 产物路径约定、结果文件的事务替换 |
| `config.py` | 46 | 环境变量与路径 |
| `version.py` | 19 | 版本号（与 package.json、pyproject.toml 同步，见 scripts/check_version.py） |

### `nitomatch/sports/badminton/`：羽毛球

| 模块 | 行数 | 职责 |
|---|---|---|
| `events.py` | 2207 | 击球、落地、回合切分、球路分类、事件时间线 |
| `hud.py` | 1411 | HUD 绘制：顶栏、面板、卡片、球场图、羽毛球尾迹、事件横幅 |
| `coach.py` | 1135 | 教练规则引擎，读取 `knowledge/*.yaml` 生成建议 |
| `pipeline.py` | 786 | 编排整条分析流程，串联各阶段并写产物 |
| `tactics.py` | 659 | 战术统计：站位、回合结构、得分模式 |
| `tracker.py` | 608 | 多人跟踪与身份维持 |
| `api.py` | 514 | 羽毛球分析的路由：球场标定、预览、开始分析、修正、统计、导出、三维回放、借来的文件 |
| `replay.py` | 411 | 3D 回放数据（抬升骨架、三维球、相机） |
| `cli.py` | 395 | 命令行 |
| `scoring.py` | 373 | 比分解码（动态规划） |
| `shuttle.py` | 364 | TrackNetV3 推理与羽毛球轨迹 |
| `photo_calib.py` | 351 | 照片自动标定球场四角 |
| `frames_export.py` | 320 | 逐帧数据导出 |
| `trajectory.py` | 336 | 三维弹道拟合（重力 + 阻力） |
| `takes.py` | 311 | 回合切分：机位一致性判定（手持抖动容忍） |
| `worker.py` | 303 | 远程 worker |
| `analysis.py` | 297 | 速度、距离、体能、热区、双打站位 |
| `hud_preview.py` | 256 | HUD 实时预览 |
| `camera.py` | 214 | 由球场 + 网高还原三维相机 |
| `export.py` | 185 | `match.json` 导出 |
| `exchange.py` | 163 | 羽毛球分析的数据包（用 `nitomatch/exchange.py` 读写） |
| `i18n.py` | 164 | 画进视频的文案（zh/en/fr） |
| `court_detect.py` | 116 | 球场线检测 |
| `court.py` | 112 | 球场几何模型（BWF 尺寸、图像 ↔ 球场单应） |
| `engine.py` | 14 | `Engine`：任务存储调用的入口（校验设置、运行流水线） |

### 两条规则

- **`core/` 不依赖具体运动。** 它需要某个运动的部件（引擎、路由、模型是否就绪）时，经注册表 `nitomatch.sports` 取得（`package(sport).engine()`、`.router()`、`.health()`……），不 `import nitomatch.sports.badminton`。`backend/tests/test_layout.py` 守着这条规则。
- **`nitobad` 是只读的兼容层。** 旧路径上的名字就是新路径上的同一个对象（`nitobad.events.EventAnalyzer is nitomatch.sports.badminton.events.EventAnalyzer`），所以已有脚本、缓存的分析结果（`detections.pkl` 这类 pickle 记录的是 `nitobad.*` 路径）和 `uvicorn nitobad.api:app` 继续可用。要替换模块属性（例如测试里的 monkeypatch）请用新路径：改兼容层模块的属性不影响真正的实现。

### HTTP 接口

与运动无关的地址在 `/api` 下：`/api/health`、`/api/network`、`/api/sports`、`/api/assets/*`。每个运动自己的地址在 `/api/<运动>/` 下（例如 `/api/badminton/jobs/<id>/start`）；通用的任务路由也挂在每个运动下面（`/api/badminton/jobs`）。**不带前缀的 `/api/jobs/...`、`/api/hud/templates` 是默认运动的同一套路由**，为已有的界面、脚本和书签保留（接口文档 `/openapi.json` 只列带前缀的地址）。每个任务记着自己属于哪项运动（`sport`），迁移前建立的任务读出来时按默认运动算。

## 3. 还差什么：从羽毛球模块里抽出共享核心

现在 `core/` 里只有本来就和运动无关的模块。下面这些模块写的时候只考虑羽毛球，但其中大部分逻辑是通用的，要支持第二种运动时按这个表把它们拆开——每次只拆一个模块，门禁不变（测试视频结果一致）：

| 现在的位置 | 抽到 `core/` 的部分 | 留在 `sports/badminton/` 的部分 |
|---|---|---|
| `court.py` | `court.py`：`CourtModel`——球场线、关键点、单应（`to_court` / `to_image`）、吸附 | `court.py`：BWF 尺寸，网高 1.55 / 1.524 m |
| `tracker.py` | `tracking.py`：多人跟踪、身份维持、换人修正 | 发球区内的站位判定等羽毛球规则 |
| `camera.py` | `camera.py`：由球场 + 已知高度还原三维相机（网高作为参数） | 网高常数、按球网标定焦距 |
| `trajectory.py` | `flight.py`：物理积分 + 批量拟合（Levenberg–Marquardt） | `physics.py`：羽毛球阻力（终端速度 6.7 m/s） |
| `scoring.py` | `decoder.py`：通用的动态规划比分解码 | `rules.py`：21 分制、发球区、双打轮转 |
| `analysis.py` | `movement.py`：速度、距离、体能、区域、热区 | 双打站位等 |
| `coach.py`、`tactics.py` | `coach.py`：规则引擎（读 `knowledge/<sport>/*.yaml`） | 羽毛球的规则与阈值（移到 `knowledge/badminton/`） |
| `hud.py` | `hud/`：绘制原语、布局、主题、卡片、球场图 | `hud.py`：比方面板、球路标签、羽毛球尾迹 |
| `replay.py` | `replay.py`：3D 回放数据 | 三维羽毛球 |

最后把 `pipeline.py` 改为向 `Sport` 协议（第 4 节）索取这些部件，`cli.py`、`worker.py`、`api.py` 里剩下的羽毛球知识随之消失。知识库从 `knowledge/*.yaml` 移到 `knowledge/badminton/*.yaml` 时，同步改 `KNOWLEDGE_DIR` 的用法和读取它的界面代码。

## 4. `Sport` 协议（目标）

```python
class Sport(Protocol):
    id: str                                  # "badminton"
    formats: dict[str, Format]               # {"singles": Format(per_side=1), "doubles": Format(per_side=2)}
    court: CourtModel                        # 尺寸、可吸附的线、三维参照、区域
    shared_court: bool                       # 是否双方共用同一片场地

    def ball_tracker(self, models_dir) -> BallTracker | None      # None：只做球员
    flight: FlightModel                      # simulate(p0, v0, t) + 落地 / 墙面事件
    events: EventRules                       # 击球 / 落地判定、回合起止
    rules: ScoringRules                      # 比分状态、转移、局末、发球规则
    shots: ShotTaxonomy                      # 来自 knowledge/<id>/shots.yaml
    knowledge_dir: Path                      # 教练阈值与文案
    hud: HudVocabulary                       # 三语文案、比方面板渲染
```

`nitomatch/sports/__init__.py` 的注册表已经有雏形：每个运动的子包向核心提供 `NAME`、`engine()`、`router()`、`health()`、`cli_module()`、`worker_module()`。第 3 节的拆分完成后，把它们收敛成这个协议，`SPORTS = {"badminton": Badminton()}`，流水线向协议索取各部件，**绝不出现 `if sport == ...`**。

### 比分解码

`scoring.py` 的状态是 `(A 方得分, B 方得分, 发球方, 双方站位)`，对每条线索（得分证据、发球区、球在手上、漏检、局末）赋代价，做动态规划搜索。搜索过程是通用的，只有**状态与转移**是羽毛球特有的。拆分后由 `ScoringRules` 提供：

- `initial_states(start_known, start_score)`
- `transitions(state, winner) -> [(next_state, cost)]`（局末、轮转、换发球）
- `observation_cost(candidate, state)`（发球区、轮转等专项线索）

### 弹道模型

`core/flight.py` 保留批量 Levenberg–Marquardt 拟合器，运动只提供加速度与事件：

| 物体 | 加速度 | 事件 |
|---|---|---|
| 羽毛球 | g − ‖v‖v / L，L ≈ 4.6 m | 落地 = 回合结束 |
| 网球 / 板网球 | g − k‖v‖v + 马格努斯（ω × v） | 落地反弹（弹性、摩擦）、玻璃墙 |
| 壁球 | 同网球，弹性低 | 前墙 / 侧墙 / 后墙 |
| 乒乓球 | 强阻力 + 马格努斯 | 台面反弹、球网 |
| 排球 | g − k‖v‖v | 落地 = 回合结束，按触球次数计 |

## 5. 迁移步骤

| 步骤 | 内容 | 状态 |
|---|---|---|
| 0 | 名称、站点、安装文档、许可证、CI、中文文档 | ✅ 已完成 |
| 1 | 任务加 `sport` 字段（老任务默认 `badminton`）、`/api/sports`、路由挂到 `/api/<运动>/…`（不带前缀的地址保留为默认运动的别名）；界面改用带前缀的地址 | ✅ 已完成 |
| 2 | 代码搬到 `nitomatch/core` + `sports/badminton`，保留 `nitobad` 兼容层，**不改行为**：整文件搬迁只改导入行（每个文件除导入语句外与原文件语法完全相同，已逐个校验），`api.py`、`jobs.py` 按"通用 / 羽毛球"拆开，处理函数逐字保留；测试、启动脚本、Docker、CI 改到新路径 | 🔧 代码完成，后端测试与前端构建通过；**"同一批测试视频跑出同样结果"这一门禁要在有显卡和模型的机器上跑一次** |
| 3 | 按第 3 节的表，一次一个模块地抽出共享核心；从 `scoring.py` 抽出 `ScoringRules`，从 `trajectory.py` 抽出 `FlightModel`；同一门禁 | 🔜 |
| 4 | 引入第二种运动（建议网球，其次板网球） | 🔜 |

**为什么值得拆**：`events.py`（2207 行）、`hud.py`（1411 行）、`coach.py`（1135 行）已经大到单文件难以评审、难以并行开发；拆分后每个文件只对一个概念负责，测试也更容易定位。

## 6. 硬性约束

- `match.json` 是公开契约，改动必须同步 `schema/` 与 [match-format.md](match-format.md)。
- 引擎不得直接调用 `torch.cuda`，设备和编码器分别来自 `device.current()`、`encoders.pick()`。
- `core/` 不得 import 具体运动的子包（只经 `nitomatch.sports` 注册表）。
- 空目录不会进 git：新建的包必须先放 `__init__.py`。
