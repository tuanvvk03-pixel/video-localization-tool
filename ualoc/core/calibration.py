"""Remember how fast each voice really speaks.

The per-language table in `languages` is only a first guess, and voices of the
same language differ (measured on the demo: vi-VN-HoaiMy 15.8 chars/s against a
guess of 12.5). A budget that is too tight leaves the presenter's lips moving with
no sound, so every run records the speed it measured, and the next run with that
voice budgets from the measurement.
"""

from __future__ import annotations

import json
import threading
from pathlib import Path

from . import languages

_LOCK = threading.Lock()
# Weight of a new measurement against what is stored (a run is ~8 lines: noisy).
NEW_WEIGHT = 0.5


class VoiceSpeeds:
    def __init__(self, path: Path):
        self.path = path

    def _load(self) -> dict:
        try:
            return json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}

    def chars_per_second(self, voice_name: str, locale: str) -> tuple[float, str]:
        """(speed, where it came from: 'measured' | 'table')."""
        entry = self._load().get(voice_name)
        if entry and entry.get("cps"):
            return float(entry["cps"]), "measured"
        return languages.chars_per_second(locale), "table"

    def record(self, voice_name: str, cps: float, chars: int) -> None:
        if cps <= 0 or chars < 40:   # too little speech to trust
            return
        with _LOCK:
            data = self._load()
            old = data.get(voice_name)
            if old and old.get("cps"):
                cps = (1 - NEW_WEIGHT) * float(old["cps"]) + NEW_WEIGHT * cps
            data[voice_name] = {"cps": round(cps, 2), "runs": int((old or {}).get("runs", 0)) + 1}
            self.path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.path.with_suffix(".tmp")
            tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2, sort_keys=True), encoding="utf-8")
            tmp.replace(self.path)
