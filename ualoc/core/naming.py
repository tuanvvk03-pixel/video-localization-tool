"""Output file names that follow the team's convention.

"V55_English_9.mp4" dubbed into Spanish becomes "V55_Spanish_9.mp4": the source
language in the name is swapped for the target. If the name carries no language,
the target is appended: "promo.mp4" -> "promo_es-MX.mp4".
"""

from __future__ import annotations

import re

from . import languages

_SPLIT = re.compile(r"([_\-\s.]+)")


def _tokens_for(source_lang: str) -> set[str]:
    code = languages.primary(source_lang)
    tokens = {code.upper()}
    name = languages.english_name(code)
    if name:
        tokens |= {name.upper(), name[:3].upper()}
    return tokens


def target_label(locale: str, language_short: str, all_locales: list[str]) -> str:
    """'Spanish', or 'Spanish-MX' when the batch has more than one Spanish."""
    same_language = [l for l in all_locales if languages.primary(l) == languages.primary(locale)]
    if len(same_language) > 1 and "-" in locale:
        return f"{language_short}-{locale.split('-', 1)[1]}"
    return language_short


def output_stem(source_stem: str, source_lang: str, label: str, locale: str) -> str:
    parts = _SPLIT.split(source_stem)
    wanted = _tokens_for(source_lang)
    for i, part in enumerate(parts):
        if part.upper() in wanted:
            if part.isupper() and len(part) <= 3:
                parts[i] = locale.upper()           # "EN" -> "ES-MX"
            else:
                parts[i] = label.replace(" ", "")   # "English" -> "Spanish"
            return "".join(parts)
    return f"{source_stem}_{locale}"
