"""Per-frame export of one badminton job: time, per-player pose / speed / racket-hand speed,
and where the shuttle is.

    python export_frames.py <job-dir> [-o <out-dir>]

Reads what the analysis already wrote (tracks.npz, scene.npz, shuttle.npy, stats.json) and writes
`frames.csv` (one row per video frame, wide), `poses3d.csv` (one row per frame x player x joint, in
court metres) and `hits.csv` (one row per stroke). No graphics card, no re-analysis.
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent / "backend"))

from nitomatch.sports.badminton.replay import _smooth, body_3d, load_camera  # noqa: E402

JOINTS = (
    "nose",
    "left_eye",
    "right_eye",
    "left_ear",
    "right_ear",
    "left_shoulder",
    "right_shoulder",
    "left_elbow",
    "right_elbow",
    "left_wrist",
    "right_wrist",
    "left_hip",
    "right_hip",
    "left_knee",
    "right_knee",
    "left_ankle",
    "right_ankle",
)
L_WR, R_WR = 9, 10
SHUTTLE_SRC = {0: "none", 1: "seen", 2: "fitted"}


def _num(v, digits=3):
    return "" if v is None or not np.isfinite(v) else round(float(v), digits)


def _speed_series(xyz: np.ndarray, fps: float) -> np.ndarray:
    """|d/dt| of a (n, 3) track, in m/s; NaN where either side is unknown."""
    n = len(xyz)
    v = np.full(n, np.nan)
    if n < 2:
        return v
    d = (np.roll(xyz, -1, axis=0) - np.roll(xyz, 1, axis=0)) * (fps / 2.0)
    v[1:-1] = np.linalg.norm(d[1:-1], axis=1)
    v[~np.isfinite(xyz).all(axis=1)] = np.nan
    return v


def _median3(v: np.ndarray) -> np.ndarray:
    out = v.copy()
    for k in range(1, len(v) - 1):
        w = v[k - 1 : k + 2]
        w = w[np.isfinite(w)]
        if len(w):
            out[k] = float(np.median(w))
    return out


def _smooth_track(xyz: np.ndarray, fps: float) -> np.ndarray:
    """Same smoothing the 3D replay uses, so a single noisy frame does not become a speed spike."""
    out = np.array(xyz, dtype=float)
    if not np.isfinite(out).all(axis=1).any():
        return out
    filled = out.copy()
    idx = np.arange(len(filled))
    for k in range(3):
        ok = np.isfinite(filled[:, k])
        if ok.sum() >= 2:
            filled[:, k] = np.interp(idx, idx[ok], filled[ok, k])
    win = max(5, int(round(0.13 * fps)) | 1)
    return _smooth(filled, win) if len(filled) >= win else filled


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("job_dir")
    ap.add_argument("-o", "--out", default=None)
    ap.add_argument("--no-xlsx", action="store_true")
    args = ap.parse_args()

    job = Path(args.job_dir).resolve()
    out = Path(args.out) if args.out else job / "export"
    out.mkdir(parents=True, exist_ok=True)

    stats = json.loads((job / "stats.json").read_text(encoding="utf-8"))
    fps = float(stats["fps"])
    n = int(stats["n_frames"])
    tracks = np.load(job / "tracks.npz")
    scene = np.load(job / "scene.npz")
    cam = load_camera(scene)

    shuttle_px = np.load(job / "shuttle.npy") if (job / "shuttle.npy").exists() else np.full((n, 2), np.nan)
    shuttle_px = np.where(np.abs(shuttle_px) < 1e-6, np.nan, shuttle_px)  # 0 = not seen
    shuttle_court = scene["shuttle"]
    shuttle_src = scene["shuttle_src"]
    shuttle_speed = _median3(_speed_series(_smooth_track(shuttle_court, fps), fps))

    players = stats["players"]
    handed = {int(k): v.get("handed", "right") for k, v in (stats["events"].get("players") or {}).items()}

    pose = []
    for i, p in enumerate(players):
        pid = int(p["pid"])
        joints, seen = body_3d(cam, tracks["kpts"][i], tracks["pos"][i], int(p["side"]), fps)
        wr = R_WR if handed.get(pid, "right") != "left" else L_WR
        wrist_v = _speed_series(_smooth_track(joints[:, wr, :], fps), fps)
        wrist_v = _median3(_median3(wrist_v))
        pose.append(
            {
                "pid": pid,
                "name": p["name"],
                "side": int(p["side"]),
                "joints": joints,
                "seen": seen,
                "wrist_idx": wr,
                "wrist_v": wrist_v,
            }
        )

    # strokes: frame -> hit
    hits = []
    for r in stats["events"]["rallies"]:
        for h in r["hits"]:
            hits.append({**h, "rally": r["index"]})
    by_frame = {int(h["frame"]): h for h in hits}

    with (out / "frames.csv").open("w", newline="", encoding="utf-8-sig") as fh:
        w = csv.writer(fh)
        head = ["t_s", "frame", "rally"]
        for p in pose:
            tag = f"p{p['pid']}"
            head += [
                f"{tag}_name",
                f"{tag}_x_m",
                f"{tag}_y_m",
                f"{tag}_speed_mps",
                f"{tag}_speed_kmh",
                f"{tag}_racket_hand",
                f"{tag}_wrist_x_m",
                f"{tag}_wrist_y_m",
                f"{tag}_wrist_z_m",
                f"{tag}_wrist_speed_mps",
                f"{tag}_wrist_speed_kmh",
                f"{tag}_seen",
            ]
        head += [
            "shuttle_img_x",
            "shuttle_img_y",
            "shuttle_x_m",
            "shuttle_y_m",
            "shuttle_z_m",
            "shuttle_speed_kmh",
            "shuttle_source",
            "hit_pid",
            "hit_shot",
            "hit_speed_kmh",
        ]
        w.writerow(head)
        rally_of = np.full(n, -1)
        for r in stats["events"]["rallies"]:
            rally_of[int(r["start_t"] * fps) : int(r["end_t"] * fps)] = r["index"]
        for f in range(n):
            row = [round(f / fps, 3), f, int(rally_of[f])]
            for p, tr in zip(pose, range(len(pose))):
                j = p["joints"][f]
                wr = j[p["wrist_idx"]]
                row += [
                    p["name"],
                    _num(tracks["pos"][tr, f, 0], 2),
                    _num(tracks["pos"][tr, f, 1], 2),
                    _num(tracks["speed"][tr, f], 2),
                    _num(tracks["speed"][tr, f] * 3.6, 1),
                    "left" if p["wrist_idx"] == L_WR else "right",
                    _num(wr[0]),
                    _num(wr[1]),
                    _num(wr[2]),
                    _num(p["wrist_v"][f], 2),
                    _num(p["wrist_v"][f] * 3.6, 1),
                    int(bool(p["seen"][f])),
                ]
            row += [
                _num(shuttle_px[f, 0], 1),
                _num(shuttle_px[f, 1], 1),
                _num(shuttle_court[f, 0], 2),
                _num(shuttle_court[f, 1], 2),
                _num(shuttle_court[f, 2], 2),
                _num(shuttle_speed[f] * 3.6, 1),
                SHUTTLE_SRC.get(int(shuttle_src[f]), ""),
                "",
                "",
                "",
            ]
            h = by_frame.get(f)
            if h:
                row[-3:] = [h["pid"], h["shot"], _num(h.get("speed_kmh") or None, 1)]
            w.writerow(row)

    with (out / "poses3d.csv").open("w", newline="", encoding="utf-8-sig") as fh:
        w = csv.writer(fh)
        w.writerow(["t_s", "frame", "pid", "name", "joint", "x_m", "y_m", "z_m", "observed"])
        for f in range(n):
            for p in pose:
                j = p["joints"][f]
                for k, name in enumerate(JOINTS):
                    w.writerow(
                        [
                            round(f / fps, 3),
                            f,
                            p["pid"],
                            p["name"],
                            name,
                            _num(j[k, 0]),
                            _num(j[k, 1]),
                            _num(j[k, 2]),
                            int(bool(p["seen"][f])),
                        ]
                    )

    with (out / "hits.csv").open("w", newline="", encoding="utf-8-sig") as fh:
        w = csv.writer(fh)
        w.writerow(
            [
                "t_s",
                "frame",
                "rally",
                "pid",
                "shot",
                "shuttle_speed_kmh",
                "contact",
                "direction",
                "stroke",
                "course",
                "height",
                "inferred",
                "racket_wrist_speed_mps",
                "racket_wrist_speed_kmh",
            ]
        )
        for h in sorted(hits, key=lambda x: x["frame"]):
            f = int(h["frame"])
            p = next((q for q in pose if q["pid"] == int(h["pid"])), None)
            wv = (
                float(np.nanmax(p["wrist_v"][max(0, f - int(round(0.15 * fps))) : f + int(round(0.15 * fps)) + 1]))
                if p is not None
                else np.nan
            )
            w.writerow(
                [
                    round(f / fps, 3),
                    f,
                    h["rally"],
                    h["pid"],
                    h["shot"],
                    _num(h.get("speed_kmh") or None, 1),
                    h.get("contact", ""),
                    h.get("direction", ""),
                    h.get("stroke", ""),
                    h.get("course", ""),
                    h.get("height", ""),
                    int(bool(h.get("inferred"))),
                    _num(wv, 2),
                    _num(wv * 3.6, 1),
                ]
            )

    print("written:", out)
    for f in ("frames.csv", "poses3d.csv", "hits.csv"):
        p = out / f
        print(f"  {f:14s} {p.stat().st_size / 1024:8.1f} KB  {sum(1 for _ in p.open(encoding='utf-8-sig')) - 1} rows")

    if not args.no_xlsx:
        try:
            _write_xlsx(out, job, stats, fps, n, len(players))
            print("  frames.xlsx   (sheets: 说明 / 逐帧 / 击球)")
        except ImportError:
            print("  (openpyxl 未安装，跳过 xlsx)")
    return 0


def _write_xlsx(out: Path, job: Path, stats: dict, fps: float, n: int, n_players: int) -> None:
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill
    from openpyxl.utils import get_column_letter

    wb = Workbook()
    info = wb.active
    info.title = "说明"
    notes = [
        ("逐帧数据导出 · NitoMatch", ""),
        ("", ""),
        ("视频", str(job)),
        ("帧率", f"{fps:.3f} fps"),
        ("帧数 / 时长", f"{n} 帧 / {n / fps:.1f} s"),
        ("球员数", str(n_players)),
        ("", ""),
        ("列", "含义"),
        ("t_s / frame", "时间戳（秒）/ 帧号"),
        ("pN_x_m, pN_y_m", "球员脚点在球场坐标系（米），原点=近端左角，x 沿球网方向 0–6.1，y 沿边线方向 0–13.4"),
        ("pN_speed_mps / _kmh", "球员移动速度（脚点轨迹求导）"),
        ("pN_racket_hand", "持拍手（来自分析结果）"),
        ("pN_wrist_*", "持拍手腕的三维坐标（米）与速度：即可用的“挥拍速度”代理量"),
        ("pN_seen", "该帧是否真的检测到这名球员；0 表示姿态由相邻帧插值/平滑补出"),
        ("shuttle_img_x/y", "羽毛球在画面里的像素坐标（未识别到为空）"),
        ("shuttle_x_m/y_m/z_m", "羽毛球在球场坐标系的三维坐标（米），z 为高度"),
        ("shuttle_speed_kmh", "羽毛球速度（三维轨迹求导）"),
        ("shuttle_source", "seen=画面中直接看到；fitted=3D 拟合；none=该帧没有球"),
        ("hit_*", "该帧若是击球：谁打、什么球、出球速度"),
        ("", ""),
        ("注", "手腕速度由姿态关键点求导，个别姿态误检帧会出现尖峰；统计时建议用 hits.csv 的窗口最大值。"),
        ("注", "姿态的完整三维坐标见 poses3d.csv（每帧 × 球员 × 17 个关节）。"),
    ]
    for r in notes:
        info.append(r)
    info.column_dimensions["A"].width = 22
    info.column_dimensions["B"].width = 96
    info["A1"].font = Font(bold=True, size=14)

    for name, path, widths in (
        ("逐帧", out / "frames.csv", 12),
        ("击球", out / "hits.csv", 14),
    ):
        rows = list(csv.reader(path.open(encoding="utf-8-sig")))
        ws = wb.create_sheet(name)
        for row in rows:
            ws.append([_cell(v) for v in row])
        for c in range(1, len(rows[0]) + 1):
            ws.column_dimensions[get_column_letter(c)].width = widths
        for c in range(1, len(rows[0]) + 1):
            ws.cell(row=1, column=c).font = Font(bold=True, color="FFFFFF")
            ws.cell(row=1, column=c).fill = PatternFill("solid", fgColor="2F5597")
        ws.freeze_panes = "C2"
    wb.save(out / "frames.xlsx")


def _cell(v: str):
    if v == "":
        return None
    try:
        f = float(v)
    except ValueError:
        return v
    return int(f) if f.is_integer() and abs(f) < 1e9 and "." not in v else f


if __name__ == "__main__":
    raise SystemExit(main())
