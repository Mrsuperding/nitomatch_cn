"""HTTP 接口（FastAPI）中与运动无关的部分。运行：

    uvicorn nitomatch.core.api:app --port 8000

这里有：应用本身（跨域、服务模式的令牌）、健康检查、手机访问用的网络地址、能分析的运动、任务的管理
（上传、列表、删除、取消、缩略图、帧、视频）、HUD 用的图片资源，以及构建好的界面文件。

与某项运动有关的分析接口（球场标定、预览、开始分析、修正、统计、导出、三维回放……）在各运动的子包里
（`nitomatch/sports/<运动>/api.py`）。文件末尾的 `mount_sports()` 把通用的任务路由和每个运动自己的路由挂到
`/api/<运动>/` 下；不带运动前缀的 `/api/...` 是默认运动（`nitomatch.sports.DEFAULT`）的同一套路由，为已有的
界面与脚本保留。每个任务记着自己属于哪项运动（`sport`）；迁移前建立的任务按默认运动算。
"""

from __future__ import annotations

import hashlib
import io
import socket
from functools import partial
from pathlib import Path

from fastapi import APIRouter, FastAPI, File, HTTPException, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from PIL import Image

from nitomatch.sports import DEFAULT, SPORTS, package

from . import service
from .config import DATA_DIR, ROOT_DIR, settings
from .http import jpeg, job_or_404, lent_video
from .jobs import JobStore
from .version import VERSION
from .video import read_frame

app = FastAPI(title="NitoMatch", version=VERSION)
app.add_middleware(
    CORSMiddleware,
    # 默认只放开本机 Vite 开发服务器；用 start.ps1 在 8000 端口同时提供界面时是同源请求，
    # 不需要跨域。局域网或反向代理后面要放开时用 NITOMATCH_CORS_ORIGINS 显式列出。
    allow_origins=list(settings.cors_origins),
    allow_methods=["*"],
    allow_headers=["*"],
)
store = JobStore()
app.state.store = store  # 各运动的路由经 nitomatch.core.http.store_of 取到它

# Run as the service of another server (service.py): every API route asks for its token,
# except the health check (Docker's, which says nothing of the videos).
app.state.service_token = service.token()


@app.middleware("http")
async def service_only(request: Request, call_next):
    path = request.url.path
    if (
        path.startswith("/api/")
        and path != "/api/health"
        and not service.allowed(request.headers.get("authorization"), request.app.state.service_token)
    ):
        return JSONResponse({"detail": "service token required"}, status_code=401)
    return await call_next(request)


VIDEO_EXT = {".mp4", ".mov", ".m4v", ".mkv", ".avi", ".webm"}


class RemoteVideo(BaseModel):
    url: str = Field(min_length=10, max_length=4096)
    filename: str = Field(default="video.mp4", min_length=1, max_length=200)


