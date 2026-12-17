"""The per-frame tables of a finished analysis (backend/nitomatch/sports/badminton/frames_export.py): the same files the
pipeline writes (tracks.npz, scene.npz, shuttle.npy, stats.json), made up — no video, no model,
nothing recomputed. The Excel workbook is the API's default download, so it is read back."""

import csv
import io
import json
from pathlib import Path

import numpy as np

from nitomatch.sports.badminton import frames_export
from nitomatch.sports.badminton.replay import DEFAULT_REL

FPS, N = 30.0, 90


def a_camera() -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """A fixed camera at the side of the court looking down at it, as scene.npz has it."""
    fwd = np.array([0.0, 0.68, -0.733])
    fwd /= np.linalg.norm(fwd)
    right = np.array([-1.0, 0.0, 0.0])
    up = np.cross(fwd, right)
    R = np.vstack([right, up, fwd])
    c = np.array([0.0, -6.5, 8.0])
    K = np.array([[800.0, 0.0, 960.0], [0.0, 800.0, 540.0], [0.0, 0.0, 1.0]])
    return K, R, -R @ c


def project(K: np.ndarray, R: np.ndarray, t: np.ndarray, X: np.ndarray) -> np.ndarray:
    """(..., 3) court metres -> (..., 2) pixels, as Camera.project does."""
    cam = X @ R.T + t
    uv = cam[..., :2] / cam[..., 2:3]
    return uv * K[[0, 1], [0, 1]] + K[[0, 1], [2, 2]]


def an_analysis(job: Path) -> Path:
    """A finished analysis: two players seen on every frame, one rally with a serve and a smash."""
    K, R, t = a_camera()
    kpts, pos, speed = [], [], []
    for x, y in ((1.0, 2.0), (-1.0, 11.0)):
        body = DEFAULT_REL + np.array([x, y, 0.0])  # a standing player, the same on every frame
        uv = project(K, R, t, body)  # what the detector would have seen
        kpts.append(np.tile(np.hstack([uv, np.full((17, 1), 0.9)])[None], (N, 1, 1)))
        pos.append(np.tile(np.array([x, y], dtype=float), (N, 1)))
        speed.append(np.full(N, 1.5))

    shuttle = np.zeros((N, 3))
    shuttle[:, 0] = np.linspace(-2.0, 2.0, N)
    shuttle[:, 1] = 6.7
    shuttle[:, 2] = 1.5 + 0.5 * np.sin(np.linspace(0.0, 6.0, N))
    src = np.zeros(N, dtype=int)
    src[10:70] = 2  # fitted on the flight, not seen elsewhere
    pixels = project(K, R, t, shuttle)
    pixels[src == 0] = 0.0  # 0 = not seen on that frame

    serve = {
        "frame": 20,
        "pid": 0,
        "shot": "serve",
        "speed_kmh": 0.0,
        "contact": "",
        "direction": "",
        "stroke": "",
        "course": "",
        "height": "",
        "inferred": True,
    }
    smash = {
        **serve,
        "frame": 60,
        "pid": 1,
        "shot": "smash",
        "speed_kmh": 212.4,
        "contact": "forehand",
        "direction": "straight",
        "stroke": "overhead",
        "course": "cross",
        "height": "high",
        "inferred": False,
    }
    stats = {
        "fps": FPS,
        "n_frames": N,
        "mode": "singles",
        "players": [{"pid": 0, "name": "Alex", "side": 0}, {"pid": 1, "name": "Blues", "side": 1}],
        "events": {
            "rallies": [{"index": 0, "start_t": 0.5, "end_t": 2.5, "hits": [serve, smash]}],
            "players": {"1": {"handed": "left"}},
        },
    }
    (job / "stats.json").write_text(json.dumps(stats), encoding="utf-8")
    np.savez(job / "tracks.npz", kpts=np.array(kpts), pos=np.array(pos), speed=np.array(speed))
    np.savez(job / "scene.npz", K=K, R=R, t=t, width=1920, height=1080, shuttle=shuttle, shuttle_src=src)
    np.save(job / "shuttle.npy", pixels)
    return job


def rows_of(job: Path, kind: str) -> tuple[list[str], list[list[str]]]:
    body, _, _ = frames_export.payload(job, kind)
    table = list(csv.reader(io.StringIO(body.decode("utf-8-sig"))))
    return table[0], table[1:]


def test_the_frames_table_has_every_frame_and_the_hits_on_them(tmp_path):
    head, data = rows_of(an_analysis(tmp_path), "frames")
    assert len(data) == N
    assert head[:3] == ["t_s", "frame", "rally"] and "p0_name" in head and "shuttle_source" in head
    by_frame = {int(row[1]): row for row in data}
    assert by_frame[0][2] == "-1" and by_frame[30][2] == "0"  # outside / inside the rally
    assert by_frame[0][head.index("p0_speed_mps")] == "1.5"
    assert by_frame[30][head.index("p0_racket_hand")] == "right"
    assert by_frame[30][head.index("p1_racket_hand")] == "left"  # the left-handed player
    assert (
        by_frame[30][head.index("shuttle_source")] == "fitted" and by_frame[0][head.index("shuttle_source")] == "none"
    )
    assert by_frame[0][head.index("shuttle_img_x")] == ""  # not seen on that frame
    hit = head.index("hit_pid")
    assert by_frame[60][hit] == "1" and by_frame[59][hit] == ""


def test_the_hits_table_has_one_row_per_stroke(tmp_path):
    head, data = rows_of(an_analysis(tmp_path), "hits")
    assert len(data) == 2
    serve, smash = data
    assert serve[head.index("shot")] == "serve" and serve[head.index("inferred")] == "1"
    assert serve[head.index("shuttle_speed_kmh")] == ""  # a speed of 0 is not known, same as match.json
    assert smash[head.index("shot")] == "smash" and float(smash[head.index("shuttle_speed_kmh")]) == 212.4
    assert smash[head.index("contact")] == "forehand" and smash[head.index("rally")] == "0"
    assert float(smash[head.index("racket_wrist_speed_mps")]) == 0.0  # a body that never moves


def test_the_poses_table_is_one_row_per_frame_and_player_and_joint(tmp_path):
    head, data = rows_of(an_analysis(tmp_path), "poses")
    assert head == ["t_s", "frame", "pid", "name", "joint", "x_m", "y_m", "z_m", "observed"]
    assert len(data) == N * 2 * 17
    nose = data[0]
    assert nose[2:5] == ["0", "Alex", "nose"] and nose[8] == "1"
    assert abs(float(nose[5]) - 1.0) < 0.2 and abs(float(nose[6]) - 2.08) < 0.2  # where the player stands
    assert 0.4 < float(nose[7]) < 0.9  # at the height of the standing pose


def test_the_workbook_is_the_default_download_and_opens_in_excel(tmp_path):
    body, media, name = frames_export.payload(an_analysis(tmp_path), "xlsx")
    assert media == "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    assert name.endswith("-frames.xlsx") and body[:2] == b"PK"
    from openpyxl import load_workbook

    book = load_workbook(io.BytesIO(body))
    assert book.sheetnames == ["说明", "逐帧", "击球"]
    frames = book["逐帧"]
    assert frames.max_row == N + 1  # the header and one row per frame
    assert [cell.value for cell in frames[1][:3]] == ["t_s", "frame", "rally"]
    assert book["击球"].max_row == 3  # the header, a serve and a smash


def test_the_tables_are_built_once_per_set_of_files(tmp_path):
    job = an_analysis(tmp_path)
    assert frames_export.series(job) is frames_export.series(job)
