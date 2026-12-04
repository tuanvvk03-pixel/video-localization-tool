"""One source video -> one dubbed video per chosen voice (one voice = one language).

Shared work runs once per source and is cached in work_dir/shared:
  probe -> extract audio -> ASR -> group into lines -> check for a bed (-> Demucs).
Each language then runs in parallel in work_dir/<voice>:
  transcreate with a per-line budget -> TTS + fit each line -> voice track ->
  level match -> mix with the bed -> mux onto the untouched picture.
"""

from __future__ import annotations

import hashlib
import json
import math
import time
import traceback
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Callable

import numpy as np

from . import asr, audio, media, mix, naming, separate, transcreate
from .calibration import VoiceSpeeds
from .fit import SOFT_RATE, Fitted, fit_line, slots_for
from .tts import Synth, TTSEngine, Voice

LANG_WORKERS = 4
LINE_WORKERS = 3
LENGTHEN_BELOW = 0.80   # lines filling less of their slot get one fuller rewrite

Log = Callable[[str], None]


@dataclass
class Source:
    video: Path
    info: media.VideoInfo
    language: str
    lines: list[asr.Line]
    bed: np.ndarray | None
    bed_check: separate.BedCheck | None   # None when the original audio is muted
    reference_db: float
    seconds: dict[str, float] = field(default_factory=dict)


# What happens to the source soundtrack in the output.
MUTE = "mute"            # drop it entirely: the output carries only the new voice (default)
KEEP_BED = "keep-bed"    # keep music/SFX under the new voice (Demucs when a bed is found)
ORIGINAL_AUDIO_MODES = (MUTE, KEEP_BED)


def _write_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def prepare_source(video: Path, work_dir: Path, *, asr_model: str, log: Log,
                   original_audio: str = MUTE) -> Source:
    if original_audio not in ORIGINAL_AUDIO_MODES:
        raise ValueError(f"original_audio must be one of {ORIGINAL_AUDIO_MODES}")
    shared = work_dir / "shared"
    shared.mkdir(parents=True, exist_ok=True)
    seconds: dict[str, float] = {}

    t = time.perf_counter()
    info = media.probe(video)
    if not info.has_audio:
        raise media.MediaError(f"{video.name} has no audio track: nothing to localize")
    original = shared / "original.wav"
    asr_wav = shared / "asr16k.wav"
    if not original.is_file():
        media.extract_audio(video, original, sample_rate=audio.SAMPLE_RATE, channels=2)
    if not asr_wav.is_file():
        media.extract_audio(video, asr_wav, sample_rate=16_000, channels=1)
    seconds["extract"] = time.perf_counter() - t

    t = time.perf_counter()
    asr_json = shared / "asr.json"
    cached = json.loads(asr_json.read_text(encoding="utf-8")) if asr_json.is_file() else {}
    if cached.get("model") == asr_model:
        words, language = asr.words_from_json(cached["words"]), cached["language"]
        log(f"ASR: cached ({language})")
    else:
        words, language = asr.transcribe(asr_wav, model_size=asr_model)
        _write_json(asr_json, {"model": asr_model, "language": language, "words": asr.words_to_json(words)})
    lines = asr.group_lines(words)
    if not lines:
        raise RuntimeError(f"no speech found in {video.name}")
    _write_json(shared / "lines.json", [asdict(l) for l in lines])
    seconds["asr"] = time.perf_counter() - t
    log(f"ASR: {len(lines)} lines, {len(words)} words, language={language} ({seconds['asr']:.1f}s)")

    t = time.perf_counter()
    mono, sr = audio.read_mono(original)
    bed = None
    speech = mono
    check = None
    if original_audio == MUTE:
        log("Original audio: muted (output carries only the new voice)")
    else:
        check = separate.check_bed(mono, sr, lines, info.duration)
        log(f"Bed: {check.reason}")
    if check is not None and check.has_bed:
        bed_wav, vocals_wav = shared / "bed.wav", shared / "vocals.wav"
        if not (bed_wav.is_file() and vocals_wav.is_file()):
            vocals_stem, bed_stem = separate.separate(original, shared / "demucs")
            media.to_wav(bed_stem, bed_wav, sample_rate=audio.SAMPLE_RATE, channels=2)
            media.to_wav(vocals_stem, vocals_wav, sample_rate=audio.SAMPLE_RATE, channels=1)
        bed, _ = audio.read(bed_wav)
        speech, _ = audio.read_mono(vocals_wav)
    seconds["separate"] = time.perf_counter() - t
    reference_db = audio.active_level_db(speech, sr)
    return Source(video, info, language, lines, bed, check, reference_db, seconds)


