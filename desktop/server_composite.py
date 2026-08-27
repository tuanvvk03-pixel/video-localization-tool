"""Batch composite generator endpoints (Phase H).

Thin request/response adapters over engine.composite_batch. A batch is not tied
to a job workspace — it is described entirely by the asset paths in the request —
so these handlers keep their own JobManager slot keyed by the output folder,
which is what makes two batches writing to the same folder mutually exclusive.

Endpoints:
    /api/composite/defaults  — settings schema + defaults for the UI
    /api/composite/plan      — dry run: how many videos, under what names
    /api/composite/start     — queue the batch, returns a job id to poll
    /api/composite/progress  — per-video progress for a running batch
    /api/composite/cancel    — stop after the in-flight renders finish
"""
from __future__ import annotations

import threading
import time
from http import HTTPStatus
from pathlib import Path
from typing import Any

from desktop.server_shared import _err, _ok, _require
from engine.composite_batch import (
    CompositeBatchError,
    plan_batch,
    resolve_max_workers,
    run_batch,
)
from engine.ffmpeg_bins import resolve_ffmpeg_executable
from engine.machine_probe import (
    BENCH_SECONDS,
    benchmark,
    build_benchmark_fixtures,
    estimate,
    pick_best,
    probe_encoders,
    scan,
)
from engine.composite_settings import (
    ALLOWED_ANCHORS,
    ALLOWED_ASPECT_RATIOS,
    ALLOWED_BACKGROUND_EXTS,
    ALLOWED_BGM_EXTS,
    ALLOWED_LOGO_EXTS,
    ALLOWED_OVERLAY_EXTS,
    ALLOWED_VOICE_EXTS,
    CompositeSettingsError,
    normalize_composite_settings,
)

# Progress for in-flight batches, keyed by the resolved output directory. The
# renders themselves run on JOB_MANAGER's pool; this only mirrors their state so
# /progress can answer without blocking.
_PROGRESS: dict[str, dict[str, Any]] = {}
_PROGRESS_LOCK = threading.Lock()

# Per-video ceiling. None means "scale it to the work" — render_composite uses
# max(180s, 20x the voice-over) — which is what we want here. A flat 1800s was
# far worse than no ceiling at all: renders do occasionally wedge at 0% CPU, and
# with a 30-minute ceiling two of them pin both workers and the whole batch
# appears frozen. Auto-scaling catches the same stall in about seven minutes for
# a 21s video, and the retry then almost always succeeds.
_TIMEOUT_PER_VIDEO = None


# One machine scan per process. The hardware does not change between batches and
# the WMI calls behind it cost a second or two, which is too slow to repeat every
# time the screen mounts.
_MACHINE_CACHE: dict[str, Any] = {}


def handle_composite_machine(body: dict[str, Any]) -> tuple[int, dict[str, Any]]:
    """Hardware summary + which encoders actually work, for the first-run panel.

    Encoder probing trial-renders 20 frames each (a few seconds) because ffmpeg
    lists encoders it cannot run; the result is cached for the session. Pass
    ``refresh: true`` to re-probe, e.g. after a driver update.
    """
    if body.get("refresh"):
        _MACHINE_CACHE.clear()
    if not _MACHINE_CACHE:
        ffmpeg, err = resolve_ffmpeg_executable()
        if not ffmpeg:
            return _err("ffmpeg_missing", err or "ffmpeg not found.")
        info = scan(ffmpeg, out_dir=body.get("out_dir") or None)
        encoders = probe_encoders(ffmpeg)
        _MACHINE_CACHE.update({
            "machine": info,
            "encoders": encoders,
            "working_encoders": [e for e, v in encoders.items() if v == "ok"],
            "bench_seconds": BENCH_SECONDS,
        })
    out = dict(_MACHINE_CACHE)
    # Disk headroom is the one thing that does change between runs.
    if body.get("out_dir"):
        from engine.machine_probe import disk_free_gb

        out["machine"] = {**out["machine"],
                          "disk_free_gb": disk_free_gb(str(body["out_dir"]))}
    return _ok(out)


def _batch_key(out_dir: Path) -> str:
    return f"composite::{out_dir}"


def _as_list(value: Any) -> Any:
    """Accept a folder path or an explicit list of files from the UI."""
    if isinstance(value, list):
        return [str(v) for v in value if str(v).strip()]
    return str(value or "").strip()


def handle_composite_defaults(_body: dict[str, Any]) -> tuple[int, dict[str, Any]]:
    return _ok({
        "settings": normalize_composite_settings({}),
        "anchors": sorted(ALLOWED_ANCHORS),
        "aspect_ratios": sorted(ALLOWED_ASPECT_RATIOS),
        "accepts": {
            "background": sorted(ALLOWED_BACKGROUND_EXTS),
            "overlay": sorted(ALLOWED_OVERLAY_EXTS),
            "logo": sorted(ALLOWED_LOGO_EXTS),
            "voice": sorted(ALLOWED_VOICE_EXTS),
            "bgm": sorted(ALLOWED_BGM_EXTS),
        },
        "max_workers_default": resolve_max_workers(None),
    })


