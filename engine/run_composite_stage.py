"""H4 — CLI entry point for the batch composite generator.

    python -m engine.run_composite_stage \
        --background nen.mp4 \
        --overlays  ./ai_clips \
        --voices    ./sound \
        --logo      logo.png \
        --bgm       nhac.mp3 \
        --out-dir   ./output

Renders every presenter clip x every voice-over. The voice-over sets the
duration; shorter background/presenter clips loop to cover it.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from engine.composite_batch import (
    CompositeBatchError,
    plan_batch,
    run_batch,
)
from engine.composite_settings import CompositeSettingsError


def _parse_args(argv: list[str] | None) -> argparse.Namespace:
    p = argparse.ArgumentParser(
        prog="run_composite_stage",
        description="Batch-compose ad creatives from background + presenter + voice-over.",
    )
    p.add_argument("--background", required=True,
                   help="Background video, or a folder of them (muted, looped to the "
                        "voice-over length). Several backgrounds cross into the product.")
    p.add_argument("--voices", default="",
                   help="Voice-over file or a folder of them; sets each output's "
                        "duration. Omit it to keep the background's own audio - "
                        "the background's length then sets the duration.")
    p.add_argument("--out-dir", required=True, help="Where finished .mp4 files land.")
    p.add_argument("--overlays", default="",
                   help="Alpha presenter clip (.webm/.mov) or a folder of them.")
    p.add_argument("--logo", default="", help="Logo image (.png/.webp).")
    p.add_argument("--bgm", default="", help="Background music track.")

    p.add_argument("--settings-json", default="",
                   help="Path to a JSON file with layout/audio settings.")
    p.add_argument("--aspect-ratio", default="", choices=["", "source", "16:9", "9:16", "1:1"])
    p.add_argument("--output-size", default="",
                   help="Pin the frame, e.g. 1080x1920. Without it the size is "
                        "derived from each background — a low-res background then "
                        "yields a low-res output.")
    p.add_argument("--overlay-margin", type=float, default=None,
                   help="Presenter margin from the edges, as a fraction of the frame.")
    p.add_argument("--overlay-anchor", default="",
                   help="Presenter position: top-left ... bottom-right, or center.")
    p.add_argument("--overlay-scale", type=float, default=None,
                   help="Presenter width as a fraction of the frame (0.05-1.0).")
    p.add_argument("--logo-anchor", default="")
    p.add_argument("--logo-scale", type=float, default=None)
    p.add_argument("--voice-gain-db", type=float, default=None)
    p.add_argument("--bgm-gain-db", type=float, default=None)
    p.add_argument("--background-gain-db", type=float, default=None,
                   help="Level for the background video's own audio, in dB. "
                        "-60 (default) leaves it out; 0 keeps it as recorded.")
    p.add_argument("--key-choke", type=int, default=None,
                   help="Erosion passes pulling the key's alpha edge inward "
                        "(0-4). Removes the dark rim a tight key leaves.")
    p.add_argument("--key-feather", type=float, default=None,
                   help="Blur sigma softening the key's alpha edge (0-4).")
    p.add_argument("--tail-padding-sec", type=float, default=None)

    p.add_argument("--group-by", default="", choices=["", "none", "voice", "background"],
                   help="Folder layout under --out-dir. 'voice' (default) puts "
                        "every video sharing a sound track in its own folder.")
    p.add_argument("--video-encoder", default="",
                   help="libx264 (default) or a hardware encoder. Run "
                        "scripts/composite_benchmark.py first — ffmpeg lists "
                        "encoders it cannot actually run.")
    p.add_argument("--max-workers", type=int, default=None,
                   help="Concurrent ffmpeg processes (default: conservative, CPU-based).")
    p.add_argument("--timeout-per-video", type=float, default=1800.0,
                   help="Kill a single render after N seconds so one bad asset "
                        "cannot wedge the batch (default: 1800; 0 disables).")
    p.add_argument("--overwrite", action="store_true",
                   help="Replace existing outputs instead of skipping them.")
    p.add_argument("--dry-run", action="store_true",
                   help="Print the planned outputs and exit without rendering.")
    p.add_argument("--json", action="store_true",
                   help="Emit the result manifest as JSON on stdout.")
    return p.parse_args(argv)


def _settings_from_args(ns: argparse.Namespace) -> dict[str, Any]:
    settings: dict[str, Any] = {}
    if ns.settings_json:
        path = Path(ns.settings_json).expanduser()
        if not path.is_file():
            raise CompositeBatchError(f"Settings file not found: {path}")
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as e:
            raise CompositeBatchError(f"Could not read settings file {path}: {e}") from e
        if not isinstance(raw, dict):
            raise CompositeBatchError("Settings file must contain a JSON object.")
        settings.update(raw)

    # Explicit flags win over the settings file.
    overrides = {
        "aspect_ratio": ns.aspect_ratio or None,
        "overlay_anchor": ns.overlay_anchor or None,
        "overlay_scale": ns.overlay_scale,
        "logo_anchor": ns.logo_anchor or None,
        "logo_scale": ns.logo_scale,
        "voice_gain_db": ns.voice_gain_db,
        "bgm_gain_db": ns.bgm_gain_db,
        "tail_padding_sec": ns.tail_padding_sec,
        "video_encoder": ns.video_encoder or None,
        "background_gain_db": ns.background_gain_db,
        "overlay_key_choke": ns.key_choke,
        "overlay_key_feather": ns.key_feather,
        "group_by": ns.group_by or None,
    }
    if ns.overlay_margin is not None:
        overrides["overlay_margin_x"] = ns.overlay_margin
        overrides["overlay_margin_y"] = ns.overlay_margin
    if ns.output_size:
        raw = str(ns.output_size).lower().replace("*", "x")
        try:
            w, _, h = raw.partition("x")
            settings["output_width"], settings["output_height"] = int(w), int(h)
        except ValueError:
            raise CompositeBatchError(
                f"--output-size must look like 1080x1920, got {ns.output_size!r}."
            ) from None
    settings.update({k: v for k, v in overrides.items() if v is not None})
    return settings


def main(argv: list[str] | None = None) -> int:
    ns = _parse_args(argv)
    try:
        settings = _settings_from_args(ns)
        plan = plan_batch(
            background=ns.background,
            voices=ns.voices or None,
            out_dir=ns.out_dir,
            overlays=ns.overlays or None,
            logo=ns.logo or None,
            bgm=ns.bgm or None,
            settings=settings,
            overwrite=ns.overwrite,
        )
    except (CompositeBatchError, CompositeSettingsError) as e:
        print(f"[composite] error: {e}", file=sys.stderr)
        return 2

    for entry in plan.skipped:
        print(f"[composite] skip {Path(entry['output']).name}: {entry['reason']}")
    for path in plan.incomplete:
        print(f"[composite] re-render {Path(path).name}: existing file is truncated")

    if not plan.jobs:
        print("[composite] nothing to render.")
        if ns.json:
            print(json.dumps({"ok": True, "total": 0, "rendered": [],
                              "failed": [], "skipped": plan.skipped}, ensure_ascii=False))
        return 0

    print(f"[composite] {len(plan.jobs)} video(s) planned -> {plan.out_dir}")
    if ns.dry_run:
        for job in plan.jobs:
            print(f"  {job.out_path.name}   <- {job.label()}")
        return 0

    def _progress(ev: dict[str, Any]) -> None:
        if ev.get("event") != "done":
            return
        mark = "ok " if ev.get("ok") else "FAIL"
        line = f"[composite] {mark} {ev.get('completed')}/{ev.get('total')}  {ev.get('label')}"
        if not ev.get("ok"):
            line += f"\n           {ev.get('error')}"
        print(line, flush=True)

    try:
        result = run_batch(
            plan,
            max_workers=ns.max_workers,
            on_progress=_progress,
            timeout_per_video=(ns.timeout_per_video or None),
        )
    except CompositeBatchError as e:
        print(f"[composite] error: {e}", file=sys.stderr)
        return 2

    for warning in result.get("warnings") or []:
        print(f"[composite] warning: {warning}", file=sys.stderr)

    if ns.json:
        print(json.dumps(result, ensure_ascii=False))
    else:
        print(
            f"[composite] done: {len(result['rendered'])} ok, "
            f"{len(result['failed'])} failed -> {result['out_dir']}"
        )
    return 0 if result["ok"] else 1


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
