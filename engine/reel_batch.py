"""I4 — batch driver for the multi-scene ad reel generator.

The product is presenter x voice-over: every presenter clip is cut against every
narration track. The screen recordings, the store capture, the outro and any
music are shared by the whole run - they are the app, not the creative variable.

Each output gets its own cut schedule, seeded from its own filename, so a run of
fifty is fifty differently-timed edits rather than fifty copies of one rhythm
with the face swapped. Seeding from the name rather than a counter keeps that
reproducible: re-rendering one video after deleting it gives back the same cut.
"""
from __future__ import annotations

import threading
import time
import zlib
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Sequence

from engine.composite_batch import (
    MAX_COMBINATIONS,
    CompositeBatchError,
    _collect,
    _safe_stem,
    _single,
    resolve_max_workers,
)
from engine.ffmpeg_bins import resolve_ffmpeg_executable, resolve_ffprobe_executable
from engine.project_export import _mp4_has_moov
from engine.reel_compose import ReelComposeError, render_reel
from engine.reel_settings import (
    ALLOWED_BACKGROUND_EXTS,
    ALLOWED_BGM_EXTS,
    ALLOWED_BROLL_EXTS,
    ALLOWED_OUTRO_EXTS,
    ALLOWED_PRESENTER_EXTS,
    ALLOWED_VOICE_EXTS,
    ReelSettingsError,
    normalize_reel_settings,
)
from engine.reel_timeline import detect_pauses, measure_loudness

RUN_LOG_NAME = "_reel_run.log"


class ReelBatchError(RuntimeError):
    pass


@dataclass
class ReelJob:
    index: int
    presenter: Path | None
    voice: Path | None
    out_path: Path
    seed: int
    background: Path | None = None
    presenter_plain: Path | None = None

    def label(self) -> str:
        p = self.presenter.stem if self.presenter else "no-presenter"
        v = self.voice.stem if self.voice else "no-voice"
        return f"{p} x {v}"


@dataclass
class ReelPlan:
    jobs: list[ReelJob]
    broll: list[Path]
    store: Path | None
    outro: Path | None
    bgm: Path | None
    settings: dict[str, Any]
    out_dir: Path
    backgrounds: list[Path] = field(default_factory=list)
    skipped: list[dict[str, str]] = field(default_factory=list)
    incomplete: list[str] = field(default_factory=list)


def _seed_for(name: str) -> int:
    """Stable per-output seed. crc32 so it does not move between runs.

    Python's hash() is salted per process, which would silently re-cut every
    video on every restart - the opposite of what a resumable batch needs.
    """
    return zlib.crc32(name.encode("utf-8")) & 0x7FFFFFFF


