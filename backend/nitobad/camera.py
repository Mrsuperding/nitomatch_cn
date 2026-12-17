"""兼容层：`nitobad.camera` 的代码现在在 `nitomatch.sports.badminton.camera`（docs/architecture.md 第 5 节的迁移）。

这里重新导出原来的全部名字，已有脚本、缓存的分析结果（`detections.pkl` 这类 pickle 记录的是
`nitobad.*` 旧路径）和 `uvicorn nitobad.api:app` 因此继续可用。新代码请直接从 `nitomatch` 导入；
兼容层是只读的：要替换某个模块的属性（例如测试里的 monkeypatch），请用新路径。
"""

from nitomatch.sports.badminton.camera import (  # noqa: F401
    COURT_CORNERS,
    COURT_WIDTH,
    Camera,
    Court,
    NET_CENTER_H,
    NET_POST_H,
    NET_Y,
    annotations,
    background_image,
    cv2,
    dataclass,
    net_height,
    np,
)
