# 参与 NitoMatch 开发

感谢参与！NitoMatch 在本地分析羽毛球视频，并输出中文、英文、法文三种语言的结果。Issue 与 Pull Request 的讨论可以用中文、英文或法文；**代码注释、提交说明和项目文档统一使用中文**，界面文案则必须同时维护 `zh`、`en`、`fr` 三种语言。

## 可以怎么帮

- **报告 Bug 或错误分析**（提 Issue：操作系统、显卡、你做了什么、期望什么；如果能提供一小段视频，帮助极大）。
- **带记分表的测试视频**：这是改进回合与比分识别最有效的方式。只分享你自己拍摄或有权分享的视频，并征得画面中人员同意。
- **教练规则与翻译**：`knowledge/*.yaml` 与 `frontend/src/i18n/`。
- **写代码**：修复、性能、新的 HUD 元素、更好的羽毛球分析——改动较大时请先提 Issue 讨论。

## 改动如何合入

1. **Fork** 仓库，从 `main` 拉分支（`fix/…`、`feat/…`）。
2. 完成改动，能给不依赖 GPU 的逻辑补测试就补上。
3. 向 `main` 提 **Pull Request**，填好模板。
4. CI 必须通过（格式检查、前端类型检查与构建、Python lint 与类型检查、后端测试）。由维护者（见 `.github/CODEOWNERS`）评审；`main` 受保护，任何人不能直接推送。
5. PR 采用 **squash 合并**：PR 标题会成为提交信息，因此要符合下面的提交规范（CI 会检查）。

### 提交信息

提交与 PR 标题遵循 [Conventional Commits](https://www.conventionalcommits.org/)，格式与 [Commitizen](https://commitizen-tools.github.io/commitizen/) 一致：

```
type(scope): 祈使句简述，小写，结尾不加句号
```

- **type**：`feat`、`fix`、`docs`、`style`、`refactor`、`perf`、`test`、`build`、`ci`、`chore` 或 `revert`；
- **scope**（可选）：改动部位，例如 `engine`、`shuttle`、`score`、`hud`、`cli`、`app`、`site`、`docs`、`install`；
- 冒号前加 `!` 表示破坏性变更（`feat(cli)!: …`）。

示例：`fix(score): 交换发球权后保留发球方`、`feat(cli): 在窗口中点选球场四角`、`docs(install): 说明 Windows 上的 AMD 构建`。

可以 `pip install commitizen` 后用 `cz commit` 生成，或用
`python scripts/check_commit_message.py "你的标题"` 检查。

### 贡献的许可

NitoMatch 以 [AGPL-3.0](LICENSE) 发布。提交 PR 即表示你同意贡献以相同许可证发布；著作权仍归你所有。名称与 Logo 适用[商标政策](TRADEMARKS.md)。

**请签署提交（sign-off）。** PR 的每个提交末尾都要有一行 `Signed-off-by`，由 `git commit -s` 根据你的 git 用户名和邮箱自动添加（GitHub 的 noreply 地址也可以）：

```
Signed-off-by: 你的名字 <you@example.org>
```

这一行表示你认可 [Developer Certificate of Origin 1.1](https://developercertificate.org/)：简言之，你写下了这份改动，或有权以项目许可证提交它。例如，它不属于你的雇主，也不是从许可证不允许的代码、模型或数据里抄来的。你并没有让出任何权利：这不是著作权转让，贡献仍是你的，仍以 AGPL-3.0 发布。

漏写了：`git commit --amend -s` 补最后一个提交，`git rebase --signoff main` 补一个分支上的全部提交。

## 开发环境

先按 [docs/install.md](docs/install.md) 安装，然后：

```bash
# Python 格式化与 lint，在仓库根目录执行（pip install "ruff>=0.17,<0.18"）
ruff format . && ruff check .
# Python 类型检查（配置在 pyproject.toml 的 [tool.mypy]）
mypy backend/nitobad backend/nitomatch
# 后端测试（不需要 GPU 和模型）
cd backend && .venv/bin/python -m pip install pytest && .venv/bin/python -m pytest -q tests
# 前端格式化、类型检查 + 构建
cd frontend && npm run format && npm run build
```

Windows 上用 `.venv\Scripts\python.exe`。

**格式由工具负责，不要手改**：前端用 Prettier（`frontend/.prettierrc.json`），Python 用 ruff（`ruff.toml`），CI 都会检查。提交前跑一遍，并关掉编辑器里其它保存时格式化的插件（或指向这两个工具），这样 PR 只改它想改的行。整仓库重排格式的那次提交记录在 `.git-blame-ignore-revs` 里：GitHub 的 blame 会跳过它，执行 `git config blame.ignoreRevsFile .git-blame-ignore-revs` 后本地 `git blame` 也会跳过。

在 Windows 或 macOS 改过前端依赖后，要为 Linux 刷新锁文件（CI 与 Docker 在 Linux 上跑 `npm ci`，npm 会丢掉其它平台的可选包）：
`docker run --rm -v "$PWD/frontend:/web" -w /web node:22-slim npm install --package-lock-only`。分析应用用 `start.ps1` / `start.sh` 启动；官网页面（`/`、`/demo`、`/docs`）不需要后端。

## 准则

完整规范见 [docs/development.md](docs/development.md)，要点：

- **准确性优先于启发式**：优先用规则和物理，而不是针对单个视频调参。改动检测或计分时，请给出改动前后在测试视频上的效果（回合数、与记分表比对的结果）。
- **本地应用保持本地**：视频与分析结果永不外传。未来的托管服务（[ROADMAP.md](ROADMAP.md)）是独立的、由用户自行选择的部署。
- **三语界面**：每个用户可见字符串都要同时写进 `zh.ts`、`en.ts` 和 `fr.ts`；`npm run i18n:check` 会校验三者的 key 是否一致。
- **改动公共代码时不要破坏羽毛球流程**。
- **`backend/nitomatch/core` 不依赖具体运动**：需要某个运动的部件时经 `nitomatch.sports` 注册表取得，不直接 import `nitomatch.sports.badminton`；新代码从 `nitomatch` 导入，不往兼容层 `backend/nitobad` 里加东西。模块的去向见 [docs/architecture.md](docs/architecture.md)。
- **许可证**：只引入许可证允许商用且与 AGPL-3.0 兼容的依赖与模型（不接受"仅限非商业"的权重）。
- 不要提交视频、分析结果（`data/`）、模型权重或密钥。
- **格式**：提交前跑 `npm run format`（前端）与 `ruff format .`（Python）。

## 行为准则

保持友善、建设性：见 [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md)。