def plan_reel_batch(
    *,
    presenters: str | Path | Sequence[str | Path] | None,
    voices: str | Path | Sequence[str | Path] | None,
    out_dir: str | Path,
    broll: str | Path | Sequence[str | Path] | None = None,
    store: str | Path | None = None,
    outro: str | Path | None = None,
    bgm: str | Path | None = None,
    backgrounds: str | Path | Sequence[str | Path] | None = None,
    presenter_originals: str | Path | Sequence[str | Path] | None = None,
    settings: dict[str, Any] | None = None,
    overwrite: bool = False,
) -> ReelPlan:
    """Work out what to render without touching ffmpeg."""
    try:
        cfg = normalize_reel_settings(settings or {})
    except ReelSettingsError as e:
        raise ReelBatchError(str(e)) from e

    try:
        pres_list = (
            _collect(presenters, allowed_exts=ALLOWED_PRESENTER_EXTS, label="presenter")
            if presenters not in (None, "") else []
        )
        voice_list = (
            _collect(voices, allowed_exts=ALLOWED_VOICE_EXTS, label="voice-over")
            if voices not in (None, "") else []
        )
        broll_list = (
            _collect(broll, allowed_exts=ALLOWED_BROLL_EXTS, label="screen recording")
            if broll not in (None, "") else []
        )
        # A pool, not a third axis: crossing backgrounds in would multiply a
        # 255-video run into 765. Each output picks one from its own seed, which
        # varies the batch without changing its size.
        background_list = (
            _collect(backgrounds, allowed_exts=ALLOWED_BACKGROUND_EXTS,
                     label="background video")
            if backgrounds not in (None, "") else []
        )
        # The un-keyed originals of the same takes, paired by filename. Anything
        # without a partner simply has none, and that shot plays the keyed clip.
        original_list = (
            _collect(presenter_originals, allowed_exts=ALLOWED_PRESENTER_EXTS,
                     label="original presenter clip")
            if presenter_originals not in (None, "") else []
        )
        store_p = _single(store, allowed_exts=ALLOWED_BROLL_EXTS,
                          label="Store capture", required=False)
        outro_p = _single(outro, allowed_exts=ALLOWED_OUTRO_EXTS,
                          label="Outro", required=False)
        bgm_p = _single(bgm, allowed_exts=ALLOWED_BGM_EXTS,
                        label="Background music", required=False)
    except CompositeBatchError as e:
        raise ReelBatchError(str(e)) from e

    if not pres_list and not broll_list:
        raise ReelBatchError(
            "Give at least a presenter clip or a screen recording - there is "
            "nothing to build a reel from otherwise."
        )

    out_root = Path(out_dir).expanduser()
    presenters_axis: list[Path | None] = list(pres_list) or [None]
    voices_axis: list[Path | None] = list(voice_list) or [None]
    combos = len(presenters_axis) * len(voices_axis)
    if combos > MAX_COMBINATIONS:
        raise ReelBatchError(
            f"{combos} videos planned, over the {MAX_COMBINATIONS} limit. "
            "Narrow the presenter or voice-over list."
        )

    originals_by_stem = {p.stem: p for p in original_list}
    group_by = str(cfg["group_by"])
    jobs: list[ReelJob] = []
    skipped: list[dict[str, str]] = []
    incomplete: list[str] = []
    seen: set[Path] = set()
    index = 0

    # Voice is the outer loop so a run stopped halfway has complete coverage of
    # the first language rather than a thin slice of every one.
    for voice in voices_axis:
        for presenter in presenters_axis:
            folder = out_root
            if group_by == "voice" and voice is not None:
                folder = out_root / _safe_stem(voice.name, max_len=40)
            elif group_by == "presenter" and presenter is not None:
                folder = out_root / _safe_stem(presenter.name, max_len=40)

            parts = []
            if presenter is not None and not (
                group_by == "presenter" and len(presenters_axis) > 1
            ):
                parts.append(_safe_stem(presenter.name, max_len=40))
            if voice is not None and group_by != "voice":
                parts.append(_safe_stem(voice.name, max_len=40))
            stem = "__".join(parts) or f"reel_{index + 1:03d}"

            out_path = folder / f"{stem}.mp4"
            n = 2
            while out_path in seen:
                out_path = folder / f"{stem}_{n}.mp4"
                n += 1
            seen.add(out_path)

            if out_path.exists() and not overwrite:
                # A batch killed mid-encode leaves truncated files; those carry
                # no moov atom and must be redone rather than silently accepted.
                if _mp4_has_moov(out_path):
                    skipped.append({"output": str(out_path), "reason": "already exists"})
                    continue
                incomplete.append(str(out_path))

            seed = _seed_for(out_path.relative_to(out_root).as_posix())
            jobs.append(ReelJob(
                index=index, presenter=presenter, voice=voice, out_path=out_path,
                # The folder is part of the seed, not just the filename: grouping
                # by voice puts "a.mp4" in every language folder, and seeding on
                # the name alone gave all of them the same jitter.
                seed=seed,
                background=(background_list[seed % len(background_list)]
                            if background_list else None),
                presenter_plain=(originals_by_stem.get(presenter.stem)
                                 if presenter is not None else None),
            ))
            index += 1

    return ReelPlan(
        jobs=jobs, broll=broll_list, backgrounds=background_list, store=store_p,
        outro=outro_p, bgm=bgm_p, settings=cfg, out_dir=out_root,
        skipped=skipped, incomplete=incomplete,
    )


