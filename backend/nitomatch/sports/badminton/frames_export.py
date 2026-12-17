"""The per-frame data of an analysis, for a spreadsheet: on every video frame, each player's pose,
speed and racket-hand speed, and where the shuttle is.

Read from what the analysis already wrote (`tracks.npz`, `scene.npz`, `shuttle.npy`, `stats.json`):
no video, no graphics card, nothing is computed again. `payload()` is what the API serves; the
tables are also written by `export_frames.py` in the repository root.

Kinds: `frames` (one row per frame, wide), `hits` (one row per stroke, with the racket-hand speed
around the contact) and `poses` (one row per frame x player x joint, in court metres).
"""

from __future__ import annotations

import csv
import io
import json
import threading
from pathlib import Path

import numpy as np

from .replay import _smooth, body_3d, load_camera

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
KINDS = ("xlsx", "frames", "hits", "poses")

_cache: dict[tuple, dict] = {}
_lock = threading.Lock()


def _num(v, digits: int = 3):
    return "" if v is None or not np.isfinite(v) else round(float(v), digits)


def _speed(xyz: np.ndarray, fps: float) -> np.ndarray:
    """|d/dt| of a (n, 3) track, in m/s: central difference, NaN where either side is unknown."""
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


def _steady(xyz: np.ndarray, fps: float) -> np.ndarray:
    """The same smoothing as the 3D replay, so one noisy frame does not become a speed spike."""
    out = np.array(xyz, dtype=float)
    if not np.isfinite(out).all(axis=1).any():
        return out
    idx = np.arange(len(out))
    for k in range(3):
        ok = np.isfinite(out[:, k])
        if ok.sum() >= 2:
            out[:, k] = np.interp(idx, idx[ok], out[ok, k])
    win = max(5, int(round(0.13 * fps)) | 1)
    return _smooth(out, win) if len(out) >= win else out