def _build_plan(body: dict[str, Any]):
    missing = _require(body, "background", "out_dir")
    if missing:
        return None, _err("missing_field", f"Missing required field: {missing}")
    try:
        plan = plan_batch(
            background=str(body["background"]),
            voices=_as_list(body.get("voices")) or None,
            overlays=_as_list(body.get("overlays")) or None,
            logo=str(body.get("logo") or "") or None,
            bgm=str(body.get("bgm") or "") or None,
            out_dir=str(body["out_dir"]),
            settings=body.get("settings") if isinstance(body.get("settings"), dict) else {},
            overwrite=bool(body.get("overwrite")),
        )
    except CompositeSettingsError as e:
        return None, _err("invalid_settings", str(e))
    except CompositeBatchError as e:
        return None, _err("invalid_assets", str(e))
    return plan, None


def handle_composite_plan(body: dict[str, Any]) -> tuple[int, dict[str, Any]]:
    plan, error = _build_plan(body)
    if error:
        return error
    return _ok({
        "total": len(plan.jobs),
        "out_dir": str(plan.out_dir),
        "settings": plan.settings,
        "outputs": [
            {"name": j.out_path.name,
             "folder": (j.out_path.parent.name
                        if j.out_path.parent != plan.out_dir else ""),
             "presenter": j.overlay.name if j.overlay else None,
             "voice": j.voice.name if j.voice else None}
            for j in plan.jobs
        ],
        "skipped": plan.skipped,
    })


