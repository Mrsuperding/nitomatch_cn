"""解码一次、多处使用的中间画面：任务目录下的 `frames/`，分析结束就删除。

一段 1080p 60 fps 的视频逐帧原样存盘要 22 GB/分钟，行不通；各步需要的都不是原分辨率的整帧，所以
只存小而必要的那一份：

- `thumbs`：机位扫描比较画面用的 160×90 灰度缩略图，每帧 14 KB（60 fps 的一分钟 52 MB）。原来为此在
  后台线程里把整段视频再解码一遍；现在球员检测那一遍解码时，解码线程顺手生成，扫描直接读这个文件。

缩略图与原来各自解码时得到的像素完全相同（同一个函数、同一种缩放），分析结果不变。
"""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import numpy as np

META = "frames.json"


class FrameCache:
    """`folder/` 里按帧号写入的缩略图（一个内存映射数组，每帧 14 KB），分析结束后 `release()` 删除。"""

    def __init__(self, folder: Path, n_frames: int, thumb_size: tuple[int, int]) -> None:
        """`thumb_size`: (宽, 高)，与 takes.THUMB 一样；数组是 (帧数, 高, 宽)。"""
        self.folder = folder
        self.folder.mkdir(parents=True, exist_ok=True)
        self.n_frames = int(n_frames)
        self.thumb_size = tuple(int(v) for v in thumb_size)
        # a few rows to spare: the frame count in a file's header is an estimate, and a video may
        # decode into a few more frames than it says
        self.thumbs = _open(
            self.folder / "thumbs.bin", (self.n_frames + 64, self.thumb_size[1], self.thumb_size[0]), np.uint8
        )
        self.written = 0  # 缩略图写到了第几帧
        self.complete = False
        self._save()

    thumbs: np.ndarray | None

    @classmethod
    def open(cls, folder: Path) -> "FrameCache | None":
        """打开一个上次（被取消的分析）留下的、完整的缓存；没有或不完整时为 None。"""
        meta = folder / META
        if not meta.exists():
            return None
        try:
            info = json.loads(meta.read_text(encoding="utf-8"))
            if not info.get("complete"):
                return None
            cache = cls.__new__(cls)
            cache.folder = folder
            cache.n_frames = int(info["n_frames"])
            cache.thumb_size = tuple(int(v) for v in info["thumb"])
            cache.thumbs = _open(
                folder / "thumbs.bin", (cache.n_frames + 64, cache.thumb_size[1], cache.thumb_size[0]), np.uint8
            )
            cache.written, cache.complete = cache.n_frames, True
            return cache
        except (OSError, ValueError, KeyError):
            return None

    def put(self, i: int, thumb: np.ndarray) -> None:
        arr = self.thumbs
        if arr is not None and i < len(arr):
            arr[i] = thumb
        self.written = i + 1

    def finish(self) -> None:
        self.complete = True
        self._save()

    def _save(self) -> None:
        (self.folder / META).write_text(
            json.dumps({"n_frames": self.n_frames, "thumb": self.thumb_size, "complete": self.complete}),
            encoding="utf-8",
        )

    def release(self) -> None:
        """删掉这些文件（分析结束、失败或任务被删除时）。文件在 Windows 上映射着时删不掉：
        先关掉映射，连别处留下的一两个视图一起作废（此后不该再读它）。"""
        import gc

        arr, self.thumbs = self.thumbs, None
        if arr is not None:
            mapping = getattr(arr, "_mmap", None)
            del arr
            gc.collect()
            if mapping is not None:
                mapping.close()
        remove(self.folder)


def load(folder: Path) -> FrameCache | None:
    """`FrameCache.open`: the complete cache a cancelled analysis left in `folder`, if any."""
    return FrameCache.open(folder)


def _open(path: Path, shape: tuple[int, ...], dtype) -> np.ndarray:
    """按 `shape` 新建（或打开已有的）二进制文件，并作为内存映射数组返回。"""
    count = int(np.prod(shape))
    if not path.exists() or path.stat().st_size != count * np.dtype(dtype).itemsize:
        with open(path, "wb") as fh:
            fh.truncate(count * np.dtype(dtype).itemsize)
    return np.memmap(path, dtype=dtype, mode="r+", shape=shape)


def remove(folder: Path) -> None:
    """删除任务目录里的帧缓存（没有也无妨）。"""
    shutil.rmtree(folder, ignore_errors=True)
