"""Find the fastest composite settings for *this* machine, by measuring them.

Run once before a big batch:

    python scripts/composite_benchmark.py                      # synthetic media
    python scripts/composite_benchmark.py --assets test        # your own assets
    python scripts/composite_benchmark.py --assets test --encoders

All the logic lives in engine/machine_probe.py so this CLI and the app's
"check my machine" panel can never disagree. See that module for why the
encoders are trial-rendered instead of read off ``ffmpeg -encoders``, and why
more workers stops helping.

Nothing is written to your project: renders go to a temp folder removed on exit.
"""
from __future__ import annotations

import argparse
import json
import shutil
import sys
import tempfile
from pathlib import Path
from typing import Any

# Windows consoles default to cp1252 and would raise on any non-ASCII output,
# throwing away the whole run at the moment it prints the answer.
for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[union-attr]
    except (AttributeError, ValueError):
        pass

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from engine.ffmpeg_bins import (  # noqa: E402
    resolve_ffmpeg_executable,
    resolve_ffprobe_executable,
)
from engine.machine_probe import (  # noqa: E402
    BENCH_SECONDS,
    build_benchmark_fixtures,
    MAX_WORKERS_CEILING,
    RAM_PER_WORKER_GB,
    benchmark,
    estimate,
    memory_info,
    pick_best,
    probe_encoders,
    scan,
)


