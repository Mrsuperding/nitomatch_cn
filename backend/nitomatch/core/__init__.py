"""与运动无关的核心。

配置与路径、计算设备与显存、视频解码与封装、取消、渲染进程池、人员姿态检测、结果文件的事务替换、
服务模式的鉴权、任务存储（队列、状态机）和 HTTP 接口中与运动无关的部分。

规则：`core/` 不得 import 具体运动的子包（`nitomatch.sports.badminton`），需要某个运动的部件时经
`nitomatch.sports` 注册表取得；`backend/tests/test_layout.py` 守着这条规则。各模块一览见
docs/architecture.md 第 2 节。
"""
