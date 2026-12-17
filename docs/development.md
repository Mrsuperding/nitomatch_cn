# 开发规范

NitoMatch 里代码怎么写。[CONTRIBUTING.md](../CONTRIBUTING.md) 讲改动如何合入，这里讲一个好的改动长什么样。某条规则确实碍事，就在 PR 里说明理由。

## 原则

1. **准确性靠数据说话。** 涉及检测、球路或计分的改动，要给出测试视频改动前后的数字（找到的回合数、与标注记分表比对正确的球路、需要手工修正的比分）。修好一个视频却弄坏另一个，不算修复。
2. **先讲规则和物理，再谈单视频调参。** 只对某个机位或某个球馆成立的阈值是坏味道；羽毛球规则或物理模型（重力、空气阻力）才能泛化。
3. **本地应用不往外发送任何东西。** 不做埋点、不上传、不调用第三方服务。托管服务（见 [ROADMAP.md](../ROADMAP.md)）是由用户自行选择的独立部署。
4. **仓库内用中文，界面上多语言。** 代码标识符、注释、提交说明与文档统一使用中文（变量名、函数名等标识符仍用英文）。每个用户可见文本都要同时存在于 `zh`、`en`、`fr` 三种语言（`frontend/src/i18n/`、`backend/nitomatch/sports/badminton/i18n.py`、`knowledge/`）。
   画在视频上的文字（HUD、俯视图、烧进片段的标签）使用**为该视频选择**的语言，而不是界面语言：中文用户可以给英文观众做视频。所有写视频的代码都把该语言当作设置项（羽毛球用 `hud.lang`），启动它的界面提供选择，界面语言只作为默认值。
5. **小步、可读。** 一个 PR 只做一件事。重构与行为变更分开发 PR。

## 仓库结构

```
backend/nitomatch/core/            与运动无关的核心：配置、设备与显存、视频读写、取消、渲染进程池、
                                   人员姿态检测、任务存储、HTTP 接口的通用部分
backend/nitomatch/sports/          各运动：badminton/ 是羽毛球引擎与它自己的接口路由；__init__.py 是注册表
backend/nitomatch/exchange.py      比赛数据包读写，各运动共用
backend/nitobad/                   旧包名的兼容层：只重新导出 nitomatch 里的名字，不在这里写代码
backend/tests/                     不依赖模型与 GPU 的测试
knowledge/                         教练规则与文案（YAML，zh/en/fr）
schema/                            match.json 的 JSON Schema
frontend/src/                      Vue 3 iOS 风格应用
frontend/src/i18n/                 三语界面文案
scripts/                           PyTorch 与模型下载、提交信息检查
docs/                              安装、架构、引擎、数据格式与本规范
```

模块一览、接口的地址规则与剩下的拆分工作见 [architecture.md](architecture.md)。

## Python（后端）

- Python 3.12。公共函数与 dataclass 字段要有类型标注。
- **单位写在名字或注释里**：米、秒、帧、km/h、像素。引擎内部时间统一存帧索引，在边界（JSON、界面）用 `fps` 换算。
- **坐标系**：球场米制，`x` 横向（0..6.1），`y` 纵向（0..13.4，网在 6.7），`z` 向上；图像像素为 `(u, v)`。变量属于哪一套要说清楚。
- **`match.json` 是公开契约**：改动要走 `schema/` 与 `docs/match-format.md`；次版本号只允许新增字段，`null` 表示"未计算"。
- NumPy：逐帧循环要向量化；"未看到"用 `NaN`，不要用魔法值。
- docstring 与注释解释**为什么**（羽毛球或物理上的原因、它避免了哪个 bug），而不是下一行在做什么。
- 不用全局状态；设置通过 dataclass 传递（`JobSettings`、`HudOptions`……）。
- **`nitomatch/core` 不依赖具体运动**：需要某个运动的部件时经 `nitomatch.sports` 注册表取得（`package(sport).engine()`、`.router()`……），不 `import nitomatch.sports.badminton`；`backend/tests/test_layout.py` 会检查。新代码从 `nitomatch` 导入，不要往兼容层 `nitobad` 里加东西。
- **引擎里绝不写死显卡厂商**。计算设备来自 `device.current()`，编码器来自 `encoders.pick()`：直接调 `torch.cuda` 的代码只在部分显卡上能用。
- 格式化与 lint：仓库根目录执行 `ruff format .` 再 `ruff check .`（配置在 `ruff.toml`，ruff 0.17.x）；CI 两项都查。
- 类型检查：`mypy backend/nitobad backend/nitomatch`（配置见 `pyproject.toml` 的 `[tool.mypy]`），CI 会跑。
- 测试：`backend/tests` 下用 `pytest` 覆盖不需要 GPU 的逻辑（几何、计分、判定规则、解析）。用合成的小输入，不要提交视频。

