# 为服务器分析

本地应用和命令行分析的是"机器前面那个人"自己的视频。`nitomatch.worker` 分析的是服务器分发的视频：托管的 NitoMatch 服务，或任何实现了同样几个接口的服务器。用的是同一条流水线，结果也一样。

```bash
cd backend
NITOMATCH_WORKER_TOKEN=nmw_... python -m nitomatch.worker --server https://app.nitomatch.com
```

Windows（PowerShell）先设环境变量：

```powershell
$env:NITOMATCH_WORKER_TOKEN = "nmw_..."
python -m nitomatch.worker --server https://app.nitomatch.com
```

服务器地址也可以用 `NITOMATCH_WORKER_SERVER` 给。优先用环境变量而不是 `--token`：同一台机器上的其他用户能看到命令行。

| 参数 | 作用 |
|---|---|
| `--server` | 服务器地址；只接受 `https`，本机除外 |
| `--token` | 本 worker 的令牌，由服务器所有者提供 |
| `--workdir` | 分析期间视频存放的位置（默认临时目录） |
| `--poll` | 没有任务时两次询问之间的秒数（默认 10） |
| `--once` | 做完一个分析就退出；没有任务时立即退出 |
| `--sports` | 接受的运动，例如 `badminton`（默认 `badminton`，或 `NITOMATCH_WORKER_SPORTS`） |

让它长期跑之前要知道的事：

- **只发起出站请求。** 机器和路由器都不用开放端口：家里的笔记本和租来的显卡一样能用。
- **需要分析所需的一切**：模型（`python scripts/download_models.py`）以及显卡（见 [install.md](install.md)）。缺羽毛球权重时它会直接拒绝启动，而不是交付质量不够的结果。
- **一次只做一个分析**，不留数据：视频与结果在发送完成后立刻从机器上删除，无论成败。
- **停止时**（Ctrl+C，租用机器上是 SIGTERM）把进行中的分析立即交还服务器，由别的 worker 接手。
- **失败会说明责任在谁。** 显存不足、磁盘满、网络中断属于机器的问题：服务器可以重试，在这台或别处。其余都是视频或其设置的问题：会告知服务器不要重试。

## 在租用的显卡上

租用机器每次都从零开始，所以 `Dockerfile.worker` 只构建 worker 的镜像，并把模型权重打进镜像：没有 Web 界面，启动时不需要下载任何东西。它以用户 42420 运行、`/workspace` 作为家目录，这是 OVHcloud AI Training 的要求；其它平台同样运行。

```bash
docker build -f Dockerfile.worker -t nitomatch-worker .
docker run --rm --gpus all --shm-size=1g \
  -e NITOMATCH_WORKER_SERVER=https://... -e NITOMATCH_WORKER_TOKEN=nmw_... \
  nitomatch-worker --once
```

镜像推送到镜像仓库约 4.6 GB。宿主机只需要 NVIDIA 驱动：PyTorch 的 wheel 自带 CUDA 库。

在 OVHcloud AI Training 上，先把镜像推到项目仓库（`ovhai registry list`），再为每个分析起一个 job。job 的 command 会覆盖镜像自带的，所以要写完整：

```bash
ovhai job run --flavor l4-1-gpu --flavor-count 1 \
    -e NITOMATCH_WORKER_SERVER=https://... -e NITOMATCH_WORKER_TOKEN="$NITOMATCH_WORKER_TOKEN" \
    <registry>/nitomatch-worker:<tag> \
    -- bash -c "cd /workspace/backend && python -m nitomatch.worker --once"
```

带 `--once` 时 job 在分析结束后退出，计费也随之停止。在 NVIDIA L4 上实测一次：60 fps 的 92 秒视频用 314 秒分析完（含传输），笔记本 RTX 4060 上是 427 秒，另加约一分半的机器启动与拉镜像时间。

## 协议

每个调用都是 `<server>/api/worker/` 下的 `POST`，JSON 请求体，带请求头 `Authorization: Bearer <token>`。

| 路径 | 请求体 | 返回 |
|---|---|---|
| `claim/` | `{"sports": ["badminton"], "version": "..."}` | `{"job": null}`，或属于本 worker 的 `{"job": {...}}` |
| `jobs/<id>/progress/` | `{"stage": "detect", "progress": 0.4}` | 同时作为心跳 |
| `jobs/<id>/outputs/` | `{"name": "output.mp4", "content_type": "video/mp4"}` | `{"url", "method", "headers"}`：该文件往哪传 |
| `jobs/<id>/done/` | `{"outputs": [{"name", "content_type"}], "summary": {...}}` | — |
| `jobs/<id>/failed/` | `{"error": "...", "retry": true}` | — |

一个 job 是 `{"id", "sport", "attempt", "settings", "video": {"url", "name", "size"}, "silence_seconds"}`。`settings` 就是流水线的 `JobSettings`（`corners`、`mode`、`init_time`、`player_names`、`hud`、`trim`……），与 `stats.json` 里一致。`video.url` 和上传结果的链接自带授权，可以是相对服务器的路径。

worker 每隔几秒上报一次（阶段：`detect`、`shuttle`、`track`、`render`，最后是 `upload`）。静默超过 `silence_seconds` 的 worker 会失去该任务，交给另一个；从那时起，以及任务被删除后，所有关于它的调用都返回 `409`，worker 丢弃该任务。上传的结果是 `output.mp4`、`stats.json`、`tracks.npz` 与 `scene.npz`；summary 里放服务器要在视频旁展示的少量数字（球员跑动距离与最高速度、回合数、球路、比分，以及在什么设备上跑了多久）。
