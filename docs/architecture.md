# 代码架构

本文说明当前代码如何组织、各模块的职责边界，以及计划中的拆分路径。原则：**结构可以变，行为不能变**——任何搬迁都必须以"同一批测试视频跑出同样结果"作为通过条件。

## 1. 数据流

整条流水线对羽毛球是固定的：

```
视频 → 球场标定 → 球员（姿态 + 跟踪）→ 羽毛球 → 击球 / 落地 / 回合
     → 比分 → 统计 + 教练建议 → HUD 视频
```

每个环节对应一到两个模块，模块之间只通过 dataclass 和 NumPy 数组传递数据，不共享全局状态。

## 2. 当前结构

```
backend/
  nitobad/                  羽毛球引擎 + FastAPI 应用（实际代码都在这里）
  nitomatch/                （空目录）目标包名，迁移完成后承接共享核心
  tests/                    不依赖模型与 GPU 的测试
  models/                   模型权重（不入库）
  requirements.txt
```

`nitobad/` 各模块职责：

| 模块 | 行数 | 职责 |
|---|---|---|
| `events.py` | 2207 | 击球、落地、回合切分、球路分类、事件时间线 |
| `hud.py` | 1411 | HUD 绘制：顶栏、面板、卡片、球场图、羽毛球尾迹、事件横幅 |
| `coach.py` | 1135 | 教练规则引擎，读取 `knowledge/*.yaml` 生成建议 |
| `pipeline.py` | 786 | 编排整条分析流程，串联各阶段并写产物 |
| `api.py` | 760 | FastAPI 路由：任务、标定、导出、预览、健康检查 |
| `tactics.py` | 659 | 战术统计：站位、回合结构、得分模式 |
| `tracker.py` | 608 | 多人跟踪与身份维持 |
| `replay.py` | 411 | 3D 回放数据（抬升骨架、三维球、相机） |
| `cli.py` | 395 | 命令行入口 |
| `jobs.py` | 421 | 任务存储、队列、状态机 |
| `scoring.py` | 373 | 比分解码（动态规划） |
| `shuttle.py` | 364 | TrackNetV3 推理与羽毛球轨迹 |
| `photo_calib.py` | 351 | 照片自动标定球场四角 |
| `trajectory.py` | 336 | 三维弹道拟合（重力 + 阻力） |
| `takes.py` | 311 | 回合切分：机位一致性判定（手持抖动容忍） |
| `worker.py` | 303 | 远程 worker |
| `analysis.py` | 297 | 速度、距离、体能、热区 |
| `frames_export.py` | 320 | 逐帧数据导出 |
| `hud_preview.py` | 256 | HUD 实时预览 |
| `camera.py` | 214 | 由球场 + 网高还原三维相机 |
| `detect.py` | 205 | YOLO 姿态检测 |
| `export.py` | 185 | `match.json` 与整包导出 |
| `render_pool.py` | 172 | 多进程渲染结果视频 |
| `i18n.py` | 164 | 后端文案（zh/en/fr） |
| `exchange.py` | 163 | 比赛数据包读写 |
| `video.py` | 154 | 解码、取帧、ffmpeg 封装 |
| `court_detect.py` | 116 | 球场线检测 |
| `court.py` | 112 | 球场几何模型 |
| `device.py` | 110 | 计算设备探测 |
| `cancel.py` | 95 | 任务取消 |
| `encoders.py` | 78 | 视频编码器选择 |
| `memory.py` | 74 | 显存/内存预算 |
| `service.py` | 62 | 服务模式（Bearer 鉴权） |
| `outputs.py` | 61 | 产物路径约定 |
| `config.py` | 45 | 环境变量读取 |
| `version.py` | 18 | 版本号（与 package.json、pyproject.toml 同步，见 scripts/check_version.py） |

## 3. 计划中的结构

```
backend/nitomatch/
  core/                      与运动无关
    video.py                 解码、取帧、ffmpeg 渲染
    pose.py                  YOLO 姿态
    tracking.py              多人跟踪
    court.py                 CourtModel：球场线、关键点、单应、吸附
    camera.py                由球场 + 已知高度还原三维相机
    flight.py                物理积分 + 批量拟合
    decoder.py               通用动态规划比分解码
    movement.py              速度、距离、体能、区域、热区
    coach.py                 规则引擎（读 knowledge/<sport>/*.yaml）
    hud/                     绘制原语、布局、主题、卡片、球场图
    replay.py                3D 回放数据
    jobs.py, api.py, pipeline.py
  sports/
    __init__.py              SPORTS = {"badminton": Badminton()}
    base.py                  Sport 协议
    badminton/
      court.py               BWF 场地，网高 1.55 / 1.524 m
      ball.py                TrackNetV3 + InpaintNet
      physics.py             羽毛球阻力（终端速度 6.7 m/s）
      events.py              击球、落地、回合
      rules.py               21 分制、发球区、双打轮转
      hud.py                 比方面板、球路标签
knowledge/badminton/*.yaml
```

迁移期间保留 `nitobad` 兼容包，重新导出旧模块，保证已有脚本、缓存分析结果（pickle）和 `uvicorn nitobad.api:app` 继续可用。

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

流水线向协议索取各部件，**绝不出现 `if sport == ...`**。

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

| 步骤 | 内容 | 风险 |
|---|---|---|
| 0（已完成） | 名称、站点、安装文档、许可证、CI、中文文档 | 无 |
| 1 | 任务里加 `sport` 字段（老任务默认 `badminton`）、`/api/sports`、路由改为 `/<sport>/…` | 低 |
| 2 | 代码搬到 `nitomatch/core` + `sports/badminton`，保留 `nitobad` 兼容层，**不改行为**。门禁：测试视频结果完全一致 | 中 |
| 3 | 从 `scoring.py` 抽出 `ScoringRules`，从 `trajectory.py` 抽出 `FlightModel`，同一门禁 | 中 |
| 4 | 引入第二种运动（建议网球，其次板网球） | — |

**为什么值得拆**：`events.py`（2207 行）、`hud.py`（1411 行）、`coach.py`（1135 行）已经大到单文件难以评审、难以并行开发；拆分后每个文件只对一个概念负责，测试也更容易定位。

## 6. 硬性约束

- `match.json` 是公开契约，改动必须同步 `schema/` 与 [match-format.md](match-format.md)。
- 引擎不得直接调用 `torch.cuda`，设备和编码器分别来自 `device.current()`、`encoders.pick()`。
- 空目录不会进 git：`nitomatch/` 迁移时必须先放 `__init__.py`。
