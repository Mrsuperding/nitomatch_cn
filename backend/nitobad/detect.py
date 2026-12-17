"""兼容层：`nitobad.detect` 的代码现在在 `nitomatch.core.pose`（docs/architecture.md 第 5 节的迁移）。

这里重新导出原来的全部名字，已有脚本、缓存的分析结果（`detections.pkl` 这类 pickle 记录的是
`nitobad.*` 旧路径）和 `uvicorn nitobad.api:app` 因此继续可用。新代码请直接从 `nitomatch` 导入；
兼容层是只读的：要替换某个模块的属性（例如测试里的 monkeypatch），请用新路径。
"""

from nitomatch.core.pose import (  # noqa: F401
    Detection,
    LEG_TORSO,
    L_ANK,
    L_HIP,
    L_KNEE,
    L_SHO,
    MODELS_DIR,
    NOSE,
    Path,
    PoseDetector,
    R_ANK,
    R_HIP,
    R_KNEE,
    R_SHO,
    SKELETON,
    _letterbox_on_device_predictor,
    annotations,
    appearance,
    appearance_distance,
    cv2,
    dataclass,
    field,
    foot_point,
    np,
    settings,
    threading,
)
