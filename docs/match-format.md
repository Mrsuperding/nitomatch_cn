# 比赛数据文件（`match.json`）

每场分析导出一个 JSON，供其它程序读取：俱乐部网站、表格、别的应用。这是 NitoMatch 的公开格式，所有运动共用同一个信封。

羽毛球：由分析的 **导出** 标签页给出，也可通过 `GET /api/jobs/<id>/match.json` 取。Schema：`schema/badminton.match.schema.json`。

`stats.json` 和结果目录里的其它文件是应用自己读的：它们跟着引擎变。要对接请基于 `match.json`。

## 规则

1. **`null` 表示"没有计算"**，绝不是 0：可能是这个版本不算，也可能是这个视频算不出来（没跟踪到球）。读取方展示存在的字段、忽略其余。
2. **次版本只新增字段**（`0.8` → `0.9`）。忽略未知字段的读取方不会坏。改变含义才算大版本。
3. 坐标是**球场平面上的米**，时间是**比赛秒数**（单机位即视频时间）。

## 信封

```json
{
  "format": "nitomatch.match",
  "version": "0.9",
  "sport": "badminton",
  "generator": { "name": "nitomatch", "version": "0.2.0" },
  "definitions": null,
  "match": { "date": "2026-11-29", "sources": [] },
  "teams": [],
  "players": [],
  "events": []
}
```

| 字段 | 含义 |
|---|---|
| `format`, `version` | 固定 `nitomatch.match` 与格式版本 |
| `sport` | `badminton`：决定文件其余部分有哪些字段 |
| `generator` | 生成程序的名字与版本 |
| `definitions` | 本次统计用的阈值，没有则为 `null` |
| `players[].id` | **文件内**稳定：队伍字母 + 编号（`A1`、`B3`） |
| `players[].name` | 应用里填的名字，未命名为 `null` |
| `players[].team` | 对应 `teams[].id` |
| `players[].stats` | 该球员的数字；所有运动都有 `distance_m`、`top_speed_kmh` 和 `sprints` |
| `players[].heatmap.share` | 每个 `cell_m` 米网格的停留时间占比：一行对应 y 方向一格，一列对应 x 方向一格，总和为 1 |
| `events[]` | 按时间排序的事件：`t`（秒）、`type`，已知时带 `player` 与 `team` |

## 羽毛球

球场平面：`x` 横向（0–6.1 m），`y` 纵向（0–13.4 m，网在 6.7 m）。A 方是网前 `y` 较小那一侧。

```json
{
  "definitions": null,
  "match": {
    "date": "2026-11-29", "mode": "singles",
    "court": { "length_m": 13.4, "width_m": 6.1 },
    "sources": [{ "camera": "cam1", "file": "final.mp4", "offset_s": 0.0, "duration_s": 491.5, "fps": 30.0, "width": 1920, "height": 1080 }],
    "score": { "start": [0, 0], "end": [16, 7] }, "rallies": 23, "shots": 244, "shuttle_visible_pct": 46.1
  },
  "teams": [{ "id": "A", "name": "红方", "players": ["A1"], "points": 16, "distance_m": 391.3, "formations_pct": {} }],
  "players": [{
    "id": "A1", "name": "小王", "team": "A",
    "stats": { "distance_m": 391.3, "top_speed_kmh": 21.2, "avg_speed_kmh": 6.1, "time_moving_pct": 46.3, "sprints": 86,
               "energy_min": 25.3, "energy_end": 100.0, "detection_rate_pct": 63.4, "shots": 121, "points_won": 3, "errors": 1,
               "smash_max_kmh": 329.2, "smash_avg_kmh": 263.3, "net_clear_avg_m": 0.43, "overhead_contact_avg_m": 2.4 },
    "shots_by_type": { "clear": 31, "smash": 12, "drop": 22 },
    "zones_pct": { "front": 2.6, "mid": 68.7, "back": 28.7 },
    "heatmap": { "cell_m": 0.5, "x0_m": -1.0, "y0_m": -2.0, "share": [[0.0, 0.0012]] }
  }],
  "events": [
    { "t": 8.52, "type": "rally", "rally": 0, "end_t": 29.32, "duration_s": 20.8, "shots": 24, "team": "A", "reason": "net",
      "confident": true, "score_after": [1, 0], "x_m": 3.64, "y_m": 6.46, "landing_in": true, "landing_from": "3d",
      "reviewed": false },
    { "t": 8.4, "type": "shot", "rally": 0, "player": "B1", "team": "B", "shot": "serve_short", "speed_kmh": null,
      "stroke": null, "direction": null, "serve": true, "inferred": true, "contact_height_m": null, "apex_m": null,
      "net_clearance_m": null, "reviewed": false }
  ]
}
```

