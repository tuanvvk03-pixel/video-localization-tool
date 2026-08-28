"""I5 — CLI entry point for the multi-scene ad reel generator.

    python -m engine.run_reel_stage \
        --presenters ./AI \
        --voices     ./Sound \
        --broll      ./DL/Show \
        --store      ./DL/Store/install.mp4 \
        --outro      ./outro.mp4 \
        --out-dir    ./output

Cuts every presenter clip against every narration track: hook, cut away to the
app, back to the presenter, the store install, then the outro. The narration is
the clock and the cuts land on its pauses.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from engine.reel_batch import ReelBatchError, plan_reel_batch, run_reel_batch_plan
from engine.reel_settings import ReelSettingsError


def _parse_args(argv: list[str] | None) -> argparse.Namespace:
    p = argparse.ArgumentParser(
        prog="run_reel_stage",
        description="Batch-cut multi-scene app ads from a presenter, screen "
                    "recordings and a narration track.",
    )
    p.add_argument("--presenters", default="",
                   help="Presenter clip or a folder of them. Fills the frame as "
                        "shot, unless --backgrounds is given, in which case it "
                        "is keyed onto the background instead.")
    p.add_argument("--voices", default="",
                   help="Narration file or a folder of them. Sets each video's "
                        "length, and its pauses decide where the cuts land.")
    p.add_argument("--out-dir", required=True, help="Where finished .mp4 files land.")
    p.add_argument("--broll", default="",
                   help="Screen recording of the app, or a folder of them. "
                        "Cutaways rotate through the folder in order, so two "
                        "recordings alternate - much better than re-using one.")
    p.add_argument("--store", default="",
                   help="Screen recording of the store install. Always the last "
                        "shot before the outro.")
    p.add_argument("--outro", default="",
                   help="Fixed branded ending, ~5s, with its own audio.")
    p.add_argument("--bgm", default="", help="Music bed under the narration.")
    p.add_argument("--backgrounds", default="",
                   help="Background video, or a folder of them. Given one, the "
                        "presenter is keyed onto it instead of filling the "
                        "frame. A pool, not an axis: each video picks one.")

    p.add_argument("--settings-json", default="",
                   help="Path to a JSON file with layout/timing settings.")
    p.add_argument("--output-size", default="",
                   help="Frame size, e.g. 1080x1920 (default). The screen "
                        "recordings are usually 1440x2560, so 1080 costs nothing.")
    p.add_argument("--output-fps", type=float, default=None)
    p.add_argument("--hook-sec", type=float, default=None,
                   help="Opening presenter beat before the first cutaway.")
    p.add_argument("--min-presenter-sec", type=float, default=None)
    p.add_argument("--max-presenter-sec", type=float, default=None)
    p.add_argument("--min-broll-sec", type=float, default=None)
    p.add_argument("--max-broll-sec", type=float, default=None)
    p.add_argument("--transition", default="",
                   help="xfade transition name, 'auto' (default: one per video, "
                        "varied across the batch), 'varied' (a different one on "
                        "every cut) or 'cut' for hard cuts.")
    p.add_argument("--transition-sec", type=float, default=None)
    p.add_argument("--presenter-originals", default="",
                   help="Folder of the same presenter takes BEFORE the "
                        "background was cut out, matched by filename. Shots the "
                        "background does not cover play these instead.")
    p.add_argument("--background-scope", default="", choices=["", "hook", "all"],
                   help="Which presenter shots sit on the background: 'hook' "
                        "(default, the opening beat only) or 'all'.")
    p.add_argument("--presenter-anchor", default="",
                   help="Where the keyed presenter sits: top-left ... "
                        "bottom-right, or center. Needs --backgrounds.")
    p.add_argument("--presenter-scale", type=float, default=None,
                   help="Keyed presenter width as a fraction of the frame.")
    p.add_argument("--presenter-key", default="",
                   help="auto (default) / none / black / green / #RRGGBB.")
    p.add_argument("--broll-scale", type=float, default=None,
                   help="Screen-recording width as a fraction of the frame; "
                        "below 1.0 it sits over a blurred copy of itself.")
    p.add_argument("--rhythm-ramp", type=float, default=None,
                   help="How much longer the last presenter shot is than the "
                        "first. 0 spaces every shot evenly.")
    p.add_argument("--broll-zoom", type=float, default=None,
                   help="Slow push-in on screen recordings (1.0 disables).")
    p.add_argument("--cut-jitter-sec", type=float, default=None,
                   help="Random slack per cut so a batch is not fifty "
                        "identically-timed edits. 0 makes a run repeatable.")
    p.add_argument("--snap-window-sec", type=float, default=None,
                   help="How far a cut may move to land on a pause. 0 disables "
                        "pause-snapping entirely.")
    p.add_argument("--voice-gain-db", type=float, default=None)
    p.add_argument("--bgm-gain-db", type=float, default=None)
    p.add_argument("--outro-gain-db", type=float, default=None)

    p.add_argument("--group-by", default="", choices=["", "none", "voice", "presenter"])
    p.add_argument("--video-encoder", default="",
                   help="libx264 (default) or a hardware encoder. Run "
                        "scripts/composite_benchmark.py first.")
    p.add_argument("--max-workers", type=int, default=None)
    p.add_argument("--timeout-per-video", type=float, default=0.0,
                   help="Kill a render after N seconds (0 = scale it to the "
                        "work, which is what you want).")
    p.add_argument("--overwrite", action="store_true")
    p.add_argument("--dry-run", action="store_true",
                   help="Print the planned outputs and exit without rendering.")
    p.add_argument("--json", action="store_true")
    return p.parse_args(argv)


def _settings_from_args(ns: argparse.Namespace) -> dict[str, Any]:
    settings: dict[str, Any] = {}
    if ns.settings_json:
        path = Path(ns.settings_json).expanduser()
        if not path.is_file():
            raise ReelBatchError(f"Settings file not found: {path}")
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as e:
            raise ReelBatchError(f"Could not read settings file {path}: {e}") from e
        if not isinstance(raw, dict):
            raise ReelBatchError("Settings file must contain a JSON object.")
        settings.update(raw)

    if ns.output_size:
        raw = str(ns.output_size).lower().replace("*", "x")
        try:
            w, _, h = raw.partition("x")
            settings["output_width"], settings["output_height"] = int(w), int(h)
        except ValueError:
            raise ReelBatchError(
                f"--output-size must look like 1080x1920, got {ns.output_size!r}."
            ) from None

    overrides = {
        "output_fps": ns.output_fps,
        "hook_sec": ns.hook_sec,
        "min_presenter_sec": ns.min_presenter_sec,
        "max_presenter_sec": ns.max_presenter_sec,
        "min_broll_sec": ns.min_broll_sec,
        "max_broll_sec": ns.max_broll_sec,
        "transition": ns.transition or None,
        "transition_sec": ns.transition_sec,
        "broll_zoom": ns.broll_zoom,
        "broll_scale": ns.broll_scale,
        "rhythm_ramp": ns.rhythm_ramp,
        "background_scope": ns.background_scope or None,
        "presenter_anchor": ns.presenter_anchor or None,
        "presenter_scale": ns.presenter_scale,
        "presenter_key": ns.presenter_key or None,
        "cut_jitter_sec": ns.cut_jitter_sec,
        "snap_window_sec": ns.snap_window_sec,
        "voice_gain_db": ns.voice_gain_db,
        "bgm_gain_db": ns.bgm_gain_db,
        "outro_gain_db": ns.outro_gain_db,
        "group_by": ns.group_by or None,
        "video_encoder": ns.video_encoder or None,
    }
    settings.update({k: v for k, v in overrides.items() if v is not None})
    return settings


def main(argv: list[str] | None = None) -> int:
    ns = _parse_args(argv)
    try:
        plan = plan_reel_batch(
            presenters=ns.presenters or None,
            voices=ns.voices or None,
            out_dir=ns.out_dir,
            broll=ns.broll or None,
            store=ns.store or None,
            outro=ns.outro or None,
            bgm=ns.bgm or None,
            backgrounds=ns.backgrounds or None,
            presenter_originals=ns.presenter_originals or None,
            settings=_settings_from_args(ns),
            overwrite=ns.overwrite,
        )
    except (ReelBatchError, ReelSettingsError) as e:
        print(f"[reel] error: {e}", file=sys.stderr)
        return 2

    for entry in plan.skipped:
        print(f"[reel] skip {Path(entry['output']).name}: {entry['reason']}")
    for path in plan.incomplete:
        print(f"[reel] re-render {Path(path).name}: existing file is truncated")

    if not plan.jobs:
        print("[reel] nothing to render.")
        if ns.json:
            print(json.dumps({"ok": True, "total": 0, "rendered": [],
                              "failed": [], "skipped": plan.skipped},
                             ensure_ascii=False))
        return 0

    print(f"[reel] {len(plan.jobs)} video(s) planned -> {plan.out_dir}")
    if ns.dry_run:
        for job in plan.jobs:
            rel = job.out_path.relative_to(plan.out_dir)
            print(f"  {rel}   <- {job.label()}")
        return 0

    def _progress(ev: dict[str, Any]) -> None:
        if ev.get("event") != "done":
            return
        mark = "ok " if ev.get("ok") else "FAIL"
        line = f"[reel] {mark} {ev.get('completed')}/{ev.get('total')}  {ev.get('label')}"
        if not ev.get("ok"):
            line += f"\n           {ev.get('error')}"
        print(line, flush=True)

    try:
        result = run_reel_batch_plan(
            plan,
            max_workers=ns.max_workers,
            on_progress=_progress,
            timeout_per_video=(ns.timeout_per_video or None),
        )
    except ReelBatchError as e:
        print(f"[reel] error: {e}", file=sys.stderr)
        return 2

    for warning in result.get("warnings") or []:
        print(f"[reel] warning: {warning}", file=sys.stderr)

    if ns.json:
        print(json.dumps(result, ensure_ascii=False))
    else:
        print(
            f"[reel] done: {len(result['rendered'])} ok, "
            f"{len(result['failed'])} failed -> {result['out_dir']}"
        )
    return 0 if result["ok"] else 1


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