def _script_key(source: Source, voice: Voice, llm: transcreate.LLM, glossary: list[str]) -> str:
    raw = json.dumps([[l.text, round(l.seconds, 2)] for l in source.lines]
                     + [voice.name, llm.model, glossary, transcreate.SYSTEM])
    return hashlib.sha1(raw.encode("utf-8")).hexdigest()[:16]


def localize_one(source: Source, voice: Voice, *, out_path: Path, work_dir: Path, engine: TTSEngine,
                 llm: transcreate.LLM, glossary: list[str], log: Log, speeds: VoiceSpeeds,
                 script: dict[int, str] | None = None, style_notes: str = "",
                 keep_text: bool = False) -> dict:
    """Dub one language. `script` (line id -> text) replaces transcreation, e.g. a
    script the UA edited or one written by a native translator. With `keep_text`
    its words are never rewritten: a line too long for its slot is spoken faster
    (then squeezed and flagged) instead of being shortened by the model."""
    lw = work_dir / voice.name
    seconds: dict[str, float] = {}
    slots = slots_for(source.lines, source.info.duration)
    cps, cps_source = speeds.chars_per_second(voice.name, voice.locale)
    briefs = [
        transcreate.LineBrief(l.id, l.text, s.seconds, max(6, math.floor(s.seconds * cps)))
        for l, s in zip(source.lines, slots)
    ]

    t = time.perf_counter()
    script_path = lw / "script.json"
    key = _script_key(source, voice, llm, glossary + [style_notes])
    cached = json.loads(script_path.read_text(encoding="utf-8")) if script_path.is_file() else {}
    # The cache holds the script as it stood after fitting (shortened lines included),
    # so a re-run makes no LLM calls and hits the TTS cache for every line. It is
    # rewritten only if the voice turns out to speak >10% differently than assumed.
    cache_ok = cached.get("key") == key and abs(float(cached.get("cps", 0)) - cps) <= 0.1 * cps
    if script is not None:
        missing = [l.id for l in source.lines if not str(script.get(l.id, "")).strip()]
        if missing:
            raise ValueError(f"script for {voice.locale} has no text for lines {missing}")
        texts = {l.id: str(script[l.id]).strip() for l in source.lines}
    elif cache_ok:
        texts = {int(k): v for k, v in cached["texts"].items()}
    else:
        texts = transcreate.transcreate(llm, briefs, language=voice.language, locale=voice.locale,
                                        glossary=glossary, style_notes=style_notes)
    seconds["transcreate"] = time.perf_counter() - t

    t = time.perf_counter()
    synth = Synth(engine, work_dir / "tts_cache")
    order = [l.id for l in source.lines]

    shorten_errors: list[str] = []

    def shorten_for(line_id: int):
        i = order.index(line_id)
        prev_text = texts.get(order[i - 1], "") if i > 0 else ""
        next_text = texts.get(order[i + 1], "") if i + 1 < len(order) else ""
        src = source.lines[i].text

        def shorten(text: str, max_chars: int) -> str:
            try:
                return transcreate.shorten(
                    llm, text=text, source=src, max_chars=max_chars, language=voice.language,
                    locale=voice.locale, previous=prev_text, next_line=next_text, glossary=glossary,
                )
            except Exception as exc:
                # Not fatal: the line falls through to a faster pace, flagged in the report.
                shorten_errors.append(f"line {line_id}: {str(exc)[:160]}")
                return text

        return shorten

    def keep(text: str, max_chars: int) -> str:
        return text    # same length: fit_line stops trying to shorten

    def run_line(slot, text: str | None = None) -> Fitted:
        return fit_line(
            slot, text if text is not None else texts[slot.id],
            synth=lambda text, rate: synth(text, voice, rate),
            shorten=keep if keep_text and script is not None else shorten_for(slot.id),
            squeeze=mix.squeeze,
        )

    with ThreadPoolExecutor(LINE_WORKERS) as pool:
        fitted = list(pool.map(run_line, slots))

    # Models write short when given a limit. Lines that still leave the presenter
    # talking in silence get one batched rewrite, kept only if it fills better.
    lengthened = 0
    if script is None and not cache_ok:
        # Shortened lines too: a rewrite aimed under the slot can overshoot and
        # leave a gap. The guard below keeps a new take only if it fills better.
        under = [f for f in fitted if f.fill < LENGTHEN_BELOW]
        if under:
            brief_by_id = {b.id: b for b in briefs}
            try:
                longer = transcreate.lengthen(
                    llm,
                    [transcreate.Lengthen(f.id, brief_by_id[f.id].source, f.text, brief_by_id[f.id].target_chars)
                     for f in under],
                    script={f.id: f.text for f in fitted}, language=voice.language, locale=voice.locale,
                    glossary=glossary,
                )
            except Exception as exc:
                shorten_errors.append(f"lengthen: {str(exc)[:160]}")
                longer = {}
            retry = [f for f in under if len(longer.get(f.id, "")) > len(f.text)]
            slot_by_id = {s.id: s for s in slots}
            with ThreadPoolExecutor(LINE_WORKERS) as pool:
                refits = list(pool.map(lambda f: run_line(slot_by_id[f.id], longer[f.id]), retry))
            index = {f.id: i for i, f in enumerate(fitted)}
            for old, new in zip(retry, refits):
                if new.fill > old.fill and new.speed <= 1 + SOFT_RATE / 100 + 1e-9:
                    fitted[index[old.id]] = new
                    texts[old.id] = new.text
                    lengthened += 1
    seconds["tts_fit"] = time.perf_counter() - t
    if script is None:
        _write_json(script_path, {"key": key, "cps": cps, "texts": {f.id: f.text for f in fitted}})

    t = time.perf_counter()
    track = mix.voice_track(fitted, slots, source.info.duration)
    track, gain_db = mix.match_level(track, source.reference_db)
    mix_wav = lw / "mix.wav"
    audio.write(mix_wav, mix.mix(track, source.bed), audio.SAMPLE_RATE)
    mix.mux(source.video, mix_wav, out_path)
    out_info = media.probe(out_path)
    seconds["mix_render"] = time.perf_counter() - t

    by_slot = {s.id: s for s in slots}
    rows = []
    for line, f in zip(source.lines, fitted):
        rows.append({
            "id": line.id, "start": round(line.start, 3), "slot_s": round(by_slot[f.id].seconds, 3),
            "source": line.text, "text": f.text, "chars": len(f.text), "target_chars": briefs[line.id - 1].target_chars,
            "tts_s": round(f.duration, 3), "fill": round(f.fill, 3), "rate_pct": f.rate_pct,
            "squeeze": round(f.squeeze, 3), "speed": round(f.speed, 3), "shortened": f.shortened,
            "status": f.status,
        })
    _write_json(lw / "lines.json", rows)
    chars = sum(len(f.text) for f in fitted)
    natural = sum(f.natural_s for f in fitted)
    measured_cps = chars / natural if natural > 0 else None
    if measured_cps:
        speeds.record(voice.name, measured_cps, chars)
    result = {
        "voice": voice.name, "locale": voice.locale, "language": voice.language,
        "output": str(out_path), "duration_s": round(out_info.duration, 3),
        "duration_diff_ms": round((out_info.duration - source.info.duration) * 1000, 1),
        "lines": len(fitted),
        "ok": sum(f.status == "ok" for f in fitted),
        "sped_up": sum(f.status == "sped_up" for f in fitted),
        "squeezed": sum(f.status == "squeezed" for f in fitted),
        "shortened": sum(f.shortened > 0 for f in fitted),
        "lengthened": lengthened,
        "max_speed": round(max(f.speed for f in fitted), 3),
        "share_le_115": round(sum(f.speed <= 1.15 + 1e-9 for f in fitted) / len(fitted), 3),
        "slowed": sum(f.rate_pct < 0 for f in fitted),
        "min_fill": round(min(f.fill for f in fitted), 3),
        "mean_fill": round(sum(f.fill for f in fitted) / len(fitted), 3),
        "gain_db": round(gain_db, 1),
        "cps_assumed": cps, "cps_assumed_from": cps_source,
        "cps_measured": round(measured_cps, 2) if measured_cps else None,
        "tts_calls": synth.calls, "tts_chars": synth.chars,
        "script": ("edited" if keep_text else "given") if script is not None else "transcreated",
        "shorten_errors": shorten_errors,
        "seconds": {k: round(v, 1) for k, v in seconds.items()},
    }
    if shorten_errors:
        log(f"{voice.locale:<6} WARNING: {len(shorten_errors)} line(s) could not be shortened: {shorten_errors[0]}")
    log(
        f"{voice.locale:<6} done: {result['ok']} ok, {result['sped_up']} sped up, {result['squeezed']} squeezed, "
        f"{result['shortened']} shortened, {lengthened} lengthened, max x{result['max_speed']}, "
        f"fill {result['min_fill']:.0%}-"
        f"{result['mean_fill']:.0%} -> {out_path.name}"
    )
    return result