| 字段 | 含义 |
|---|---|
| `match.date` | 视频交给 NitoMatch 的那天（比赛日期未知） |
| `match.score` | 视频第一个回合前与最后一个回合后 A、B 的得分；没跟踪到球时为 `null`（此时 `events` 为空，球路数为 `null`） |
| `teams[].points` | 视频内的得分 |
| `teams[].formations_pct` | 双打：前后站位、左右站位、过渡各占的时间比 |
| `stats.energy_min`, `energy_end` | HUD 的体能条（0–100）：最低值、结束时的值 |
| `stats.points_won`, `errors` | 由该球员制胜球结束的分数；因该球员失误（出界、下网）丢掉的分数 |
| `stats.net_clear_avg_m`, `overhead_contact_avg_m` | 过网时球在网带之上的平均高度；过顶击球的平均击球高度 |
| `shots_by_type` | 各球路的次数，类型定义见 `knowledge/shots.yaml` |
| `zones_pct` | 在己方半场前场（网前）、中场、后场的时间占比 |
| `heatmap.x0_m`, `y0_m` | 网格第一格角点的球场坐标（网格会超出边线） |
| `events[].type` | `rally`，随后是它的 `shot`（每个 `shot` 带 `rally` 序号） |
| 回合：`team`, `reason` | 拿下这一分的一方，以及结束方式：`winner`、`out`、`net`、`missed`（没看到结束）、`serve`（由下一个发球方推断） |
| 回合：`confident` | 胜方靠猜时为 `false` |
| 回合：`x_m`, `y_m`, `landing_in`, `landing_from` | 球的落点、是否界内、依据：`seen` 视频里看到，`3d` 由拟合弹道得出 |
| 球路：`shot`, `speed_kmh` | 类型与出拍速度；弹道不可知时为 `null` |
| 球路：`stroke`, `direction` | 正手、反手、绕头……；直线、中路、斜线 |
| 球路：`inferred` | 球被遮挡、靠推断得出时为 `true` |
| 球路：`contact_height_m`, `apex_m`, `net_clearance_m` | 来自拟合成功的三维弹道 |
| `events[].reviewed` | 来自应用里的人工修正（视频旁的列表）：谁赢了这一分（此时 `reason` 为 `manual`）、击球人名字或球路。修正优先于分析结果 |

## 逐帧数据（CSV / XLSX）

结果页的**逐帧数据**按钮导出同一批数据，单位与 `match.json` 一致，但按帧展开：

| 文件 / 表 | 每行一条 | 主要列 |
|---|---|---|
| `*-frames.csv` | 一帧 | `t_s`、`frame`、`rally`，每位球员一组 `p<id>_name`、`p<id>_x_m`、`p<id>_y_m`、`p<id>_speed_mps`、`p<id>_speed_kmh`、`p<id>_racket_hand`、`p<id>_wrist_x_m`、`p<id>_wrist_y_m`、`p<id>_wrist_z_m`、`p<id>_wrist_speed_mps`、`p<id>_wrist_speed_kmh`、`p<id>_seen`；羽毛球 `shuttle_img_x`、`shuttle_img_y`、`shuttle_x_m`、`shuttle_y_m`、`shuttle_z_m`、`shuttle_speed_kmh`、`shuttle_source`；该帧若有击球再加 `hit_pid`、`hit_shot`、`hit_speed_kmh` |
| `*-hits.csv` | 一次击球 | `t_s`、`frame`、`rally`、`pid`、`shot`、`shuttle_speed_kmh`、`contact`、`direction`、`stroke`、`course`、`height`、`inferred`、`racket_wrist_speed_mps`、`racket_wrist_speed_kmh` |
| `*-poses.csv` | 一帧一位球员的一个关节 | `t_s`、`frame`、`pid`、`name`、`joint`、`x_m`、`y_m`、`z_m`、`observed` |
| `*-frames.xlsx` | 同上三张表 | 另有一页说明每一列的含义 |

- `racket_hand` 是持拍手（`L` / `R`）。
- `wrist_speed_*` 是该手腕相对球场坐标系的速度，±0.15 s 窗口内的最大值，可作为"挥拍速度"使用。
- `shuttle_source` 标明球的来源：`tracknet`（模型）、`interp`（插值补全）、`fit`（弹道拟合）、空字符串表示这一帧没有球。
- CSV 带 UTF-8 BOM，Excel 直接双击即可正确显示中文。
- `null` 一律写成空单元格。

## 版本

| 版本 | 变化 |
|---|---|
| 0.9 | 增加 `sport` 字段与羽毛球内容 |
| 0.8 | 格式定名 `nitomatch.match` |
| 0.1 | 初版，只有足球 |
