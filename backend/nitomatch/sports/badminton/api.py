"""羽毛球分析自己的 HTTP 接口（FastAPI 路由）。

球场标定与球员预览、HUD 预览与 HUD 模板、开始分析、修正、重画视频、统计、match.json、逐帧数据、数据包的
导出与导入、三维回放，以及作为服务运行时借来的文件（replay/lent、export/lent）。任务的管理（上传、列表、
删除、取消……）与运动无关，在 nitomatch/core/api.py。

`router` 由 nitomatch.core.api 挂到 /api/badminton 下；不带前缀的 /api/... 是它的兼容副本。处理函数用的
任务存储来自应用的 app.state.store（nitomatch.core.http.store_of）。
"""

from __future__ import annotations

import json
import os
import threading
from pathlib import Path
from typing import Annotated, Literal

import cv2
import numpy as np
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field, ValidationError
from starlette.background import BackgroundTask

from nitomatch.core import service
from nitomatch.core.config import DATA_DIR
from nitomatch.core.http import job_or_404, lent_video, store_of
from nitomatch.core.jobs import JobStore
from nitomatch.core.version import VERSION
from nitomatch.core.video import read_frame

from . import exchange, frames_export, hud_preview, photo_calib, replay
from .court_detect import snap_corners
from .export import match_document
from .pipeline import JobSettings, calibrate_camera, ensure_scene, preview_players
from .scoring import check_sequence, parse_scores

# FastAPI 路由：路径相对 /api/<运动>（见 nitomatch.core.api.mount_sports）
router = APIRouter()


class Corners(BaseModel):
    corners: list[list[float]] = Field(min_length=4, max_length=4)
    t: float = 0.0


class PreviewRequest(Corners):
    mode: Literal["singles", "doubles"] = "doubles"


class CameraRequest(Corners):
    focal: float | None = Field(default=None, gt=100, lt=20000)


Hex = Annotated[str, Field(pattern=r"^#[0-9a-fA-F]{6}$")]


Corner = Literal["TL", "TR", "BL", "BR"]


class HudSettings(BaseModel):
    """Mirror of hud.HudOptions (same names and defaults)."""

    lang: Literal["fr", "en", "zh"] = "zh"
    # style
    theme: Literal["esport", "broadcast", "minimal"] = "esport"
    accent: Hex = "#4fd8ff"
    panel: Hex = "#0e1822"
    text: Hex = "#f5f5f5"
    shuttle_color: Hex = "#dcff5a"
    opacity: float = Field(default=0.8, ge=0.2, le=1.0)
    scale: float = Field(default=1.0, ge=0.6, le=1.6)
    color_by: Literal["player", "team"] = "player"
    player_colors: list[Hex] = Field(default_factory=list, max_length=4)
    team_colors: list[Hex] = Field(default_factory=lambda: ["#4fd8ff", "#ffb547"], min_length=2, max_length=2)
    # layers
    show_labels: bool = True
    show_rings: bool = True
    show_trails: bool = True
    show_skeleton: bool = False
    show_map: bool = True
    show_cards: bool = True
    show_topbar: bool = True
    show_shuttle: bool = False
    show_events: bool = True
    show_3d: bool = False
    # details
    show_rally_time: bool = True
    show_shot_count: bool = True
    show_shuttle_panel: bool = True
    show_score: bool = True
    show_energy: bool = True
    show_card_stats: bool = True
    show_shot_labels: bool = True
    show_shot_speed: bool = True
    show_landing: bool = True
    show_smash_radar: bool = True
    show_banner: bool = True
    show_reason: bool = True
    show_formation: bool = True
    show_rally_path: bool = True
    # layout
    topbar_pos: Literal["left", "center"] = "left"
    map_pos: Literal["auto", "TL", "TR", "BL", "BR"] = "auto"
    cards_pos: Literal["auto", "TL", "TR", "BL", "BR"] = "auto"
    # club
    club_name: str = Field(default="", max_length=40)
    logo: str = Field(default="", pattern=r"^[0-9a-f]{0,32}$")
    logo_pos: Corner = "TR"


Box = Annotated[list[float], Field(min_length=4, max_length=4)]


