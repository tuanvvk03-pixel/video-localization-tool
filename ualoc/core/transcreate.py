"""Rewrite the ad script in a target language so that each line fits its time slot.

This is transcreation, not translation: the model writes what a native speaker
would say in a UGC-style ad, under a character budget per line. Lines that still
come out too long after TTS are sent back one at a time to be shortened.
"""

from __future__ import annotations

import json
import os
import re
import threading
from dataclasses import dataclass


class LLMError(RuntimeError):
    pass


DEFAULT_MODEL = "gpt-5.4"


class LLM:
    """OpenAI Responses API returning JSON. Counts calls for the run report."""

    def __init__(self, model: str | None = None, api_key: str | None = None):
        from openai import OpenAI

        key = (api_key or os.environ.get("OPENAI_API_KEY") or "").strip()
        if not key:
            raise LLMError("OPENAI_API_KEY is not set")
        self.client = OpenAI(api_key=key)
        self.model = model or os.environ.get("UALOC_LLM_MODEL") or os.environ.get("OPENAI_TRANSLATION_MODEL") or DEFAULT_MODEL
        self.calls = 0
        self.input_tokens = 0
        self.output_tokens = 0
        self._lock = threading.Lock()

    def json(self, system: str, user: str) -> dict:
        last_error = ""
        for _ in range(2):
            resp = self.client.responses.create(model=self.model, instructions=system, input=user)
            usage = getattr(resp, "usage", None)
            with self._lock:
                self.calls += 1
                self.input_tokens += int(getattr(usage, "input_tokens", 0) or 0)
                self.output_tokens += int(getattr(usage, "output_tokens", 0) or 0)
            text = (getattr(resp, "output_text", None) or "").strip()
            text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text)
            try:
                return json.loads(text)
            except json.JSONDecodeError:
                last_error = text[:300]
        raise LLMError(f"model did not return JSON: {last_error!r}")


SYSTEM = """You localize the voice-over of short vertical video ads for mobile apps that run on Meta (Facebook, Instagram Reels).

Rewrite every line in the target language the way a native speaker would really say it in a UGC-style ad. Keep the meaning, the hook, the emotion and the call to action, but do not translate word for word: use natural, spoken, idiomatic phrasing for that market.

Each line is dubbed over a fixed time slot while the presenter is on screen talking, so length matters both ways:
- target_chars is the length that fills the slot at a natural pace: write close to it. A line much shorter leaves the presenter's lips moving with no sound, which looks broken.
- Never exceed max_chars (spaces count).

Keep app names, brand names and every glossary term exactly as given. No hashtags, emojis, quotation marks or stage directions.

If style_notes are given (written by the marketer, possibly in Vietnamese), follow them for tone, register and forms of address, e.g. which pronouns the presenter uses for herself and the viewer.

Return only JSON: {"lines": [{"id": <id>, "text": "<line>"}]} with exactly the ids you were given, in the same order."""

SHORTEN_SYSTEM = """You edit the voice-over of a short mobile app video ad that runs on Meta.

One line is too long for its time slot. Rewrite it in the same language so it has at most max_chars characters (spaces count), keeping its meaning and punch, and still flowing naturally between the previous and next lines. Keep app names, brand names and glossary terms exactly as given.

Return only JSON: {"text": "<line>"}"""


LENGTHEN_SYSTEM = """You edit the voice-over of a short mobile app video ad that runs on Meta.

Some lines are too short for their time slot: the presenter keeps talking on screen after the voice has stopped. Rewrite each of them in the same language so it comes close to its target_chars (spaces count), by phrasing it more fully and naturally, the way a native speaker would say it in a UGC-style ad. Do not add new facts, promises or claims. Keep app names, brand names and glossary terms exactly as given. It must still flow with the lines around it.

Return only JSON: {"lines": [{"id": <id>, "text": "<line>"}]} with exactly the ids you were given."""

# A slot is budgeted at the voice's natural pace (target); the line may run up to
# this much longer, because speaking up to 15% faster still sounds natural.
MAX_OVER_TARGET = 1.10


@dataclass(frozen=True)
class LineBrief:
    id: int
    source: str
    seconds: float
    target_chars: int

    @property
    def max_chars(self) -> int:
        return max(self.target_chars + 1, int(self.target_chars * MAX_OVER_TARGET))


def transcreate(llm: LLM, lines: list[LineBrief], *, language: str, locale: str,
                glossary: list[str] | None = None, style_notes: str = "") -> dict[int, str]:
    payload = {
        "target_language": language,
        "locale": locale,
        "glossary": glossary or [],
        "style_notes": style_notes.strip(),
        "lines": [
            {"id": b.id, "source": b.source, "seconds": round(b.seconds, 2),
             "target_chars": b.target_chars, "max_chars": b.max_chars}
            for b in lines
        ],
    }
    out = llm.json(SYSTEM, json.dumps(payload, ensure_ascii=False))
    items = out.get("lines") if isinstance(out, dict) else None
    if not isinstance(items, list):
        raise LLMError(f"transcreation for {locale}: no 'lines' list in the reply")
    texts = {int(it["id"]): str(it["text"]).strip() for it in items if isinstance(it, dict) and "id" in it}
    missing = [b.id for b in lines if not texts.get(b.id)]
    if missing:
        raise LLMError(f"transcreation for {locale}: lines {missing} missing from the reply")
    return texts


@dataclass(frozen=True)
class Lengthen:
    id: int
    source: str
    text: str
    target_chars: int


def lengthen(llm: LLM, items: list[Lengthen], *, script: dict[int, str], language: str, locale: str,
             glossary: list[str] | None = None) -> dict[int, str]:
    """Rewrite under-filled lines fuller, all in one call. Returns only the lines it got back."""
    payload = {
        "language": language,
        "locale": locale,
        "glossary": glossary or [],
        "whole_script": [{"id": i, "text": t} for i, t in sorted(script.items())],
        "lines_to_lengthen": [
            {"id": it.id, "source_line_meaning": it.source, "current_text": it.text,
             "current_chars": len(it.text), "target_chars": it.target_chars}
            for it in items
        ],
    }
    out = llm.json(LENGTHEN_SYSTEM, json.dumps(payload, ensure_ascii=False))
    wanted = {it.id for it in items}
    lines = out.get("lines") if isinstance(out, dict) else None
    if not isinstance(lines, list):
        return {}
    return {
        int(x["id"]): str(x["text"]).strip()
        for x in lines
        if isinstance(x, dict) and int(x.get("id", -1)) in wanted and str(x.get("text", "")).strip()
    }


def shorten(llm: LLM, *, text: str, source: str, max_chars: int, language: str, locale: str,
            previous: str = "", next_line: str = "", glossary: list[str] | None = None) -> str:
    payload = {
        "language": language,
        "locale": locale,
        "glossary": glossary or [],
        "source_line_meaning": source,
        "previous_line": previous,
        "line_to_shorten": text,
        "next_line": next_line,
        "current_chars": len(text),
        "max_chars": max_chars,
    }
    out = llm.json(SHORTEN_SYSTEM, json.dumps(payload, ensure_ascii=False))
    new = str(out.get("text", "") if isinstance(out, dict) else "").strip()
    return new or text
