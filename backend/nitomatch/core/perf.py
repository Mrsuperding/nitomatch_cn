"""一次分析里时间花在哪里：各阶段的耗时、处理帧数与帧率，以及显卡与处理器占用的采样。

流水线的每个阶段用 `with perf.stage("detect", frames=n):` 括起来（可以嵌套：渲染里的解码、绘制、
编码各是一个阶段）。帧率 = 帧数 ÷ 耗时；**实时处理倍速** = 视频帧率 ÷ 该阶段的处理帧率：视频是
60 fps 而一个阶段每秒只处理 30 帧，倍速就是 2，处理 1 秒的视频要 2 秒。小于 1 表示比实时快。
它比显卡利用率更能说明一个阶段离实时有多远。

采样线程每秒读一次显卡（NVIDIA 通过 nvidia-smi；别的显卡没有统一的读法，只给出 PyTorch 自己
占用的显存）、本进程及其子进程的处理器占用和内存。读显卡要几十毫秒，放在线程里，不占分析的时间。

`report()` 是写进任务目录 `perf.json` 的内容；`summary()` 是其中放进 `stats.json` 的精简版（没有逐秒的
采样）。
"""

from __future__ import annotations

import shutil
import subprocess
import threading
import time
from collections import defaultdict
from contextlib import contextmanager

SAMPLE_S = 1.0  # 采样间隔
NVIDIA_SMI = "nvidia-smi"


def realtime_factor(video_fps: float, fps: float | None) -> float | None:
    """视频帧率 ÷ 处理帧率（每秒处理 2 帧以内的阶段没有意义：None）。"""
    if not fps or fps < 2:
        return None
    return round(video_fps / fps, 2)


def _nvidia(query: str) -> list[list[str]] | None:
    """nvidia-smi 的一行输出（逗号分隔的数字），没有这个工具或它不回答时为 None。"""
    exe = shutil.which(NVIDIA_SMI)
    if not exe:
        return None
    try:
        out = subprocess.run(
            [exe, f"--query-gpu={query}", "--format=csv,noheader,nounits"],
            capture_output=True,
            text=True,
            timeout=10,
            check=True,
        ).stdout
    except (OSError, subprocess.SubprocessError):
        return None
    rows = [line.strip().split(",") for line in out.splitlines() if line.strip()]
    return rows or None


def gpu_in_use() -> str | None:
    """这台机器上可以被 nvidia-smi 读到的 NVIDIA 显卡的型号（没有则为 None）。"""
    rows = _nvidia("name")
    return rows[0][0].strip() if rows else None


