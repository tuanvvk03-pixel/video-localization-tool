"""Text-to-speech engines.

`AzureTTS` is the production engine (Azure Speech REST API, official and licensed).
`EdgeTTS` reaches the same Microsoft neural voices through the Edge browser's
read-aloud service: unofficial, so it is for development and testing only and must
not be used for ads that run. Both speak the same voice names (es-MX-DaliaNeural...),
so a result tested on one carries over to the other.
"""

from __future__ import annotations

import asyncio
import hashlib
import os
import threading
import time
from collections import deque
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol
from xml.sax.saxutils import escape

import httpx

from . import audio, media


class TTSError(RuntimeError):
    pass


@dataclass(frozen=True)
class Voice:
    name: str           # e.g. "es-MX-DaliaNeural"
    locale: str         # e.g. "es-MX"
    gender: str         # "Female" | "Male" | ""
    language: str       # e.g. "Spanish (Mexico)"
    styles: tuple[str, ...] = ()
    personalities: tuple[str, ...] = ()   # e.g. ("Bright", "Upbeat"), from Azure's VoiceTag
    status: str = "GA"                    # Azure: GA | Preview | Deprecated
    kind: str = "Neural"                  # Azure: Neural (standard) | NeuralHD

    @property
    def language_short(self) -> str:
        """'Spanish (Mexico)' -> 'Spanish'."""
        return self.language.split("(")[0].strip() or self.locale


class TTSEngine(Protocol):
    name: str

    def list_voices(self) -> list[Voice]: ...

    def synthesize(self, text: str, voice: Voice, rate_pct: int, out_wav: Path) -> None:
        """Write 48 kHz mono PCM16 speech. rate_pct=10 means 10% faster than normal."""
        ...


def _rate(rate_pct: int) -> str:
    return f"{rate_pct:+d}%"


class RateLimiter:
    """At most `per_minute` calls in any 60 s window, shared by all threads.

    The free Azure tier (F0) allows 20 text-to-speech transactions per 60 seconds
    and the limit cannot be raised; going over returns HTTP 429.
    """

    def __init__(self, per_minute: int, window_s: float = 60.0, clock=time.monotonic, sleep=time.sleep):
        self.per_minute = max(1, per_minute)
        self.window_s = window_s
        self._clock, self._sleep = clock, sleep
        self._calls: deque[float] = deque()
        self._lock = threading.Lock()

    def acquire(self) -> float:
        """Block until a call is allowed. Returns the seconds spent waiting."""
        waited = 0.0
        while True:
            with self._lock:
                now = self._clock()
                while self._calls and now - self._calls[0] >= self.window_s:
                    self._calls.popleft()
                if len(self._calls) < self.per_minute:
                    self._calls.append(now)
                    return waited
                pause = self.window_s - (now - self._calls[0]) + 0.05
            self._sleep(pause)
            waited += pause


_LIMITERS: dict[str, RateLimiter] = {}
_LIMITERS_LOCK = threading.Lock()


def _limiter_for(key: str) -> RateLimiter:
    per_minute = int(os.environ.get("UALOC_AZURE_MAX_PER_MIN") or 18)
    with _LIMITERS_LOCK:
        if key not in _LIMITERS:
            _LIMITERS[key] = RateLimiter(per_minute)
        return _LIMITERS[key]


