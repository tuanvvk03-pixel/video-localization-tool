"""ffmpeg / ffprobe access. Every call passes -nostdin: parallel ffmpeg processes
otherwise contend for the parent's stdin and one of them can hang forever."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path


class MediaError(RuntimeError):
    pass


def _resolve(name: str, env: str) -> str:
    raw = (os.environ.get(env) or "").strip().strip('"')
    if raw:
        if Path(raw).is_file():
            return raw
        raise MediaError(f"{env} points to a missing file: {raw}")
    found = shutil.which(name)
    if found:
        return found
    raise MediaError(f"{name} not found: put it on PATH or set {env}")


def ffmpeg() -> str:
    return _resolve("ffmpeg", "FFMPEG_BIN")


def ffprobe() -> str:
    return _resolve("ffprobe", "FFPROBE_BIN")


def run(args: list[str], *, what: str) -> subprocess.CompletedProcess:
    proc = subprocess.run(
        args,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        stdin=subprocess.DEVNULL,
    )
    if proc.returncode != 0:
        tail = "\n".join((proc.stderr or "").strip().splitlines()[-15:])
        raise MediaError(f"{what} failed (exit {proc.returncode}):\n{tail}")
    return proc


@dataclass(frozen=True)
class VideoInfo:
    duration: float
    width: int
    height: int
    fps: str
    has_audio: bool


def probe(path: Path) -> VideoInfo:
    proc = run(
        [ffprobe(), "-v", "error", "-print_format", "json", "-show_format", "-show_streams", str(path)],
        what=f"ffprobe {path.name}",
    )
    data = json.loads(proc.stdout)
    streams = data.get("streams") or []
    video = next((s for s in streams if s.get("codec_type") == "video"), None)
    if video is None:
        raise MediaError(f"{path.name} has no video stream")
    # The video stream's own length is what the output must match; the container
    # duration can be a few ms longer because of the audio track.
    duration = float(video.get("duration") or data["format"]["duration"])
    return VideoInfo(
        duration=duration,
        width=int(video["width"]),
        height=int(video["height"]),
        fps=str(video.get("r_frame_rate") or ""),
        has_audio=any(s.get("codec_type") == "audio" for s in streams),
    )


def extract_audio(video: Path, out_wav: Path, *, sample_rate: int, channels: int) -> None:
    run(
        [
            ffmpeg(), "-nostdin", "-v", "error", "-y", "-i", str(video),
            "-vn", "-ac", str(channels), "-ar", str(sample_rate), "-c:a", "pcm_s16le", str(out_wav),
        ],
        what=f"extract audio from {video.name}",
    )


def to_wav(src: Path, out_wav: Path, *, sample_rate: int, channels: int) -> None:
    """Decode any audio file (mp3 from a TTS service, a Demucs stem...) to PCM16 WAV."""
    extract_audio(src, out_wav, sample_rate=sample_rate, channels=channels)