class Cancelled(RuntimeError):
    pass


Event = Callable[[dict], None]


def localize(video: Path, voices: list[Voice], *, out_dir: Path, work_dir: Path, engine: TTSEngine,
             llm: transcreate.LLM, glossary: list[str] | None = None, asr_model: str = "small",
             scripts: dict[str, dict[int, str]] | None = None, speeds_path: Path | None = None,
             original_audio: str = MUTE, style_notes: str = "", log: Log = print,
             on_event: Event | None = None,
             should_cancel: Callable[[], bool] | None = None,
             keep_script_text: bool = False, all_locales: list[str] | None = None) -> dict:
    """Dub `video` once per voice.

    `scripts` maps a locale (or voice name) to a ready script for that language;
    with `keep_script_text` those scripts are spoken word for word (see localize_one).
    `all_locales` names every language of the batch when only some of them run now
    (a re-run of one language), so output names stay the same as in the full run.
    `speeds_path` stores measured voice speeds; it should be shared by all videos.
    `on_event` receives progress dicts: {"stage": "source", "status": ...} and
    {"voice": name, "status": "running" | "done" | "failed" | "cancelled", ...}.
    `should_cancel` is polled before each language starts.
    """
    started = time.perf_counter()
    glossary = glossary or []
    emit = on_event or (lambda event: None)
    cancelled = should_cancel or (lambda: False)
    speeds = VoiceSpeeds(speeds_path or work_dir.parent / "voice_speeds.json")
    emit({"stage": "source", "status": "running"})
    source = prepare_source(video, work_dir, asr_model=asr_model, log=log, original_audio=original_audio)
    emit({"stage": "source", "status": "done", "language": source.language, "lines": len(source.lines)})
    locales = list(all_locales or []) + [v.locale for v in voices if v.locale not in (all_locales or [])]
    jobs = []
    for voice in voices:
        label = naming.target_label(voice.locale, voice.language_short, locales)
        stem = naming.output_stem(video.stem, source.language, label, voice.locale)
        jobs.append((voice, out_dir / f"{stem}{video.suffix or '.mp4'}"))

    def run(job):
        voice, out_path = job
        if cancelled():
            emit({"voice": voice.name, "status": "cancelled"})
            return {"voice": voice.name, "locale": voice.locale, "error": "cancelled"}
        emit({"voice": voice.name, "status": "running"})
        try:
            script = (scripts or {}).get(voice.name) or (scripts or {}).get(voice.locale)
            result = localize_one(source, voice, out_path=out_path, work_dir=work_dir, engine=engine,
                                  llm=llm, glossary=glossary, log=log, speeds=speeds, script=script,
                                  style_notes=style_notes, keep_text=keep_script_text)
            emit({"voice": voice.name, "status": "done", "result": result})
            return result
        except Exception as exc:
            log(f"{voice.locale:<6} FAILED: {exc}")
            emit({"voice": voice.name, "status": "failed", "error": str(exc)})
            return {"voice": voice.name, "locale": voice.locale, "error": str(exc),
                    "traceback": traceback.format_exc()}

    with ThreadPoolExecutor(min(LANG_WORKERS, len(jobs))) as pool:
        results = list(pool.map(run, jobs))

    report = {
        "video": str(video), "duration_s": round(source.info.duration, 3),
        "source_language": source.language, "lines": [asdict(l) for l in source.lines],
        "original_audio": original_audio,
        "bed": asdict(source.bed_check) if source.bed_check else None,
        "reference_db": round(source.reference_db, 1),
        "tts_engine": engine.name, "llm_model": llm.model,
        "llm": {"calls": llm.calls, "input_tokens": llm.input_tokens, "output_tokens": llm.output_tokens},
        "shared_seconds": {k: round(v, 1) for k, v in source.seconds.items()},
        "total_seconds": round(time.perf_counter() - started, 1),
        "languages": results,
    }
    # report.json is the latest run; reports/ keeps every run (a partial re-run of
    # one language must not erase the numbers of the full run before it).
    _write_json(work_dir / "report.json", report)
    _write_json(work_dir / "reports" / f"{time.strftime('%Y%m%d-%H%M%S')}.json", report)
    return report
