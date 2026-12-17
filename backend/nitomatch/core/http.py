"""接口层里与运动无关的辅助：取任务存储、按 id 取任务、校验借来的视频链接、输出 JPEG。

核心接口（api.py）和各运动自己的路由（sports/<运动>/api.py）都用这些，所以单独放一个模块：api.py 在
文件末尾挂载各运动的路由，运动的路由模块如果反过来 import api.py，就会形成循环导入。
"""

from __future__ import annotations

import cv2
from fastapi import HTTPException, Request, Response

from . import service
from .jobs import JobStore


def store_of(request: Request) -> JobStore:
    """这个应用的任务存储：api.py 创建应用时放在 `app.state.store` 里。作为 FastAPI 依赖使用
    （`store: JobStore = Depends(store_of)`）。"""
    return request.app.state.store


def job_or_404(store: JobStore, job_id: str) -> dict:
    """id 对应的任务；不存在时是 404。"""
    try:
        return store.get(job_id)
    except KeyError:
        raise HTTPException(404, "job not found")


def jpeg(frame, quality: int = 88) -> Response:
    ok, buf = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, quality])
    if not ok:
        raise HTTPException(500, "encoding failed")
    return Response(buf.tobytes(), media_type="image/jpeg", headers={"Cache-Control": "max-age=3600"})


def lent_video(request: Request, url: str) -> None:
    """Videos lent through links: only for the app run as a service (service.py)."""
    if not request.app.state.service_token:
        raise HTTPException(404, "not found")
    if not service.link_ok(url):
        raise HTTPException(400, "not a web link")