class HudPreviewRequest(BaseModel):
    hud: HudSettings = Field(default_factory=HudSettings)
    corners: list[list[float]] = Field(min_length=4, max_length=4)
    mode: Literal["singles", "doubles"] = "doubles"
    t: float = 0.0
    team_names: list[str] = Field(default_factory=lambda: ["", ""], max_length=2)
    player_names: list[str] = Field(default_factory=list, max_length=4)
    scene: Literal["rally", "point"] = "rally"
    player_boxes: list[Box] = Field(default_factory=list, max_length=4)  # as in StartRequest


class HudTemplate(BaseModel):
    name: str = Field(min_length=1, max_length=40)
    hud: HudSettings


ShotName = Literal[
    "serve_short",
    "serve_long",
    "smash",
    "half_smash",
    "net_kill",
    "clear",
    "drop",
    "slice",
    "reverse_slice",
    "drive",
    "push",
    "block",
    "lift",
    "net_shot",
    "net_spin",
]  # events.SHOT_NAMES


class HitOverride(BaseModel):
    """What the owner says of a shot: its name, who played it (a field left out stays as found)."""

    shot: ShotName | None = None
    pid: int | None = Field(default=None, ge=0, le=3)


class StartRequest(BaseModel):
    corners: list[list[float]] = Field(min_length=4, max_length=4)
    mode: Literal["singles", "doubles"] = "doubles"
    init_time: float = 0.0
    team_names: list[str] = Field(default_factory=lambda: ["", ""], max_length=2)
    player_names: list[str] = Field(default_factory=list, max_length=4)
    hud: HudSettings = Field(default_factory=HudSettings)
    shuttle: bool = True
    score_start: list[int] = Field(default_factory=lambda: [0, 0], min_length=2, max_length=2)
    rally_overrides: dict[str, Literal[-1, 0, 1]] = Field(default_factory=dict)
    hit_overrides: dict[str, HitOverride] = Field(default_factory=dict)
    focal: float | None = Field(default=None, gt=100, lt=20000)
    trim: list[float] | None = Field(default=None, min_length=2, max_length=2)
    score_final: list[int] | None = Field(default=None, min_length=2, max_length=2)
    score_sequence: str = Field(default="", max_length=4000)
    # racket hand of some players, by pid ("0".."3"), where the analysis got it wrong
    handed: dict[Literal["0", "1", "2", "3"], Literal["left", "right"]] = Field(default_factory=dict)
    # the players pointed at on the frame at init_time (see pipeline.preview_players), a box
    # per player in slot order; empty: found automatically
    player_boxes: list[Box] = Field(default_factory=list, max_length=4)


class CorrectRequest(BaseModel):
    """What the owner corrects once the analysis is done (jobs.CORRECTABLE). A field left out stays as it is;
    a field sent replaces the one of the result, whole."""

    rally_overrides: dict[str, Literal[-1, 0, 1]] | None = None
    hit_overrides: dict[str, HitOverride] | None = None
    team_names: list[str] | None = Field(default=None, max_length=2)
    player_names: list[str] | None = Field(default=None, max_length=4)
    score_start: list[int] | None = Field(default=None, min_length=2, max_length=2)
    score_final: list[int] | None = Field(default=None, min_length=2, max_length=2)
    score_sequence: str | None = Field(default=None, max_length=4000)
    handed: dict[Literal["0", "1", "2", "3"], Literal["left", "right"]] | None = None


@router.post("/jobs/{job_id}/court/snap")
def court_snap(job_id: str, req: Corners, store: JobStore = Depends(store_of)) -> dict:
    job_or_404(store, job_id)
    return snap_corners(read_frame(store.video_path(job_id), req.t), req.corners)


def _photo(body: bytes) -> np.ndarray:
    """The image of a request body (a JPEG/PNG photo or frame), 400 when it is not one."""
    img = cv2.imdecode(np.frombuffer(body, np.uint8), cv2.IMREAD_COLOR)
    if img is None:
        raise HTTPException(400, "not an image: send a JPEG or PNG")
    return img