class Perf:
    """一次分析的计时与采样。用法：

    perf = Perf(fps, n_frames)
    perf.start()                 # 采样开始
    with perf.stage("detect", frames=n):
        ...
    perf.stop()
    report = perf.report()       # {"stages": [...], "resources": {...}, "total": {...}}
    """

    def __init__(self, video_fps: float = 0.0, n_frames: int = 0, sample_s: float = SAMPLE_S) -> None:
        self.video_fps = float(video_fps)
        self.n_frames = int(n_frames)
        self.sample_s = sample_s
        self.seconds: dict[str, float] = defaultdict(float)
        self.frames: dict[str, int] = defaultdict(int)
        self.order: list[str] = []  # 阶段第一次出现的顺序
        self._known: set[str] = set()
        self.measured_fps: dict[str, float] = {}  # 阶段 -> 别处量到的帧率（ffmpeg 自己报告的编码速度）
        self.wall_seconds = 0.0  # 从开始到结束的实际时间（并行的阶段会重叠，所以不等于各阶段之和）
        self.t0 = 0.0
        self.samples: list[dict] = []
        self.cuda_peak_mb: float | None = None
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._depth: dict[str, int] = defaultdict(int)
        self._lock = threading.Lock()

    def set_video(self, fps: float, n_frames: int) -> None:
        """The video as it is analysed (after a cut): its frame rate and frame count."""
        self.video_fps, self.n_frames = float(fps), int(n_frames)

    # ------------------------------------------------------------ stages
    @contextmanager
    def stage(self, name: str, frames: int | None = None):
        """一个阶段（可以嵌套：渲染里的解码是 `render` 里的 `render.decode`）。同一名字出现几次就累加。"""
        with self._lock:
            if name not in self._known:
                self._known.add(name)
                self.order.append(name)
            self._depth[name] += 1
            if frames:
                self.frames[name] += int(frames)
        start = time.perf_counter()
        try:
            yield self
        finally:
            with self._lock:
                self._depth[name] -= 1
                # 嵌套的同名阶段只计最外层的时间
                if self._depth[name] == 0:
                    self.seconds[name] += time.perf_counter() - start

    def add(self, name: str, seconds: float, frames: int | None = None, fps: float | None = None) -> None:
        """记一个在别处量过的阶段（渲染里解码线程、绘制进程和编码器各自的时间）。"""
        with self._lock:
            if name not in self._known:
                self._known.add(name)
                self.order.append(name)
            self.seconds[name] += float(seconds)
            if frames:
                self.frames[name] += int(frames)
            if fps:
                self.measured_fps[name] = float(fps)

    def count(self, frames: int, stage: str | None = None) -> None:
        """给一个阶段记下处理了多少帧（阶段名省略时是最近打开的阶段）。"""
        with self._lock:
            name = stage or (self.order[-1] if self.order else None)
            if name:
                self.frames[name] += int(frames)

    # ----------------------------------------------------------- sampling
    def start(self) -> None:
        """开始计时与采样；已经开始了（阶段重新计时）就接着采。"""
        if self._thread is not None:
            return
        self.t0 = time.perf_counter()
        self._stop.clear()
        self._thread = threading.Thread(target=self._run, name="nitomatch-perf", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        if self._thread is None:
            return
        self.wall_seconds = time.perf_counter() - self.t0
        self._stop.set()
        self._thread.join(timeout=SAMPLE_S * 3 + 5)
        self._thread = None
        self.cuda_peak()

    def _run(self) -> None:
        while not self._stop.is_set():
            self.samples.append(self.sample())
            self._stop.wait(self.sample_s)

    def sample(self) -> dict:
        """此刻的占用：显卡的利用率和已用显存（MB），本进程及其子进程合起来的处理器占用（%，一个核是
        100）与内存（MB），系统内存已用的百分比。读不到的一项不出现在结果里。"""
        out: dict = {"t": round(time.perf_counter() - self.t0, 1)}
        rows = _nvidia("utilization.gpu,memory.used,memory.total")
        if rows:
            out["gpu_util"] = int(rows[0][0])
            out["gpu_mem_mb"] = int(rows[0][1])
        try:
            import psutil

            proc = psutil.Process()
            procs = [proc, *proc.children(recursive=True)]
            cpu = sum(p.cpu_percent(interval=None) for p in procs)
            rss = sum(p.memory_info().rss for p in procs)
            out["cpu_pct"] = round(cpu, 1)
            out["ram_mb"] = round(rss / 2**20)
            out["system_ram_pct"] = psutil.virtual_memory().percent
        except Exception:
            pass  # 没有 psutil，或一个子进程刚结束：这一项不记
        return out

    def cuda_peak(self) -> None:
        """PyTorch 在显卡上占用过的峰值显存（MB）：本进程自己分配的部分，任何显卡都有。"""
        try:
            import torch

            if torch.cuda.is_available():
                self.cuda_peak_mb = round(torch.cuda.max_memory_allocated() / 2**20)
        except Exception:
            pass

    # ------------------------------------------------------------ reports
    def stages(self) -> list[dict]:
        out = []
        for name in self.order:
            s = float(self.seconds[name])
            n = int(self.frames.get(name, 0))
            fps = self.measured_fps.get(name) or (round(n / s, 1) if s > 0 and n else None)
            out.append(
                {
                    "name": name,
                    "seconds": round(s, 2),
                    "frames": n,
                    "fps": fps,
                    "realtime_factor": realtime_factor(self.video_fps, fps),
                }
            )
        return out

    def report(self) -> dict:
        stages = self.stages()
        # 并行的阶段（机位扫描在羽毛球跟踪时进行）会重叠：各阶段之和可能大于实际用掉的时间
        stage_s = sum(st["seconds"] for st in stages if "." not in st["name"])
        wall_s = self.wall_seconds or stage_s
        total_fps = round(self.n_frames / wall_s, 2) if wall_s > 0 and self.n_frames else None
        return {
            "version": 1,
            "video_fps": self.video_fps,
            "frames": self.n_frames,
            "duration_s": round(self.n_frames / self.video_fps, 2) if self.video_fps else None,
            "stages": stages,
            "total": {
                "seconds": round(wall_s, 2),
                "stage_seconds": round(stage_s, 2),
                "fps": total_fps,
                "realtime_factor": realtime_factor(self.video_fps, total_fps),
            },
            "resources": self.resources(),
        }

    def resources(self) -> dict:
        """逐秒采样的汇总：平均值与峰值。没有采样到的一项为 None。"""

        def stats(key, fn):
            vals = [s[key] for s in self.samples if key in s]
            return fn(vals) if vals else None

        def mean_max(vals):
            return {"avg": round(sum(vals) / len(vals), 1), "max": round(max(vals), 1)}

        return {
            "samples": len(self.samples),
            "gpu_util_pct": stats("gpu_util", mean_max),
            "gpu_mem_mb": stats("gpu_mem_mb", lambda v: {"max": max(v)}),
            "cuda_allocated_peak_mb": self.cuda_peak_mb,
            "cpu_pct": stats("cpu_pct", mean_max),
            "ram_mb": stats("ram_mb", lambda v: {"max": max(v)}),
            "system_ram_pct": stats("system_ram_pct", mean_max),
            "timeline": self.samples,
        }

    def summary(self) -> dict:
        """放进 stats.json 的部分：阶段、整体与资源汇总，不带逐秒采样。"""
        rep = self.report()
        rep["resources"] = {k: v for k, v in rep["resources"].items() if k != "timeline"}
        return rep

    def lines(self) -> list[str]:
        """控制台里的一张表：每个阶段一行，耗时、占比、帧率与实时处理倍速。"""
        rep = self.report()
        total = rep["total"]["stage_seconds"] or 1.0
        out = [f"{'阶段':<20}{'耗时':>9}{'占比':>7}{'帧数':>8}{'帧/秒':>8}{'实时倍速':>9}"]
        for st in rep["stages"]:
            share = f"{100 * st['seconds'] / total:>6.0f}%" if "." not in st["name"] else ""
            fps = "" if st["fps"] is None else f"{st['fps']:>8}"
            rt = "" if st["realtime_factor"] is None else f"{st['realtime_factor']:>9}"
            out.append(f"{st['name']:<20}{st['seconds']:>8.1f}s{share:>7}{st['frames'] or '':>8}{fps}{rt}")
        t = rep["total"]
        fps = "" if t["fps"] is None else f"{t['fps']:>8}"
        rt = "" if t["realtime_factor"] is None else f"{t['realtime_factor']:>9}"
        out.append(f"{'合计（实际用时）':<16}{t['seconds']:>8.1f}s{100:>6.0f}%{rep['frames']:>8}{fps}{rt}")
        res = rep["resources"]
        parts = []
        if res["gpu_util_pct"]:
            parts.append(f"显卡利用率 平均 {res['gpu_util_pct']['avg']:.0f}% / 峰值 {res['gpu_util_pct']['max']:.0f}%")
        if res["gpu_mem_mb"]:
            parts.append(f"显存峰值 {res['gpu_mem_mb']['max']} MB")
        if res["cpu_pct"]:
            parts.append(f"处理器 平均 {res['cpu_pct']['avg']:.0f}% / 峰值 {res['cpu_pct']['max']:.0f}%")
        if res["ram_mb"]:
            parts.append(f"内存峰值 {res['ram_mb']['max']} MB")
        if parts:
            out.append("；".join(parts))
        return out
