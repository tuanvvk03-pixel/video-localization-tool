"""Run the web app:  python -m ualoc.server

Listens on 127.0.0.1 only; Cloudflare Tunnel (cloudflared) brings the traffic in.
One process on purpose: the job worker and the voice previews share the Azure
rate limiter, which lives in memory.
"""

from __future__ import annotations

import sys

from ..config import load_env_file


def main() -> int:
    loaded = load_env_file()
    if loaded:
        print(f"settings from ualoc/.env: {', '.join(loaded)}", flush=True)

    import uvicorn

    from ..core import media
    from .app import create_app
    from .settings import SettingsError, load

    try:     # fail at start, not on the first upload
        media.ffmpeg()
        media.ffprobe()
    except media.MediaError as exc:
        print(f"error: {exc}\n  Fix FFMPEG_BIN / FFPROBE_BIN in ualoc\\.env (full path to ffmpeg.exe / ffprobe.exe).",
              file=sys.stderr)
        return 2
    settings = load()
    try:
        app = create_app(settings)
    except SettingsError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    if settings.dev_email:
        print(f"DEV MODE: everyone is signed in as {settings.dev_email}", flush=True)
    print(f"UA Localizer on http://{settings.host}:{settings.port}  data: {settings.data_dir}", flush=True)
    uvicorn.run(app, host=settings.host, port=settings.port, workers=1, log_level="info",
                proxy_headers=True, forwarded_allow_ips="127.0.0.1", timeout_keep_alive=30)
    return 0


if __name__ == "__main__":
    sys.exit(main())
