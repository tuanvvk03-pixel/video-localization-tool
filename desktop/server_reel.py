"""Multi-scene ad reel endpoints (Phase I).

Thin request/response adapters over engine.reel_batch, laid out the same way as
server_composite: a batch is described entirely by the asset paths in the
request, so these handlers keep their own JobManager slot keyed by the output
folder, which is what makes two batches writing to the same folder mutually
exclusive.

Endpoints:
    /api/reel/defaults  — settings schema + defaults for the UI
    /api/reel/plan      — dry run: how many videos, under what names
    /api/reel/preview   — the actual cut schedule for one of them
    /api/reel/start     — queue the batch, returns a job id to poll
    /api/reel/progress  — per-video progress for a running batch
    /api/reel/cancel    — stop after the in-flight renders finish

Encoder benchmarking is deliberately not duplicated here: the machine and
benchmark endpoints under /api/composite/ measure the same encoders on the same
hardware, and the answer does not change with the shape of the creative.
"""
from __future__ import annotations

import threading
import time
from http import HTTPStatus
from pathlib import Path
from typing import Any

from desktop.server_shared import _err, _ok, _require
from engine.composite_batch import resolve_max_workers
from engine.ffmpeg_bins import resolve_ffmpeg_executable, resolve_ffprobe_executable
from engine.reel_compose import ReelComposeError, prepare_reel
from engine.reel_batch import (
    ReelBatchError,
    plan_reel_batch,
    run_reel_batch_plan,
)
from engine.reel_settings import (
    ALLOWED_ANCHORS,
    ALLOWED_BACKGROUND_SCOPES,
    ALLOWED_BACKGROUND_EXTS,
    ALLOWED_BGM_EXTS,
    ALLOWED_BROLL_EXTS,
    ALLOWED_GROUP_BY,
    ALLOWED_OUTRO_EXTS,
    ALLOWED_PRESENTER_EXTS,
    ALLOWED_TRANSITIONS,
    ALLOWED_VIDEO_ENCODERS,
    ALLOWED_VOICE_EXTS,
    AUTO_TRANSITIONS,
    ReelSettingsError,
    normalize_reel_settings,
)

_PROGRESS: dict[str, dict[str, Any]] = {}
_PROGRESS_LOCK = threading.Lock()

# None means "scale the ceiling to the work" — render_reel uses
# max(180s, 20x the finished length). A flat number is worse than none: a wedged
# render then pins a worker for the whole ceiling and the batch looks frozen.
_TIMEOUT_PER_VIDEO = None


def _batch_key(out_dir: Path) -> str:
    return f"reel:{out_dir.resolve()}"


def _as_list(value: Any) -> Any:
    """Accept a folder path or an explicit list of files from the UI."""
    if isinstance(value, list):
        return [str(v) for v in value if str(v).strip()]
    return str(value or "").strip()


def handle_reel_defaults(_body: dict[str, Any]) -> tuple[int, dict[str, Any]]:
    return _ok({
        "settings": normalize_reel_settings({}),
        "transitions": sorted(ALLOWED_TRANSITIONS),
        "auto_transitions": list(AUTO_TRANSITIONS),
        "group_by": sorted(ALLOWED_GROUP_BY),
        "anchors": sorted(ALLOWED_ANCHORS),
        "background_scopes": sorted(ALLOWED_BACKGROUND_SCOPES),
        "encoders": sorted(ALLOWED_VIDEO_ENCODERS),
        "accepts": {
            "presenter": sorted(ALLOWED_PRESENTER_EXTS),
            "broll": sorted(ALLOWED_BROLL_EXTS),
            "store": sorted(ALLOWED_BROLL_EXTS),
            "outro": sorted(ALLOWED_OUTRO_EXTS),
            "background": sorted(ALLOWED_BACKGROUND_EXTS),
            "voice": sorted(ALLOWED_VOICE_EXTS),
            "bgm": sorted(ALLOWED_BGM_EXTS),
        },
        "max_workers_default": resolve_max_workers(None),
    })


def _build_plan(body: dict[str, Any]):
    missing = _require(body, "out_dir")
    if missing:
        return None, _err("missing_field", f"Missing required field: {missing}")
    try:
        plan = plan_reel_batch(
            presenters=_as_list(body.get("presenters")) or None,
            voices=_as_list(body.get("voices")) or None,
            broll=_as_list(body.get("broll")) or None,
            store=str(body.get("store") or "") or None,
            outro=str(body.get("outro") or "") or None,
            bgm=str(body.get("bgm") or "") or None,
            backgrounds=_as_list(body.get("backgrounds")) or None,
            presenter_originals=_as_list(body.get("presenter_originals")) or None,
            out_dir=str(body["out_dir"]),
            settings=body.get("settings") if isinstance(body.get("settings"), dict) else {},
            overwrite=bool(body.get("overwrite")),
        )
    except ReelSettingsError as e:
        return None, _err("invalid_settings", str(e))
    except ReelBatchError as e:
        return None, _err("invalid_assets", str(e))
    return plan, None


