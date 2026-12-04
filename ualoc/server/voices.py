"""Voice catalog for the picker, and short spoken previews of each voice."""

from __future__ import annotations

import json
import threading
import time
from pathlib import Path
from typing import Callable

from ..core import transcreate
from ..core.tts import Synth, TTSEngine, Voice

CATALOG_TTL_S = 24 * 3600

# Vietnamese names so a UA can search "Tây Ban Nha" as well as "Spanish".
VI_NAMES = {
    "af": "Nam Phi (Afrikaans)", "am": "Amhara", "ar": "Ả Rập", "az": "Azerbaijan", "bg": "Bulgaria",
    "bn": "Bengal", "bs": "Bosnia", "ca": "Catalan", "cs": "Séc", "cy": "Xứ Wales", "da": "Đan Mạch",
    "de": "Đức", "el": "Hy Lạp", "en": "Anh", "es": "Tây Ban Nha", "et": "Estonia", "eu": "Basque",
    "fa": "Ba Tư", "fi": "Phần Lan", "fil": "Philippines", "fr": "Pháp", "ga": "Ireland", "gl": "Galicia",
    "gu": "Gujarat", "he": "Do Thái", "hi": "Hindi (Ấn Độ)", "hr": "Croatia", "hu": "Hungary",
    "hy": "Armenia", "id": "Indonesia", "is": "Iceland", "it": "Ý", "ja": "Nhật", "jv": "Java",
    "ka": "Georgia", "kk": "Kazakhstan", "km": "Khmer (Campuchia)", "kn": "Kannada", "ko": "Hàn",
    "lo": "Lào", "lt": "Litva", "lv": "Latvia", "mk": "Macedonia", "ml": "Malayalam", "mn": "Mông Cổ",
    "mr": "Marathi", "ms": "Mã Lai", "mt": "Malta", "my": "Myanmar", "nb": "Na Uy", "ne": "Nepal",
    "nl": "Hà Lan", "pa": "Punjab", "pl": "Ba Lan", "ps": "Pashto", "pt": "Bồ Đào Nha", "ro": "Romania",
    "ru": "Nga", "si": "Sinhala", "sk": "Slovakia", "sl": "Slovenia", "so": "Somali", "sq": "Albania",
    "sr": "Serbia", "sv": "Thuỵ Điển", "sw": "Swahili", "ta": "Tamil", "te": "Telugu", "th": "Thái",
    "tr": "Thổ Nhĩ Kỳ", "uk": "Ukraina", "ur": "Urdu", "uz": "Uzbekistan", "vi": "Việt", "zh": "Trung",
    "zu": "Zulu",
}

# Markets UA runs most often: shown first in the picker.
POPULAR = ["en-US", "es-MX", "es-ES", "pt-BR", "fr-FR", "de-DE", "it-IT", "ja-JP", "ko-KR", "id-ID",
           "th-TH", "vi-VN", "hi-IN", "ar-SA", "tr-TR", "ru-RU", "pl-PL", "nl-NL", "fil-PH", "ms-MY"]

PREVIEW_EN = "Hey! I found this app last week, and honestly, I use it every single day now."
PREVIEW_SYSTEM = """Translate the sentence into the given locale the way a native speaker would say it casually in a short video ad. Return only JSON: {"text": "<sentence>"}"""


def usable(voice: Voice) -> bool:
    # Standard, generally available neural voices only. HD / Dragon voices (names
    # with ':', type NeuralHD) are priced differently and not on the free tier;
    # Preview voices can change or disappear, which ads that run for weeks cannot afford.
    return ":" not in voice.name and voice.status == "GA" and voice.kind == "Neural"


def display_name(voice: Voice) -> str:
    """'es-MX-DaliaNeural' -> 'Dalia'; 'en-US-AvaMultilingualNeural' -> 'Ava Multilingual'."""
    short = voice.name[len(voice.locale) + 1:] if voice.name.startswith(voice.locale + "-") else voice.name
    short = short.removesuffix("Neural")
    return short.replace("Multilingual", " Multilingual").strip() or voice.name