def job_router(sport: str) -> APIRouter:
    """The job routes that do not depend on a sport, bound to one: the list and the uploads are those
    of `sport`. One is mounted under /api/<sport>/ for each sport, and one under /api/ for the default
    sport (see mount_sports). The routes inside are relative to that prefix."""
    router = APIRouter()

    @router.get("/jobs")
    def list_jobs() -> list[dict]:
        """The jobs of the sport these routes are mounted for."""
        return [job for job in store.list() if job["sport"] == sport]

    @router.post("/jobs")
    def create_job(file: UploadFile = File(...)) -> dict:
        name = Path(file.filename or "video.mp4").name
        if Path(name).suffix.lower() not in VIDEO_EXT:
            raise HTTPException(400, "unsupported file type")
        # 先按浏览器报的大小快速拒绝，免得为了一个 4 GB 的文件先传完再失败；
        # 真正的防线在 jobs.new_job 里（边写边计数，超限立即中止并删掉半个文件）
        limit = settings.max_upload_bytes
        if limit and file.size and file.size > limit:
            raise HTTPException(413, f"upload too large: limit {settings.max_upload_mb} MB (NITOMATCH_MAX_UPLOAD_MB)")
        try:
            return store.create(name, file.file, max_bytes=limit, sport=sport)
        except ValueError as exc:
            raise HTTPException(400, str(exc))

    @router.post("/jobs/remote")
    def create_remote_job(req: RemoteVideo, request: Request) -> dict:
        """A job on a video that stays on the server that lends it: read through the link, never
        copied."""
        lent_video(request, req.url)
        name = Path(req.filename).name
        if Path(name).suffix.lower() not in VIDEO_EXT:
            raise HTTPException(400, "unsupported file type")
        try:
            return store.create_remote(name, req.url, sport=sport)
        except ValueError as exc:
            raise HTTPException(400, str(exc))

    @router.put("/jobs/{job_id}/remote")
    def renew_remote_video(job_id: str, req: RemoteVideo, request: Request) -> dict:
        """A new link to the same video, the previous one having expired."""
        lent_video(request, req.url)
        if not job_or_404(store, job_id).get("video_url"):
            raise HTTPException(409, "the video of this job is not lent")
        store.update(job_id, video_url=req.url)
        return {"ok": True}

    @router.get("/jobs/{job_id}")
    def get_job(job_id: str) -> dict:
        return job_or_404(store, job_id)

    @router.delete("/jobs/{job_id}")
    def delete_job(job_id: str) -> dict:
        """Delete a job and its files. The job being analysed is cancelled first: `pending` is
        true then, and it leaves the list within seconds, once the analysis has stopped. 409 for
        an analysis that the command line is running (`--library`): it is stopped there."""
        job_or_404(store, job_id)
        try:
            deleted = store.delete(job_id)
        except KeyError:
            raise HTTPException(404, "job not found")
        except RuntimeError as exc:  # analysed by another program (the command line)
            raise HTTPException(409, str(exc))
        return {"ok": True, "pending": not deleted}

    @router.get("/jobs/{job_id}/thumbnail")
    def thumbnail(job_id: str):
        job_or_404(store, job_id)
        return FileResponse(store.dir(job_id) / "thumb.jpg", media_type="image/jpeg")

    @router.get("/jobs/{job_id}/frame")
    def frame(job_id: str, t: float = 0.0):
        job_or_404(store, job_id)
        return jpeg(read_frame(store.video_path(job_id), t))

    @router.post("/jobs/{job_id}/cancel")
    def cancel(job_id: str) -> dict:
        """Stop the analysis of a job and answer the job as it is now. A job that waits leaves
        the queue at once (`cancelled`). The one being analysed stays `processing` with
        `cancelling` set for the few seconds the analysis takes to stop, then becomes `cancelled`,
        or `done` again when it had a result before this run (that result is kept). Nothing
        happens to a job that is not being analysed; 409 for an analysis that the command line
        is running (`--library`), which only that program can stop."""
        job_or_404(store, job_id)
        try:
            return store.cancel(job_id)
        except KeyError:
            raise HTTPException(404, "job not found")
        except RuntimeError as exc:  # analysed by another program (the command line)
            raise HTTPException(409, str(exc))

    @router.get("/jobs/{job_id}/video")
    def output_video(job_id: str, download: bool = False):
        job = job_or_404(store, job_id)
        path = store.dir(job_id) / "output.mp4"
        if not path.exists():
            raise HTTPException(404, "no output yet")
        name = f"{Path(job['filename']).stem}-hud.mp4" if download else None
        return FileResponse(path, media_type="video/mp4", filename=name)

    @router.get("/jobs/{job_id}/source")
    def source_video(job_id: str):
        job = job_or_404(store, job_id)
        if job.get("video_url"):  # a lent video: its server shows it
            raise HTTPException(409, "the video of this job is not here")
        return FileResponse(store.video_path(job_id))

    return router


def _lan_addresses() -> list[str]:
    """IPv4 addresses this computer can be reached at from the same network."""
    found: list[str] = []
    # The physical adapters first. Hyper-V/WSL, Docker and VPN adapters are not reachable from
    # the iPhone: showing their 172.x address would only make the settings page confusing.
    virtual = (
        "vethernet",
        "hyper-v",
        "wsl",
        "loopback",
        "docker",
        "vmware",
        "virtualbox",
        "vmnet",
        "tailscale",
        "zerotier",
        "virbr",
        "bridge",
        "utun",
        "awdl",
        "tun",
        "tap",
    )
    try:
        import psutil  # installed with the computer vision stack; optional for this helper

        stats = psutil.net_if_stats()
        for name, addrs in psutil.net_if_addrs().items():
            if not stats.get(name) or not stats[name].isup or any(k in name.lower() for k in virtual):
                continue
            for addr in addrs:
                if addr.family == socket.AF_INET:
                    found.append(addr.address)
    except Exception:
        try:
            found += [str(info[4][0]) for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET)]
        except OSError:
            pass
    primary = None
    try:
        # the address of the adapter that would route to the internet; on a phone hotspot it is
        # the address the iPhone has to open
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
            probe.connect(("8.8.8.8", 80))
            primary = str(probe.getsockname()[0])
    except OSError:
        pass
    clean = [
        a for a in dict.fromkeys(found + ([primary] if primary else [])) if a and not a.startswith(("127.", "169.254."))
    ]
    if primary in clean:
        clean.remove(primary)
        clean.insert(0, primary)
    return clean