def series(job_dir: Path) -> dict:
    """Every table of one analysis, built once per set of files (the caches are the key)."""
    job_dir = Path(job_dir)
    key = (str(job_dir), (job_dir / "tracks.npz").stat().st_mtime, (job_dir / "stats.json").stat().st_mtime)
    with _lock:
        hit = _cache.get(key)
        if hit is not None:
            return hit

    stats = json.loads((job_dir / "stats.json").read_text(encoding="utf-8"))
    fps = float(stats["fps"])
    n = int(stats["n_frames"])
    tracks = np.load(job_dir / "tracks.npz")
    scene = np.load(job_dir / "scene.npz")
    cam = load_camera(scene)

    shuttle_px = np.load(job_dir / "shuttle.npy") if (job_dir / "shuttle.npy").exists() else np.full((n, 2), np.nan)
    shuttle_px = np.where(np.abs(shuttle_px) < 1e-6, np.nan, shuttle_px)  # 0 = not seen on that frame
    shuttle_court = scene["shuttle"]
    shuttle_src = scene["shuttle_src"]
    shuttle_v = _median3(_speed(_steady(shuttle_court, fps), fps))

    players = stats["players"]
    handed = {int(k): v.get("handed", "right") for k, v in (stats["events"].get("players") or {}).items()}
    poses = []
    for i, p in enumerate(players):
        pid = int(p["pid"])
        joints, seen = body_3d(cam, tracks["kpts"][i], tracks["pos"][i], int(p["side"]), fps)
        wrist = R_WR if handed.get(pid, "right") != "left" else L_WR
        wrist_v = _median3(_median3(_speed(_steady(joints[:, wrist, :], fps), fps)))
        poses.append(
            {
                "pid": pid,
                "name": p["name"],
                "seen": seen,
                "joints": joints,
                "wrist": wrist,
                "wrist_v": wrist_v,
            }
        )

    hits = [{**h, "rally": r["index"]} for r in stats["events"]["rallies"] for h in r["hits"]]
    by_frame = {int(h["frame"]): h for h in hits}
    rally_of = np.full(n, -1)
    for r in stats["events"]["rallies"]:
        rally_of[int(r["start_t"] * fps) : int(r["end_t"] * fps)] = r["index"]

    frames: list[list] = []
    for f in range(n):
        row = [round(f / fps, 3), f, int(rally_of[f])]
        for i, p in enumerate(poses):
            j = p["joints"][f][p["wrist"]]
            row += [
                p["name"],
                _num(tracks["pos"][i, f, 0], 2),
                _num(tracks["pos"][i, f, 1], 2),
                _num(tracks["speed"][i, f], 2),
                _num(tracks["speed"][i, f] * 3.6, 1),
                "left" if p["wrist"] == L_WR else "right",
                _num(j[0]),
                _num(j[1]),
                _num(j[2]),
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
            _num(shuttle_v[f] * 3.6, 1),
            SHUTTLE_SRC.get(int(shuttle_src[f]), ""),
            "",
            "",
            "",
        ]
        h = by_frame.get(f)
        if h:
            row[-3:] = [h["pid"], h["shot"], _num(h.get("speed_kmh") or None, 1)]
        frames.append(row)

    w = max(1, int(round(0.15 * fps)))
    hit_rows = []
    for h in sorted(hits, key=lambda x: int(x["frame"])):
        f = int(h["frame"])
        p = next((q for q in poses if q["pid"] == int(h["pid"])), None)
        wv = float(np.nanmax(p["wrist_v"][max(0, f - w) : f + w + 1])) if p is not None else np.nan
        hit_rows.append(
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

    pose_rows = []
    for f in range(n):
        for p in poses:
            j = p["joints"][f]
            for k, name in enumerate(JOINTS):
                pose_rows.append(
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

    head = ["t_s", "frame", "rally"]
    for p in poses:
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
    data = {
        "frames": (head, frames),
        "hits": (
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
            ],
            hit_rows,
        ),
        "poses": (
            ["t_s", "frame", "pid", "name", "joint", "x_m", "y_m", "z_m", "observed"],
            pose_rows,
        ),
        "meta": {"fps": fps, "n": n, "mode": stats.get("mode", ""), "players": [p["name"] for p in poses]},
    }
    with _lock:
        if len(_cache) > 8:
            _cache.clear()
        _cache[key] = data
    return data


def to_csv(rows: list[list], head: list[str]) -> bytes:
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\r\n")
    w.writerow(head)
    w.writerows(rows)
    return ("\ufeff" + buf.getvalue()).encode("utf-8")  # the BOM makes Excel read it as UTF-8


def to_xlsx(data: dict) -> bytes:
    """One workbook: what the columns mean, one row per frame, one row per stroke."""
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill
    from openpyxl.utils import get_column_letter

    meta = data["meta"]
    wb = Workbook()
    info = wb.active
    info.title = "说明"
    info.append(["逐帧数据", ""])
    info["A1"].font = Font(bold=True, size=14)
    for k, v in (
        ("帧率", f"{meta['fps']:.3f} fps"),
        ("帧数", str(meta["n"])),
        ("比赛模式", meta["mode"]),
        ("球员", " / ".join(meta["players"])),
    ):
        info.append([k, v])
    info.append(["", ""])
    for k, v in (
        ("t_s / frame", "时间戳（秒）/ 帧号"),
        ("pN_x_m, pN_y_m", "球员脚点在球场坐标系（米）：x 沿球网 0–6.1，y 沿边线 0–13.4"),
        ("pN_speed_*", "球员移动速度（脚点轨迹求导）"),
        ("pN_racket_hand", "持拍手"),
        ("pN_wrist_*", "持拍手腕的三维坐标（米）与速度：可用的挥拍速度"),
        ("pN_seen", "1 = 该帧真的检测到这名球员；0 = 姿态由相邻帧插值补出"),
        ("shuttle_img_x/y", "羽毛球在画面中的像素坐标"),
        ("shuttle_x_m/y_m/z_m", "羽毛球在球场坐标系的三维坐标（z 为高度）"),
        ("shuttle_speed_kmh", "羽毛球速度（三维轨迹求导）"),
        ("shuttle_source", "seen = 画面中看到；fitted = 三维拟合；none = 该帧没有球"),
        ("hit_*", "该帧若是击球：谁打、什么球、出球速度"),
    ):
        info.append([k, v])
    info.column_dimensions["A"].width = 22
    info.column_dimensions["B"].width = 92

    for name, key, width in (("逐帧", "frames", 12), ("击球", "hits", 14)):
        head, rows = data[key]
        ws = wb.create_sheet(name)
        ws.append(head)
        for r in rows:
            ws.append([None if v == "" else v for v in r])
        for c in range(1, len(head) + 1):
            cell = ws.cell(row=1, column=c)
            cell.font = Font(bold=True, color="FFFFFF")
            cell.fill = PatternFill("solid", fgColor="2F5597")
            ws.column_dimensions[get_column_letter(c)].width = width
        ws.freeze_panes = "C2"
    out = io.BytesIO()
    wb.save(out)
    return out.getvalue()


def payload(job_dir: Path, kind: str) -> tuple[bytes, str, str]:
    """(body, media type, file name) for one download."""
    data = series(Path(job_dir))
    tag = Path(job_dir).name[:12]
    if kind == "xlsx":
        return (
            to_xlsx(data),
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            f"nitomatch-badminton-{tag}-frames.xlsx",
        )
    head, rows = data[kind]
    return to_csv(rows, head), "text/csv; charset=utf-8", f"nitomatch-badminton-{tag}-{kind}.csv"
