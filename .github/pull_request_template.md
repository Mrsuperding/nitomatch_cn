## 改了什么、为什么

<!-- 这次改动做了什么，解决什么问题？关联 Issue："修复 #…" -->

## 怎么验证的

- [ ] `npm run format`、`npm run build`、`npm run i18n:check`（前端）
- [ ] `ruff format .`、`ruff check .`、`mypy backend/nitobad backend/nitomatch`、`python -m pytest -q tests`（后端）
- [ ] 在应用里实际跑过（说明视频 / 操作步骤），或本次不需要
- [ ] 涉及检测或计分：给出测试视频改动前后的结果（回合数、与记分表比对）

## 检查清单

- [ ] 用户可见文案已同步中文、英文 **和** 法文（`frontend/src/i18n/`）
- [ ] 画在视频上的文字跟随"视频语言"选项，而不是界面语言（见 `docs/development.md`）
- [ ] 没有提交视频、分析结果、模型权重或密钥
- [ ] 羽毛球流程仍然正常
- [ ] 新增依赖或模型：许可证允许商用，且已列入 `THIRD_PARTY_NOTICES.md`
- [ ] 每个提交都已签署（`git commit -s`）：我同意以 AGPL-3.0 提交本次贡献（见 `CONTRIBUTING.md`）
- [ ] 标题符合提交规范：`type(scope): 描述`（见 `CONTRIBUTING.md`）
