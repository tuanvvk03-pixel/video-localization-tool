"""Pure-logic tests: line grouping, slot budgets, the fit ladder, output names."""

from __future__ import annotations

from pathlib import Path

import numpy as np

from ualoc.core import asr, naming, separate
from ualoc.core.fit import HARD_RATE, MAX_SHORTEN, SOFT_RATE, Slot, fit_line, slots_for


def _words(spec):
    """spec: list of (start, end, text)."""
    return [asr.Word(s, e, t) for s, e, t in spec]


# --- grouping --------------------------------------------------------------

def test_group_lines_breaks_on_sentence_end_and_merges_across_short_pauses():
    words = _words([
        (17.56, 17.8, " Don't"), (17.8, 18.0, " say"), (18.0, 18.9, " warn you!"),
        (18.95, 19.4, " Before"), (19.4, 20.02, " hitting play,"),
        (20.36, 20.8, " don't"), (20.8, 23.2, " forget the volume."),
    ])
    lines = asr.group_lines(words)
    assert [l.text for l in lines] == [
        "Don't say warn you!",
        "Before hitting play, don't forget the volume.",
    ]
    assert lines[1].start == 18.95 and lines[1].end == 23.2


def test_group_lines_breaks_on_long_pause_without_punctuation():
    lines = asr.group_lines(_words([(0, 1, " hello"), (2, 3, " world")]))
    assert [l.text for l in lines] == ["hello", "world"]


def test_group_lines_splits_long_sentence_at_a_comma():
    words = _words([(0, 3, " one two three"), (3, 6.5, " four five,"), (6.6, 8, " six.")])
    assert [l.text for l in asr.group_lines(words)] == ["one two three four five,", "six."]


# --- slots -----------------------------------------------------------------

def test_slots_borrow_part_of_the_pause_and_stop_before_the_video_ends():
    lines = [asr.Line(1, 0.0, 2.0, "a"), asr.Line(2, 3.0, 5.0, "b")]
    s1, s2 = slots_for(lines, duration=6.0)
    assert abs(s1.max_end - 2.7) < 1e-9          # 70% of the 1 s pause
    assert abs(s2.max_end - 5.95) < 1e-9         # up to the tail guard
    assert s2.max_end < 6.0


# --- fit ladder ------------------------------------------------------------

class FakeVoice:
    """Speaks 10 chars/s; rate_pct speeds it up linearly."""

    def __init__(self):
        self.calls = []

    def synth(self, text, rate):
        self.calls.append((text, rate))
        return Path(f"{len(text)}_{rate}.wav"), len(text) / 10 / (1 + rate / 100)


def _no_shorten(text, max_chars):
    raise AssertionError("should not shorten")


def _no_squeeze(wav, factor):
    raise AssertionError("should not squeeze")


SLOT = Slot(1, 0.0, 2.0, 2.0)  # 2 s = 20 chars at normal pace


def test_fits_as_spoken():
    v = FakeVoice()
    f = fit_line(SLOT, "x" * 18, synth=v.synth, shorten=_no_shorten, squeeze=_no_squeeze)
    assert f.status == "ok" and f.rate_pct == 0


def test_small_overflow_is_spoken_faster_not_rewritten():
    v = FakeVoice()
    f = fit_line(SLOT, "x" * 22, synth=v.synth, shorten=_no_shorten, squeeze=_no_squeeze)  # needs +10%
    assert f.status == "sped_up" and 0 < f.rate_pct <= SOFT_RATE and f.duration <= 2.0


def test_large_overflow_is_rewritten_shorter_first():
    v = FakeVoice()
    asked = []

    def shorten(text, max_chars):
        asked.append(max_chars)
        return "y" * max_chars

    f = fit_line(SLOT, "x" * 30, synth=v.synth, shorten=shorten, squeeze=_no_squeeze)
    assert asked == [19]                       # 30 * (2.0 / 3.0) * 0.95
    assert f.status == "ok" and f.shortened == 1 and f.text == "y" * 19


def test_hard_rate_when_shortening_does_not_help():
    v = FakeVoice()
    f = fit_line(SLOT, "x" * 24, synth=v.synth, shorten=lambda t, n: t, squeeze=_no_squeeze)  # +20%
    assert f.status == "sped_up" and SOFT_RATE < f.rate_pct <= HARD_RATE


