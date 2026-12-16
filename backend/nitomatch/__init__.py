"""NitoMatch 的目标包：与运动无关的核心（core/）与各运动的实现（sports/）。

当前状态：**迁移尚未开始**。引擎代码全部在 `nitobad` 包里，`nitobad` 也会长期保留为
兼容层——已有脚本、缓存的分析结果（pickle）和 `uvicorn nitobad.api:app` 都依赖它。

迁移步骤见 docs/architecture.md 第 5 节，硬性门槛是"同一批测试视频跑出同样结果"。
同目录的 `exchange.py` 是共享的比赛数据包读写，`nitobad` 暂时仍用自己的那一份。
"""
