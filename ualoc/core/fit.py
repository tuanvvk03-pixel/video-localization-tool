"""Fit each dubbed line into the time slot of the line it replaces.

Order of preference, cheapest loss of quality first:
  1. it fits as spoken;
  2. speak up to SOFT_RATE % faster;
  3. have the line rewritten shorter (up to MAX_SHORTEN rounds);
  4. speak up to HARD_RATE % faster;
  5. squeeze the audio to the slot and flag the line for a human.
The output video always keeps the source length: a line never runs into the next one.

A line that fills too little of its slot is the opposite problem: on a presenter
ad the lips keep moving after the voice has stopped. Such a line is spoken up to
MAX_SLOW % slower, which is not audible, to close part of the gap.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from .asr import Line

SOFT_RATE = 15
HARD_RATE = 25
MAX_SHORTEN = 2
MAX_SLOW = 6          # % slower allowed for an under-filled line
UNDERFILL = 0.85      # below this share of the slot a line counts as under-filled
FILL_AIM = 0.92       # share of the slot a slowed line aims for
BORROW = 0.7          # share of the pause after a line it may run into
TAIL_GUARD_S = 0.05   # never end speech closer than this to the end of the video


@dataclass(frozen=True)
class Slot:
    id: int
    start: float
    end: float        # where the original speech ended
    max_end: float    # how far the dub may run

    @property
    def seconds(self) -> float:
        return self.max_end - self.start


def slots_for(lines: list[Line], duration: float) -> list[Slot]:
    slots = []
    for i, line in enumerate(lines):
        limit = lines[i + 1].start if i + 1 < len(lines) else duration - TAIL_GUARD_S
        pause = max(0.0, limit - line.end)
        max_end = min(limit, line.end + BORROW * pause) if i + 1 < len(lines) else max(line.end, limit)
        slots.append(Slot(line.id, line.start, line.end, max(max_end, line.end)))
    return slots


@dataclass
class Fitted:
    id: int
    text: str
    wav: Path
    duration: float
    slot_seconds: float
    natural_s: float = 0.0    # length of the final text at the voice's normal pace
    rate_pct: int = 0         # negative = spoken slower to fill the slot
    shortened: int = 0
    squeeze: float = 1.0      # > 1.0 when the audio had to be time-compressed
    status: str = "ok"        # ok | sped_up | squeezed

    @property
    def speed(self) -> float:
        """Overall speed relative to the voice's normal pace."""
        return (1 + self.rate_pct / 100) * self.squeeze

    @property
    def fill(self) -> float:
        return self.duration / self.slot_seconds if self.slot_seconds else 0.0


Synth = Callable[[str, int], tuple[Path, float]]          # (text, rate_pct) -> (wav, seconds)
Shorten = Callable[[str, int], str]                       # (text, max_chars) -> shorter text
Squeeze = Callable[[Path, float], tuple[Path, float]]     # (wav, factor) -> (wav, seconds)


def _rate_needed(duration: float, slot: float) -> int:
    return max(1, math.ceil((duration / slot - 1) * 100))


def _speed_up(text: str, slot: float, duration: float, synth: Synth, cap: int) -> tuple[Path, float, int] | None:
    """Raise the speaking rate until the line fits, never above `cap`. None if it can't."""
    rate = min(cap, _rate_needed(duration, slot))
    for _ in range(3):
        wav, d = synth(text, rate)
        if d <= slot:
            return wav, d, rate
        if rate >= cap:
            return None
        # TTS rate is not exactly linear in duration: nudge by what is still missing.
        rate = min(cap, rate + _rate_needed(d, slot))
    return None


def _fill_out(text: str, slot: float, wav: Path, duration: float, synth: Synth) -> tuple[Path, float, int]:
    """Speak an under-filled line a little slower, never past the slot."""
    if duration >= UNDERFILL * slot:
        return wav, duration, 0
    rate = max(-MAX_SLOW, math.floor((duration / (FILL_AIM * slot) - 1) * 100))
    slow_wav, slow_d = synth(text, rate)
    if slow_d <= slot:
        return slow_wav, slow_d, rate
    return wav, duration, 0


def fit_line(slot: Slot, text: str, *, synth: Synth, shorten: Shorten, squeeze: Squeeze) -> Fitted:
    w = slot.seconds
    shortened = 0
    while True:
        wav, d = synth(text, 0)
        if d <= w:
            wav2, d2, rate = _fill_out(text, w, wav, d, synth)
            return Fitted(slot.id, text, wav2, d2, w, natural_s=d, rate_pct=rate, shortened=shortened)
        if _rate_needed(d, w) <= SOFT_RATE:
            sped = _speed_up(text, w, d, synth, SOFT_RATE)
            if sped:
                return Fitted(slot.id, text, sped[0], sped[1], w, natural_s=d, rate_pct=sped[2],
                              shortened=shortened, status="sped_up")
        if shortened >= MAX_SHORTEN:
            break
        # Aim slightly under the slot so the shorter line fits at a normal pace.
        target = max(1, math.floor(len(text) * (w / d) * 0.95))
        new = shorten(text, target).strip()
        if not new or len(new) >= len(text):
            break
        text = new
        shortened += 1

    natural = d
    sped = _speed_up(text, w, d, synth, HARD_RATE)
    if sped:
        return Fitted(slot.id, text, sped[0], sped[1], w, natural_s=natural, rate_pct=sped[2],
                      shortened=shortened, status="sped_up")
    wav, d = synth(text, HARD_RATE)
    factor = d / w
    wav, d = squeeze(wav, factor)
    return Fitted(slot.id, text, wav, d, w, natural_s=natural, rate_pct=HARD_RATE, shortened=shortened,
                  squeeze=factor, status="squeezed")
