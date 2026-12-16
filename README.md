# NitoMatch

**本地羽毛球视频分析，配 iPhone 友好的 Web 应用。**

从固定机位拍摄一场比赛。NitoMatch 追踪球员和羽毛球，自动计分，测量速度，解析得分原因，并生成带 HUD 叠加的视频——全部在你的电脑上完成。

本版本仅支持**羽毛球**，提供**中文 / 英文 / 法文**界面和报告，并以 iOS 风格 Web 应用的形式呈现，可添加到 iPhone 主屏幕。

## 快速开始（Windows）

环境要求：Python 3.12、Node.js 20+、ffmpeg。有显卡（推荐 8 GB 显存）可大幅加速分析；仅用 CPU 也可以运行，但速度较慢。

```powershell
.\setup.ps1     # 首次运行：配置 Python 环境、PyTorch、模型、前端依赖
.\start.ps1     # 构建界面（如需要），在 0.0.0.0:8000 启动服务，显示手机访问地址
```

在电脑上打开 <http://localhost:8000>。`start.ps1` 会调用 `start-lan.ps1`，它会：

- 从同一端口（8000）提供前端和 API 服务；
- 打印 iPhone 应访问的地址，例如 `http://192.168.1.7:8000`；
- 首次使用时添加 Windows 防火墙规则（仅限本地子网）放行 8000 端口；
- 在电脑上自动打开应用。

开发模式（热重载）请使用 `.\start-dev.ps1`（API 在 127.0.0.1:8000，Vite 前端在 http://localhost:5173）。

### 在 iPhone 上打开应用

1. 将 iPhone 和电脑连接到同一 Wi-Fi 网络，或开启 iPhone 个人热点并将电脑连接到该热点。
2. 在电脑上运行 `.\start.ps1`（或 `.\start-lan.ps1`），首次运行时允许防火墙提示。
3. 在 iPhone 上用 Safari 打印输出的 `http://<电脑IP>:8000` 地址。
4. 点击 **分享 → 添加到主屏幕**。图标会像原生应用一样全屏打开。
5. 在 iPhone 上从相册上传视频，或直接使用电脑上的视频。从设置页面启动分析；在 iPhone 上观看 HUD 视频并阅读报告。

没有账号系统，也不会上传任何内容到互联网。iPhone 仅在两者处于同一局域网且电脑运行时才能访问电脑。打印页面和设置页面会显示当前地址。如果 iPhone 无法打开页面，请在 Windows 防火墙中放行 TCP 8000 端口。

### 视频和语言提示

- 建议以 **1080p、60 fps** 拍摄（30 fps 也可），使用主摄 ×1 镜头，固定在三脚架上；确保整个球场在画面内，并锁定对焦/曝光。4K 会大幅增加处理时间，但对分析精度提升有限。
- 可在应用中选择中文作为界面、网页报告和 HUD 视频的语言。HUD 视频的语言在设置页面单独选择。
- 中文更新之前完成的分析可能只包含英文/法文教练文本；重新运行分析即可获得中文内容。
- iPhone 视频通常是 `.mov` 文件中的 HEVC 编码。后端支持 `.mov`；如果某个 iPhone 文件无法解码，请将相机设置为"最高兼容"（H.264）并重新拍摄。
- 在电脑上，电池节能模式可能中断长时间分析：请保持接电并防止休眠。

### 低机位和远端球员

**不需要**俯视角度。固定在适中高度的侧视或斜视角度即可，只要整个球场和球员脚部可见即可。为让检测器在低机位下有最佳效果：

