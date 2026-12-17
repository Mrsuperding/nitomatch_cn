# 羽毛球知识库

这些文件由**程序读取**（不是给大模型看的）：它们以结构化数据描述分析引擎需要识别与校验的内容。其中面向用户的文案同时存在中文、英文、法文三种。

| 文件 | 内容 | 使用方 |
|---|---|---|
| `shots.yaml` | 球路分类（发球、高远、吊球、扣杀、平抽、推球、挑球、网前球、扑杀、挡网）与 HUD 展示的六类、可测量的依据（击球区域、路径、速度、落点区域）、一分如何结束 | HUD 标签与球路分类（`backend/nitomatch/sports/badminton/events.py`） |
| `positioning.yaml` | BWF 场地尺寸、区域划分、单打中心位、双打站位与轮转、分步、准备姿态、数值规则与三语解释模板 | 区域与站位统计、教练 |
| `coaching.yaml` | 教练引擎的阈值（挑球太短、网前球太高、屈膝、步法、第一步、轮转、接发球、谁先挑高、站位……）与全部三语文案：每一分的解释、建议、按水平（初级 / 中级 / 高级）的建议、针对对手弱点的打法、球员水平如何估计 | `backend/nitomatch/sports/badminton/coach.py` 与 `tactics.py`，每次分析都重新读取 |

## 原则

- **单打**：回到中心位，每次击球后回位，对手击球瞬间做分步。
- **双打**：进攻（向下击球）时前后站位，防守（挑高之后）时左右站位；轮转跟着击球走，而不是反过来。
- **姿态**：屈膝、重心在前脚掌、拍在身前；双打网前举拍。
- **解释一分**：制胜、被迫失误或非受迫失误，然后给出战术原因（没回中心位、中路空档、挑球太短、站位错误、接发球挑高……）。
- **回合开始**（双打）：从 T 点发球，接发靠近前发球线；回球保持低（推、搓、平抽）而不是挑高；先挑高的一方通常丢掉这一回合。
- **攻防**（双打）：高球要进攻（扣杀、吊球）而不是高远；扣直线或中路；防守站位离网 3.5–4.5 m，并偏向搭档挑球的那一侧；前场球员站在前发球线附近。

## 来源

- BWF《羽毛球竞赛规则》（场地与球网尺寸）。
- Badminton Bible — 双打战术：<https://www.badmintonbible.com/tactics/doubles/positions>
- Jake Downey, *Winning Badminton Doubles*（攻防站位与轮转）。
- BWF 教练培训《Coaches' Manual Level 1》（中心位、分步）。
- 关于接发球、双打轮转与中心位的俱乐部教学资料，互相校对：Badminton Insight（<https://badminton-insight.com/how-to-return-the-serve-in-doubles/>）、Badminton HQ（<https://badmintonhq.co.uk/pages/how-to-play-badminton-doubles-positioning-rotation-and-winning-tactics>）、Badminton House（<https://badmintonhouse.ca/blogs/news/badminton-doubles-return-of-serve>、<https://badmintonhouse.ca/blogs/news/badminton-base-position>）、Badminton Fanatiker（<https://badmintonfanatiker.com/positioning-and-formations-in-doubles/>）、Decathlon Conseil Sport（<https://conseilsport.decathlon.fr/le-jeu-en-double-au-badminton>）。
- Wang et al., *ShuttleSet: A Human-Annotated Stroke-Level Singles Dataset for Badminton Tactical Analysis*, KDD 2023 — <https://arxiv.org/abs/2306.04948>（球路分类）。
- Chen et al., *TrackNetV3*（羽毛球跟踪）— <https://github.com/qaz812345/TrackNetV3>