def handle_reel_plan(body: dict[str, Any]) -> tuple[int, dict[str, Any]]:
    plan, error = _build_plan(body)
    if error:
        return error
    return _ok({
        "total": len(plan.jobs),
        "out_dir": str(plan.out_dir),
        "settings": plan.settings,
        "has_outro": plan.outro is not None,
        "has_store": plan.store is not None,
        "broll_count": len(plan.broll),
        "background_count": len(plan.backgrounds),
        "original_count": sum(1 for j in plan.jobs if j.presenter_plain),
        "outputs": [
            {"name": j.out_path.name,
             "folder": (j.out_path.parent.name
                        if j.out_path.parent != plan.out_dir else ""),
             "presenter": j.presenter.name if j.presenter else None,
             "voice": j.voice.name if j.voice else None}
            for j in plan.jobs
        ],
        "skipped": plan.skipped,
    })


def handle_reel_preview(body: dict[str, Any]) -> tuple[int, dict[str, Any]]:
    """The cut schedule for one video, before committing to a whole batch.

    Runs the real planner on real assets rather than re-deriving it in the
    browser: a JavaScript copy would drift from the Python one the first time
    either changed, and the schedule is the entire product here.
    """
    plan, error = _build_plan(body)
    if error:
        return error
    if not plan.jobs:
        return _err("nothing_planned", "Nothing to preview.")

    ffmpeg, err = resolve_ffmpeg_executable()
    if not ffmpeg:
        return _err("ffmpeg_missing", err or "ffmpeg not found.")
    ffprobe = resolve_ffprobe_executable()
    if not ffprobe:
        return _err("ffprobe_missing", "ffprobe not found.")

    try:
        index = max(0, min(int(body.get("index") or 0), len(plan.jobs) - 1))
    except (TypeError, ValueError):
        index = 0
    job = plan.jobs[index]

    try:
        prepared = prepare_reel(
            presenter=job.presenter, voice=job.voice, broll=list(plan.broll),
            store=plan.store, outro=plan.outro, bgm=plan.bgm,
            background=job.background,
            settings=plan.settings, seed=job.seed, ffmpeg=ffmpeg, ffprobe=ffprobe,
        )
    except ReelComposeError as e:
        return _err("preview_failed", str(e))

    tl = prepared.timeline
    return _ok({
        "index": index,
        "label": job.label(),
        "output": job.out_path.name,
        "total_sec": round(tl.total_sec, 3),
        "body_sec": round(tl.body_sec, 3),
        "outro_sec": round(tl.outro_sec, 3),
        "cuts_on_pause": tl.pauses_used,
        "notes": tl.notes,
        "warnings": prepared.warnings,
        "segments": [
            {"role": s.role, "source": s.source_key,
             "start": round(s.start, 3), "visible": round(s.visible, 3),
             "source_start": round(s.source_start, 3),
             "transition": s.transition, "snapped": s.snapped}
            for s in tl.segments
        ],
    })


def make_reel_handlers(job_manager: Any, job_busy_error: type[Exception]):
    """Bind start/progress/cancel to the server's JobManager.

    Passed in rather than imported so this module stays free of a circular
    import back into desktop.server.
    """

    def handle_reel_start(body: dict[str, Any]) -> tuple[int, dict[str, Any]]:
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
        except Exception as e:  # noqa: BLE001 - resolve_max_workers raises its own type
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
            result = run_reel_batch_plan(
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
                f"A reel batch is already running for {plan.out_dir}.",
                HTTPStatus.CONFLICT,
            )
        return _ok({
            "job_id": key, "total": len(plan.jobs), "queued": True,
            "workers": max_workers, "out_dir": str(plan.out_dir),
            "skipped": plan.skipped,
        })

    def handle_reel_progress(body: dict[str, Any]) -> tuple[int, dict[str, Any]]:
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

    def handle_reel_cancel(body: dict[str, Any]) -> tuple[int, dict[str, Any]]:
        missing = _require(body, "out_dir")
        if missing:
            return _err("missing_field", f"Missing required field: {missing}")
        key = _batch_key(Path(str(body["out_dir"])).expanduser())
        if not job_manager.request_cancel(key):
            return _err("job_not_found", f"No reel batch for {key}.",
                        HTTPStatus.NOT_FOUND)
        # Cooperative only: renders already handed to ffmpeg finish, queued ones
        # are dropped, so no half-written file is ever left behind.
        return _ok({"job_id": key, "cancel_requested": True})

    return handle_reel_start, handle_reel_progress, handle_reel_cancel
