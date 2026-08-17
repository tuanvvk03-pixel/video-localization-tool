"""End-to-end smoke test for the batch composite generator (Phase H).

Synthesizes throwaway media with ffmpeg, runs a real batch, then asserts the two
properties the unit tests cannot reach because they never invoke ffmpeg:

  1. The voice-over sets the duration — a 5s background and a 3s presenter clip
     must still fill a 12.5s voice-over by looping.
  2. The presenter's alpha survives — the transparent part of the clip must show
     the background through it, not black.

    python scripts/composite_smoke.py [--keep]

Exits non-zero on the first failed assertion.
"""
from __future__ import annotations

import argparse
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from engine.composite_batch import run_composite_batch  # noqa: E402
from engine.ffmpeg_bins import (  # noqa: E402
    resolve_ffmpeg_executable,
    resolve_ffprobe_executable,
)

BG_SEC = 5.0
AI_SEC = (3.0, 4.0)
VOICE_SEC = (12.5, 7.25)
BGM_SEC = 4.0
W, H = 540, 960

_failures: list[str] = []


def check(label: str, ok: bool, detail: str = "") -> None:
    print(f"  [{'PASS' if ok else 'FAIL'}] {label}{('  — ' + detail) if detail else ''}")
    if not ok:
        _failures.append(label)


def run(ffmpeg: str, args: list[str]) -> None:
    proc = subprocess.run(
        [ffmpeg, "-y", "-v", "error", "-nostdin", *args],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
    )
    if proc.returncode != 0:
        raise SystemExit(f"ffmpeg fixture failed:\n{proc.stderr}")


def make_alpha_clip(ffmpeg: str, out: Path, colour: str, seconds: float) -> None:
    """A coloured rectangle that is genuinely transparent around the edges.

    alphamerge is the reliable way to author this: drawbox alone only blends the
    colour planes and leaves the alpha plane untouched.
    """
    run(ffmpeg, [
        "-f", "lavfi", "-i", f"color=c={colour}:s=300x600:r=30:d={seconds}",
        "-f", "lavfi", "-i", f"color=c=black:s=300x600:r=30:d={seconds}",
        "-filter_complex",
        "[1:v]drawbox=x=60:y=150:w=180:h=300:color=white:t=fill,format=gray[m];"
        "[0:v][m]alphamerge[o]",
        "-map", "[o]", "-c:v", "libvpx-vp9", "-pix_fmt", "yuva420p",
        "-auto-alt-ref", "0", str(out),
    ])


def probe_duration(ffprobe: str, path: Path) -> float:
    proc = subprocess.run(
        [ffprobe, "-v", "error", "-show_entries", "format=duration",
         "-of", "csv=p=0", str(path)],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
    )
    return float((proc.stdout or "0").strip() or 0.0)


def pixel(ffmpeg: str, path: Path, x: int, y: int, at: float = 1.0) -> tuple[int, int, int]:
    """RGB at (x, y). format=rgb24 precedes crop because cropping an odd-sized
    window out of a subsampled plane rounds the width to zero."""
    with tempfile.TemporaryDirectory() as d:
        raw = Path(d) / "px.raw"
        run(ffmpeg, [
            "-ss", f"{at}", "-i", str(path),
            "-vf", f"format=rgb24,crop=w=2:h=2:x={x}:y={y}",
            "-frames:v", "1", "-f", "rawvideo", str(raw),
        ])
        b = raw.read_bytes()
    return b[0], b[1], b[2]


def psnr(ffmpeg: str, a: Path, b: Path) -> float:
    proc = subprocess.run(
        [ffmpeg, "-hide_banner", "-nostdin", "-i", str(a), "-i", str(b),
         "-lavfi", "psnr", "-f", "null", "-"],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
    )
    m = re.search(r"average:(inf|[0-9.]+)", proc.stderr or "")
    if not m:
        return -1.0
    return float("inf") if m.group(1) == "inf" else float(m.group(1))


