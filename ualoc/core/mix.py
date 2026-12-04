"""Assemble the dubbed voice track, mix it with the bed, mux it onto the video."""

from __future__ import annotations

from pathlib import Path

import numpy as np

from . import audio, media
from .fit import Fitted, Slot


def squeeze(wav: Path, factor: float) -> tuple[Path, float]:
    """Time-compress a clip by `factor` (>1 = shorter) with ffmpeg atempo."""
    out = wav.with_name(f"{wav.stem}.x{factor:.3f}.wav")
    if not out.is_file():
        stages, left = [], factor
        while left > 2.0:          # atempo accepts 0.5..2.0 per stage
            stages.append(2.0)
            left /= 2.0
        stages.append(left)
        media.run(
            [media.ffmpeg(), "-nostdin", "-v", "error", "-y", "-i", str(wav),
             "-af", ",".join(f"atempo={s:.5f}" for s in stages), "-ar", str(audio.SAMPLE_RATE), str(out)],
            what="atempo squeeze",
        )
    return out, audio.duration_s(out)


def voice_track(fitted: list[Fitted], slots: list[Slot], duration: float) -> np.ndarray:
    """Place every line at the start of its slot on a silent track of the video's length."""
    sr = audio.SAMPLE_RATE
    track = np.zeros(int(round(duration * sr)), dtype=np.float32)
    by_id = {s.id: s for s in slots}
    for f in fitted:
        clip, clip_sr = audio.read_mono(f.wav)
        if clip_sr != sr:
            raise ValueError(f"{f.wav.name}: expected {sr} Hz, got {clip_sr}")
        start = int(round(by_id[f.id].start * sr))
        end = min(len(track), start + len(clip))
        track[start:end] += clip[: end - start]
    return track


def match_level(track: np.ndarray, reference_db: float) -> tuple[np.ndarray, float]:
    """Scale the dub so its speech is as loud as the original speech."""
    current = audio.active_level_db(track, audio.SAMPLE_RATE)
    if current <= -150 or reference_db <= -150:
        return track, 0.0
    gain_db = reference_db - current
    return track * (10 ** (gain_db / 20.0)), gain_db


def mix(voice: np.ndarray, bed: np.ndarray | None) -> np.ndarray:
    """Return stereo samples (frames, 2)."""
    stereo = np.repeat(voice[:, None], 2, axis=1)
    if bed is not None:
        n = min(len(stereo), len(bed))
        stereo[:n] += bed[:n, :2] if bed.shape[1] >= 2 else np.repeat(bed[:n], 2, axis=1)
    return stereo


def mux(video: Path, audio_wav: Path, out_mp4: Path) -> None:
    """Copy the picture untouched and replace the soundtrack.

    No subtitles are burned in, so the video stream is copied, not re-encoded: no
    quality loss and the render takes about a second. A limiter catches peaks that
    the mix may push over full scale without changing the overall level.
    """
    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    tmp = out_mp4.with_name(out_mp4.stem + ".part.mp4")
    media.run(
        [
            media.ffmpeg(), "-nostdin", "-v", "error", "-y", "-i", str(video), "-i", str(audio_wav),
            "-map", "0:v:0", "-map", "1:a:0", "-c:v", "copy",
            "-af", "alimiter=limit=0.95:level=0", "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
            "-movflags", "+faststart", str(tmp),
        ],
        what=f"mux {out_mp4.name}",
    )
    tmp.replace(out_mp4)
