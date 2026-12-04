"""Who is calling: Cloudflare Access JWT -> email -> users table.

Cloudflare Access stops strangers at the edge and attaches a signed JWT to every
request it lets through. The app checks that signature itself, so a request that
reaches the server some other way (another tunnel route, the LAN) gets nowhere.
Same scheme as the ADC web (adc.manusora.com), same Cloudflare team.

Revoking a UA who leaves: lock them on the Users page (takes effect on their next
request) and remove their email from the Cloudflare Access policy.

Shared with ADC (UALOC_ADC_API set): the ADC web's user list decides who gets in
and who is an admin. The tool asks ADC about each person with that person's own
JWT, mirrors the answer into its users table (for names, usage, audit) and keeps
only its own "blocked from this tool" flag. If ADC can't answer (its /api/toi not
deployed yet, Cloud Run down), the tool's own list is used meanwhile.
"""

from __future__ import annotations

import sys
import time
from dataclasses import dataclass
from typing import Callable

import httpx
import jwt
from jwt import PyJWKClient

from .db import DB
from .settings import Settings


class Denied(Exception):
    """Not signed in through Cloudflare Access, unknown, or locked."""


class AdcUnavailable(Exception):
    """ADC could not say who someone is: endpoint missing, network error, 5xx."""


ADC_TTL = 60.0     # seconds an ADC answer is reused (job pages poll every 4 s)
ADC_RETRY = 15.0   # after ADC failed to answer, use the tool's own list this long
_ADC_DOWN = object()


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
    def __init__(self, settings: Settings, signing_key: Callable[[str], object] | None = None,
                 adc_lookup: Callable[[str], dict | None] | None = None, adc_ttl: float = ADC_TTL):
        self.settings = settings
        self._jwks: PyJWKClient | None = None
        # Tests inject a key resolver; production fetches Cloudflare's public keys.
        self._signing_key = signing_key or self._cloudflare_key
        # Same for ADC: a fake in tests, GET {adc_api}/api/toi in production.
        self._adc_lookup = adc_lookup or (self._ask_adc if settings.adc_api else None)
        self._adc_ttl = adc_ttl
        self._adc_cache: dict[str, tuple[float, object]] = {}

    @property
    def shares_adc_users(self) -> bool:
        return self._adc_lookup is not None

    def _cloudflare_key(self, token: str):
        if self._jwks is None:
            self._jwks = PyJWKClient(f"https://{self.settings.cf_team_domain}/cdn-cgi/access/certs",
                                     cache_keys=True, lifespan=3600)
        return self._jwks.get_signing_key_from_jwt(token).key

    @staticmethod
    def _token(headers, cookies) -> str:
        return (headers.get("Cf-Access-Jwt-Assertion") or cookies.get("CF_Authorization") or "").strip()

    def _dev_login(self, headers) -> bool:
        # DEV_EMAIL skips login only for a browser on this PC. Once the tunnel is up,
        # a forgotten dev server must not let the Internet in as an admin.
        return bool(self.settings.dev_email) and not any(headers.get(h) for h in VIA_CLOUDFLARE)

    def email(self, headers, cookies) -> str:
        if self._dev_login(headers):
            return self.settings.dev_email
        token = self._token(headers, cookies)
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

    # ------------------------------------------------------------ ADC user list
    def _ask_adc(self, token: str) -> dict | None:
        """ADC's answer for the person holding `token`: {email, ten, vai_tro}, or None
        when ADC refuses them (not in its list, or switched off there)."""
        try:
            r = httpx.get(f"{self.settings.adc_api}/api/toi", headers={"Cf-Access-Jwt-Assertion": token},
                          timeout=8.0, follow_redirects=False)
        except httpx.HTTPError as exc:
            raise AdcUnavailable(type(exc).__name__) from exc
        if r.status_code == 403:
            return None
        if r.status_code != 200:
            raise AdcUnavailable(f"HTTP {r.status_code}")
        try:
            return r.json()
        except ValueError as exc:
            raise AdcUnavailable("answer is not JSON") from exc

    def _adc_answer(self, email: str, token: str):
        now = time.monotonic()
        hit = self._adc_cache.get(email)
        if hit and now < hit[0]:
            return hit[1]
        try:
            answer, ttl = self._adc_lookup(token), self._adc_ttl
            if answer is not None and (not isinstance(answer, dict)
                                       or str(answer.get("email") or "").strip().lower() != email):
                raise AdcUnavailable("answer is not about this email")
        except AdcUnavailable as exc:
            print(f"ADC user list unavailable ({exc}); using the tool's own list", file=sys.stderr, flush=True)
            answer, ttl = _ADC_DOWN, ADC_RETRY
        self._adc_cache[email] = (now + ttl, answer)
        return answer

    def user(self, db: DB, headers, cookies) -> User:
        email = self.email(headers, cookies)
        token = self._token(headers, cookies)
        parent = self.settings.parent_name or "ADC Report"
        shared = self.shares_adc_users and token and not self._dev_login(headers)
        if shared:
            answer = self._adc_answer(email, token)
            if answer is None:
                raise Denied(f"{email} không có trong danh sách người dùng của {parent}, hoặc đã bị tắt ở đó. "
                             f"Nhờ quản trị viên thêm bạn ở {parent} → Người dùng.")
            if answer is not _ADC_DOWN:
                admin = str(answer.get("vai_tro") or "").upper() == "ADMIN" or email in self.settings.bootstrap_admins
                name = str(answer.get("ten") or "").strip()[:60] or email.split("@")[0]
                change = db.sync_user(email, name, "ADMIN" if admin else "UA")
                if change:
                    db.log(email, "user_from_adc", email, change)
        row = db.user(email)
        if not row:
            raise Denied(f"{email} chưa được cấp quyền dùng công cụ này. Nhờ quản trị viên thêm bạn ở trang Người dùng.")
        if not row["active"]:
            if shared:
                raise Denied(f"{email} đang bị chặn dùng công cụ chuyển ngữ (vẫn dùng {parent} bình thường). "
                             "Hỏi quản trị viên nếu cần mở lại.")
            raise Denied(f"Tài khoản {email} đã bị khoá.")
        return User(email=email, name=row["name"], role=row["role"])
