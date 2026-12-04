"""Who is calling: Cloudflare Access JWT -> email -> users table.

Cloudflare Access stops strangers at the edge and attaches a signed JWT to every
request it lets through. The app checks that signature itself, so a request that
reaches the server some other way (another tunnel route, the LAN) gets nowhere.
Same scheme as the ADC web (adc.manusora.com), same Cloudflare team.

Revoking a UA who leaves: lock them on the Users page (takes effect on their next
request) and remove their email from the Cloudflare Access policy.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

import jwt
from jwt import PyJWKClient

from .db import DB
from .settings import Settings


class Denied(Exception):
    """Not signed in through Cloudflare Access, unknown, or locked."""


@dataclass(frozen=True)
class User:
    email: str
    name: str
    role: str

    @property
    def is_admin(self) -> bool:
        return self.role == "ADMIN"


# Cloudflare adds these to every request it forwards, through a tunnel or a Worker.
# A browser on the server PC itself never sends them.
VIA_CLOUDFLARE = ("cf-ray", "cf-connecting-ip", "cdn-loop")


class Verifier:
    def __init__(self, settings: Settings, signing_key: Callable[[str], object] | None = None):
        self.settings = settings
        self._jwks: PyJWKClient | None = None
        # Tests inject a key resolver; production fetches Cloudflare's public keys.
        self._signing_key = signing_key or self._cloudflare_key

    def _cloudflare_key(self, token: str):
        if self._jwks is None:
            self._jwks = PyJWKClient(f"https://{self.settings.cf_team_domain}/cdn-cgi/access/certs",
                                     cache_keys=True, lifespan=3600)
        return self._jwks.get_signing_key_from_jwt(token).key

    def email(self, headers, cookies) -> str:
        # DEV_EMAIL skips login only for a browser on this PC. Once the tunnel is up,
        # a forgotten dev server must not let the Internet in as an admin.
        if self.settings.dev_email and not any(headers.get(h) for h in VIA_CLOUDFLARE):
            return self.settings.dev_email
        token = (headers.get("Cf-Access-Jwt-Assertion") or cookies.get("CF_Authorization") or "").strip()
        if not token:
            raise Denied("Không thấy chữ ký đăng nhập của Cloudflare Access. Hãy mở trang qua địa chỉ chính thức.")
        try:
            payload = jwt.decode(
                token, self._signing_key(token), algorithms=["RS256"],
                audience=self.settings.cf_access_aud,
                issuer=f"https://{self.settings.cf_team_domain}",
                options={"require": ["exp", "iat"]},
            )
        except Exception as exc:
            raise Denied(f"Chữ ký đăng nhập không hợp lệ: {exc}") from exc
        email = str(payload.get("email") or "").strip().lower()
        if not email:
            raise Denied("Chữ ký đăng nhập không có email.")
        return email

    def user(self, db: DB, headers, cookies) -> User:
        email = self.email(headers, cookies)
        row = db.user(email)
        if not row:
            raise Denied(f"{email} chưa được cấp quyền dùng công cụ này. Nhờ quản trị viên thêm bạn ở trang Người dùng.")
        if not row["active"]:
            raise Denied(f"Tài khoản {email} đã bị khoá.")
        return User(email=email, name=row["name"], role=row["role"])
