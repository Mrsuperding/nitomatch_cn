# NitoMatch 中文版（nitomatch_cn）

**在本地分析羽毛球比赛视频，界面适配 iPhone。**

把手机固定在一处拍摄比赛即可。NitoMatch 会跟踪球员和羽毛球、记录比分、测算球速、解释每一分的得失，并渲染出带 HUD 的比赛视频——全部在你自己的电脑上完成，不上传任何数据。

本分支（`nitomatch_cn`）只保留**羽毛球**，界面与报告提供**中文 / 英文 / 法文**三语，并以 iOS 风格 Web App 的形式呈现，可添加到 iPhone 主屏幕。

## 快速开始（Windows）

依赖：Python 3.12、Node.js 20+、ffmpeg。有独立显卡（建议 8 GB 显存）会快很多，纯 CPU 也能跑，只是慢。

```powershell
git clone https://github.com/Mrsuperding/nitomatch_cn.git nitomatch
cd nitomatch
.\setup.ps1     # 只跑一次：Python 环境、PyTorch、模型、前端依赖
.\start.ps1     # 需要时构建界面，在 0.0.0.0:8000 提供服务，并打印手机访问地址
```

在电脑上打开 <http://localhost:8000>。`start.ps1` 会转调 `start-lan.ps1`，它会：

- 用同一个端口（8000）同时提供构建好的前端和 API；
- 打印 iPhone 应该打开的地址，例如 `http://192.168.1.7:8000`；
- 首次运行时为 8000 端口添加 Windows 防火墙规则（仅限本地子网）；
- 在电脑上打开应用。

需要热更新开发时用 `.\start-dev.ps1`（API 在 127.0.0.1:8000，Vite 界面在 <http://localhost:5173>）。

Linux / macOS 用 `./setup.sh` 和 `./start.sh`。

### 在 iPhone 上打开

1. 让 iPhone 和电脑连同一个 Wi-Fi；或者打开 iPhone 个人热点，让电脑连上去。
2. 在电脑上运行 `.\start.ps1`（或 `.\start-lan.ps1`），首次允许一次防火墙提示。
3. 在 iPhone 的 Safari 里打开脚本打印的 `http://<电脑IP>:8000`。
4. 点 **分享 → 添加到主屏幕**，图标会像原生应用一样全屏打开。
5. 从 iPhone 相册上传视频，或在电脑上上传；在设置页开始分析，在 iPhone 上看 HUD 视频和报告。

没有账号系统，不会往互联网上传任何东西。只要两台设备在同一局域网、电脑开着，iPhone 就能访问。打印页和设置页会显示当前地址。如果 iPhone 打不开，检查 Windows 防火墙是否放行了 TCP 8000。

### 拍摄与语言建议

- 用 **1080p、60 fps**（30 fps 也可以）拍摄，主摄 ×1，三脚架固定；让整个球场都在画面里，锁定对焦和曝光。4K 会明显拖慢分析，精度提升却很少。
- 界面、网页报告和 HUD 视频都可以选中文；HUD 视频的语言在设置页单独选择。
- 中文化之前跑出的分析结果里，教练文案可能只有英文/法文，重新跑一次即可得到中文。
- iPhone 视频一般是 HEVC 的 `.mov`。后端接受 `.mov`；如果某个文件解码失败，把相机改成"兼容性最佳"（H.264）重拍。
- 在笔记本上，省电模式可能中断长时间分析：插上电源，并关闭自动睡眠。

### 低机位与远端球员

**不要求**俯拍。固定的侧面或斜侧面机位、中等高度即可，只要整个球场和球员的脚都在画面内。为了在低机位下让检测器表现更好：

- 上传手机原始视频（1080p/60 或 4K），不要用聊天软件压缩过的副本或翻拍屏幕。480×360 时远端球员只有 30–40 像素高。
- 用主摄 1×，别用超广角；把手机适度抬高（2–3 米）比贴着地面好。不要边走边拍，也不要中途变焦、平移。
- 如果虚线球场没有贴合实际场地线，重新点四个角。画面外的角可以点进黑边里，注意保持要求的顺序。
- 如果设置页提示"这一帧没有找全球员"，换个时间点再试，或者直接继续。分析会在更高分辨率（1920 px）重试球员检测，并在放弃前忽略偶发的"换机位"切分；随后还有一次放大跟踪远端球员的流程。
- 如果远端球员整局都被近端球员或球网完全挡住，任何基于摄像头的跟踪都无法恢复；稍微抬高机位或改成斜侧机位可以解决。

## 功能

