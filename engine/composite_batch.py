"""H3 — batch driver for the composite generator.

One run takes a pool of presenter clips and a pool of voice-overs and renders
the cartesian product: every presenter × every voice-over, each against the
same shared background / logo / BGM. Ten presenters and six language tracks
therefore produce sixty creatives from one click.

Work is spread over a thread pool because each unit of work is an ffmpeg
subprocess — the GIL is irrelevant and threads keep cancellation simple. The
default worker count is deliberately conservative: libx264 already saturates
several cores per process, so oversubscribing makes the whole batch slower.
"""
from __future__ import annotations

import os
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Iterable, Sequence

from engine.composite_settings import (
    ALLOWED_BACKGROUND_EXTS,
    ALLOWED_BGM_EXTS,
    ALLOWED_LOGO_EXTS,
    ALLOWED_OVERLAY_EXTS,
    ALLOWED_VOICE_EXTS,
    normalize_composite_settings,
)
from engine.ffmpeg_bins import resolve_ffmpeg_executable, resolve_ffprobe_executable
from engine.project_export import _mp4_has_moov
from engine.video_composite import VideoCompositeError, render_composite

DEFAULT_MAX_WORKERS = 2
MAX_MAX_WORKERS = 8
MAX_COMBINATIONS = 2000
# Run log written into the output folder, so a failure survives closing the app.
RUN_LOG_NAME = "_composite_run.log"


class CompositeBatchError(RuntimeError):
    pass


@dataclass
class CompositeJob:
    """One planned output: background × presenter clip × voice-over."""

    index: int
    background: Path
    overlay: Path | None
    voice: Path | None
    out_path: Path

    def label(self) -> str:
        ov = self.overlay.stem if self.overlay else "no-presenter"
        vo = self.voice.stem if self.voice else "no-voice"
        return f"{self.background.stem[:18]} x {ov} x {vo}"


@dataclass
class BatchPlan:
    jobs: list[CompositeJob]
    backgrounds: list[Path]
    logo: Path | None
    bgm: Path | None
    settings: dict[str, Any]
    out_dir: Path
    skipped: list[dict[str, str]] = field(default_factory=list)
    # Outputs that exist but are truncated — re-rendered rather than skipped.
    incomplete: list[str] = field(default_factory=list)


def _safe_stem(name: str, *, max_len: int = 60) -> str:
    """Filesystem-safe slug that still reads like the source filename.

    Non-ASCII is kept out of output names on purpose: these files get uploaded
    to ad platforms and passed between tools that mishandle it. Downloaded
    backgrounds often carry 60-char opaque names, so callers building a
    three-part name pass a shorter cap for that component.
    """
    stem = Path(name).stem.strip()
    stem = re.sub(r"[^A-Za-z0-9._-]+", "-", stem).strip("-._")
    return (stem or "clip")[:max_len]


def _collect(
    source: str | Path | Iterable[str | Path],
    *,
    allowed_exts: set[str],
    label: str,
) -> list[Path]:
    """Resolve a directory (non-recursive) or an explicit list into sorted files."""
    if isinstance(source, (str, Path)):
        p = Path(source).expanduser()
        if p.is_dir():
            found = [
                c for c in sorted(p.iterdir())
                if c.is_file() and c.suffix.lower() in allowed_exts
            ]
            if not found:
                exts = ", ".join(sorted(allowed_exts))
                raise CompositeBatchError(
                    f"No {label} files in {p} (looking for: {exts})."
                )
            return found
        if p.is_file():
            return [p]
        raise CompositeBatchError(f"{label} path not found: {p}")

    out: list[Path] = []
    for raw in source:
        c = Path(raw).expanduser()
        if not c.is_file():
            raise CompositeBatchError(f"{label} file not found: {c}")
        if c.suffix.lower() not in allowed_exts:
            exts = ", ".join(sorted(allowed_exts))
            raise CompositeBatchError(
                f"{label} '{c.name}' has an unsupported extension (allowed: {exts})."
            )
        out.append(c)
    if not out:
        raise CompositeBatchError(f"No {label} files given.")
    return sorted(out)


