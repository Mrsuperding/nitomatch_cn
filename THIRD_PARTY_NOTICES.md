# 第三方组件声明

NitoMatch 以 GNU AGPL-3.0 授权（见 [LICENSE](LICENSE)）。它使用下列第三方软件与模型。模型权重在安装或首次使用时下载，不存放在本仓库中。

## 模型

| 组件 | 用途 | 许可证 | 来源 |
|---|---|---|---|
| Ultralytics YOLO11（代码与 `yolo11m-pose.pt` 权重） | 球员姿态 | AGPL-3.0 | https://github.com/ultralytics/ultralytics |
| TrackNetV3 + InpaintNet（结构改写于 `backend/nitomatch/sports/badminton/shuttle.py`，含检查点） | 羽毛球跟踪 | MIT | https://github.com/qaz812345/TrackNetV3 |

`InpaintNet` 只用于补帧，权重缺失时相关功能自动跳过。

## 主要依赖库

| 库 | 许可证 |
|---|---|
| PyTorch、torchvision | BSD-3-Clause |
| OpenCV（opencv-python-headless） | Apache-2.0 |
| NumPy、SciPy | BSD-3-Clause |
| Pillow | MIT-CMU（HPND） |
| PyYAML | MIT |
| lap（线性指派，跟踪器使用） | BSD-2-Clause |
| FastAPI、Starlette、Pydantic、Uvicorn | MIT / BSD-3-Clause |
| FFmpeg（外部程序，不随包分发；Docker 镜像中来自 Debian） | 视构建而定：LGPL-2.1+ / GPL-2.0+ |
| Vue、Vue Router、vue-i18n、Vite、Pinia | MIT |

## TrackNetV3 许可证

```
MIT License

Copyright (c) 2024 qaz812345

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

## 研究致谢

- Chen et al., *TrackNetV3: Enhancing ShuttleCock Tracking with Augmentations and
  Trajectory Rectification*（2023）。
- Liu & Wang, *MonoTrack: Shuttle trajectory reconstruction from monocular badminton
  video*（CVPR Workshops 2022）——三维弹道拟合的思路来源。