- 上传原始手机视频（1080p/60 或 4K），而非压缩后的聊天副本或屏幕录制。在 480×360 分辨率下，远端球员仅约 30-40 像素高。
- 使用主摄 1× 镜头，避免超广角镜头，适度抬高手机（2-3 米），而非放在球场地面高度。不要开始录制后摇移、变焦或移动手机。
- 如果虚线球场没有跟随实际球场线，请重新选取四个球场角点。画面外的角点可放在暗色边缘区域；请按要求的顺序选取。
- 如果设置提示"未能在当前帧找到所有球员"，请尝试其他时刻或直接继续。分析会在更高分辨率（1920 px）下重试球员检测，并在放弃前忽略偶然的"其他相机"分屏。随后会进行第二次放大跟踪远端球员。
- 如果远端球员在整个回合中完全被近端球员或球网遮挡，任何基于摄像头的追踪器都无法恢复；稍微提高机位或采用更斜的角度可以解决此问题。

## 功能概览

- **球员**：YOLO11-pose 关键点检测每位球员，球场追踪、速度、距离、热力图、双打阵型、屈膝和步法分析。
- **羽毛球**：TrackNetV3 追踪，击球和回合识别，单摄像头 3D 飞行轨迹（重力+阻力模型）：出拍速度、过网高度、落点在界内/界外/挂网（即使不可见也能推断）。
- **比分**：按比赛规则解码比分；可输入最终比分或比分表，也可手动修正任意回合比分。
- **教练分析**：解析每个得分的原因，团队优先事项，针对每位球员的建议并附带视频中对应时刻的链接，基于可编辑的知识库（`knowledge/`）。
- **3D 回放**：以 3D 重建一个回合，环绕摄像机视角，切换电视/侧视/俯视视角，逐帧步进并保存截图。
- **HUD 视频**：主题、颜色、元素、俱乐部名称和标志、实时预览、模板。羽毛球准星及其渐隐飞行轨迹（约 0.6 秒，在 24/30/60 fps 下持续时间相同）默认开启；**羽毛球和轨迹**组可关闭或重新开启。
- **数据导出**：`match.json`、CSV 表格和用于迁移到其他电脑的打包文件。

分析在本地显卡（NVIDIA、AMD、Intel Arc、Apple 芯片）或 CPU 上运行。引擎详情见 [docs/badminton.md](docs/badminton.md)，安装和显卡详情见 [docs/install.md](docs/install.md)。

## 其他入口

- 命令行：`.\analyse.ps1 C:\videos\match.mp4 --lang zh`（Linux/macOS 使用 `./analyse.sh`）。
- Docker：`docker compose --profile cpu up -d --build`，然后打开 <http://localhost:8000>；NVIDIA/AMD 配置在 `docker-compose.yml` 中。
- 远程 worker：`python -m nitobad.worker --server ... --token ...`；仅支持羽毛球。

## 项目结构

```
backend/nitobad/                 羽毛球引擎 + FastAPI 应用 + 任务存储
backend/nitomatch/exchange.py    共享的比赛包读写器
frontend/                        Vue 3 + Vite 应用（iOS 风格界面、PWA 清单、i18n）
frontend/src/i18n/               中文、英文和法文界面字符串
knowledge/                       羽毛球知识库（含 zh / en / fr 文本）
schema/badminton.match.schema.json
scripts/                         PyTorch 和模型下载脚本
docs/                            引擎、安装和格式说明
data/                            分析结果（视频、结果、日志；git 忽略）
start.ps1 / start-lan.ps1        Windows 正常局域网模式
start-dev.ps1                    Vite 开发模式
```

## 测试

```powershell
cd backend
.\.venv\Scripts\python.exe -m pip install pytest httpx
.\.venv\Scripts\python.exe -m pytest tests -q

cd ..\frontend
npm run build
```

后端测试覆盖不需要模型或 GPU 即可运行的部分：几何计算、比分解码、击球规则、羽毛球 API、三种语言的知识库和 worker。

## 许可证

NitoMatch 基于 [GNU AGPL-3.0](LICENSE) 发布。它构建于 [Ultralytics YOLO](https://github.com/ultralytics/ultralytics)（AGPL-3.0）和 TrackNetV3（MIT）之上。"NitoMatch" 名称及其标志不在代码许可证范围内（[TRADEMARKS.md](TRADEMARKS.md)）。第三方组件：[THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)。
