"""The pipeline end to end on a tiny video: real ffmpeg, fake TTS and model, cached ASR."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

import numpy as np
import pytest

from ualoc.core import audio, media, pipeline, transcreate
from ualoc.core.tts import Voice

DALIA = Voice("es-MX-DaliaNeural", "es-MX", "Female", "Spanish (Mexico)")
LONG = "Esta frase es demasiado larga para caber en su sitio"   # ~3.6 s for a ~1.5 s slot


class LengthTTS:
    """Speech as long as the text: 70 ms per character at the normal pace."""
    name = "fake-len"

    def __init__(self):
        self.texts: list[str] = []

    def list_voices(self):
        return []

    def synthesize(self, text, voice, rate_pct, out_wav):
        self.texts.append(text)
        seconds = max(0.2, 0.07 * len(text)) / (1 + rate_pct / 100)
        t = np.arange(int(seconds * audio.SAMPLE_RATE)) / audio.SAMPLE_RATE
        audio.write(out_wav, 0.3 * np.sin(2 * np.pi * 220 * t), audio.SAMPLE_RATE)


class ScriptLLM:
    model = "fake"

    def __init__(self):
        self.calls = self.input_tokens = self.output_tokens = 0
        self.systems: list[str] = []

    def json(self, system, user):
        self.calls += 1
        self.systems.append(system)
        data = json.loads(user)
        if system == transcreate.SYSTEM:
            return {"lines": [{"id": l["id"], "text": "Hola amigo"} for l in data["lines"]]}
        if system == transcreate.SHORTEN_SYSTEM:
            return {"text": data["line_to_shorten"][: data["max_chars"]]}
        return {"lines": []}


@pytest.fixture
def source(tmp_path):
    try:
        ffmpeg = media.ffmpeg()
        media.ffprobe()
    except media.MediaError:
        pytest.skip("ffmpeg/ffprobe not found (PATH or FFMPEG_BIN / FFPROBE_BIN)")
    video = tmp_path / "V1_English.mp4"
    subprocess.run([ffmpeg, "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=blue:s=64x112:d=4",
                    "-f", "lavfi", "-i", "sine=frequency=300:duration=4", "-shortest",
                    "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", str(video)],
                   check=True, stdin=subprocess.DEVNULL)
    work = tmp_path / "work"
    (work / "shared").mkdir(parents=True)
    words = [{"start": 0.3, "end": 0.8, "text": " Hello"}, {"start": 0.8, "end": 1.3, "text": " there."},
             {"start": 2.0, "end": 2.6, "text": " Get"}, {"start": 2.6, "end": 3.2, "text": " it now."}]
    (work / "shared" / "asr.json").write_text(json.dumps({"model": "small", "language": "en", "words": words}))
    return video, work


def run(video, work, tmp_path, **kw):
    llm = ScriptLLM()
    engine = LengthTTS()
    report = pipeline.localize(video, [DALIA], out_dir=tmp_path / "out", work_dir=work, engine=engine, llm=llm,
                               speeds_path=tmp_path / "speeds.json", log=lambda m: None, **kw)
    return report, llm, engine


def test_edited_script_is_spoken_word_for_word(source, tmp_path):
    video, work = source
    script = {1: LONG, 2: "¡Descárgala ya!"}
    report, llm, engine = run(video, work, tmp_path, scripts={DALIA.name: script}, keep_script_text=True)
    result = report["languages"][0]
    assert "error" not in result, result
    assert llm.calls == 0                                    # no transcreation, no shortening, no lengthening
    rows = json.loads((work / DALIA.name / "lines.json").read_text(encoding="utf-8"))
    assert [r["text"] for r in rows] == [LONG, "¡Descárgala ya!"]
    assert rows[0]["status"] == "squeezed" and rows[0]["shortened"] == 0
    assert result["script"] == "edited" and result["squeezed"] == 1
    assert abs(result["duration_diff_ms"]) < 100              # still exactly as long as the source


def test_given_script_without_keep_is_still_shortened(source, tmp_path):
    video, work = source
    report, llm, _ = run(video, work, tmp_path, scripts={DALIA.name: {1: LONG, 2: "¡Descárgala ya!"}})
    rows = json.loads((work / DALIA.name / "lines.json").read_text(encoding="utf-8"))
    assert transcreate.SHORTEN_SYSTEM in llm.systems
    assert len(rows[0]["text"]) < len(LONG) and rows[0]["shortened"] > 0
    assert report["languages"][0]["script"] == "given"


def test_output_names_follow_the_whole_batch(source, tmp_path):
    # Re-running one language of a job that also has es-ES must keep the "-MX" name.
    video, work = source
    report, *_ = run(video, work, tmp_path, all_locales=["es-MX", "es-ES"])
    assert Path(report["languages"][0]["output"]).name == "V1_Spanish-MX.mp4"
    report, *_ = run(video, work, tmp_path)
    assert Path(report["languages"][0]["output"]).name == "V1_Spanish.mp4"
