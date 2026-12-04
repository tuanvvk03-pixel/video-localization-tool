"""Small numpy helpers for PCM audio: read/write, levels, silence trimming."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import soundfile as sf

SAMPLE_RATE = 48_000


def read(path: Path) -> tuple[np.ndarray, int]:
    """Return (samples, sample_rate); samples are float32 shaped (frames, channels)."""
    data, sr = sf.read(str(path), dtype="float32", always_2d=True)
    return data, int(sr)


def read_mono(path: Path) -> tuple[np.ndarray, int]:
    data, sr = read(path)
    return data.mean(axis=1), sr


def duration_s(path: Path) -> float:
    info = sf.info(str(path))
    return info.frames / info.samplerate


def write(path: Path, data: np.ndarray, sr: int) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    sf.write(str(path), np.clip(data, -1.0, 1.0), sr, subtype="PCM_16")


def to_db(value: float) -> float:
    return 20.0 * float(np.log10(max(float(value), 1e-10)))


def frame_rms(x: np.ndarray, sr: int, frame_s: float = 0.02) -> np.ndarray:
    n = max(1, int(sr * frame_s))
    usable = (len(x) // n) * n
    if usable == 0:
        return np.array([float(np.sqrt(np.mean(np.square(x)))) if len(x) else 0.0])
    frames = x[:usable].reshape(-1, n)
    return np.sqrt(np.mean(np.square(frames), axis=1))


def rms_db(x: np.ndarray) -> float:
    if len(x) == 0:
        return -200.0
    return to_db(float(np.sqrt(np.mean(np.square(x)))))


def active_level_db(x: np.ndarray, sr: int, gate_db: float = -45.0) -> float:
    """Loudness of the parts that are actually sounding (speech), ignoring pauses."""
    rms = frame_rms(x, sr)
    gate = 10 ** (gate_db / 20.0)
    active = rms[rms > gate]
    if active.size == 0:
        return -200.0
    return to_db(float(np.sqrt(np.mean(np.square(active)))))


def trim_silence(x: np.ndarray, sr: int, *, floor_db: float = -55.0, below_peak_db: float = 40.0,
                 keep_s: float = 0.015) -> np.ndarray:
    """Cut the leading/trailing silence a TTS service pads every clip with."""
    if len(x) == 0:
        return x
    rms = frame_rms(x, sr, 0.005)
    peak = float(rms.max()) if rms.size else 0.0
    thr = max(10 ** (floor_db / 20.0), peak * 10 ** (-below_peak_db / 20.0))
    loud = np.nonzero(rms > thr)[0]
    if loud.size == 0:
        return x[:0]
    hop = int(sr * 0.005)
    keep = int(sr * keep_s)
    start = max(0, loud[0] * hop - keep)
    end = min(len(x), (loud[-1] + 1) * hop + keep)
    return x[start:end]
