"""Load secrets and settings from ualoc/.env (gitignored).

Values in the file win over the process environment on purpose: a stale key left
in the user's Windows environment (as happened on the dev machine) would otherwise
silently shadow the one the team put in the file.
"""

from __future__ import annotations

import os
import re
from pathlib import Path

DEFAULT_ENV_FILE = Path(__file__).resolve().parent / ".env"


def load_env_file(path: Path | None = None) -> list[str]:
    """Apply KEY=VALUE lines to os.environ. Returns the names set (never the values)."""
    path = Path(os.environ.get("UALOC_ENV_FILE") or path or DEFAULT_ENV_FILE)
    if not path.is_file():
        return []
    names = []
    for raw in path.read_text(encoding="utf-8-sig").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        name, value = line.split("=", 1)
        name, value = name.strip(), value.strip()
        if value[:1] in ('"', "'") and value.count(value[0]) >= 2:
            value = value[1:value.index(value[0], 1)]       # quoted: keep everything inside
        else:
            # "KEY=   # note" must mean empty, not the value "# note".
            value = re.split(r"(?:^|\s)#", value, maxsplit=1)[0].strip()
        if name and value:
            os.environ[name] = value
            names.append(name)
    return names