def frame(ffmpeg: str, src: Path, at: float, out: Path) -> Path:
    """Background-only crop — the presenter occupies the lower-left corner."""
    run(ffmpeg, ["-ss", f"{at}", "-i", str(src),
                 "-vf", "crop=w=240:h=300:x=300:y=300", "-frames:v", "1", str(out)])
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--keep", action="store_true", help="Keep the temp workspace.")
    ns = ap.parse_args()

    ffmpeg, err = resolve_ffmpeg_executable()
    if not ffmpeg:
        print(f"ffmpeg unavailable: {err}", file=sys.stderr)
        return 2
    ffprobe = resolve_ffprobe_executable()
    if not ffprobe:
        print("ffprobe unavailable.", file=sys.stderr)
        return 2

    work = Path(tempfile.mkdtemp(prefix="composite_smoke_"))
    try:
        ai_dir, vo_dir, out_dir = work / "ai", work / "sound", work / "out"
        for d in (ai_dir, vo_dir, out_dir):
            d.mkdir(parents=True, exist_ok=True)

        print(f"[1/4] building fixtures in {work}")
        bg = work / "nen.mp4"
        run(ffmpeg, ["-f", "lavfi", "-i", f"testsrc=s={W}x{H}:r=30:d={BG_SEC}",
                     "-c:v", "libx264", "-pix_fmt", "yuv420p", str(bg)])
        make_alpha_clip(ffmpeg, ai_dir / "ai_01.webm", "red", AI_SEC[0])
        make_alpha_clip(ffmpeg, ai_dir / "ai_02.webm", "blue", AI_SEC[1])
        logo = work / "logo.png"
        run(ffmpeg, ["-f", "lavfi", "-i", "color=c=yellow:s=100x100,format=rgba",
                     "-frames:v", "1", str(logo)])
        voices = []
        for name, secs in zip(("indo_nam", "malay_nu"), VOICE_SEC):
            p = vo_dir / f"{name}.m4a"
            run(ffmpeg, ["-f", "lavfi", "-i", f"sine=f=440:d={secs}", "-c:a", "aac", str(p)])
            voices.append((p, secs))
        bgm = work / "nhac.mp3"
        run(ffmpeg, ["-f", "lavfi", "-i", f"sine=f=220:d={BGM_SEC}",
                     "-c:a", "libmp3lame", str(bgm)])

        print("[2/4] running the batch")
        result = run_composite_batch(
            background=bg, overlays=ai_dir, voices=vo_dir, logo=logo, bgm=bgm,
            out_dir=out_dir, max_workers=2, timeout_per_video=300,
            settings={"overlay_anchor": "bottom-left", "overlay_scale": 0.45},
        )
        check("every combination rendered",
              result["ok"] and len(result["rendered"]) == 4,
              f"{len(result['rendered'])} ok, {len(result['failed'])} failed")
        if result["failed"]:
            for f in result["failed"]:
                print(f"        {f['label']}: {f['error']}")
        check("no spurious alpha warning", not result["warnings"],
              "; ".join(result["warnings"]))

        print("[3/4] duration follows the voice-over")
        # Outputs are grouped one folder per voice-over by default, and the
        # folder name is dropped from the filename.
        check("grouped one folder per voice-over",
              sorted(d.name for d in out_dir.iterdir() if d.is_dir())
              == sorted(v.stem for v, _ in voices),
              ", ".join(sorted(d.name for d in out_dir.iterdir() if d.is_dir())))
        for (vo_path, secs) in voices:
            for ai in ("ai_01", "ai_02"):
                out = out_dir / vo_path.stem / f"{ai}.mp4"
                if not out.is_file():
                    check(f"{out.name} exists", False)
                    continue
                got = probe_duration(ffprobe, out)
                check(f"{out.name} is {secs}s", abs(got - secs) < 0.1,
                      f"got {got:.3f}s from a {BG_SEC}s background / "
                      f"{AI_SEC[0]}s presenter")

        print("[4/4] alpha and looping")
        sample = out_dir / voices[0][0].stem / "ai_01.mp4"
        if sample.is_file():
            # The presenter box sits around (130, 650); its transparent surround
            # around (30, 500) must reveal the background pixel underneath.
            box = pixel(ffmpeg, sample, 130, 650)
            check("presenter body is opaque", box[0] > 200 and box[1] < 60,
                  f"RGB{box}")
            through = pixel(ffmpeg, sample, 30, 500)
            behind = pixel(ffmpeg, bg, 30, 500)
            check("background shows through the transparent area",
                  max(abs(a - b) for a, b in zip(through, behind)) < 40,
                  f"composite RGB{through} vs background RGB{behind}")

            logo_px = pixel(ffmpeg, sample, 500, 30)
            check("logo drawn top-right",
                  logo_px[0] > 200 and logo_px[1] > 200 and logo_px[2] < 60,
                  f"RGB{logo_px}")

            # A 5s background under a 12.5s voice-over must repeat: frames one
            # cycle apart match, frames out of phase do not. Compared with PSNR
            # rather than hashes because H.264 is lossy.
            a = frame(ffmpeg, sample, 1.0, work / "a.png")
            b = frame(ffmpeg, sample, 1.0 + BG_SEC, work / "b.png")
            c = frame(ffmpeg, sample, 3.5, work / "c.png")
            same, diff = psnr(ffmpeg, a, b), psnr(ffmpeg, a, c)
            check("background loops in phase", same > 35.0, f"PSNR {same:.1f} dB")
            check("background is not frozen", diff < 30.0,
                  f"out-of-phase PSNR {diff:.1f} dB")

        print()
        if _failures:
            print(f"FAILED ({len(_failures)}): " + "; ".join(_failures))
            return 1
        print("All composite smoke checks passed.")
        return 0
    finally:
        if ns.keep:
            print(f"workspace kept at {work}")
        else:
            shutil.rmtree(work, ignore_errors=True)


if __name__ == "__main__":
    raise SystemExit(main())