class AzureTTS:
    name = "azure"

    def __init__(self, key: str | None = None, region: str | None = None):
        self.key = (key or os.environ.get("AZURE_SPEECH_KEY") or "").strip()
        self.region = (region or os.environ.get("AZURE_SPEECH_REGION") or "").strip().lower().replace(" ", "")
        if not self.key or not self.region:
            raise TTSError("Azure Speech needs AZURE_SPEECH_KEY and AZURE_SPEECH_REGION")
        self._base = f"https://{self.region}.tts.speech.microsoft.com/cognitiveservices"
        # One limiter per key: every voice and language of a run share the quota.
        self._limiter = _limiter_for(self.key)

    def _request(self, method: str, url: str, **kw) -> httpx.Response:
        headers = {"Ocp-Apim-Subscription-Key": self.key, "User-Agent": "ualoc", **kw.pop("headers", {})}
        for attempt in range(6):
            self._limiter.acquire()
            resp = httpx.request(method, url, headers=headers, timeout=60, **kw)
            if resp.status_code in (429, 500, 502, 503, 504) and attempt < 5:
                retry_after = resp.headers.get("Retry-After", "")
                time.sleep(float(retry_after) if retry_after.isdigit() else min(60.0, 5.0 * 2 ** attempt))
                continue
            if resp.status_code == 401:
                raise TTSError("Azure Speech rejected the key (401): check AZURE_SPEECH_KEY and AZURE_SPEECH_REGION")
            if resp.status_code >= 400:
                raise TTSError(f"Azure Speech {resp.status_code}: {resp.text[:300]}")
            return resp
        raise TTSError("Azure Speech: retries exhausted")

    def list_voices(self) -> list[Voice]:
        rows = self._request("GET", f"{self._base}/voices/list").json()
        return [
            Voice(r["ShortName"], r["Locale"], r.get("Gender", ""), r.get("LocaleName", r["Locale"]),
                  tuple(r.get("StyleList") or ()),
                  tuple((r.get("VoiceTag") or {}).get("VoicePersonalities") or ()),
                  r.get("Status") or "GA", r.get("VoiceType") or "Neural")
            for r in rows
        ]

    def synthesize(self, text: str, voice: Voice, rate_pct: int, out_wav: Path) -> None:
        ssml = (
            f"<speak version='1.0' xmlns='http://www.w3.org/2001/10/synthesis' xml:lang='{voice.locale}'>"
            f"<voice name='{voice.name}'><prosody rate='{_rate(rate_pct)}'>{escape(text)}</prosody></voice></speak>"
        )
        resp = self._request(
            "POST", f"{self._base}/v1", content=ssml.encode("utf-8"),
            headers={"Content-Type": "application/ssml+xml", "X-Microsoft-OutputFormat": "riff-48khz-16bit-mono-pcm"},
        )
        out_wav.parent.mkdir(parents=True, exist_ok=True)
        out_wav.write_bytes(resp.content)


class EdgeTTS:
    """DEVELOPMENT ONLY - see the module docstring."""

    name = "edge"

    def list_voices(self) -> list[Voice]:
        import edge_tts

        rows = asyncio.run(edge_tts.list_voices())
        voices = []
        for r in rows:
            friendly = r.get("FriendlyName", "")
            language = friendly.split(" - ", 1)[1] if " - " in friendly else r["Locale"]
            voices.append(Voice(r["ShortName"], r["Locale"], r.get("Gender", ""), language))
        return voices

    def synthesize(self, text: str, voice: Voice, rate_pct: int, out_wav: Path) -> None:
        import edge_tts

        mp3 = out_wav.with_suffix(".mp3")
        mp3.parent.mkdir(parents=True, exist_ok=True)
        for attempt in range(3):
            try:
                asyncio.run(edge_tts.Communicate(text, voice.name, rate=_rate(rate_pct)).save(str(mp3)))
                break
            except Exception as exc:  # the service drops connections under load
                if attempt == 2:
                    raise TTSError(f"edge-tts failed for {voice.name}: {exc}") from exc
                time.sleep(1.0 * (attempt + 1))
        media.to_wav(mp3, out_wav, sample_rate=audio.SAMPLE_RATE, channels=1)
        mp3.unlink(missing_ok=True)


def make_engine(name: str) -> TTSEngine:
    if name == "azure":
        return AzureTTS()
    if name == "edge":
        return EdgeTTS()
    raise TTSError(f"unknown TTS engine {name!r} (azure | edge)")


class Synth:
    """Cached synthesis that returns trimmed speech and its length.

    The cache key covers engine, voice, rate and text, so editing one line or
    re-running a language only calls the service for what actually changed.
    """

    def __init__(self, engine: TTSEngine, cache_dir: Path):
        self.engine = engine
        self.cache_dir = cache_dir
        self.calls = 0
        self.chars = 0

    def __call__(self, text: str, voice: Voice, rate_pct: int) -> tuple[Path, float]:
        key = hashlib.sha1(f"{self.engine.name}|{voice.name}|{rate_pct}|{text}".encode("utf-8")).hexdigest()[:20]
        trimmed = self.cache_dir / voice.name / f"{key}.wav"
        if not trimmed.is_file():
            raw = trimmed.with_name(f"{key}.raw.wav")
            self.engine.synthesize(text, voice, rate_pct, raw)
            self.calls += 1
            self.chars += len(text)
            mono, sr = audio.read_mono(raw)
            if sr != audio.SAMPLE_RATE:
                media.to_wav(raw, raw.with_name(f"{key}.48k.wav"), sample_rate=audio.SAMPLE_RATE, channels=1)
                mono, sr = audio.read_mono(raw.with_name(f"{key}.48k.wav"))
            audio.write(trimmed, audio.trim_silence(mono, sr), sr)
            raw.unlink(missing_ok=True)
            raw.with_name(f"{key}.48k.wav").unlink(missing_ok=True)
        return trimmed, audio.duration_s(trimmed)