@app.get("/api/network")
def network(request: Request) -> dict:
    """What the settings page shows to open this app on an iPhone on the same network."""
    port = request.url.port or 8000
    addresses = _lan_addresses()
    return {
        "port": port,
        "addresses": addresses,
        "urls": [f"{request.url.scheme}://{address}:{port}" for address in addresses],
    }


ASSETS_DIR = DATA_DIR / "assets"


@app.post("/api/assets/logo")
def upload_logo(file: UploadFile = File(...)) -> dict:
    """Club logo for the HUD: stored once as PNG (transparency kept), referenced by its id."""
    raw = file.file.read(8 * 1024 * 1024 + 1)
    if len(raw) > 8 * 1024 * 1024:
        raise HTTPException(413, "logo too large (8 MB max)")
    try:
        im = Image.open(io.BytesIO(raw))
        if im.width * im.height > 40_000_000:
            raise ValueError("image too large")
        im = im.convert("RGBA")
    except Exception:
        raise HTTPException(400, "unsupported image (PNG, JPEG or WebP)")
    im.thumbnail((1024, 1024))
    out = io.BytesIO()
    im.save(out, "PNG")
    data = out.getvalue()
    asset_id = hashlib.sha1(data).hexdigest()[:16]
    ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    (ASSETS_DIR / f"{asset_id}.png").write_bytes(data)
    return {"id": asset_id, "width": im.width, "height": im.height}


@app.get("/api/assets/{asset_id}.png")
def get_asset(asset_id: str):
    if not asset_id or len(asset_id) > 32 or any(c not in "0123456789abcdef" for c in asset_id):
        raise HTTPException(404, "not found")
    path = ASSETS_DIR / f"{asset_id}.png"
    if not path.exists():
        raise HTTPException(404, "not found")
    return FileResponse(path, media_type="image/png", headers={"Cache-Control": "max-age=86400"})


# ------------------------------------------------- built frontend (optional)
DIST = ROOT_DIR / "frontend" / "dist"


def _unique(route, sport: str) -> str:
    """同一批通用的任务路由每个运动挂一次，接口文档里的 id 要能区分开。"""
    return f"{sport}-{route.name}"


def mount_sports(app: FastAPI) -> None:
    """把通用的任务路由和各运动自己的路由挂到 /api/<运动>/ 下；再把默认运动的那一套挂到不带前缀的 /api 下，
    给已有的界面、脚本和书签用（两处是同一批处理函数）。要在界面文件的页面（/ 下）之前调用。"""
    for sport in SPORTS:
        app.include_router(
            job_router(sport), prefix=f"/api/{sport}", generate_unique_id_function=partial(_unique, sport=sport)
        )
        app.include_router(package(sport).router(), prefix=f"/api/{sport}")
    app.include_router(job_router(DEFAULT), prefix="/api")
    # 兼容用的那一份不进接口文档：文档里只写带运动前缀的分析接口
    app.include_router(package(DEFAULT).router(), prefix="/api", include_in_schema=False)


@app.get("/api/health")
def health() -> dict:
    from . import device

    chosen = device.current()
    return {
        "ok": True,
        # any graphics card PyTorch can use: NVIDIA, AMD, Intel or Apple (device.py)
        "gpu": chosen.accelerated,
        "device": chosen.name if chosen.accelerated else "cpu",
        "accelerator": chosen.kind,
        "pose_model": settings.pose_model,
        # the models of the default sport (badminton: its shuttle tracker), asked through the registry
        **package(DEFAULT).health(),
    }


@app.get("/api/sports")
def sports() -> list[dict]:
    """The sports this version analyses. Each one's own routes are under /api/<id>/; those of the default
    sport are also under /api/."""
    return [{"id": sport, "name": package(sport).NAME} for sport in SPORTS]


mount_sports(app)

if DIST.exists():
    app.mount("/assets", StaticFiles(directory=DIST / "assets"), name="assets")

    @app.get("/{path:path}", include_in_schema=False)
    def spa(path: str):
        target = (DIST / path).resolve()
        if path and target.is_file() and DIST.resolve() in target.parents:
            return FileResponse(target)
        return FileResponse(DIST / "index.html")