## TypeScript 与 Vue（前端）

- Vue 3 `<script setup lang="ts">`、Composition API、TypeScript 严格模式：`vue-tsc` 必须通过（`npm run build`）。
- 格式化：Prettier（`frontend/.prettierrc.json`，版本锁在 `package.json`），在 `frontend` 下 `npm run format`；CI 跑 `npm run format:check`。
- 纯逻辑（几何、数学、数据整形）放 `src/lib/`，不要写在组件里，方便复用与测试。
- 文案走 vue-i18n：**三份** `src/i18n/zh.ts`、`en.ts`、`fr.ts` 都要加；`npm run i18n:check` 校验 key 一致性。
- 不引入新的 UI 框架或 CSS 库（先讨论）；复用现有变量（`--accent`、`--panel`……）。
- 构建产物要能由 FastAPI 在 8000 端口直接提供服务。
- 点击时控件不能在光标下移动（给后续出现的按钮预留空间，步骤之间面板尺寸保持稳定）。

## 依赖、模型与许可证

NitoMatch 以 AGPL-3.0 发布。新增依赖、模型或权重前先确认许可证：

- **可以**：MIT、BSD、Apache-2.0、ISC、MPL-2.0、LGPL、GPL-3.0、AGPL-3.0。
- **不可以**："非商业""仅限研究"（CC BY-NC、多数论文权重）、GPL-2.0-only 代码、没有许可证的东西。
- 新组件要登记到 [THIRD_PARTY_NOTICES.md](../THIRD_PARTY_NOTICES.md)。
- 模型权重通过 `scripts/download_models.py` 下载，绝不提交进仓库。

## 数据与隐私

- 绝不提交真实人物的视频、帧或分析结果（`data/` 已被忽略）。测试素材要么是合成的，要么是经所有当事人同意并有意分享的。
- 日志与错误信息不得包含数据目录之外的路径或任何个人数据。

## Git

- 分支：`fix/短名`、`feat/短名`、`docs/…`、`chore/…`。
- 提交与 PR 标题遵循 Conventional Commits（与 Commitizen 一致）：`type(scope): 描述`，祈使句、简短、中文（例如 *"fix(app): 修复设置按钮跳动"*）；正文说明原因。类型与 scope 见 [CONTRIBUTING.md](../CONTRIBUTING.md)。PR 采用 squash 合并：标题成为 `main` 上的提交，格式不符 CI 会拒绝。
- 提交需签署（`git commit -s`）：`Signed-off-by` 行表示你可以按项目许可证提交该改动（见 [CONTRIBUTING.md](../CONTRIBUTING.md)）。
- 不要改写别人正在用的分支；永不 force-push `main`。

## 发布

版本遵循[语义化版本](https://semver.org/)。发布 = 打 tag + GitHub Release，由维护者分两步：

1. 一个 `chore(release): X.Y.Z` 的 PR，把 [CHANGELOG.md](../CHANGELOG.md) 的 "Unreleased" 段变成带版本号与日期的段，在上方新开一个空的 "Unreleased" 段，并更新 `frontend/package.json` 与 `backend/nitomatch/core/version.py` 中的版本号。
2. 合并后在该提交上打 `vX.Y.Z` 标签，发布 GitHub Release，说明直接用该版本的变更日志（beta 标记为 pre-release）。

两次发布之间，凡是改变用户可见行为的 PR，都要往 "Unreleased" 加一行。

## 提 PR 前的检查

```bash
ruff format . && ruff check .                  # Python 格式化与 lint（仓库根目录）
mypy backend/nitobad backend/nitomatch         # 类型检查
cd backend && python -m pytest -q tests        # 后端测试
cd frontend && npm run format && npm run i18n:check && npm run build
```

涉及引擎的改动，还要至少在一个真实视频上跑一遍，查看 HUD 视频与结果各标签页。