def test_squeezed_and_flagged_as_last_resort():
    v = FakeVoice()
    squeezed = []

    def squeeze(wav, factor):
        squeezed.append(factor)
        return wav, 2.0

    f = fit_line(SLOT, "x" * 40, synth=v.synth, shorten=lambda t, n: t[:-1], squeeze=squeeze)
    assert f.shortened == MAX_SHORTEN
    assert f.status == "squeezed" and squeezed and squeezed[0] > 1.0
    assert f.speed > 1 + HARD_RATE / 100


# --- bed check -------------------------------------------------------------

def test_bed_check_tells_silent_pauses_from_music():
    sr = 1000
    lines = [asr.Line(1, 1.0, 2.0, "a"), asr.Line(2, 3.0, 4.0, "b")]
    rng = np.random.default_rng(0)
    silent = rng.normal(0, 1e-5, 5 * sr).astype(np.float32)
    music = rng.normal(0, 0.05, 5 * sr).astype(np.float32)
    assert not separate.check_bed(silent, sr, lines, 5.0).has_bed
    assert separate.check_bed(music, sr, lines, 5.0).has_bed


# --- naming ----------------------------------------------------------------

def test_output_name_swaps_the_language_word():
    assert naming.output_stem("V55_English_9", "en", "Spanish", "es-MX") == "V55_Spanish_9"


def test_output_name_swaps_a_language_code():
    assert naming.output_stem("V55_EN_9", "en", "German", "de-DE") == "V55_DE-DE_9"


def test_output_name_appends_when_no_language_in_name():
    assert naming.output_stem("promo-final", "en", "Japanese", "ja-JP") == "promo-final_ja-JP"


def test_label_adds_region_only_when_the_language_repeats():
    assert naming.target_label("es-MX", "Spanish", ["es-MX", "de-DE"]) == "Spanish"
    assert naming.target_label("es-MX", "Spanish", ["es-MX", "es-ES"]) == "Spanish-MX"


def test_under_filled_line_is_spoken_slightly_slower():
    from ualoc.core.fit import MAX_SLOW

    v = FakeVoice()
    f = fit_line(SLOT, "x" * 14, synth=v.synth, shorten=_no_shorten, squeeze=_no_squeeze)  # fills 70%
    assert f.status == "ok" and f.rate_pct == -MAX_SLOW
    assert f.natural_s == 1.4 and 1.4 < f.duration <= 2.0


def test_well_filled_line_keeps_its_natural_pace():
    v = FakeVoice()
    f = fit_line(SLOT, "x" * 18, synth=v.synth, shorten=_no_shorten, squeeze=_no_squeeze)  # fills 90%
    assert f.rate_pct == 0 and len(v.calls) == 1


# --- voice speed calibration ----------------------------------------------

def test_voice_speeds_start_from_the_table_then_learn(tmp_path):
    from ualoc.core import languages
    from ualoc.core.calibration import VoiceSpeeds

    speeds = VoiceSpeeds(tmp_path / "speeds.json")
    assert speeds.chars_per_second("vi-VN-HoaiMyNeural", "vi-VN") == (languages.chars_per_second("vi-VN"), "table")
    speeds.record("vi-VN-HoaiMyNeural", 16.0, chars=300)
    assert speeds.chars_per_second("vi-VN-HoaiMyNeural", "vi-VN") == (16.0, "measured")
    speeds.record("vi-VN-HoaiMyNeural", 14.0, chars=300)
    assert speeds.chars_per_second("vi-VN-HoaiMyNeural", "vi-VN")[0] == 15.0
    speeds.record("vi-VN-HoaiMyNeural", 99.0, chars=10)   # too little speech: ignored
    assert speeds.chars_per_second("vi-VN-HoaiMyNeural", "vi-VN")[0] == 15.0


# --- transcreation reply handling -----------------------------------------

class FakeLLM:
    model = "fake"

    def __init__(self, reply):
        self.reply = reply
        self.sent = []

    def json(self, system, user):
        import json as _json

        self.sent.append(_json.loads(user))
        return self.reply