@router.put("/jobs/{job_id}/court/photo")
async def court_photo(job_id: str, request: Request, store: JobStore = Depends(store_of)) -> dict:
    """Court corners from a photo taken before recording, and the players standing on it.

    The photo (the raw body) is kept for `court/verify`: while the camera stays where it was,
    its corners and its player slots can be reused; when it has moved, the check says so.
    """
    job = job_or_404(store, job_id)
    img = _photo(await request.body())
    mode = (job.get("settings") or {}).get("mode") or "singles"
    res = await run_in_threadpool(photo_calib.detect_corners, img)
    meta = job.get("meta") or {}
    vw = int(meta.get("width") or img.shape[1])
    vh = int(meta.get("height") or img.shape[0])
    fx, fy = vw / img.shape[1], vh / img.shape[0]
    for cand in res["candidates"]:
        cand["video"] = [[round(x * fx, 1), round(y * fy, 1)] for x, y in cand["corners"]]
    if res["candidates"]:
        res["corners_video"] = res["candidates"][0]["video"]
        res["players"] = await run_in_threadpool(
            photo_calib.players_on_court, img, res["candidates"][0]["corners"], mode
        )
    res["photo"] = {
        "width": img.shape[1],
        "height": img.shape[0],
        "video_width": vw,
        "video_height": vh,
        "same_aspect": bool(abs(fx - fy) <= 0.02 * max(fx, fy)),
    }
    path = store.dir(job_id) / "panorama.jpg"
    await run_in_threadpool(cv2.imwrite, str(path), img)
    return res


@router.post("/jobs/{job_id}/court/verify")
async def court_verify(
    job_id: str, request: Request, t: float | None = None, store: JobStore = Depends(store_of)
) -> dict:
    """Is this frame still the view of the calibration photo? The frame is either the raw body
    of the request (a live picture) or, with `t`, the video's frame at that second."""
    job_or_404(store, job_id)
    path = store.dir(job_id) / "panorama.jpg"
    if not path.exists():
        raise HTTPException(404, "no calibration photo for this job")
    photo = await run_in_threadpool(cv2.imread, str(path))
    img = (
        await run_in_threadpool(read_frame, store.video_path(job_id), t)
        if t is not None
        else _photo(await request.body())
    )
    return await run_in_threadpool(photo_calib.compare, photo, img)


@router.post("/jobs/{job_id}/court/camera")
def court_camera(job_id: str, req: CameraRequest, store: JobStore = Depends(store_of)) -> dict:
    """3D camera for these corners: focal length (auto from the net tape, or
    given), camera position and the projected net, to check the calibration."""
    job = job_or_404(store, job_id)
    meta = job.get("meta") or {}
    cam = calibrate_camera(
        store.video_path(job_id), req.corners, int(meta["width"]), int(meta["height"]), req.focal, store.dir(job_id)
    )
    return cam.to_json()


@router.post("/jobs/{job_id}/hud/preview")
def hud_preview_frame(job_id: str, req: HudPreviewRequest, store: JobStore = Depends(store_of)):
    """The real HUD drawn on a frame of the video, with a simulated rally (live preview)."""
    job = job_or_404(store, job_id)
    fps = float((job.get("meta") or {}).get("fps") or 30.0)
    img = hud_preview.render(
        store.video_path(job_id),
        fps,
        req.corners,
        req.mode,
        req.t,
        req.team_names,
        req.player_names,
        req.hud.model_dump(),
        req.scene,
        req.player_boxes,
    )
    ok, buf = cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, 85])
    if not ok:
        raise HTTPException(500, "encoding failed")
    return Response(buf.tobytes(), media_type="image/jpeg", headers={"Cache-Control": "no-store"})


TEMPLATES_FILE = DATA_DIR / "hud_templates.json"


_templates_lock = threading.Lock()


def _read_templates() -> list[dict]:
    if not TEMPLATES_FILE.exists():
        return []
    try:
        return json.loads(TEMPLATES_FILE.read_text(encoding="utf-8"))
    except Exception:
        return []