- **球员**：YOLO11-pose 关键点、球场内跟踪、速度、跑动距离、热区、双打站位、屈膝角度与步法。
- **羽毛球**：TrackNetV3 跟踪、击球与回合、单机位三维弹道（重力 + 空气阻力）：出手球速、过网高度、落点界内/界外/下网，即使若干帧看不到球也能推断。
- **比分**：按羽毛球规则解码整场比赛；可以录入最终比分或记分表，任何一分都能手工修正。
- **教练建议**：每一分为什么得失、团队优先级、每位球员的改进建议，并链接到视频中的对应时刻，内容来自可编辑的知识库（`knowledge/`）。
- **3D 回放**：把一分重建为三维场景，可环绕相机、切换 TV／侧视／俯视、逐帧前进并保存截图。
- **HUD 视频**：主题、配色、元素、俱乐部名称与 Logo、实时预览、模板。羽毛球准星和渐隐尾迹（约 0.6 秒，24/30/60 fps 下时长一致）默认开启，"羽毛球与尾迹"分组可以关掉或重新打开。
- **数据导出**：`match.json`、多张 CSV 表，以及可拷到另一台电脑的整包数据。

分析在本地显卡（NVIDIA、AMD、Intel Arc、Apple 芯片）或 CPU 上运行。引擎细节见
[docs/badminton.md](docs/badminton.md)，安装与显卡说明见 [docs/install.md](docs/install.md)。

## 其他入口

- 命令行：`.\analyse.ps1 C:\videos\match.mp4 --lang zh`（Linux/macOS 用 `./analyse.sh`）。
- Docker：`docker compose --profile cpu up -d --build`，然后打开 <http://localhost:8000>；NVIDIA/AMD 的 profile 见 `docker-compose.yml`。
- 远程 worker：`python -m nitomatch.worker --server ... --token ...`，仅支持羽毛球。

## 项目结构

```
backend/nitomatch/core/         与运动无关的核心：配置、设备、视频读写、取消、渲染进程池、
                                人员姿态检测、任务存储、HTTP 接口的通用部分
backend/nitomatch/sports/       各运动：badminton/ 是羽毛球引擎与它自己的接口路由
backend/nitomatch/exchange.py   比赛数据包的公共读写
backend/nitobad/                旧包名的兼容层：已有脚本、缓存的分析结果和旧入口继续可用
frontend/                       Vue 3 + Vite 应用（iOS 风格界面、PWA 清单、多语言）
frontend/src/i18n/              中文、英文、法文界面文案
knowledge/                      羽毛球知识库，含 zh / en / fr 文本
schema/badminton.match.schema.json
scripts/                        PyTorch 与模型下载脚本
docs/                           引擎、安装与数据格式说明
data/                           分析结果（视频、结果、日志；不纳入 git）
start.ps1 / start-lan.ps1       Windows 上的局域网模式
start-dev.ps1                   Vite 开发模式
```

模块一览与接口的地址规则（`/api/badminton/...`，不带前缀的 `/api/...` 为兼容保留）见 [docs/architecture.md](docs/architecture.md)。

## 测试

```powershell
cd backend
.\.venv\Scripts\python.exe -m pip install pytest httpx
.\.venv\Scripts\python.exe -m pytest tests -q

cd ..\frontend
npm run build
```

后端测试覆盖不需要模型和 GPU 的部分：几何、比分解码、击球规则、羽毛球 API、三语知识库、worker 和架构规则（`nitomatch.core` 不依赖具体运动、旧包名 `nitobad` 的兼容层）。

## 文档

| 文档 | 内容 |
| --- | --- |
| [docs/install.md](docs/install.md) | 安装、显卡、Docker、排错 |
| [docs/badminton.md](docs/badminton.md) | 检测与计分引擎原理 |
| [docs/architecture.md](docs/architecture.md) | 代码架构与模块边界 |
| [docs/development.md](docs/development.md) | 代码规范与开发流程 |
| [docs/match-format.md](docs/match-format.md) | `match.json` 数据格式 |
| [docs/worker.md](docs/worker.md) | 远程 worker 部署 |
| [CONTRIBUTING.md](CONTRIBUTING.md) | 如何贡献 |
| [ROADMAP.md](ROADMAP.md) | 路线图 |

## 许可证

NitoMatch 以 [GNU AGPL-3.0](LICENSE) 发布，基于
[Ultralytics YOLO](https://github.com/ultralytics/ultralytics)（AGPL-3.0）与 TrackNetV3（MIT）。
"NitoMatch" 名称与 Logo 不在代码许可证范围内（见 [TRADEMARKS.md](TRADEMARKS.md)）。
第三方组件见 [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)。
