"""H5 — what is this machine good for, measured rather than guessed.

Backs both ``scripts/composite_benchmark.py`` and the app's "check my machine"
panel, so the CLI and the UI can never drift apart.

Two things here are worth stating plainly, because both cost real debugging time
and neither is guessable from a spec sheet:

* **ffmpeg lists encoders it cannot run.** On the development laptop
  ``-encoders`` advertises ``h264_nvenc`` for an RTX 3050, yet every render dies
  with "Driver does not support the required nvenc API". ``probe_encoders``
  therefore trial-renders 20 frames with each candidate instead of trusting the
  list.
* **More workers is not faster past a point.** libx264 already saturates the
  cores from a single process, so extra workers only add ~1GB of memory each;
  on a 16GB laptop 6 workers pushed the commit charge to 93% and the batch
  stalled outright, while 4 finished faster.
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any, Callable

from engine.composite_settings import ALLOWED_VIDEO_ENCODERS

# Roughly what one concurrent 1080x1920 render was measured holding. Used to cap
# the worker count by memory, which is the real ceiling, rather than by cores.
RAM_PER_WORKER_GB = 1.2
# Length of the synthetic voice-over each benchmark render is driven by. Short
# enough to keep a UI-triggered run bearable, long enough that per-process
# startup does not dominate the measurement.
BENCH_SECONDS = 10.0
MAX_WORKERS_CEILING = 8


def _powershell(script: str, timeout: float = 30.0) -> list[str]:
    if sys.platform != "win32":
        return []
    try:
        out = subprocess.run(
            ["powershell", "-NoProfile", "-NonInteractive", "-Command", script],
            capture_output=True, text=True, timeout=timeout,
            encoding="utf-8", errors="replace",
        ).stdout
    except (OSError, subprocess.SubprocessError):
        return []
    return [ln.strip() for ln in out.splitlines() if ln.strip()]


def cpu_info() -> dict[str, Any]:
    logical: int | None = os.cpu_count()
    physical: int | None = None
    name = ""
    lines = _powershell(
        "$c=Get-CimInstance Win32_Processor;"
        "Write-Output $c.Name;"
        "Write-Output $c.NumberOfCores;"
        "Write-Output $c.NumberOfLogicalProcessors"
    )
    if len(lines) >= 3:
        name = lines[0]
        try:
            physical, logical = int(lines[1]), int(lines[2])
        except ValueError:
            pass
    return {"name": name, "physical_cores": physical, "logical_cores": logical}


def memory_info() -> dict[str, float]:
    lines = _powershell(
        "$o=Get-CimInstance Win32_OperatingSystem;"
        "Write-Output $o.TotalVisibleMemorySize;"
        "Write-Output $o.FreePhysicalMemory"
    )
    if len(lines) >= 2:
        try:
            return {"total_gb": int(lines[0]) / 1024 / 1024,
                    "free_gb": int(lines[1]) / 1024 / 1024}
        except ValueError:
            pass
    try:  # POSIX
        total = os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES") / 1024**3
        free = os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_AVPHYS_PAGES") / 1024**3
        return {"total_gb": total, "free_gb": free}
    except (ValueError, OSError, AttributeError):
        return {"total_gb": 0.0, "free_gb": 0.0}


def gpu_names() -> list[str]:
    return _powershell(
        "Get-CimInstance Win32_VideoController | Select-Object -ExpandProperty Name"
    )


def disk_free_gb(path: str | Path) -> float:
    try:
        return shutil.disk_usage(Path(path)).free / 1024**3
    except OSError:
        return 0.0


def probe_encoders(ffmpeg: str, *, timeout: float = 120.0) -> dict[str, str]:
    """Trial-render with each candidate encoder: ``"ok"`` or the failure reason.

    A listing check would be wrong — see the module docstring.
    """
    results: dict[str, str] = {}
    with tempfile.TemporaryDirectory(prefix="enc_probe_") as d:
        for enc in sorted(ALLOWED_VIDEO_ENCODERS):
            out = Path(d) / f"{enc}.mp4"
            try:
                proc = subprocess.run(
                    [ffmpeg, "-y", "-v", "error", "-nostdin",
                     "-f", "lavfi", "-i", "testsrc=s=1080x1920:r=30:d=1",
                     "-c:v", enc, "-frames:v", "20", str(out)],
                    capture_output=True, text=True, encoding="utf-8",
                    errors="replace", timeout=timeout, stdin=subprocess.DEVNULL,
                )
            except (OSError, subprocess.SubprocessError) as e:
                results[enc] = f"{type(e).__name__}: {e}"[:140]
                continue
            if proc.returncode == 0 and out.is_file() and out.stat().st_size > 0:
                results[enc] = "ok"
            else:
                results[enc] = (" ".join((proc.stderr or "").split())[:140] or "failed")
    return results


def worker_candidates(logical: int | None, free_gb: float) -> list[int]:
    """Worker counts worth timing, bounded by cores *and* by memory."""
    by_cpu = max(1, min(MAX_WORKERS_CEILING, logical or 4))
    by_ram = max(1, int(free_gb / RAM_PER_WORKER_GB)) if free_gb > 0 else by_cpu
    ceiling = max(1, min(MAX_WORKERS_CEILING, by_cpu, by_ram + 2))
    return sorted({1, 2, 3, 4, 6, 8} & set(range(1, ceiling + 1))) or [1]


def scan(ffmpeg: str | None = None, *, out_dir: str | Path | None = None) -> dict[str, Any]:
    """Fast, render-free machine summary (a second or two).

    Encoder probing is *not* included: it costs several seconds and belongs to
    the benchmark, which the UI runs separately and explicitly.
    """
    cpu, mem = cpu_info(), memory_info()
    info: dict[str, Any] = {
        "cpu": cpu,
        "memory": mem,
        "gpus": gpu_names(),
        "ram_per_worker_gb": RAM_PER_WORKER_GB,
        "suggested_workers": max(
            1, min(MAX_WORKERS_CEILING,
                   int(mem["free_gb"] / RAM_PER_WORKER_GB) or 1,
                   cpu["logical_cores"] or 4)
        ),
        "worker_candidates": worker_candidates(cpu["logical_cores"], mem["free_gb"]),
    }
    if out_dir:
        info["disk_free_gb"] = disk_free_gb(out_dir)
    return info


def estimate(*, realtime_factor: float, video_count: int, seconds_each: float) -> dict[str, Any]:
    """Turn a measured realtime factor into an ETA for a concrete batch.

    ``realtime_factor`` is seconds of finished video produced per wall second —
    length-independent, unlike "videos per hour", which is meaningless unless
    everyone's voice-overs happen to be the benchmark length.
    """
    if realtime_factor <= 0:
        return {"seconds_each": 0.0, "total_seconds": 0.0, "total_minutes": 0.0}
    per_video = seconds_each / realtime_factor
    total = per_video * max(0, video_count)
    return {
        "seconds_each": round(per_video, 2),
        "total_seconds": round(total, 1),
        "total_minutes": round(total / 60.0, 1),
        "videos_per_hour": round(3600.0 / per_video, 1) if per_video > 0 else 0.0,
    }


def build_benchmark_fixtures(
    ffmpeg: str, work: Path, assets: Path | None = None
) -> dict[str, Any]:
    """Assets for the benchmark; real ones are strongly preferred.

    Decoding a 1440x2560 HEVC presenter is a large share of the per-render cost,
    so synthetic clips understate it. The voice-over is always synthetic so every
    trial renders exactly the same number of seconds and the runs stay comparable.
    """
    def _ff(args: list[str]) -> None:
        proc = subprocess.run(
            [ffmpeg, "-y", "-v", "error", "-nostdin", *args],
            capture_output=True, text=True, encoding="utf-8", errors="replace",
            stdin=subprocess.DEVNULL,
        )
        if proc.returncode != 0:
            raise RuntimeError(f"benchmark fixture build failed: {proc.stderr[-400:]}")

    vo_dir = work / "voice"
    vo_dir.mkdir(parents=True, exist_ok=True)
    voice = vo_dir / "bench.m4a"
    _ff(["-f", "lavfi", "-i", f"sine=f=440:d={BENCH_SECONDS}", "-c:a", "aac", str(voice)])

    if assets is not None:
        bg_dir, ai_dir = assets / "Background", assets / "AI"
        backgrounds = sorted(bg_dir.glob("*.mp4")) if bg_dir.is_dir() else []
        overlays = sorted(p for p in ai_dir.glob("*.*")) if ai_dir.is_dir() else []
        if backgrounds and overlays:
            return {"background": backgrounds[0],
                    "overlays": overlays[: MAX_WORKERS_CEILING * 2],
                    "voices": [voice], "source": "real"}

    bg = work / "bg.mp4"
    _ff(["-f", "lavfi", "-i", "testsrc=s=1080x1920:r=30:d=6",
         "-c:v", "libx264", "-pix_fmt", "yuv420p", str(bg)])
    ai_dir = work / "ai"
    ai_dir.mkdir(parents=True, exist_ok=True)
    overlays: list[Path] = []
    for i in range(MAX_WORKERS_CEILING * 2):
        p = ai_dir / f"ai_{i:02d}.mp4"
        _ff(["-f", "lavfi", "-i", "color=c=black:s=720x1280:r=30:d=4",
             "-vf", f"drawbox=x={40 + i}:y=200:w=300:h=700:color=red@1.0:t=fill",
             "-c:v", "libx264", "-pix_fmt", "yuv420p", str(p)])
        overlays.append(p)
    return {"background": bg, "overlays": overlays, "voices": [voice],
            "source": "synthetic"}


def benchmark(
    *,
    ffmpeg: str,
    fixtures: dict[str, Any],
    workers: list[int],
    encoders: list[str],
    work_dir: Path,
    on_trial: Callable[[dict[str, Any]], None] | None = None,
    cancel: Callable[[], bool] | None = None,
) -> list[dict[str, Any]]:
    """Time ``workers x encoders`` real batches. Returns one row per trial.

    Imported lazily to keep this module importable without the batch stack.
    """
    from engine.composite_batch import plan_batch, run_batch

    results: list[dict[str, Any]] = []
    for enc in encoders:
        for w in workers:
            if cancel is not None and cancel():
                return results
            out_dir = work_dir / "out"
            shutil.rmtree(out_dir, ignore_errors=True)
            out_dir.mkdir(parents=True, exist_ok=True)
            overlays = list(fixtures["overlays"])[: w * 2] or fixtures["overlays"]
            plan = plan_batch(
                background=fixtures["background"],
                overlays=overlays,
                voices=fixtures["voices"],
                out_dir=out_dir,
                overwrite=True,
                settings={
                    "output_width": 1080, "output_height": 1920,
                    "overlay_anchor": "bottom-left", "overlay_scale": 0.45,
                    "video_encoder": enc, "preset": "medium",
                },
            )
            started = time.perf_counter()
            res = run_batch(plan, max_workers=w, retries=0, timeout_per_video=600)
            elapsed = time.perf_counter() - started
            ok = len(res["rendered"])
            row = {
                "encoder": enc,
                "workers": w,
                "videos": len(plan.jobs),
                "ok": ok,
                "failed": len(res["failed"]),
                "elapsed_sec": round(elapsed, 2),
                "sec_per_video": round(elapsed / ok, 3) if ok else None,
                "realtime_factor": round(BENCH_SECONDS / (elapsed / ok), 2) if ok else 0.0,
                "error": (res["failed"][0]["error"][:200] if res["failed"] else ""),
            }
            results.append(row)
            if on_trial is not None:
                on_trial(row)
            if ok == 0:
                break  # this encoder is broken under load; don't time the rest
    return results


def pick_best(results: list[dict[str, Any]]) -> dict[str, Any] | None:
    usable = [r for r in results if r.get("ok") and r.get("sec_per_video")]
    if not usable:
        return None
    return min(usable, key=lambda r: r["sec_per_video"])