def _write_templates(items: list[dict]) -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    tmp = TEMPLATES_FILE.with_suffix(".tmp")
    tmp.write_text(json.dumps(items, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(TEMPLATES_FILE)


@router.get("/hud/templates")
def list_templates() -> list[dict]:
    return _read_templates()


@router.post("/hud/templates")
def save_template(req: HudTemplate) -> list[dict]:
    """Save (or replace) a named HUD, e.g. a club's colours and logo."""
    name = req.name.strip()
    if not name:
        raise HTTPException(400, "empty name")
    with _templates_lock:
        items = [t for t in _read_templates() if t.get("name") != name]
        items.append({"name": name, "hud": req.hud.model_dump()})
        items.sort(key=lambda t: t["name"].lower())
        _write_templates(items)
        return items


@router.delete("/hud/templates/{name}")
def delete_template(name: str) -> list[dict]:
    with _templates_lock:
        items = [t for t in _read_templates() if t.get("name") != name]
        _write_templates(items)
        return items


@router.post("/jobs/{job_id}/players/preview")
def players_preview(job_id: str, req: PreviewRequest, store: JobStore = Depends(store_of)) -> dict:
    job_or_404(store, job_id)
    return preview_players(store.video_path(job_id), req.corners, req.mode, req.t)


@router.post("/jobs/{job_id}/start")
def start(job_id: str, req: StartRequest, store: JobStore = Depends(store_of)) -> dict:
    job_or_404(store, job_id)
    try:
        seq = parse_scores(req.score_sequence)
        check_sequence(seq, tuple(req.score_start))
    except ValueError as exc:
        raise HTTPException(400, f"score sequence: {exc}")
    try:
        return store.enqueue(job_id, req.model_dump())
    except RuntimeError as exc:
        raise HTTPException(409, str(exc))


@router.post("/jobs/{job_id}/correct")
def correct(job_id: str, req: CorrectRequest, store: JobStore = Depends(store_of)) -> dict:
    """The results computed again with what the owner corrects: who won a rally, the name or the player of a
    shot, a player's racket hand, the names, the score. Nothing is detected again (the caches hold it) and the HUD video is not drawn:
    seconds, where an analysis takes minutes. The job answered is queued; once done, `video_stale` says whether
    its video still shows the previous results (POST .../render draws it again). 409 for a job without a
    result, or already being analysed."""
    job = job_or_404(store, job_id)
    sent = req.model_dump(exclude_unset=True)
    # what is not nullable stays as it is when null is sent (only the final score can be taken back)
    changes = {k: v for k, v in sent.items() if v is not None or k == "score_final"}
    try:
        merged = StartRequest(**{**(job.get("settings") or {}), **changes}).model_dump()
        check_sequence(parse_scores(merged["score_sequence"]), tuple(merged["score_start"]))
    except ValidationError as exc:
        raise HTTPException(400, str(exc))
    except ValueError as exc:
        raise HTTPException(400, f"score sequence: {exc}")
    try:
        return store.correct(job_id, {k: merged[k] for k in changes})
    except RuntimeError as exc:
        raise HTTPException(409, str(exc))


@router.post("/jobs/{job_id}/render")
def render(job_id: str, store: JobStore = Depends(store_of)) -> dict:
    """The HUD video drawn again from the results as they are now (after corrections). The job answered is
    queued; the previous video stays until the new one is complete. 409 for a job without a result."""
    job_or_404(store, job_id)
    try:
        return store.redraw(job_id)
    except RuntimeError as exc:
        raise HTTPException(409, str(exc))


@router.get("/jobs/{job_id}/stats")
def stats(job_id: str, store: JobStore = Depends(store_of)):
    job_or_404(store, job_id)
    path = store.dir(job_id) / "stats.json"
    if not path.exists():
        raise HTTPException(404, "no stats yet")
    return JSONResponse(json.loads(path.read_text(encoding="utf-8")))


@router.get("/jobs/{job_id}/match.json")
def match_file(job_id: str, download: bool = False, store: JobStore = Depends(store_of)):
    """The analysis in NitoMatch's public format (docs/match-format.md, schema/badminton.match.schema.json):
    for another app, a spreadsheet, a club's website. Built from the statistics when asked."""
    job = job_or_404(store, job_id)
    path = store.dir(job_id) / "stats.json"
    if not path.exists():
        raise HTTPException(404, "no stats yet")
    document = match_document(
        json.loads(path.read_text(encoding="utf-8")), job.get("filename"), job.get("created_at"), VERSION
    )
    headers = {"Content-Disposition": f'attachment; filename="nitomatch-badminton-{job_id}.json"'} if download else None
    return JSONResponse(document, headers=headers)


@router.get("/jobs/{job_id}/export")
def job_frames(
    job_id: str, kind: Literal["xlsx", "frames", "hits", "poses"] = "xlsx", store: JobStore = Depends(store_of)
):
    """The analysis frame by frame (nitomatch/sports/badminton/frames_export.py): time, each player's pose, speed and
    racket-hand speed, and where the shuttle is, as one Excel workbook or as .csv tables. Read from
    the caches the analysis wrote: no video, no graphics card, nothing computed again."""
    job = job_or_404(store, job_id)
    if job["status"] != "done":
        raise HTTPException(409, "the analysis is not finished")
    d = store.dir(job_id)
    for needed in ("stats.json", "tracks.npz", "scene.npz"):
        if not (d / needed).exists():
            raise HTTPException(409, "this analysis has no per-frame data: run it again")
    try:
        body, media, name = frames_export.payload(d, kind)
    except ImportError:  # the workbook needs openpyxl, the tables do not
        raise HTTPException(501, "the Excel file needs openpyxl: pip install openpyxl, or download a .csv")
    return Response(content=body, media_type=media, headers={"Content-Disposition": f'attachment; filename="{name}"'})


@router.get("/jobs/{job_id}/bundle")
def job_bundle(
    job_id: str, kind: Literal["setup", "results", "analysis"] = "setup", store: JobStore = Depends(store_of)
):
    """The analysis as one file for another computer (nitomatch/sports/badminton/exchange.py): its preparation, its results (the
    HUD video with them) or everything it wrote. Never the match video."""
    job_or_404(store, job_id)
    try:
        path = exchange.export_job(store, job_id, kind, VERSION)
    except ValueError as exc:
        raise HTTPException(400, str(exc))
    return FileResponse(
        path,
        filename=f"nitomatch-badminton-{job_id}-{kind}.zip",
        media_type="application/zip",
        background=BackgroundTask(path.unlink, missing_ok=True),
    )


@router.put("/jobs/{job_id}/import")
async def job_import(job_id: str, request: Request, store: JobStore = Depends(store_of)) -> dict:
    """A bundle (the raw body of the request) brought into this analysis, which was opened by dropping the
    same video here: a preparation fills the set-up pages, results show at once. 400 for a file that is
    not one, or was made from another video; 409 while the video is being analysed."""
    job_or_404(store, job_id)
    received = store.dir(job_id) / "import.zip.part"
    try:
        with received.open("wb") as out:
            async for chunk in request.stream():
                await run_in_threadpool(out.write, chunk)
        return await run_in_threadpool(exchange.import_into, store, job_id, received)
    except RuntimeError as exc:
        raise HTTPException(409, str(exc))
    except ValueError as exc:  # not a bundle, another sport, another video
        raise HTTPException(400, str(exc))
    finally:
        received.unlink(missing_ok=True)


_scene_lock = threading.Lock()


@router.get("/jobs/{job_id}/replay")
def replay_scene(job_id: str, t0: float, t1: float, store: JobStore = Depends(store_of)):
    """Everything the analysis knows about [t0, t1] (s), in court metres, for the 3D replay."""
    job = job_or_404(store, job_id)
    d = store.dir(job_id)
    path = d / "stats.json"
    if job["status"] != "done" or not path.exists():
        raise HTTPException(409, "the analysis is not finished")
    stats = json.loads(path.read_text(encoding="utf-8"))
    if not stats.get("events"):
        raise HTTPException(409, "no shuttle analysis for this video: the 3D replay needs it")
    if t1 <= t0:
        raise HTTPException(400, "t1 must be after t0")
    # jobs analysed before the replay existed: built once from the caches
    with _scene_lock:
        ok = ensure_scene(store.video_path(job_id), d, JobSettings.from_dict(job["settings"]))
    if not ok:
        raise HTTPException(409, "run the analysis again to enable the 3D replay")
    return JSONResponse(replay.build(d, stats, t0, t1))


class LentReplay(BaseModel):
    """The 3D replay of an analysis made elsewhere, from its files lent through links."""

    # the lender's name for these files: the same key, the same files (copied once)
    key: str = Field(pattern=r"^[A-Za-z0-9_-]{1,80}$")
    stats: str = Field(min_length=10, max_length=4096)
    scene: str = Field(min_length=10, max_length=4096)
    tracks: str = Field(min_length=10, max_length=4096)
    t0: float
    t1: float


LENT_DIR = DATA_DIR / "lent"


_lent_lock = threading.Lock()


@router.post("/replay/lent")
def lent_replay(req: LentReplay, request: Request):
    """The same as /api/jobs/{id}/replay, for the app run as a service (service.py): the
    analysis was made by a worker, and the server lends what it made (stats.json, scene.npz,
    tracks.npz). They are copied once, then read again for each interval."""
    links = {"stats.json": req.stats, "scene.npz": req.scene, "tracks.npz": req.tracks}
    for url in links.values():
        lent_video(request, url)
    if req.t1 <= req.t0:
        raise HTTPException(400, "t1 must be after t0")
    d = LENT_DIR / req.key
    with _lent_lock:
        service.prune_lent(LENT_DIR)
        try:
            service.fetch_lent(links, d)
        except (OSError, ValueError) as exc:
            raise HTTPException(409, f"the analysis's files could not be read: {exc}")
    stats = json.loads((d / "stats.json").read_text(encoding="utf-8"))
    if not stats.get("events"):
        raise HTTPException(409, "no shuttle analysis for this video: the 3D replay needs it")
    return JSONResponse(replay.build(d, stats, req.t0, req.t1))


class LentVideo(BaseModel):
    """The match video an analysis made elsewhere was made from, as the server that lends it knows it."""

    name: str = Field("", max_length=255)
    width: int | None = None
    height: int | None = None
    duration_s: float | None = None
    fps: float | None = None


class LentExport(BaseModel):
    """What leaves the app from an analysis made elsewhere: its match.json, or a bundle for another computer
    (`setup`: its settings; `results`: the settings, the statistics and the 3D scene, without the HUD video,
    which the server that lends the files has already)."""

    key: str = Field(pattern=r"^[A-Za-z0-9_-]{1,80}$")
    kind: Literal["match", "setup", "results"]
    stats: str | None = Field(None, min_length=10, max_length=4096)
    scene: str | None = Field(None, min_length=10, max_length=4096)
    tracks: str | None = Field(None, min_length=10, max_length=4096)
    settings: dict = Field(default_factory=dict)
    video: LentVideo = Field(default_factory=LentVideo)
    created_at: float | None = None


@router.post("/export/lent")
def lent_export(req: LentExport, request: Request):
    """The same as /api/jobs/{id}/match.json and /api/jobs/{id}/bundle, for the app run as a service
    (service.py). The lent files are copied once, with those of the 3D replay (the same key)."""
    if not request.app.state.service_token:
        raise HTTPException(404, "not found")
    links = {
        name: url
        for name, url in (("stats.json", req.stats), ("scene.npz", req.scene), ("tracks.npz", req.tracks))
        if url and req.kind != "setup"
    }
    for url in links.values():
        lent_video(request, url)
    if req.kind != "setup" and "stats.json" not in links:
        raise HTTPException(400, "the statistics are needed")
    if req.kind != "match" and not req.settings:
        raise HTTPException(400, "the settings of the analysis are needed")
    d = LENT_DIR / req.key
    with _lent_lock:
        service.prune_lent(LENT_DIR)
        try:
            service.fetch_lent(links, d)
        except (OSError, ValueError) as exc:
            raise HTTPException(409, f"the analysis's files could not be read: {exc}")
    name = Path(req.video.name).name or None
    if req.kind == "match":
        stats = json.loads((d / "stats.json").read_text(encoding="utf-8"))
        return JSONResponse(match_document(stats, name, req.created_at, VERSION))
    target = DATA_DIR / "exports" / f"lent-{req.key}-{req.kind}-{os.urandom(4).hex()}.zip"
    try:
        path = exchange.write_bundle(
            d,
            req.settings,
            req.kind,
            req.key,
            {**req.video.model_dump(), "name": name},
            req.created_at,
            VERSION,
            target,
        )
    except ValueError as exc:
        raise HTTPException(400, str(exc))
    return FileResponse(
        path,
        filename=f"nitomatch-badminton-{req.key}-{req.kind}.zip",
        media_type="application/zip",
        background=BackgroundTask(path.unlink, missing_ok=True),
    )
