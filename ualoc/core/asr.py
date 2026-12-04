"""Speech recognition (faster-whisper) and grouping of words into dub lines.

A dub line is roughly one spoken sentence: the unit we transcreate, synthesize and
fit back into the source timing.
"""

from __future__ import annotations

import os
import threading
from dataclasses import asdict, dataclass
from pathlib import Path

SENTENCE_END = (".", "!", "?", "…", "。", "！", "？")
CLAUSE_END = (",", ";", ":", "，", "、", "；")


@dataclass(frozen=True)
class Word:
    start: float
    end: float
    text: str


@dataclass(frozen=True)
class Line:
    id: int
    start: float
    end: float
    text: str

    @property
    def seconds(self) -> float:
        return self.end - self.start


def transcribe(wav16k: Path, *, model_size: str = "small", language: str | None = None) -> tuple[list[Word], str]:
    """Return (words with timestamps, detected language code).

    Uses the GPU when one works. A GPU that is present but unusable (no CUDA
    libraries, a driver mismatch) only fails once inference starts, so the whole
    run is retried on the CPU in that case.
    """
    device = (os.environ.get("UALOC_ASR_DEVICE") or "auto").lower()
    if device in ("auto", "cuda") and _GPU_OK.get(model_size, True):
        model = _cached(model_size, "cuda")
        if model is not None:
            try:
                return _run(model, wav16k, language)
            except RuntimeError:
                if device == "cuda":
                    raise
                _GPU_OK[model_size] = False   # don't pay for the failed attempt again
                _MODELS.pop((model_size, "cuda"), None)
    return _run(_cached(model_size, "cpu"), wav16k, language)


# A long-running server transcribes many videos: load each model once.
_MODELS: dict[tuple[str, str], object] = {}
_GPU_OK: dict[str, bool] = {}
_MODELS_LOCK = threading.Lock()


def _cached(model_size: str, device: str):
    with _MODELS_LOCK:
        key = (model_size, device)
        if key not in _MODELS:
            model = _gpu_model(model_size) if device == "cuda" else _cpu_model(model_size)
            if model is None:
                return None
            _MODELS[key] = model
        return _MODELS[key]


def _cpu_model(model_size: str):
    from faster_whisper import WhisperModel

    return WhisperModel(model_size, device="cpu", compute_type="int8")


def _run(model, wav16k: Path, language: str | None) -> tuple[list[Word], str]:
    segments, info = model.transcribe(
        str(wav16k), word_timestamps=True, vad_filter=True, language=language, beam_size=5
    )
    words = [
        Word(float(w.start), float(w.end), w.word)
        for seg in segments
        for w in (seg.words or [])
        if w.word.strip()
    ]
    return words, str(info.language)


def _gpu_model(model_size: str):
    try:
        import ctranslate2
        from faster_whisper import WhisperModel

        if ctranslate2.get_cuda_device_count() == 0:
            return None
        # Older GPUs (Pascal) have no fast float16: try cheaper types before giving up.
        for compute_type in ("float16", "int8_float16", "int8"):
            try:
                return WhisperModel(model_size, device="cuda", compute_type=compute_type)
            except (ValueError, RuntimeError):
                continue
    except Exception:
        pass
    return None


def group_lines(words: list[Word], *, pause_s: float = 0.6, clause_break_s: float = 6.0,
                hard_max_s: float = 10.0) -> list[Line]:
    """Group words into sentence-sized lines.

    A line ends at sentence punctuation or at a pause of `pause_s`. Long sentences are
    split at a comma once they pass `clause_break_s`, and unconditionally at `hard_max_s`.
    """
    lines: list[Line] = []
    current: list[Word] = []

    def flush() -> None:
        if not current:
            return
        text = "".join(w.text for w in current).strip()
        lines.append(Line(len(lines) + 1, current[0].start, current[-1].end, " ".join(text.split())))
        current.clear()

    for word in words:
        if current and word.start - current[-1].end >= pause_s:
            flush()
        current.append(word)
        token = word.text.strip()
        span = current[-1].end - current[0].start
        if (
            token.endswith(SENTENCE_END)
            or (span >= clause_break_s and token.endswith(CLAUSE_END))
            or span >= hard_max_s
        ):
            flush()
    flush()
    return lines


def words_to_json(words: list[Word]) -> list[dict]:
    return [asdict(w) for w in words]


def words_from_json(raw: list[dict]) -> list[Word]:
    return [Word(float(w["start"]), float(w["end"]), str(w["text"])) for w in raw]
