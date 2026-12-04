"""Language facts the pipeline needs: names, and a first guess at speaking speed.

The speaking speed only seeds the transcreation budget. After the first TTS pass
the pipeline measures the chosen voice's real speed and uses that instead.
"""

from __future__ import annotations

# Approximate spoken characters per second (spaces included) at a neutral TTS rate.
# es, pt, de, ja, vi are measured on Microsoft neural voices (2026-12-04, demo ad);
# the rest are estimates that calibration.VoiceSpeeds replaces after one run.
_CHARS_PER_SECOND = {
    "en": 15.0, "es": 17.5, "pt": 16.5, "fr": 15.5, "it": 16.0, "de": 14.5, "nl": 14.5,
    "ru": 14.0, "uk": 14.0, "pl": 14.0, "cs": 14.0, "ro": 15.0, "tr": 14.0, "id": 15.0,
    "ms": 15.0, "fil": 15.0, "vi": 15.5, "th": 12.0, "ar": 12.5, "he": 12.5, "fa": 12.5,
    "hi": 13.5, "bn": 13.5, "ur": 13.0, "ja": 6.5, "ko": 7.0, "zh": 5.0, "yue": 5.0,
    "el": 14.0, "hu": 14.0, "sv": 14.5, "da": 14.5, "nb": 14.5, "fi": 14.0,
}
DEFAULT_CHARS_PER_SECOND = 14.0

# ISO 639-1 codes Whisper reports -> English name, used to find the source language
# in a file name ("V55_English_9" -> "V55_Spanish_9").
_ENGLISH_NAMES = {
    "en": "English", "es": "Spanish", "pt": "Portuguese", "fr": "French", "it": "Italian",
    "de": "German", "nl": "Dutch", "ru": "Russian", "uk": "Ukrainian", "pl": "Polish",
    "cs": "Czech", "ro": "Romanian", "tr": "Turkish", "id": "Indonesian", "ms": "Malay",
    "tl": "Filipino", "vi": "Vietnamese", "th": "Thai", "ar": "Arabic", "he": "Hebrew",
    "fa": "Persian", "hi": "Hindi", "bn": "Bengali", "ur": "Urdu", "ja": "Japanese",
    "ko": "Korean", "zh": "Chinese", "el": "Greek", "hu": "Hungarian", "sv": "Swedish",
    "da": "Danish", "no": "Norwegian", "fi": "Finnish",
}


def primary(locale: str) -> str:
    return locale.split("-")[0].lower()


def chars_per_second(locale: str) -> float:
    return _CHARS_PER_SECOND.get(primary(locale), DEFAULT_CHARS_PER_SECOND)


def english_name(code: str) -> str | None:
    return _ENGLISH_NAMES.get(primary(code))
