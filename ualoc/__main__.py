"""Command line entry point.

    python -m ualoc voices --locale es --gender Female
    python -m ualoc localize ad.mp4 --voice es-MX-DaliaNeural --voice de-DE-KatjaNeural

Credentials come from the environment: OPENAI_API_KEY, and AZURE_SPEECH_KEY +
AZURE_SPEECH_REGION for the Azure engine.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

from .config import load_env_file
from .core import media, pipeline, transcreate, tts


def _log(msg: str) -> None:
    print(f"[{time.strftime('%H:%M:%S')}] {msg}", flush=True)


def _cmd_voices(ns: argparse.Namespace) -> int:
    voices = tts.make_engine(ns.tts).list_voices()
    for v in voices:
        if ns.locale and not v.locale.lower().startswith(ns.locale.lower()):
            continue
        if ns.gender and v.gender.lower() != ns.gender.lower():
            continue
        print(f"{v.name:<40} {v.gender:<7} {v.language}")
    return 0


def _cmd_localize(ns: argparse.Namespace) -> int:
    video = Path(ns.video).resolve()
    if not video.is_file():
        print(f"no such video: {video}", file=sys.stderr)
        return 2
    engine = tts.make_engine(ns.tts)
    if engine.name == "edge":
        _log("WARNING: edge-tts is for testing only - do not run ads made with it. Use --tts azure.")
    catalog = {v.name: v for v in engine.list_voices()}
    unknown = [name for name in ns.voice if name not in catalog]
    if unknown:
        print(f"unknown voice(s) for {engine.name}: {', '.join(unknown)} (see: python -m ualoc voices)", file=sys.stderr)
        return 2
    out_dir = Path(ns.out).resolve() if ns.out else video.parent / "localized"
    work_dir = Path(ns.work).resolve() if ns.work else out_dir / ".work" / video.stem
    scripts = None
    if ns.script:
        raw = json.loads(Path(ns.script).read_text(encoding="utf-8"))
        scripts = {lang: {int(k): v for k, v in lines.items()} for lang, lines in raw.items()}
    llm = transcreate.LLM(model=ns.model)
    report = pipeline.localize(
        video, [catalog[name] for name in ns.voice], out_dir=out_dir, work_dir=work_dir,
        engine=engine, llm=llm, glossary=ns.glossary, asr_model=ns.asr_model, scripts=scripts,
        original_audio=ns.original_audio, style_notes=ns.style, log=_log,
    )
    failed = [r for r in report["languages"] if "error" in r]
    _log(f"finished in {report['total_seconds']}s; report: {work_dir / 'report.json'}")
    return 1 if failed else 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="ualoc", description="Localize a UA ad video into many languages.")
    sub = p.add_subparsers(dest="cmd", required=True)

    pv = sub.add_parser("voices", help="list the available voices")
    pv.add_argument("--tts", default="azure", choices=["azure", "edge"])
    pv.add_argument("--locale", default="", help="prefix filter, e.g. 'es' or 'pt-BR'")
    pv.add_argument("--gender", default="", help="Female | Male")
    pv.set_defaults(func=_cmd_voices)

    pl = sub.add_parser("localize", help="dub a video into one language per --voice")
    pl.add_argument("video")
    pl.add_argument("--voice", action="append", required=True, help="voice name; repeat for more languages")
    pl.add_argument("--tts", default="azure", choices=["azure", "edge"])
    pl.add_argument("--out", default="", help="output folder (default: <video folder>/localized)")
    pl.add_argument("--work", default="", help="cache folder (default: <out>/.work/<video name>)")
    pl.add_argument("--glossary", action="append", default=[], help="term to keep unchanged; repeatable")
    pl.add_argument("--script", default="", help='JSON {"es-MX": {"1": "line 1", ...}, ...}: use these lines '
                    "instead of transcreating (edited or human-translated scripts)")
    pl.add_argument("--original-audio", default=pipeline.MUTE, choices=pipeline.ORIGINAL_AUDIO_MODES,
                    help="mute (default): output has only the new voice; keep-bed: keep music/SFX (Demucs)")
    pl.add_argument("--style", default="", help='tone / forms of address for the script, e.g. "flirty, presenter says em, viewer anh"')
    pl.add_argument("--asr-model", default="small")
    pl.add_argument("--model", default=None, help="LLM model (default: $UALOC_LLM_MODEL or gpt-5.4)")
    pl.set_defaults(func=_cmd_localize)

    ns = p.parse_args(argv)
    loaded = load_env_file()
    if loaded:
        _log(f"settings from ualoc/.env: {', '.join(loaded)}")
    try:
        return ns.func(ns)
    except (tts.TTSError, transcreate.LLMError, media.MediaError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