def make_start_handler(job_manager: Any, job_busy_error: type[Exception]):
    """Bind the start/cancel handlers to the server's JobManager.

    Passed in rather than imported so this module stays free of a circular
    import back into desktop.server.
    """

    def handle_composite_start(body: dict[str, Any]) -> tuple[int, dict[str, Any]]:
        plan, error = _build_plan(body)
        if error:
            return error
        if not plan.jobs:
            return _ok({
                "job_id": _batch_key(plan.out_dir), "total": 0, "queued": False,
                "skipped": plan.skipped, "message": "Nothing to render.",
            })

        key = _batch_key(plan.out_dir)
        try:
            max_workers = resolve_max_workers(body.get("max_workers"))
        except CompositeBatchError as e:
            return _err("invalid_workers", str(e))

        with _PROGRESS_LOCK:
            _PROGRESS[key] = {
                "total": len(plan.jobs), "completed": 0, "running": [],
                "failed": [], "started_at": time.time(), "result": None,
                "out_dir": str(plan.out_dir),
            }

        def _on_progress(ev: dict[str, Any]) -> None:
            with _PROGRESS_LOCK:
                snap = _PROGRESS.get(key)
                if snap is None:
                    return
                label = str(ev.get("label") or "")
                if ev.get("event") == "start":
                    snap["running"].append(label)
                    return
                if label in snap["running"]:
                    snap["running"].remove(label)
                snap["completed"] = int(ev.get("completed") or snap["completed"])
                if not ev.get("ok"):
                    snap["failed"].append({"label": label, "error": ev.get("error")})

        def _work(cancel_event: threading.Event) -> tuple[int, dict[str, Any]]:
            result = run_batch(
                plan, max_workers=max_workers, on_progress=_on_progress,
                cancel_event=cancel_event, timeout_per_video=_TIMEOUT_PER_VIDEO,
            )
            with _PROGRESS_LOCK:
                snap = _PROGRESS.get(key)
                if snap is not None:
                    snap["result"] = result
                    snap["running"] = []
            return _ok(result)

        try:
            job_manager.submit(key, _work)
        except job_busy_error:
            return _err(
                "batch_busy",
                f"A composite batch is already running for {plan.out_dir}.",
                HTTPStatus.CONFLICT,
            )
        return _ok({
            "job_id": key, "total": len(plan.jobs), "queued": True,
            "workers": max_workers, "out_dir": str(plan.out_dir),
            "skipped": plan.skipped,
        })

    def handle_composite_progress(body: dict[str, Any]) -> tuple[int, dict[str, Any]]:
        missing = _require(body, "out_dir")
        if missing:
            return _err("missing_field", f"Missing required field: {missing}")
        key = _batch_key(Path(str(body["out_dir"])).expanduser())
        with _PROGRESS_LOCK:
            snap = dict(_PROGRESS.get(key) or {})
            snap["running"] = list(snap.get("running") or [])
            snap["failed"] = list(snap.get("failed") or [])
        record = job_manager.get(key)
        return _ok({
            "job_id": key,
            "state": record.state if record else "unknown",
            "cancel_requested": record.cancel_event.is_set() if record else False,
            "error": record.error if record else None,
            **snap,
        })

    def handle_composite_cancel(body: dict[str, Any]) -> tuple[int, dict[str, Any]]:
        missing = _require(body, "out_dir")
        if missing:
            return _err("missing_field", f"Missing required field: {missing}")
        key = _batch_key(Path(str(body["out_dir"])).expanduser())
        if not job_manager.request_cancel(key):
            return _err("job_not_found", f"No composite batch for {key}.",
                        HTTPStatus.NOT_FOUND)
        # Cooperative only: renders already handed to ffmpeg finish, queued ones
        # are dropped. The batch never leaves a half-written file behind.
        return _ok({"job_id": key, "cancel_requested": True})

    # ---- machine benchmark -------------------------------------------------
    # Minutes of real rendering, so it runs on the job pool like a batch does and
    # the UI polls it. Keyed on a constant: one benchmark at a time is plenty.
    BENCH_KEY = "composite-benchmark"
    bench_state: dict[str, Any] = {}
    bench_lock = threading.Lock()

    def handle_composite_benchmark_start(body: dict[str, Any]) -> tuple[int, dict[str, Any]]:
        ffmpeg, err = resolve_ffmpeg_executable()
        if not ffmpeg:
            return _err("ffmpeg_missing", err or "ffmpeg not found.")

        info = scan(ffmpeg)
        encoders_status = probe_encoders(ffmpeg)
        working = [e for e, v in encoders_status.items() if v == "ok"]
        if not working:
            return _err("no_encoder", "No usable video encoder on this machine.")

        # Assets are optional: real media makes the numbers trustworthy, but a
        # first-run user has none yet and synthetic media still ranks the options.
        assets = str(body.get("assets_dir") or "").strip()
        assets_path = Path(assets).expanduser() if assets else None
        if assets_path is not None and not assets_path.is_dir():
            return _err("assets_missing", f"Assets folder not found: {assets_path}")

        workers = body.get("workers")
        candidates = ([int(w) for w in workers] if isinstance(workers, list) and workers
                      else info["worker_candidates"])
        encoders = working if body.get("all_encoders", True) else ["libx264"]

        with bench_lock:
            bench_state.clear()
            bench_state.update({
                "machine": info, "encoders": encoders_status,
                "planned": len(candidates) * len(encoders),
                "trials": [], "best": None, "started_at": time.time(),
                "bench_seconds": BENCH_SECONDS, "assets": "real" if assets_path else "synthetic",
            })

        def _work(cancel_event: threading.Event) -> tuple[int, dict[str, Any]]:
            import shutil as _shutil
            import tempfile as _tempfile

            work_dir = Path(_tempfile.mkdtemp(prefix="composite_bench_"))
            try:
                fixtures = build_benchmark_fixtures(ffmpeg, work_dir, assets_path)
                with bench_lock:
                    bench_state["assets"] = fixtures["source"]

                def _on_trial(row: dict[str, Any]) -> None:
                    with bench_lock:
                        bench_state["trials"].append(row)

                trials = benchmark(
                    ffmpeg=ffmpeg, fixtures=fixtures, workers=candidates,
                    encoders=encoders, work_dir=work_dir, on_trial=_on_trial,
                    cancel=cancel_event.is_set,
                )
                best = pick_best(trials)
                with bench_lock:
                    bench_state["best"] = best
                    bench_state["finished_at"] = time.time()
                return _ok({"trials": trials, "best": best, "machine": info,
                            "encoders": encoders_status})
            finally:
                _shutil.rmtree(work_dir, ignore_errors=True)

        try:
            job_manager.submit(BENCH_KEY, _work)
        except job_busy_error:
            return _err("benchmark_busy", "A benchmark is already running.",
                        HTTPStatus.CONFLICT)
        return _ok({"job_id": BENCH_KEY, "planned": len(candidates) * len(encoders),
                    "machine": info, "encoders": encoders_status,
                    "worker_candidates": candidates})

    def handle_composite_benchmark_progress(body: dict[str, Any]) -> tuple[int, dict[str, Any]]:
        record = job_manager.get(BENCH_KEY)
        with bench_lock:
            snap = {k: (list(v) if isinstance(v, list) else v)
                    for k, v in bench_state.items()}
        best = snap.get("best")
        # Give the caller the ETA for the batch it is actually about to run,
        # rather than a videos-per-hour figure tied to the benchmark's length.
        if best and body.get("video_count"):
            snap["eta"] = estimate(
                realtime_factor=float(best.get("realtime_factor") or 0),
                video_count=int(body["video_count"]),
                seconds_each=float(body.get("seconds_each") or BENCH_SECONDS),
            )
        snap["state"] = record.state if record else "idle"
        snap["error"] = record.error if record else None
        return _ok(snap)

    def handle_composite_benchmark_cancel(_body: dict[str, Any]) -> tuple[int, dict[str, Any]]:
        if not job_manager.request_cancel(BENCH_KEY):
            return _err("job_not_found", "No benchmark running.", HTTPStatus.NOT_FOUND)
        return _ok({"job_id": BENCH_KEY, "cancel_requested": True})

    return (handle_composite_start, handle_composite_progress, handle_composite_cancel,
            handle_composite_benchmark_start, handle_composite_benchmark_progress,
            handle_composite_benchmark_cancel)
