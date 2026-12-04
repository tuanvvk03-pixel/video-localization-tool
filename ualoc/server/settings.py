"""Server settings, all from the environment (or ualoc/.env)."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]


class SettingsError(RuntimeError):
    pass


@dataclass(frozen=True)
class Settings:
    data_dir: Path
    cf_team_domain: str
    cf_access_aud: str
    dev_email: str
    bootstrap_admins: tuple[str, ...]
    retention_days: int
    max_upload_mb: int
    min_free_gb: float      # below this, the oldest finished jobs are deleted early
    tts_engine: str
    host: str
    port: int
    public_host: str = ""   # e.g. adc.manusora.com: the name UAs open, behind the tunnel
    base_path: str = ""     # e.g. /chuyen-ngu when served under the ADC web's domain
    parent_url: str = ""    # sidebar link back to the parent site, e.g. "/"
    parent_name: str = ""   # e.g. "ADC Report"
    # The ADC web's own URL (Cloud Run): when set, who may use the tool and who is an
    # admin come from the ADC user list (GET {adc_api}/api/toi); see auth.Verifier.
    adc_api: str = ""

    @property
    def db_path(self) -> Path:
        return self.data_dir / "ualoc.sqlite3"

    @property
    def jobs_dir(self) -> Path:
        return self.data_dir / "jobs"

    def check(self) -> None:
        """Refuse to start in a state that would let anyone in."""
        if not self.dev_email and not self.cf_access_aud:
            raise SettingsError(
                "CF_ACCESS_AUD is empty. Set it to the Application Audience (AUD) tag of the "
                "Cloudflare Access application, or set DEV_EMAIL for local development only."
            )
        if self.dev_email and self.host not in ("127.0.0.1", "localhost"):
            raise SettingsError("DEV_EMAIL bypasses login: only allowed when UALOC_HOST is 127.0.0.1")
        if self.adc_api and not self.adc_api.startswith("https://"):
            raise SettingsError("UALOC_ADC_API must be the https:// URL of the ADC web")


def load() -> Settings:
    admins = tuple(
        e.strip().lower() for e in (os.environ.get("UALOC_ADMINS") or "").split(",") if e.strip()
    )
    return Settings(
        data_dir=Path(os.environ.get("UALOC_DATA_DIR") or REPO_ROOT / "ualoc_data").resolve(),
        cf_team_domain=(os.environ.get("CF_TEAM_DOMAIN") or "manusora-adc.cloudflareaccess.com").strip(),
        cf_access_aud=(os.environ.get("CF_ACCESS_AUD") or "").strip(),
        dev_email=(os.environ.get("DEV_EMAIL") or "").strip().lower(),
        bootstrap_admins=admins,
        retention_days=int(os.environ.get("UALOC_RETENTION_DAYS") or 30),
        # Cloudflare (Free/Pro plans) refuses request bodies over 100 MB, tunnel included.
        max_upload_mb=int(os.environ.get("UALOC_MAX_UPLOAD_MB") or 95),
        min_free_gb=float(os.environ.get("UALOC_MIN_FREE_GB") or 30),
        tts_engine=(os.environ.get("UALOC_TTS") or "azure").strip(),
        host=(os.environ.get("UALOC_HOST") or "127.0.0.1").strip(),
        port=int(os.environ.get("UALOC_PORT") or 8090),
        public_host=(os.environ.get("UALOC_PUBLIC_HOST") or "").strip().lower(),
        base_path=normalize_base_path(os.environ.get("UALOC_BASE_PATH") or ""),
        parent_url=(os.environ.get("UALOC_PARENT_URL") or "").strip(),
        parent_name=(os.environ.get("UALOC_PARENT_NAME") or "ADC Report").strip(),
        adc_api=(os.environ.get("UALOC_ADC_API") or "").strip().rstrip("/"),
    )


def normalize_base_path(raw: str) -> str:
    """'chuyen-ngu/' -> '/chuyen-ngu'; '' or '/' -> ''."""
    path = "/" + raw.strip().strip("/")
    return "" if path == "/" else path