def main() -> int:
    ap = argparse.ArgumentParser(
        description="Measure the fastest worker count / encoder for this machine.")
    ap.add_argument("--assets", default="",
                    help="Folder holding Background/ and AI/ (e.g. 'test').")
    ap.add_argument("--workers", default="",
                    help="Comma-separated worker counts to try (default: auto).")
    ap.add_argument("--encoders", action="store_true",
                    help="Also time every working encoder, not just libx264.")
    ap.add_argument("--videos", type=int, default=0,
                    help="How many videos you plan to render, for an ETA.")
    ap.add_argument("--seconds-each", type=float, default=BENCH_SECONDS,
                    help="Typical voice-over length, for the ETA.")
    ap.add_argument("--json", default="", help="Write the full result here.")
    ns = ap.parse_args()

    ffmpeg, err = resolve_ffmpeg_executable()
    if not ffmpeg:
        print(f"ffmpeg unavailable: {err}", file=sys.stderr)
        return 2
    if not resolve_ffprobe_executable():
        print("ffprobe unavailable.", file=sys.stderr)
        return 2

    info = scan(ffmpeg)
    cpu, mem = info["cpu"], info["memory"]
    print("=" * 66)
    print("MACHINE")
    print("=" * 66)
    print(f"  CPU        : {cpu['name'] or 'unknown'}")
    print(f"  Cores      : {cpu['physical_cores'] or '?'} physical / "
          f"{cpu['logical_cores'] or '?'} logical")
    print(f"  RAM        : {mem['total_gb']:.1f} GB total, {mem['free_gb']:.1f} GB free")
    for g in info["gpus"]:
        print(f"  GPU        : {g}")

    print()
    print("ENCODERS (trial render - listing is not availability)")
    enc_status = probe_encoders(ffmpeg)
    working = [e for e, v in enc_status.items() if v == "ok"]
    for enc, status in enc_status.items():
        print(f"  {enc:<12} {'ok' if status == 'ok' else 'UNUSABLE - ' + status}")

    cands = ([int(x) for x in ns.workers.split(",") if x.strip()]
             if ns.workers else info["worker_candidates"])
    encoders = working if ns.encoders else ["libx264"]
    if "libx264" not in encoders and "libx264" in working:
        encoders.insert(0, "libx264")

    assets = Path(ns.assets).expanduser() if ns.assets else None
    if assets is not None and not assets.is_dir():
        print(f"\n--assets {assets} is not a folder.", file=sys.stderr)
        return 2

    work = Path(tempfile.mkdtemp(prefix="composite_bench_"))
    try:
        print("\nBuilding benchmark fixtures...")
        fixtures = build_benchmark_fixtures(ffmpeg, work, assets)
        print(f"  media: {fixtures['source']}  "
              f"({BENCH_SECONDS:.0f}s output per render, 1080x1920)")

        print()
        print("=" * 66)
        print(f"BENCHMARK  ({len(cands)} worker counts x {len(encoders)} encoder(s))")
        print("=" * 66)
        print(f"  {'encoder':<12} {'workers':>7} {'videos':>7} {'total':>9} {'per video':>11}")

        def _row(r: dict[str, Any]) -> None:
            if not r["ok"]:
                print(f"  {r['encoder']:<12} {r['workers']:>7} {r['videos']:>7}   "
                      f"FAILED - {r['error'][:38]}")
            else:
                print(f"  {r['encoder']:<12} {r['workers']:>7} {r['ok']:>7} "
                      f"{r['elapsed_sec']:>8.1f}s {r['sec_per_video']:>10.1f}s")

        results = benchmark(ffmpeg=ffmpeg, fixtures=fixtures, workers=cands,
                            encoders=encoders, work_dir=work, on_trial=_row)
        best = pick_best(results)
        if best is None:
            print("\nEvery trial failed - cannot recommend anything.", file=sys.stderr)
            return 1

        baseline = next((r for r in results
                         if r["encoder"] == "libx264" and r["workers"] == 1 and r["ok"]), None)
        print()
        print("=" * 66)
        print("RECOMMENDATION")
        print("=" * 66)
        print(f"  {best['workers']} workers with {best['encoder']} "
              f"-> {best['sec_per_video']:.1f}s per {BENCH_SECONDS:.0f}s video")
        if baseline and baseline is not best:
            print(f"  {baseline['sec_per_video'] / best['sec_per_video']:.1f}x faster "
                  f"than 1 worker / libx264")
        print(f"  {best['realtime_factor']:.1f}x realtime overall")

        print()
        print("  Throughput by voice-over length:")
        for length in (10, 20, 30, 60):
            e = estimate(realtime_factor=best["realtime_factor"],
                         video_count=1, seconds_each=length)
            print(f"    {length:>3}s video -> {e['seconds_each']:5.1f}s each, "
                  f"{e['videos_per_hour']:5.0f} per hour")

        if ns.videos > 0:
            e = estimate(realtime_factor=best["realtime_factor"],
                         video_count=ns.videos, seconds_each=ns.seconds_each)
            print()
            print(f"  Your batch: {ns.videos} videos x {ns.seconds_each:.0f}s "
                  f"-> {e['total_minutes']:.0f} minutes")

        print()
        print("  CLI:")
        line = f"    --max-workers {best['workers']}"
        if best["encoder"] != "libx264":
            line += f" --video-encoder {best['encoder']}"
        print(line)

        by_ram = int(mem["free_gb"] / RAM_PER_WORKER_GB) if mem["free_gb"] > 0 else 0
        if by_ram and best["workers"] >= by_ram:
            print()
            print(f"  Note: free RAM ({mem['free_gb']:.1f} GB) supports about {by_ram} "
                  f"concurrent renders. Close other apps before a long batch - memory "
                  f"exhaustion stalls renders rather than failing them.")

        if ns.json:
            Path(ns.json).expanduser().write_text(
                json.dumps({"machine": info, "encoders": enc_status,
                            "trials": results,
                            "recommended": {"max_workers": best["workers"],
                                            "video_encoder": best["encoder"],
                                            "sec_per_video": best["sec_per_video"],
                                            "realtime_factor": best["realtime_factor"]}},
                           indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
            print(f"\n  written to {ns.json}")
        return 0
    finally:
        shutil.rmtree(work, ignore_errors=True)


if __name__ == "__main__":
    raise SystemExit(main())
