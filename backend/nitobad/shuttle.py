"""兼容层：`nitobad.shuttle` 的代码现在在 `nitomatch.sports.badminton.shuttle`（docs/architecture.md 第 5 节的迁移）。

这里重新导出原来的全部名字，已有脚本、缓存的分析结果（`detections.pkl` 这类 pickle 记录的是
`nitobad.*` 旧路径）和 `uvicorn nitobad.api:app` 因此继续可用。新代码请直接从 `nitomatch` 导入；
兼容层是只读的：要替换某个模块的属性（例如测试里的 monkeypatch），请用新路径。
"""

from nitomatch.sports.badminton.shuttle import (  # noqa: F401
    CHECKPOINT_URL,
    HEATMAP_THRESHOLD,
    INPAINT_FILE,
    InpaintNet,
    MODELS_DIR,
    NET_H,
    NET_W,
    Path,
    ShuttleTracker,
    TRACKNET_FILE,
    TrackNet,
    _Conv1DBlock,
    _Conv2DBlock,
    _Double1DConv,
    _Double2DConv,
    _Triple2DConv,
    _ensemble_weight,
    _heatmap_center,
    _inpaint_mask,
    _low_res_frames,
    annotations,
    checkpoint,
    closing,
    current_device,
    cv2,
    ffmpeg_bin,
    nn,
    np,
    probe,
    subprocess,
    threading,
    time,
    torch,
)