def test_transcreate_sends_budgets_and_maps_ids():
    from ualoc.core import transcreate

    llm = FakeLLM({"lines": [{"id": 1, "text": " Hola "}, {"id": 2, "text": "Adiós"}]})
    briefs = [transcreate.LineBrief(1, "Hi", 1.0, 20), transcreate.LineBrief(2, "Bye", 1.0, 10)]
    out = transcreate.transcreate(llm, briefs, language="Spanish (Mexico)", locale="es-MX", glossary=["MyApp"])
    assert out == {1: "Hola", 2: "Adiós"}
    sent = llm.sent[0]
    assert sent["glossary"] == ["MyApp"]
    assert sent["lines"][0]["target_chars"] == 20 and sent["lines"][0]["max_chars"] == 22


def test_transcreate_rejects_a_reply_with_missing_lines():
    import pytest

    from ualoc.core import transcreate

    llm = FakeLLM({"lines": [{"id": 1, "text": "Hola"}]})
    briefs = [transcreate.LineBrief(1, "Hi", 1.0, 20), transcreate.LineBrief(2, "Bye", 1.0, 10)]
    with pytest.raises(transcreate.LLMError, match=r"\[2\]"):
        transcreate.transcreate(llm, briefs, language="Spanish", locale="es-MX")


# --- Azure rate limit --------------------------------------------------------

def test_rate_limiter_holds_calls_to_the_window():
    from ualoc.core.tts import RateLimiter

    now = [0.0]
    slept = []

    def sleep(s):
        slept.append(s)
        now[0] += s

    lim = RateLimiter(3, window_s=60.0, clock=lambda: now[0], sleep=sleep)
    assert [lim.acquire() for _ in range(3)] == [0.0, 0.0, 0.0]
    now[0] = 10.0
    waited = lim.acquire()                     # 4th call must wait for the 1st to age out
    assert 49.9 < waited < 50.2 and now[0] >= 60.0


# --- lengthen ----------------------------------------------------------------

def test_lengthen_returns_only_lines_it_was_asked_for():
    from ualoc.core import transcreate

    llm = FakeLLM({"lines": [{"id": 2, "text": "Te enseño cómo se hace"}, {"id": 9, "text": "extra"}]})
    out = transcreate.lengthen(
        llm, [transcreate.Lengthen(2, "Let me show you how.", "Te enseño.", 22)],
        script={1: "¿Quieres?", 2: "Te enseño."}, language="Spanish", locale="es-MX",
    )
    assert out == {2: "Te enseño cómo se hace"}
    assert llm.sent[0]["lines_to_lengthen"][0]["target_chars"] == 22


# --- settings file -------------------------------------------------------------

def test_env_file_wins_over_a_stale_environment(tmp_path, monkeypatch):
    from ualoc.config import load_env_file

    env = tmp_path / ".env"
    env.write_text("# comment\nOPENAI_API_KEY=sk-new\nAZURE_SPEECH_KEY=\nAZURE_SPEECH_REGION = southeastasia\n",
                   encoding="utf-8")
    monkeypatch.setenv("OPENAI_API_KEY", "sk-stale")
    monkeypatch.delenv("UALOC_ENV_FILE", raising=False)
    monkeypatch.delenv("AZURE_SPEECH_REGION", raising=False)
    assert load_env_file(env) == ["OPENAI_API_KEY", "AZURE_SPEECH_REGION"]   # empty values skipped
    import os
    assert os.environ["OPENAI_API_KEY"] == "sk-new" and os.environ["AZURE_SPEECH_REGION"] == "southeastasia"


def test_env_file_inline_comments_and_quotes(tmp_path, monkeypatch):
    from ualoc.config import load_env_file

    env = tmp_path / ".env"
    env.write_text("CF_ACCESS_AUD=          # fill in at step 4.4\n"
                   "UALOC_DATA_DIR=D:\\ualoc_data   # biggest drive\n"
                   "UALOC_X='a # b'\nUALOC_Y=abc#def\n", encoding="utf-8")
    for name in ("CF_ACCESS_AUD", "UALOC_DATA_DIR", "UALOC_X", "UALOC_Y", "UALOC_ENV_FILE"):
        monkeypatch.delenv(name, raising=False)
    assert load_env_file(env) == ["UALOC_DATA_DIR", "UALOC_X", "UALOC_Y"]     # the AUD stays unset
    import os
    assert os.environ["UALOC_DATA_DIR"] == "D:\\ualoc_data"
    assert os.environ["UALOC_X"] == "a # b" and os.environ["UALOC_Y"] == "abc#def"
