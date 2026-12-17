"""旧包名 `nitobad`：兼容层。

代码已迁到 `nitomatch`（核心在 `nitomatch.core`，羽毛球引擎在 `nitomatch.sports.badminton`，见
docs/architecture.md）。这里的每个模块只重新导出原来位置上的全部名字，为的是已有脚本、缓存的分析结果
（`detections.pkl` 这类 pickle 记录的是 `nitobad.*` 旧路径）和 `uvicorn nitobad.api:app` 继续可用。

新代码请从 `nitomatch` 导入。兼容层是只读的：要替换某个模块的属性（例如测试里的 monkeypatch），请用
新路径——改兼容层模块的属性不会影响真正的实现。
"""