class Catalog:
    def __init__(self, engine: TTSEngine, cache_path: Path, ttl_s: float = CATALOG_TTL_S):
        self.engine = engine
        self.cache_path = cache_path
        self.ttl_s = ttl_s
        self._voices: dict[str, Voice] | None = None
        self._loaded_at = 0.0
        self._lock = threading.Lock()

    def _load(self) -> dict[str, Voice]:
        rows = None
        if self.cache_path.is_file() and time.time() - self.cache_path.stat().st_mtime < self.ttl_s:
            rows = json.loads(self.cache_path.read_text(encoding="utf-8"))
        if rows is None:
            try:
                voices = self.engine.list_voices()
                rows = [{"name": v.name, "locale": v.locale, "gender": v.gender, "language": v.language,
                         "styles": list(v.styles), "personalities": list(v.personalities),
                         "status": v.status, "kind": v.kind} for v in voices]
                self.cache_path.parent.mkdir(parents=True, exist_ok=True)
                self.cache_path.write_text(json.dumps(rows, ensure_ascii=False), encoding="utf-8")
            except Exception:
                # Service down: an old list is better than none.
                if not self.cache_path.is_file():
                    raise
                rows = json.loads(self.cache_path.read_text(encoding="utf-8"))
        voices = [Voice(r["name"], r["locale"], r["gender"], r["language"], tuple(r.get("styles") or ()),
                        tuple(r.get("personalities") or ()), r.get("status") or "GA", r.get("kind") or "Neural")
                  for r in rows]
        return {v.name: v for v in voices if usable(v)}

    def voices(self) -> dict[str, Voice]:
        with self._lock:
            if self._voices is None or time.time() - self._loaded_at > self.ttl_s:
                self._voices = self._load()
                self._loaded_at = time.time()
            return self._voices

    def get(self, name: str) -> Voice | None:
        return self.voices().get(name)

    def grouped(self) -> list[dict]:
        by_locale: dict[str, list[Voice]] = {}
        for v in self.voices().values():
            by_locale.setdefault(v.locale, []).append(v)
        groups = []
        for locale, voices in by_locale.items():
            primary = locale.split("-")[0].lower()
            groups.append({
                "locale": locale,
                "language": voices[0].language,
                "vi": VI_NAMES.get(primary, ""),
                "popular": POPULAR.index(locale) if locale in POPULAR else None,
                "voices": [{"name": v.name, "label": display_name(v), "gender": v.gender,
                            "tags": list(v.personalities)}
                           for v in sorted(voices, key=lambda v: (v.gender != "Female", display_name(v)))],
            })
        groups.sort(key=lambda g: (g["popular"] is None, g["popular"] or 0, g["language"]))
        return groups


class Previews:
    """One cached sample clip per voice. The sample sentence is translated once per
    locale by the LLM and kept in texts.json."""

    def __init__(self, engine: TTSEngine, folder: Path, llm_factory: Callable[[], transcreate.LLM]):
        self.engine = engine
        self.folder = folder
        self.llm_factory = llm_factory
        self._lock = threading.Lock()
        self._voice_locks: dict[str, threading.Lock] = {}

    def _texts_path(self) -> Path:
        return self.folder / "texts.json"

    def sample_text(self, voice: Voice) -> str:
        if voice.locale.lower().startswith("en-"):
            return PREVIEW_EN
        path = self._texts_path()
        with self._lock:
            texts = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}
            if voice.locale in texts:
                return texts[voice.locale]
        try:
            out = self.llm_factory().json(PREVIEW_SYSTEM, json.dumps(
                {"locale": voice.locale, "language": voice.language, "sentence": PREVIEW_EN}, ensure_ascii=False))
            text = str(out.get("text", "")).strip() if isinstance(out, dict) else ""
        except Exception:
            text = ""
        if not text:
            return PREVIEW_EN    # not cached: try the translation again next time
        with self._lock:
            texts = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}
            texts[voice.locale] = text
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(texts, ensure_ascii=False, indent=1), encoding="utf-8")
        return text

    def clip(self, voice: Voice) -> Path:
        with self._lock:
            lock = self._voice_locks.setdefault(voice.name, threading.Lock())
        with lock:
            out = self.folder / f"{voice.name}.wav"
            if not out.is_file():
                wav, _ = Synth(self.engine, self.folder / "cache")(self.sample_text(voice), voice, 0)
                out.parent.mkdir(parents=True, exist_ok=True)
                out.write_bytes(wav.read_bytes())
            return out
