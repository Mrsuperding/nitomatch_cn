# 安装 NitoMatch

NitoMatch 是**跑在你自己的电脑上**的 Web 应用：一个 Python 服务负责分析（有显卡就用显卡），界面在浏览器里打开，同一局域网下的 iPhone 也能访问。视频不会离开你的机器。界面和报告提供中文、英文、法文三种语言。

## 选哪种安装方式

| | 直接安装 | Docker |
|---|---|---|
| 适用 | Windows（推荐）、Linux、macOS | 带 NVIDIA 或 AMD 显卡的 Linux、服务器、NAS |
| 需要 | Python 3.12、Node 20+、ffmpeg、Git | Docker（NVIDIA 需 Container Toolkit，AMD 需驱动） |
| 磁盘 | 约 5 GB | 约 8 GB（NVIDIA 镜像）、约 2.5 GB（CPU 镜像），AMD 镜像更大 |
| 优点 | 最快，可直接访问你的视频 | 一条命令，宿主机不用装任何东西 |

Windows 上直接安装最简单：Docker Desktop 走 WSL2，GPU 镜像很大，通过 bind mount 读大视频也更慢。Linux 上如果用的是 NVIDIA 或 AMD 显卡，Docker 很方便。

## 最低配置

| | 最低 | 推荐 |
|---|---|---|
| 系统 | Windows / Linux / macOS，64 位 | Windows 11 或 Linux |
| 处理器 | 64 位：Intel、AMD 或 Apple 芯片 | 8 核，尤其在没有显卡时 |
| 内存 | 8 GB | 16 GB，尤其在没有显卡时 |
| 显卡 | 无：分析退回 CPU，约慢十倍 | NVIDIA、AMD、Intel Arc 或 Apple 芯片，显存 6 GB 以上（见[显卡](#显卡)） |
| 磁盘 | 直接安装 5 GB（Docker 8 GB），另留视频空间 | 20 GB 可用 |
| 软件 | Python 3.11、Node.js 20.19、ffmpeg、Git（或仅 Docker） | Python 3.12、当前 Node.js LTS |
| 浏览器 | 较新的 Chrome、Edge、Firefox 或 Safari | — |
| 网络 | 安装与首次运行需要联网（下载模型） | — |

实测（8 核 Ryzen 7、16 GB 内存、8 GB RTX 4060、Windows 11，1080p 60 fps 单打）：

- 有显卡：每分钟视频约 4 分钟计算，内存不到 3 GB，显存最高约 7 GB；
- 无显卡：每分钟视频约 45 分钟计算，内存最高约 6 GB；
- 30 fps 的视频大约只用一半时间。

显存不足 8 GB 时，分析会自动调小 batch：显存限制到 4 GB 时速度基本不变。低于 4 GB 未做测试。

## Windows

1. 先一次性装好依赖，例如在 PowerShell 里用 winget，四条命令一起装完且不打断询问：

   ```powershell
   winget install Python.Python.3.12 OpenJS.NodeJS.LTS Gyan.FFmpeg Git.Git --accept-package-agreements --accept-source-agreements
   ```

2. 关闭 PowerShell，用普通方式重新打开（不要"以管理员身份运行"，那样会停在 `C:\WINDOWS\System32`），然后把项目拉到用户目录并安装（Python 环境 + 对应显卡的 PyTorch、后端依赖、TrackNetV3 权重、前端）：

   ```powershell
   cd $HOME
   git clone https://github.com/Mrsuperding/nitomatch_cn.git nitomatch
   cd nitomatch
   .\setup.ps1
   ```

3. 启动。需要时会自动构建前端，服务在 <http://localhost:8000>；脚本同时打印 iPhone 上要打开的地址，例如 `http://192.168.1.7:8000`。

   ```powershell
   .\start.ps1
   ```

   首次运行会请求 Windows 放行 8000 端口（只添加一条仅限本地子网的防火墙规则）。需要 Vite 开发服务器时用 `.\start-dev.ps1`。

如果 PowerShell 拒绝执行脚本：`powershell -ExecutionPolicy Bypass -File .\setup.ps1`（`start.ps1` 同理）。

## Linux 与 macOS

依赖：Python 3.12（含 `venv`）、Node 20+（发行版太旧就用 [nvm](https://github.com/nvm-sh/nvm)）、ffmpeg、Git。Ubuntu / Debian：

```bash
sudo apt install python3.12 python3.12-venv ffmpeg git
git clone https://github.com/Mrsuperding/nitomatch_cn.git nitomatch
cd nitomatch
./setup.sh
./start.sh          # 然后打开 http://localhost:8000
```

`setup.sh` 会识别显卡，安装与之匹配的 PyTorch：NVIDIA、AMD、Intel Arc 或 Apple 芯片，否则装 CPU 版本。

## 显卡

分析跑在 PyTorch 能用的显卡上。安装器（`scripts/install_torch.py`，由 `setup` 调用）会自动选择：

| 显卡 | Windows | Linux | macOS |
|---|---|---|---|
| NVIDIA | 自动 | 自动 | — |
| AMD Radeon | AMD 官方构建，需手工安装（较新显卡） | 自动（ROCm） | — |
| Intel Arc、Core Ultra | 自动 | 自动 | — |
| Apple（M1 及以后） | — | — | 自动 |
| 无 | CPU | CPU | CPU |

- **Windows + AMD 显卡**：安装器会装 CPU 版本，装完即可用。想用显卡，按
  [AMD 官方指南](https://rocm.docs.amd.com/projects/radeon-ryzen/en/latest/docs/install/installrad/windows/install-pytorch.html)
  把 AMD 发布的 PyTorch 装进 `backend\.venv`（仅较新显卡），再执行一次 `.\setup.ps1 -Torch skip`。
- **Linux + AMD 显卡**：ROCm 通过 `/dev/kfd` 和 `/dev/dri` 访问显卡，这两个设备属于 `render` 与 `video` 组。把当前用户加进去（`sudo usermod -aG render,video $USER`），然后重新登录。Docker 镜像以 root 运行，不需要这一步。
- **手动指定**：`.\setup.ps1 -Torch cpu` 或 `./setup.sh --torch=cpu`。可选值：`cuda`（NVIDIA）、`rocm`（Linux 上的 AMD）、`xpu`（Intel）、`mps`（Apple）、`cpu`，以及 `skip`（保留你已装的 PyTorch）。
- **运行时**可用 `NITOMATCH_DEVICE` 强制指定 CPU 或某张卡（`cpu`、`cuda:1`……）。应用顶栏会显示当前使用的显卡，或显示"CPU"。
- **视频编码**在可用时使用显卡编码器（NVIDIA NVENC、AMD AMF、Intel Quick Sync、Apple VideoToolbox），否则用 CPU（`libx264`）。

目前维护者只测过 NVIDIA 显卡。其它显卡走同一套代码、由 PyTorch 支持：如果出问题，请带上显卡型号与报错提 Issue。

## 命令行

不打开界面直接分析视频：

```powershell
.\analyse.ps1 C:\videos\match.mp4      # Windows
```

```bash
./analyse.sh ~/videos/match.mp4        # Linux、macOS
```

它会问必要信息（单打/双打、姓名、语言），并弹出窗口点选球场四个角；没有屏幕的机器上改为手动输入坐标。结果写在视频旁边的文件夹里：`output.mp4`（带 HUD 的视频）、`stats.json`（球员、回合、球路、比分、教练建议）、`court_check.jpg`（程序理解的球场）。

| 参数 | 用途 |
|---|---|
| `--mode singles` / `doubles` | 跳过提问 |
| `--corners "x,y;x,y;x,y;x,y"` | 球场四角像素坐标：一条底线的两点，再另一条底线的两点 |
| `--names "Ana,Ben,Cleo,Dan"` | 球员姓名，先 A 方后 B 方 |
| `--start 30 --end 300` | 只分析该时间段（秒） |
| `--final-score 21-15` | 已知的最终比分：比分判定更可靠 |
| `--lang zh` / `en` / `fr` | HUD 与教练文案的语言（默认 `zh`） |
| `--library` | 把结果加入界面的任务列表（可修正、可 3D 回放） |
| `--yes` | 不再提问，全部用默认值（需要 `--corners`） |
| `--help` | 查看全部参数 |

界面仍是完整工具（HUD 设计、修正、3D 回放）；命令行是使用默认 HUD 的快捷方式。

## Docker

NVIDIA 显卡：Linux 上先装
[NVIDIA Container Toolkit](https://docs.nvidia.com/datacenter/cloud-native/container-toolkit/latest/install-guide.html)；
Windows 上 Docker Desktop（WSL2 引擎）会自行暴露 GPU。AMD 显卡：宿主机装好 `amdgpu` 驱动，Docker 以设备方式直通，不需要 toolkit。

```bash
git clone https://github.com/Mrsuperding/nitomatch_cn.git nitomatch
cd nitomatch
docker compose --profile nvidia up -d --build        # NVIDIA 显卡
docker compose --profile rocm   up -d --build        # 或：AMD 显卡
docker compose --profile cpu    up -d --build        # 或：仅 CPU
```

GPU 镜像面向 NVIDIA 与 AMD，由 PyTorch 驱动。AMD 镜像最大：仅 PyTorch 的 ROCm 构建就有 6.2 GB（构建后的体积未测）。每个镜像有独立 profile，一条命令只会启动自己的那一个。Intel 或 Apple 显卡不支持 Docker 驱动：请用直接安装或 CPU 镜像。

打开 <http://localhost:8000>（服务同时提供界面）。分析结果存在 `./data`（与直接安装相同的结构），模型权重在 `models` 卷里，首次启动时下载。日志：`docker compose logs -f`。

镜像内的容器以非 root 用户 `nitomatch`（UID 10001）运行，`/app/data` 与 `/app/backend/models` 两个卷需对该 UID 可写；用 `docker compose` 时由它自动建卷，权限正确。

## 模型

| 模型 | 用途 | 许可 | 位置 |
|---|---|---|---|
| YOLO11m-pose（Ultralytics） | 球员 + 17 个关键点 | AGPL-3.0 | 首次分析时下载到 `backend/models/` |
| TrackNetV3（可选 InpaintNet） | 羽毛球 | MIT | `scripts/download_models.py` → `backend/models/tracknetv3/` |

如果 TrackNetV3 下载失败（Google Drive 配额），从
[qaz812345/TrackNetV3](https://github.com/qaz812345/TrackNetV3) 取 `TrackNetV3_ckpts.zip`，把
`TrackNet_best.pt`（以及可选的 `InpaintNet_best.pt`）放进 `backend/models/tracknetv3/`。
没有 TrackNet 时分析仍可运行，但没有羽毛球数据（只有球员与跑动统计）；没有 InpaintNet 时羽毛球仍能跟踪，只是缺帧无法补全。

## 配置

环境变量：

| 变量 | 默认值 | 作用 |
|---|---|---|
| `NITOMATCH_DEVICE` | `auto` | 模型运行设备：`auto`、`cpu`、`cuda`、`cuda:1`、`xpu`、`mps` |
| `NITOMATCH_POSE_MODEL` | `yolo11m-pose.pt` | Ultralytics 姿态模型（`yolo11l-pose.pt` 更准但更慢） |
| `NITOMATCH_POSE_IMGSZ` | `1280` | 推理分辨率 |
| `NITOMATCH_BATCH_SIZE` | `8` | 批大小（显存不足时调小） |
| `NITOMATCH_ENCODER` | `auto` | `h264_nvenc`、`h264_amf`、`h264_qsv`、`h264_videotoolbox` 或 `libx264` |
| `NITOMATCH_RENDER_WORKERS` | `0` | 渲染结果视频的进程数：`0` = 每个空闲核心一个，最多 4 个；`1` = 不并行 |
| `NITOMATCH_MAX_UPLOAD_MB` | `4096` | 单个上传文件的大小上限（MB），超出直接拒绝 |
| `NITOMATCH_DATA_DIR` | `data/` | 分析结果存放位置 |
| `NITOMATCH_MODELS_DIR` | `backend/models/` | 模型权重 |
| `NITOMATCH_SERVICE_TOKEN` | （无） | 把应用当作其它服务器的后端服务运行：除 `/api/health` 外所有 `/api/` 路由都要求 `Authorization: Bearer <token>`，并可通过网络链接外借视频（`POST /api/jobs/remote`，`{"url","filename"}`；更换链接用 `PUT /api/jobs/<id>/remote`），就地读取而不复制。worker 分析结果的 3D 回放：`POST /api/replay/lent`（`{"key","stats","scene","tracks","t0","t1"}`），链接其 `stats.json`、`scene.npz` 与 `tracks.npz`，复制到 `data/lent/<key>/`，3 天未使用即删除。导出 `match.json` 与整包：`POST /api/export/lent`（`{"key","kind","stats","scene","tracks","settings","video","created_at"}`，`kind` 取 `match`、`setup` 或 `results`，最后一种不含 HUD 视频）。普通使用不要设置 |

## 第一次分析

羽毛球：

1. 在羽毛球页**导入**视频（MP4、MOV、MKV、WEBM）。
2. **裁剪**（可选）：只保留比赛部分。
3. **球场**：点四个角，**吸附到边线**，确认蓝色虚线网贴合实际网带。
4. **球员**：单打或双打，自动检测并命名。
5. **HUD**：从模板开始，再微调。
6. **分析**：起始比分，可选填最终比分或记分表 → **开始生成**。
7. **结果**：HUD 视频、统计数据、回合（可手工改胜负，只重算不重跑检测）、教练建议。

拍摄要求：三脚架固定机位、位置稍高、整个球场在画面内、**1080p**（4K 很耗时但几乎没收益）、用主摄而非超广角、回合结束时能看见落在场地上的球。

不要求俯拍。侧面或斜侧面机位、中等高度也可以，只要整个球场和球员的脚都在画面内。请上传手机原始 1080p 文件（不要用聊天软件压缩版或翻拍屏幕），480×360 时远端球员太小。设置页找不到全部球员时，换个时间点或直接继续：分析会在 1920 px 重试球员检测，再放大跟踪远端半场，并在可能挡住球员时忽略偶发的"换机位"切分。若远端球员被近端球员永久遮挡，把机位抬高一点或更靠向角上。

在 iPhone 上使用：

1. 让 iPhone 和电脑连同一个 Wi-Fi，或连到 iPhone 个人热点。
2. 启动电脑端应用（Windows 用 `.\start.ps1`，Linux/macOS 用 `./start.sh`），在 iPhone Safari 里打开打印出来的 `http://<电脑IP>:8000`。
3. 应用的设置页也会显示可用地址。点 **分享 → 添加到主屏幕**，即可当全屏应用使用。
4. 在 iPhone 浏览器里上传、开始分析、观看 HUD 视频都可以。手机与电脑必须保持在同一网络，视频不会离开局域网。

## 排错

| 现象 | 处理 |
|---|---|
| 提示找不到 `git` | Windows 安装第 1 步后关闭并重开 PowerShell（PATH 生效），或重新执行 `winget install Git.Git` 再重开 |
| 顶栏显示 CPU | PyTorch 没识别到显卡：更新驱动，重跑 `setup`（见[显卡](#显卡)） |
| 提示 "ffmpeg not found" | 安装 ffmpeg 并重开终端（PATH） |
| 没有羽毛球跟踪 | 缺 TrackNetV3 权重：`python scripts/download_models.py` |
| 8000 端口被占用 | 关掉占用它的程序，或停掉已在运行的 NitoMatch 窗口 |
| 顶栏显示"服务器离线"，或视频发不出去 | 分析服务没响应。它启动需要几秒，页面会自动感知就绪。一直离线就看服务窗口（标题含 `uvicorn`）里的报错；安装中断的话重跑 `setup` |
| 视频编码很慢 | 显卡编码器需要较新驱动，否则退回 CPU（`libx264`） |
| 分析时报显存不足 | 关掉其它占用显卡的程序，或调小 `NITOMATCH_BATCH_SIZE` |
| 上传被拒绝，提示文件过大 | 默认上限 4 GB，按需调 `NITOMATCH_MAX_UPLOAD_MB` |

还是不行？带上报错信息与操作系统/显卡型号提 Issue。