def run_reel_batch_plan(
    plan: ReelPlan,
    *,
    max_workers: int | None = None,
    ffmpeg: str | None = None,
    ffprobe: str | None = None,
    on_progress: Callable[[dict[str, Any]], None] | None = None,
    cancel_event: threading.Event | None = None,
    timeout_per_video: float | None = None,
    retries: int = 2,
) -> dict[str, Any]:
    """Render every job. Never raises for a single failed video."""
    if not plan.jobs:
        return {"ok": True, "total": 0, "rendered": [], "failed": [],
                "skipped": plan.skipped, "out_dir": str(plan.out_dir)}

    ff, ff_err = resolve_ffmpeg_executable() if ffmpeg is None else (ffmpeg, None)
    if not ff:
        raise ReelBatchError(ff_err or "ffmpeg not found.")
    fp = ffprobe or resolve_ffprobe_executable()
    if not fp:
        raise ReelBatchError(
            "ffprobe not found: set FFPROBE_BIN or install ffmpeg with ffprobe on PATH."
        )

    plan.out_dir.mkdir(parents=True, exist_ok=True)
    workers = resolve_max_workers(max_workers)
    log_path = plan.out_dir / RUN_LOG_NAME
    log_lock = threading.Lock()

    def _write_log(line: str) -> None:
        stamp = time.strftime("%Y-%m-%d %H:%M:%S")
        with log_lock:
            try:
                with log_path.open("a", encoding="utf-8") as fh:
                    fh.write(f"{stamp}  {line}\n")
            except OSError:
                pass

    # Pause detection is per voice-over, not per video, and a batch re-uses each
    # track across every presenter. Two ffmpeg passes per track instead of per
    # output is the difference between 2 and 100 subprocesses on a 50-clip run.
    pause_cache: dict[Path, list[float]] = {}
    cache_lock = threading.Lock()

    # The outro is shared by the whole run, so its loudness is measured once.
    loudness_cache: dict[str, float | None] = {}

    def _loudness_for(voice: Path | None) -> dict[str, float | None]:
        if not plan.settings.get("outro_match_loudness") or plan.outro is None:
            return {}
        out: dict[str, float | None] = {}
        for key, path in (("voice", voice), ("outro", plan.outro)):
            if path is None:
                continue
            ck = f"{key}:{path}"
            with cache_lock:
                hit = ck in loudness_cache
                if hit:
                    out[key] = loudness_cache[ck]
            if not hit:
                value = measure_loudness(ff, path)
                with cache_lock:
                    loudness_cache[ck] = value
                out[key] = value
        return out

    def _pauses_for(voice: Path | None) -> list[float]:
        if voice is None:
            return []
        with cache_lock:
            if voice in pause_cache:
                return pause_cache[voice]
        found = detect_pauses(
            ff, voice,
            offset_db=float(plan.settings["pause_offset_db"]),
            min_sec=float(plan.settings["pause_min_sec"]),
        )
        with cache_lock:
            pause_cache[voice] = found
        return found

    total = len(plan.jobs)
    done_lock = threading.Lock()
    done = 0

    _write_log(
        f"=== run start: {total} video(s), {workers} worker(s), "
        f"encoder={plan.settings.get('video_encoder')}, "
        f"group_by={plan.settings.get('group_by')} ==="
    )

    def _emit(payload: dict[str, Any]) -> None:
        if on_progress is None:
            return
        try:
            on_progress(payload)
        except Exception:  # noqa: BLE001 - progress must never kill a render
            pass

    def _one(job: ReelJob) -> dict[str, Any]:
        nonlocal done
        if cancel_event is not None and cancel_event.is_set():
            return {"index": job.index, "label": job.label(), "ok": False,
                    "cancelled": True, "error": "cancelled before start"}
        _emit({"event": "start", "index": job.index, "label": job.label(),
               "total": total})

        result: dict[str, Any] | None = None
        last_error = ""
        try:
            pauses = _pauses_for(job.voice)
        except Exception as e:  # noqa: BLE001 - fall back to even spacing
            pauses, last_error = [], f"pause detection failed: {e}"
            _write_log(f"warn {job.label()}: {last_error}")
        try:
            loudness = _loudness_for(job.voice)
        except Exception as e:  # noqa: BLE001 - fall back to the raw outro level
            loudness = {}
            _write_log(f"warn {job.label()}: loudness match failed: {e}")

        # Renders wedge intermittently on this workload at a measured ~9%, and a
        # killed one almost always succeeds straight after. Same mitigation as
        # the composite batch: kill on a stalled output file, then retry.
        for attempt in range(1 + retries):
            if cancel_event is not None and cancel_event.is_set():
                last_error = "cancelled"
                break
            try:
                manifest = render_reel(
                    presenter=job.presenter,
                    voice=job.voice,
                    out_path=job.out_path,
                    broll=list(plan.broll),
                    store=plan.store,
                    outro=plan.outro,
                    bgm=plan.bgm,
                    background=job.background,
                    presenter_plain=job.presenter_plain,
                    settings=plan.settings,
                    seed=job.seed,
                    pauses=pauses,
                    loudness=loudness,
                    ffmpeg=ff,
                    ffprobe=fp,
                    timeout=timeout_per_video,
                )
                result = {"index": job.index, "label": job.label(), "ok": True,
                          "attempts": attempt + 1, **manifest}
                break
            except (ReelComposeError, OSError) as e:
                last_error = str(e)
                job.out_path.unlink(missing_ok=True)
                if attempt < retries:
                    _write_log(f"retry {attempt + 1}/{retries} {job.label()}: "
                               f"{last_error.splitlines()[0][:160]}")
                    _emit({"event": "retry", "index": job.index,
                           "label": job.label(), "error": last_error})

        if result is None:
            result = {"index": job.index, "label": job.label(), "ok": False,
                      "attempts": 1 + retries, "output_path": str(job.out_path),
                      "error": last_error}
        with done_lock:
            done += 1
            completed = done
        if result["ok"]:
            _write_log(
                f"ok   [{completed}/{total}] {job.label()}  "
                f"{result.get('duration_sec')}s, {result.get('cuts_on_pause')} cut(s) on a pause"
                + (f"  (attempt {result.get('attempts')})"
                   if int(result.get("attempts") or 1) > 1 else "")
            )
        else:
            _write_log(f"FAIL [{completed}/{total}] {job.label()}\n"
                       f"         {result.get('error')}")
        _emit({"event": "done", "index": job.index, "label": job.label(),
               "ok": result["ok"], "completed": completed, "total": total,
               "error": result.get("error")})
        return result

    results: list[dict[str, Any]] = []
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = [pool.submit(_one, job) for job in plan.jobs]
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


