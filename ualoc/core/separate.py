"""Decide whether a video has a music/SFX bed under the voice, and extract it.

Many UA ads are a clean voice recording with no music. Separating those is wasted
minutes (about 85 s of CPU for a 26 s ad) and only adds artefacts, so we first
measure the noise floor while the presenter is talking: the quietest 5% of 50 ms
frames. Breaths and pauses in a voice-only track drop to near silence (about
-70 dBFS); a music bed keeps them well above -50.

Word timestamps are not used to find the pauses: Whisper tends to end words early,
so its "pauses" contain the tail of the speech and read far too loud.
"""

from __future__ import annotations

import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from . import audio
from .asr import Line

# A noise floor below this (dBFS) means the soundtrack is voice only.
NO_BED_BELOW_DB = -50.0
FLOOR_PERCENTILE = 5
FRAME_S = 0.05


@dataclass(frozen=True)
class BedCheck:
    floor_db: float
    has_bed: bool
    reason: str


def check_bed(mono: np.ndarray, sr: int, lines: list[Line], duration: float) -> BedCheck:
    span = mono
    if lines and lines[-1].end - lines[0].start >= 2.0:
        span = mono[int(lines[0].start * sr): int(lines[-1].end * sr)]
    rms = audio.frame_rms(span, sr, FRAME_S)
    floor = audio.to_db(float(np.percentile(rms, FLOOR_PERCENTILE))) if rms.size else -200.0
    if floor < NO_BED_BELOW_DB:
        return BedCheck(floor, False, f"noise floor {floor:.0f} dBFS under the speech: voice only, no separation")
    return BedCheck(floor, True, f"noise floor {floor:.0f} dBFS under the speech: music/SFX bed, separating")


def separate(source_wav: Path, out_dir: Path) -> tuple[Path, Path]:
    """Run Demucs two-stem separation. Returns (vocals.wav, bed.wav)."""
    out_dir.mkdir(parents=True, exist_ok=True)
    proc = subprocess.run(
        [sys.executable, "-m", "demucs", "--two-stems=vocals", "-n", "htdemucs", "-o", str(out_dir), str(source_wav)],
        capture_output=True, text=True, encoding="utf-8", errors="replace", stdin=subprocess.DEVNULL,
    )
    stem_dir = out_dir / "htdemucs" / source_wav.stem
    vocals, bed = stem_dir / "vocals.wav", stem_dir / "no_vocals.wav"
    if proc.returncode != 0 or not vocals.is_file() or not bed.is_file():
        tail = "\n".join((proc.stderr or "").strip().splitlines()[-15:])
        raise RuntimeError(f"Demucs separation failed (exit {proc.returncode}):\n{tail}")
    return vocals, bed