def _single(
    source: str | Path | None, *, allowed_exts: set[str], label: str, required: bool
) -> Path | None:
    if source in (None, ""):
        if required:
            raise CompositeBatchError(f"{label} is required.")
        return None
    p = Path(source).expanduser()
    if not p.is_file():
        raise CompositeBatchError(f"{label} not found: {p}")
    if p.suffix.lower() not in allowed_exts:
        exts = ", ".join(sorted(allowed_exts))
        raise CompositeBatchError(
            f"{label} '{p.name}' has an unsupported extension (allowed: {exts})."
        )
    return p


def resolve_max_workers(requested: int | None) -> int:
    if requested is not None:
        try:
            n = int(requested)
        except (TypeError, ValueError):
            raise CompositeBatchError("max_workers must be an integer.") from None
        if n < 1:
            raise CompositeBatchError("max_workers must be at least 1.")
        return min(n, MAX_MAX_WORKERS)
    cpu = os.cpu_count() or 2
    return max(1, min(DEFAULT_MAX_WORKERS, cpu // 2 or 1))


def plan_batch(
    *,
    background: str | Path,
    voices: str | Path | Iterable[str | Path] | None,
    out_dir: str | Path,
    overlays: str | Path | Iterable[str | Path] | None = None,
    logo: str | Path | None = None,
    bgm: str | Path | None = None,
    settings: dict[str, Any] | None = None,
    overwrite: bool = False,
) -> BatchPlan:
    """Validate inputs and enumerate the presenter × voice-over product.

    Nothing is rendered here — call this first to show the user exactly how many
    files they are about to produce, and under what names.
    """
    cfg = normalize_composite_settings(settings or {})

    # One background, a list of them, or a folder — all three cross into the
    # product, so a batch can sweep several backgrounds in a single run.
    background_files = _collect(
        background, allowed_exts=ALLOWED_BACKGROUND_EXTS, label="background video"
    )
    logo_path = _single(
        logo, allowed_exts=ALLOWED_LOGO_EXTS, label="Logo", required=False
    )
    bgm_path = _single(
        bgm, allowed_exts=ALLOWED_BGM_EXTS, label="Background music", required=False
    )

    # No voice-over is a valid batch: the background's own audio can carry the
    # video, and its length then sets the duration. One None stands in for the
    # single "no voice" combination so the product below stays one shape.
    voice_files: list[Path | None]
    if voices in (None, "") or (isinstance(voices, (list, tuple)) and not voices):
        voice_files = [None]
    else:
        voice_files = list(
            _collect(voices, allowed_exts=ALLOWED_VOICE_EXTS, label="voice-over")
        )
    overlay_files: list[Path | None]
    if overlays in (None, ""):
        overlay_files = [None]
    else:
        overlay_files = list(
            _collect(overlays, allowed_exts=ALLOWED_OVERLAY_EXTS, label="presenter clip")
        )

    total = len(background_files) * len(overlay_files) * len(voice_files)
    if total > MAX_COMBINATIONS:
        raise CompositeBatchError(
            f"{len(background_files)} backgrounds x {len(overlay_files)} presenter "
            f"clips x {len(voice_files)} voice-overs = {total} videos, above the "
            f"{MAX_COMBINATIONS} limit for one run. Split the batch."
        )

    dest = Path(out_dir).expanduser()
    group_by = str(cfg.get("group_by") or "none")
    jobs: list[CompositeJob] = []
    skipped: list[dict[str, str]] = []
    incomplete: list[str] = []
    # Names only have to be unique inside their own folder, so grouping keys the
    # collision check by directory too.
    seen: set[tuple[str, str]] = set()
    i = 0
    # Background is the outer loop so a partial run still covers every presenter
    # and language for the first background rather than a thin slice of each.
    multi_bg = len(background_files) > 1
    for bg in background_files:
        for ov in overlay_files:
            for vo in voice_files:
                # The component a folder is named after is dropped from the
                # filename: "Arabic/0816-1.mp4" beats "Arabic/0816-1__Arabic.mp4".
                folder = dest
                if group_by == "voice" and vo is not None:
                    folder = dest / _safe_stem(vo.name, max_len=40)
                elif group_by == "background":
                    folder = dest / _safe_stem(bg.name, max_len=40)

                stem_parts = [p for p in (
                    _safe_stem(bg.name, max_len=20)
                    if (multi_bg and group_by != "background") else "",
                    _safe_stem(ov.name, max_len=30) if ov else "",
                    _safe_stem(vo.name, max_len=30)
                    if (vo is not None and group_by != "voice") else "",
                ) if p]
                base = "__".join(stem_parts) or f"composite_{i + 1:03d}"
                name = base
                n = 2
                while (str(folder), name) in seen:  # distinct sources can slug alike
                    name = f"{base}_{n}"
                    n += 1
                seen.add((str(folder), name))
                out_path = folder / f"{name}.mp4"
                if out_path.exists() and not overwrite:
                    # Presence alone is not proof of a finished render: a batch
                    # killed mid-encode leaves empty/truncated .mp4 files behind,
                    # and skipping those would silently bake the damage into the
                    # resumed run. Only a file with a moov atom is really done.
                    if _mp4_has_moov(out_path):
                        skipped.append({
                            "output": str(out_path),
                            "reason": "already rendered (enable overwrite to replace)",
                        })
                        continue
                    incomplete.append(str(out_path))
                jobs.append(CompositeJob(
                    index=i, background=bg, overlay=ov, voice=vo, out_path=out_path
                ))
                i += 1

    return BatchPlan(
        jobs=jobs, backgrounds=background_files, logo=logo_path, bgm=bgm_path,
        settings=cfg, out_dir=dest, skipped=skipped, incomplete=incomplete,
    )


def run_batch(
    plan: BatchPlan,
    *,
    max_workers: int | None = None,
    ffmpeg: str | None = None,
    ffprobe: str | None = None,
    on_progress: Callable[[dict[str, Any]], None] | None = None,
    cancel_event: threading.Event | None = None,
    timeout_per_video: float | None = None,
    retries: int = 2,
) -> dict[str, Any]:
    """Render every job in ``plan``. Never raises for a single failed video.

    ``on_progress`` is called from worker threads — it must be thread-safe.
    """
    total_planned = len(plan.jobs)
    if not plan.jobs:
        return {
            "ok": True, "total": 0, "rendered": [], "failed": [],
            "skipped": plan.skipped, "out_dir": str(plan.out_dir),
        }

    ff, ff_err = resolve_ffmpeg_executable() if ffmpeg is None else (ffmpeg, None)
    if not ff:
        raise CompositeBatchError(ff_err or "ffmpeg not found.")
    fp = ffprobe or resolve_ffprobe_executable()
    if not fp:
        raise CompositeBatchError(
            "ffprobe not found: set FFPROBE_BIN or install ffmpeg with ffprobe on PATH."
        )

    plan.out_dir.mkdir(parents=True, exist_ok=True)
    workers = resolve_max_workers(max_workers)
    # A run log next to the output. The GUI build has no console, so without this
    # a failure that happened three hours ago is simply unrecoverable — the only
    # record lived in the progress endpoint's memory and died with the app.
    log_path = plan.out_dir / RUN_LOG_NAME
    log_lock = threading.Lock()

    def _write_log(line: str) -> None:
        stamp = time.strftime("%Y-%m-%d %H:%M:%S")
        with log_lock:
            try:
                with log_path.open("a", encoding="utf-8") as fh:
                    fh.write(f"{stamp}  {line}\n")
            except OSError:
                pass  # logging must never take the batch down

    _write_log(
        f"=== run start: {total_planned} video(s), {workers} worker(s), "
        f"encoder={plan.settings.get('video_encoder')}, "
        f"group_by={plan.settings.get('group_by')} ==="
    )
    total = total_planned
    done_lock = threading.Lock()
    done = 0

    def _emit(payload: dict[str, Any]) -> None:
        if on_progress is None:
            return
        try:
            on_progress(payload)
        except Exception:  # noqa: BLE001 - progress must never kill a render
            pass

    def _one(job: CompositeJob) -> dict[str, Any]:
        nonlocal done
        if cancel_event is not None and cancel_event.is_set():
            return {"index": job.index, "label": job.label(), "ok": False,
                    "cancelled": True, "error": "cancelled before start"}
        _emit({"event": "start", "index": job.index, "label": job.label(),
               "total": total})
        result: dict[str, Any] | None = None
        last_error = ""
        # Two retries. Renders wedge at a measured ~9% on this workload, and a
        # killed one almost always succeeds immediately after (a render killed at
        # 475s re-ran in 6s). With one retry a 612-video run still lost 6 videos
        # to back-to-back stalls; a third attempt costs seconds and closes that.
        for attempt in range(1 + retries):
            if cancel_event is not None and cancel_event.is_set():
                last_error = "cancelled"
                break
            try:
                manifest = render_composite(
                    background=job.background,
                    voice=job.voice,
                    out_path=job.out_path,
                    overlay=job.overlay,
                    logo=plan.logo,
                    bgm=plan.bgm,
                    settings=plan.settings,
                    ffmpeg=ff,
                    ffprobe=fp,
                    timeout=timeout_per_video,
                )
                result = {"index": job.index, "label": job.label(), "ok": True,
                          "attempts": attempt + 1, **manifest}
                break
            except (VideoCompositeError, OSError) as e:
                last_error = str(e)
                # A partial file from the killed attempt would otherwise be
                # mistaken for a finished render by the next run's skip check.
                job.out_path.unlink(missing_ok=True)
                if attempt < retries:
                    _write_log(f"retry {attempt + 1}/{retries} {job.label()}: "
                               f"{last_error.splitlines()[0][:160]}")
                    _emit({"event": "retry", "index": job.index,
                           "label": job.label(), "error": last_error})
        if result is None:
            result = {"index": job.index, "label": job.label(), "ok": False,
                      "attempts": 1 + retries,
                      "output_path": str(job.out_path), "error": last_error}
        with done_lock:
            done += 1
            completed = done
        if result["ok"]:
            _write_log(f"ok   [{completed}/{total}] {job.label()}"
                       + (f"  (attempt {result.get('attempts')})"
                          if int(result.get("attempts") or 1) > 1 else ""))
        else:
            _write_log(f"FAIL [{completed}/{total}] {job.label()}\n"
                       f"         {result.get('error')}")
        _emit({"event": "done", "index": job.index, "label": job.label(),
               "ok": result["ok"], "completed": completed, "total": total,
               "error": result.get("error")})
        return result

    results: list[dict[str, Any]] = []
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = {pool.submit(_one, job): job for job in plan.jobs}
        for fut in as_completed(futures):
            results.append(fut.result())

    results.sort(key=lambda r: int(r.get("index") or 0))
    rendered = [r for r in results if r.get("ok")]
    failed = [r for r in results if not r.get("ok")]
    _write_log(f"=== run end: {len(rendered)} ok, {len(failed)} failed ===")
    for r in failed:
        _write_log(f"    unrecovered: {r.get('label')}")
    warnings = sorted({w for r in rendered for w in (r.get("warnings") or [])})
    return {
        "ok": not failed,
        "total": total,
        "workers": workers,
        "rendered": rendered,
        "failed": failed,
        "skipped": plan.skipped,
        "warnings": warnings,
        "out_dir": str(plan.out_dir),
    }


def run_composite_batch(
    *,
    background: str | Path,
    voices: str | Path | Sequence[str | Path],
    out_dir: str | Path,
    overlays: str | Path | Sequence[str | Path] | None = None,
    logo: str | Path | None = None,
    bgm: str | Path | None = None,
    settings: dict[str, Any] | None = None,
    overwrite: bool = False,
    max_workers: int | None = None,
    on_progress: Callable[[dict[str, Any]], None] | None = None,
    cancel_event: threading.Event | None = None,
    timeout_per_video: float | None = None,
    retries: int = 2,
) -> dict[str, Any]:
    """plan_batch + run_batch in one call — the entry point callers should use."""
    plan = plan_batch(
        background=background, voices=voices, out_dir=out_dir, overlays=overlays,
        logo=logo, bgm=bgm, settings=settings, overwrite=overwrite,
    )
    return run_batch(
        plan, max_workers=max_workers, on_progress=on_progress,
        cancel_event=cancel_event, timeout_per_video=timeout_per_video,
        retries=retries,
    )