def run_reel_batch(
    *,
    presenters: str | Path | Sequence[str | Path] | None,
    voices: str | Path | Sequence[str | Path] | None,
    out_dir: str | Path,
    broll: str | Path | Sequence[str | Path] | None = None,
    store: str | Path | None = None,
    outro: str | Path | None = None,
    bgm: str | Path | None = None,
    backgrounds: str | Path | Sequence[str | Path] | None = None,
    presenter_originals: str | Path | Sequence[str | Path] | None = None,
    settings: dict[str, Any] | None = None,
    overwrite: bool = False,
    max_workers: int | None = None,
    ffmpeg: str | None = None,
    ffprobe: str | None = None,
    on_progress: Callable[[dict[str, Any]], None] | None = None,
    cancel_event: threading.Event | None = None,
    timeout_per_video: float | None = None,
    retries: int = 2,
) -> dict[str, Any]:
    """plan + run in one call — the entry point callers should use."""
    plan = plan_reel_batch(
        presenters=presenters, voices=voices, out_dir=out_dir, broll=broll,
        store=store, outro=outro, bgm=bgm, backgrounds=backgrounds,
        presenter_originals=presenter_originals, settings=settings,
        overwrite=overwrite,
    )
    return run_reel_batch_plan(
        plan, max_workers=max_workers, ffmpeg=ffmpeg, ffprobe=ffprobe,
        on_progress=on_progress, cancel_event=cancel_event,
        timeout_per_video=timeout_per_video, retries=retries,
    )


__all__ = [
    "ReelBatchError", "ReelJob", "ReelPlan", "RUN_LOG_NAME",
    "plan_reel_batch", "run_reel_batch", "run_reel_batch_plan",
]
