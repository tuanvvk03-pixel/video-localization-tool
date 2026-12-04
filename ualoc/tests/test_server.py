"""Web app: login, access rules, uploads, the job worker. No network, no real Azure/OpenAI."""

from __future__ import annotations

import io
import json
import subprocess
import time
import zipfile
from pathlib import Path

import httpx
import jwt
import numpy as np
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi.testclient import TestClient

from ualoc.core import audio, media
from ualoc.core.tts import Voice
from ualoc.server import worker as worker_mod
from ualoc.server.app import create_app, parse_glossary, safe_file_name
from ualoc.server.auth import AdcUnavailable, Verifier
from ualoc.server.settings import Settings, SettingsError

TEAM = "team.cloudflareaccess.com"
AUD = "test-aud"
ORIGIN = {"origin": "http://testserver"}
VOICES = [
    Voice("es-MX-DaliaNeural", "es-MX", "Female", "Spanish (Mexico)"),
    Voice("es-MX-JorgeNeural", "es-MX", "Male", "Spanish (Mexico)"),
    Voice("de-DE-KatjaNeural", "de-DE", "Female", "German (Germany)"),
    Voice("en-US-Ava:DragonHDLatestNeural", "en-US", "Female", "English (United States)", kind="NeuralHD"),
    Voice("en-US-BlueNeural", "en-US", "Male", "English (United States)", status="Preview"),
    Voice("en-US-AvaNeural", "en-US", "Female", "English (United States)", personalities=("Pleasant", "Caring")),
]


class FakeEngine:
    name = "fake"

    def __init__(self):
        self.calls = 0

    def list_voices(self):
        return list(VOICES)

    def synthesize(self, text, voice, rate_pct, out_wav):
        self.calls += 1
        t = np.linspace(0, 1, audio.SAMPLE_RATE, endpoint=False)
        audio.write(out_wav, 0.3 * np.sin(2 * np.pi * 220 * t), audio.SAMPLE_RATE)


class FakeLLM:
    model = "fake-llm"
    calls = input_tokens = output_tokens = 0

    def json(self, system, user):
        return {"text": "¡Hola! Encontré esta app."}


KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)


def token(email: str, aud: str = AUD, exp_in: int = 3600) -> str:
    now = int(time.time())
    return jwt.encode({"email": email, "aud": aud, "iss": f"https://{TEAM}", "iat": now, "exp": now + exp_in},
                      KEY, algorithm="RS256")


def as_user(email: str, **kw) -> dict:
    return {"Cf-Access-Jwt-Assertion": token(email, **kw)}


@pytest.fixture
def env(tmp_path):
    settings = Settings(data_dir=tmp_path / "data", cf_team_domain=TEAM, cf_access_aud=AUD, dev_email="",
                        bootstrap_admins=("boss@x.com",), retention_days=30, max_upload_mb=5,
                        min_free_gb=0, tts_engine="fake", host="127.0.0.1", port=8090)
    engine = FakeEngine()
    app = create_app(settings, engine=engine, llm_factory=FakeLLM,
                     verifier=Verifier(settings, signing_key=lambda t: KEY.public_key()), start_worker=False)
    db = app.state.db
    db.save_user("ua1@x.com", "Minh", "UA")
    db.save_user("ua2@x.com", "Lan", "UA")
    client = TestClient(app)
    return app, client, db, settings, engine


def make_video(path: Path, seconds: float = 2.0, with_audio: bool = True) -> Path:
    try:
        ffmpeg, _ = media.ffmpeg(), media.ffprobe()
    except media.MediaError:
        pytest.skip("ffmpeg/ffprobe not found (PATH or FFMPEG_BIN / FFPROBE_BIN)")
    args = [ffmpeg, "-v", "error", "-y", "-f", "lavfi", "-i", f"color=c=blue:s=64x112:d={seconds}"]
    if with_audio:
        args += ["-f", "lavfi", "-i", f"sine=frequency=300:duration={seconds}", "-shortest"]
    args += ["-c:v", "libx264", "-pix_fmt", "yuv420p"]
    if with_audio:
        args += ["-c:a", "aac"]
    subprocess.run(args + [str(path)], check=True, stdin=subprocess.DEVNULL)
    return path


# ---------------------------------------------------------------- settings
def test_settings_refuse_open_door(tmp_path):
    base = dict(data_dir=tmp_path, cf_team_domain=TEAM, bootstrap_admins=(), retention_days=30, max_upload_mb=5,
                min_free_gb=0, tts_engine="fake", port=8090)
    with pytest.raises(SettingsError):
        Settings(cf_access_aud="", dev_email="", host="127.0.0.1", **base).check()
    with pytest.raises(SettingsError):     # dev bypass only on localhost
        Settings(cf_access_aud="", dev_email="me@x.com", host="0.0.0.0", **base).check()
    Settings(cf_access_aud="", dev_email="me@x.com", host="127.0.0.1", **base).check()


def test_dev_login_never_reaches_through_the_tunnel(tmp_path):
    settings = Settings(data_dir=tmp_path / "d", cf_team_domain=TEAM, cf_access_aud=AUD, dev_email="boss@x.com",
                        bootstrap_admins=("boss@x.com",), retention_days=30, max_upload_mb=5, min_free_gb=0,
                        tts_engine="fake", host="127.0.0.1", port=8090)
    app = create_app(settings, engine=FakeEngine(), llm_factory=FakeLLM,
                     verifier=Verifier(settings, signing_key=lambda t: KEY.public_key()), start_worker=False)
    client = TestClient(app)
    assert client.get("/").status_code == 200                                   # browser on the PC itself
    for header in ("CF-Ray", "CF-Connecting-IP", "CDN-Loop"):
        assert client.get("/", headers={header: "x"}).status_code == 403          # came in through Cloudflare
    via_tunnel = {"CF-Ray": "x", **as_user("ua1@x.com")}
    app.state.db.save_user("ua1@x.com", "Minh", "UA")
    assert "Minh" in client.get("/", headers=via_tunnel).text                   # real logins still work


def test_safe_file_name_and_glossary():
    assert safe_file_name("Quảng cáo đẹp 01.MP4") == "Quang_cao_dep_01.mp4"
    assert safe_file_name("../../etc/passwd.mov") == "passwd.mov"
    assert safe_file_name("???.mp4") == "video.mp4"
    assert parse_glossary("Manusora, PDF Reader\nmanusora;  ;Pro") == ["Manusora", "PDF Reader", "Pro"]


# ------------------------------------------------------------------- login
def test_login_rules(env):
    app, client, db, *_ = env
    assert client.get("/").status_code == 403                                  # no token
    assert client.get("/", headers=as_user("ua1@x.com")).status_code == 200
    client.cookies.set("CF_Authorization", token("ua1@x.com"))
    assert client.get("/").status_code == 200
    client.cookies.clear()
    assert client.get("/", headers=as_user("ua1@x.com", aud="other-app")).status_code == 403
    assert client.get("/", headers=as_user("ua1@x.com", exp_in=-10)).status_code == 403
    assert client.get("/", headers=as_user("stranger@x.com")).status_code == 403
    db.set_active("ua1@x.com", False)
    r = client.get("/", headers=as_user("ua1@x.com"))
    assert r.status_code == 403 and "khoá" in r.text
    assert client.get("/api/voices").json()["error"]                            # API: JSON 403
    assert client.get("/healthz").json() == {"ok": True}


def test_bootstrap_admin_and_admin_only_pages(env):
    app, client, db, *_ = env
    assert db.user("boss@x.com")["role"] == "ADMIN"
    assert client.get("/admin/users", headers=as_user("ua1@x.com")).status_code == 403
    assert client.get("/admin/users", headers=as_user("boss@x.com")).status_code == 200


def test_admin_user_rules(env):
    app, client, db, *_ = env
    h = {**as_user("boss@x.com"), **ORIGIN}
    post = lambda **data: client.post("/admin/users", data=data, headers=h)
    assert post(action="lock", email="boss@x.com").status_code == 400          # not yourself
    assert post(action="save", email="boss@x.com", name="Boss", role="UA").status_code == 400  # no self-demote
    assert post(action="save", email="new@x.com", name="Hoa", role="UA").status_code == 200
    assert db.user("new@x.com")["role"] == "UA"
    assert post(action="lock", email="new@x.com").status_code == 200
    assert not db.user("new@x.com")["active"]
    assert client.get("/", headers=as_user("new@x.com")).status_code == 403
    assert post(action="unlock", email="new@x.com").status_code == 200
    assert client.get("/", headers=as_user("new@x.com")).status_code == 200
    # Last active admin cannot be locked, even by another admin.
    db.save_user("boss2@x.com", "Boss 2", "ADMIN")
    db.set_active("boss@x.com", False)
    r = client.post("/admin/users", data={"action": "lock", "email": "boss2@x.com"},
                    headers={**as_user("boss2@x.com"), **ORIGIN})
    assert r.status_code == 400
    actions = [a["action"] for a in db.audit()]
    assert "user_lock" in actions and "user_unlock" in actions and "user_add" in actions


def test_posts_need_same_origin(env):
    app, client, db, *_ = env
    data = {"action": "save", "email": "a@x.com", "name": "A"}
    assert client.post("/admin/users", data=data, headers=as_user("boss@x.com")).status_code == 403
    bad = {**as_user("boss@x.com"), "origin": "https://evil.example"}
    assert client.post("/admin/users", data=data, headers=bad).status_code == 403
    assert db.user("a@x.com") is None


# ------------------------------------------------------------------ voices
def test_voice_catalog_hides_hd_voices_and_previews(env):
    app, client, db, settings, engine = env
    groups = client.get("/api/voices", headers=as_user("ua1@x.com")).json()["groups"]
    names = [v["name"] for g in groups for v in g["voices"]]
    assert "en-US-Ava:DragonHDLatestNeural" not in names and "en-US-BlueNeural" not in names
    assert groups[0]["locale"] == "en-US"                                      # popular markets first
    assert groups[0]["voices"] == [{"name": "en-US-AvaNeural", "label": "Ava", "gender": "Female",
                                    "tags": ["Pleasant", "Caring"]}]
    es = next(g for g in groups if g["locale"] == "es-MX")
    assert es["vi"] == "Tây Ban Nha" and es["voices"][0]["label"] == "Dalia"
    r = client.get("/api/voices/es-MX-DaliaNeural/preview", headers=as_user("ua1@x.com"))
    assert r.status_code == 200 and r.headers["content-type"] == "audio/wav"
    calls = engine.calls
    client.get("/api/voices/es-MX-DaliaNeural/preview", headers=as_user("ua1@x.com"))
    assert engine.calls == calls                                                # cached
    assert json.loads((settings.data_dir / "previews" / "texts.json").read_text(encoding="utf-8"))["es-MX"]


# ------------------------------------------------------------------ upload
def upload(client, user, video: Path | None, voices, **extra):
    files = {"video": (video.name, video.read_bytes(), "video/mp4")} if video else None
    data = {"voices": voices, "style_notes": extra.get("style", ""), "glossary": extra.get("glossary", "")}
    return client.post("/jobs", data=data, files=files,
                       headers={**as_user(user), **ORIGIN, "X-Ualoc-Upload": "1"})


def test_upload_validation(env, tmp_path):
    app, client, db, settings, _ = env
    video = make_video(tmp_path / "ad.mp4")
    assert "giọng" in upload(client, "ua1@x.com", video, []).json()["error"]
    assert upload(client, "ua1@x.com", video, ["xx-XX-Nobody"]).status_code == 400
    dup = upload(client, "ua1@x.com", video, ["es-MX-DaliaNeural", "es-MX-JorgeNeural"])
    assert dup.status_code == 400 and "es-MX" in dup.json()["error"]
    txt = tmp_path / "notes.txt"
    txt.write_text("hi")
    assert upload(client, "ua1@x.com", txt, ["es-MX-DaliaNeural"]).status_code == 400
    fake = tmp_path / "fake.mp4"
    fake.write_bytes(b"not a video")
    assert "Không đọc được file" in upload(client, "ua1@x.com", fake, ["es-MX-DaliaNeural"]).json()["error"]
    with pytest.MonkeyPatch.context() as mp:      # a missing ffprobe is the server's fault, not the video's
        mp.setenv("FFPROBE_BIN", str(tmp_path / "nowhere" / "ffprobe.exe"))
        err = upload(client, "ua1@x.com", video, ["es-MX-DaliaNeural"]).json()["error"]
        assert "ffprobe" in err and "Không đọc được file" not in err
    mute = make_video(tmp_path / "mute.mp4", with_audio=False)
    assert "tiếng" in upload(client, "ua1@x.com", mute, ["es-MX-DaliaNeural"]).json()["error"]
    assert db.jobs() == []
    assert not any(settings.jobs_dir.iterdir())                                  # nothing left behind
    # Without the JS header the form page is rendered again with the error.
    r = client.post("/jobs", data={"voices": []}, files={"video": ("ad.mp4", video.read_bytes(), "video/mp4")},
                    headers={**as_user("ua1@x.com"), **ORIGIN})
    assert r.status_code == 400 and "Chọn ít nhất một giọng" in r.text


def test_upload_creates_job_and_access_is_private(env, tmp_path):
    app, client, db, settings, _ = env
    video = make_video(tmp_path / "Quảng cáo V55.mp4")
    r = upload(client, "ua1@x.com", video, ["es-MX-DaliaNeural", "de-DE-KatjaNeural"],
               style="thân mật", glossary="Manusora")
    assert r.status_code == 200, r.text
    url = r.json()["redirect"]
    job_id = url.rsplit("/", 1)[1]
    job = db.job(job_id)
    assert job["status"] == "queued" and job["video_file"] == "Quang_cao_V55.mp4"
    assert job["glossary"] == ["Manusora"] and job["style_notes"] == "thân mật"
    assert (settings.jobs_dir / job_id / "Quang_cao_V55.mp4").is_file()
    assert client.get(url, headers=as_user("ua1@x.com")).status_code == 200
    assert client.get(url, headers=as_user("ua2@x.com")).status_code == 404     # someone else's job
    assert client.get(url, headers=as_user("boss@x.com")).status_code == 200    # admin sees all
    assert client.get(f"/api/jobs/{job_id}", headers=as_user("ua2@x.com")).status_code == 404
    home = client.get("/", headers=as_user("ua2@x.com")).text
    assert "Quảng cáo V55" not in home


# ------------------------------------------------------------------ worker
def fake_localize(fail: set[str] = frozenset(), calls: list | None = None):
    def run(video, voices, *, out_dir, work_dir, on_event, should_cancel, log, **kw):
        if calls is not None:
            calls.append({"voices": [v.name for v in voices], **kw})
        on_event({"stage": "source", "status": "running"})
        on_event({"stage": "source", "status": "done", "language": "en", "lines": 3})
        results = []
        for v in voices:
            if should_cancel():
                on_event({"voice": v.name, "status": "cancelled"})
                results.append({"voice": v.name, "error": "cancelled"})
                continue
            on_event({"voice": v.name, "status": "running"})
            if v.name in fail:
                on_event({"voice": v.name, "status": "failed", "error": "boom"})
                results.append({"voice": v.name, "error": "boom"})
                continue
            out = out_dir / f"{video.stem}_{v.locale}.mp4"
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_bytes(b"mp4-" + v.name.encode())
            (work_dir / v.name).mkdir(parents=True, exist_ok=True)
            script = (kw.get("scripts") or {}).get(v.name) or {}
            (work_dir / v.name / "lines.json").write_text(json.dumps([
                {"id": 1, "start": 0.0, "source": "Hi", "text": script.get(1, "Hola"), "chars": 4, "fill": 0.8,
                 "speed": 1.0, "status": "ok"},
                {"id": 2, "start": 1.0, "source": "Get it", "text": script.get(2, "Bájala"), "fill": 0.9,
                 "speed": 1.0, "status": "ok", "target_chars": 12}]))
            result = {"voice": v.name, "output": str(out), "tts_chars": 100, "tts_calls": 3, "squeezed": 0,
                      "max_speed": 1.0, "min_fill": 0.9, "shorten_errors": []}
            on_event({"voice": v.name, "status": "done", "result": result})
            results.append(result)
        return {"duration_s": 2.0, "total_seconds": 5.0, "llm_model": "fake", "languages": results,
                "llm": {"calls": 1, "input_tokens": 10, "output_tokens": 5}}
    return run


def queued_job(db, settings, owner="ua1@x.com", voices=("es-MX-DaliaNeural", "de-DE-KatjaNeural")):
    job_id = db.new_job_id()
    (settings.jobs_dir / job_id).mkdir(parents=True)
    (settings.jobs_dir / job_id / "ad.mp4").write_bytes(b"x")
    by_name = {v.name: v for v in VOICES}
    db.create_job(job_id, owner=owner, source_name="ad.mp4", video_file="ad.mp4", style_notes="", glossary=[],
                  voices=[{"name": n, "locale": by_name[n].locale, "language": by_name[n].language} for n in voices])
    return job_id


def test_worker_runs_job_and_downloads(env, monkeypatch):
    app, client, db, settings, _ = env
    monkeypatch.setattr(worker_mod.pipeline, "localize", fake_localize(fail={"de-DE-KatjaNeural"}))
    job_id = queued_job(db, settings)
    app.state.worker.run_job(job_id)
    job = db.job(job_id)
    assert job["status"] == "partial" and job["source_lang"] == "en" and job["summary"]["tts_chars"] == 100
    by_voice = {l["voice"]: l for l in job["langs"]}
    assert by_voice["es-MX-DaliaNeural"]["status"] == "done"
    assert by_voice["de-DE-KatjaNeural"]["status"] == "failed" and by_voice["de-DE-KatjaNeural"]["error"] == "boom"

    h = as_user("ua1@x.com")
    page = client.get(f"/jobs/{job_id}", headers=h).text
    assert "Hola" in page and "boom" in page
    r = client.get(f"/jobs/{job_id}/files/es-MX-DaliaNeural", headers=h)
    assert r.status_code == 200 and r.content == b"mp4-es-MX-DaliaNeural"
    assert "attachment" in r.headers["content-disposition"]
    assert client.get(f"/jobs/{job_id}/files/de-DE-KatjaNeural", headers=h).status_code == 404
    assert client.get(f"/jobs/{job_id}/files/..%2F..%2Fualoc.sqlite3", headers=h).status_code == 404
    assert client.get(f"/jobs/{job_id}/files/es-MX-DaliaNeural", headers=as_user("ua2@x.com")).status_code == 404
    z = client.get(f"/jobs/{job_id}/all.zip", headers=h)
    assert zipfile.ZipFile(io.BytesIO(z.content)).namelist() == ["ad_es-MX.mp4"]
    assert "ad_1_languages.zip" in z.headers["content-disposition"]
    assert not list((settings.jobs_dir / job_id).glob("*.zip"))                 # not kept on disk

    # Retry puts only the failed language back in the queue.
    monkeypatch.setattr(worker_mod.pipeline, "localize", fake_localize())
    assert client.post(f"/jobs/{job_id}/retry", headers={**h, **ORIGIN}).status_code == 200
    assert db.job(job_id)["status"] == "queued"
    app.state.worker.run_job(job_id)
    assert db.job(job_id)["status"] == "done"
    assert db.tts_chars_since(0) == 200


def test_worker_source_failure_and_cancel(env, monkeypatch):
    app, client, db, settings, _ = env

    def broken(*a, **kw):
        raise RuntimeError("no speech found in ad.mp4")
    monkeypatch.setattr(worker_mod.pipeline, "localize", broken)
    job_id = queued_job(db, settings)
    app.state.worker.run_job(job_id)
    job = db.job(job_id)
    assert job["status"] == "failed" and "Không nghe thấy lời thoại" in job["error"]
    assert {l["status"] for l in job["langs"]} == {"failed"}

    # Cancelling a job that is still waiting stops it on the spot.
    job2 = queued_job(db, settings)
    h = {**as_user("ua1@x.com"), **ORIGIN}
    assert client.post(f"/jobs/{job2}/cancel", headers=h).status_code == 200
    assert db.job(job2)["status"] == "cancelled"
    assert db.next_queued() is None

    # Cancel while running: languages not started are dropped.
    monkeypatch.setattr(worker_mod.pipeline, "localize", fake_localize())
    job3 = queued_job(db, settings)
    db.update_job(job3, cancel=1)
    app.state.worker.run_job(job3)
    assert db.job(job3)["status"] == "cancelled"


def test_restart_recovery_and_retention(env, monkeypatch):
    app, client, db, settings, _ = env
    w = app.state.worker
    job_id = queued_job(db, settings)
    db.update_job(job_id, status="running", attempts=1)
    w.recover()
    assert db.job(job_id)["status"] == "queued"
    db.update_job(job_id, status="running", attempts=2)
    w.recover()
    assert db.job(job_id)["status"] == "failed"

    old = queued_job(db, settings)
    db.update_job(old, status="done", finished_at=time.time() - 31 * 86400)
    assert w.purge_expired() == [old]
    assert db.job(old)["status"] == "purged" and not (settings.jobs_dir / old).exists()
    assert (settings.jobs_dir / job_id).exists()


def test_delete_job(env, monkeypatch):
    app, client, db, settings, _ = env
    monkeypatch.setattr(worker_mod.pipeline, "localize", fake_localize())
    job_id = queued_job(db, settings)
    h = {**as_user("ua1@x.com"), **ORIGIN}
    assert client.post(f"/jobs/{job_id}/delete", headers=h).status_code == 409   # still queued
    app.state.worker.run_job(job_id)
    assert client.post(f"/jobs/{job_id}/delete", headers={**as_user("ua2@x.com"), **ORIGIN}).status_code == 404
    assert client.post(f"/jobs/{job_id}/delete", headers=h).status_code == 200
    assert db.job(job_id)["status"] == "purged" and not (settings.jobs_dir / job_id).exists()


def test_low_disk_purges_oldest_finished_jobs(env, monkeypatch):
    app, client, db, settings, _ = env
    w = app.state.worker
    old, new, waiting = queued_job(db, settings), queued_job(db, settings), queued_job(db, settings)
    db.update_job(old, status="done", finished_at=time.time() - 3600)
    db.update_job(new, status="done", finished_at=time.time() - 60)
    free = iter([10, 60])                        # GB free before each check
    monkeypatch.setattr(w, "free_gb", lambda: next(free))
    w.settings = settings.__class__(**{**settings.__dict__, "min_free_gb": 50})
    assert w.purge_for_space() == [old]                                         # oldest first, then enough
    assert db.job(new)["status"] == "done" and db.job(waiting)["status"] == "queued"


def test_errors_shown_to_uas_never_carry_keys(env, monkeypatch):
    app, client, db, settings, _ = env
    monkeypatch.setenv("AZURE_SPEECH_KEY", "azurekey1234567890")
    leak = ("Error code: 401 - Incorrect API key provided: sk-proj-abc1********************xyz9. "
            "Azure said azurekey1234567890")

    def broken(*a, **kw):
        raise RuntimeError(leak)
    monkeypatch.setattr(worker_mod.pipeline, "localize", broken)
    job_id = queued_job(db, settings)
    app.state.worker.run_job(job_id)
    job = db.job(job_id)
    shown = job["error"] + "".join(l["error"] for l in job["langs"])
    shown += (settings.jobs_dir / job_id / "log.txt").read_text(encoding="utf-8")
    assert "sk-proj" not in shown and "azurekey1234567890" not in shown and "sk-***" in shown


def test_public_host_behind_the_tunnel(tmp_path):
    # cloudflared may hand the request over with Host 127.0.0.1:8090; the browser's
    # Origin is still the public name, which must be accepted.
    settings = Settings(data_dir=tmp_path / "d", cf_team_domain=TEAM, cf_access_aud=AUD, dev_email="",
                        bootstrap_admins=("boss@x.com",), retention_days=30, max_upload_mb=5, min_free_gb=0,
                        tts_engine="fake", host="127.0.0.1", port=8090, public_host="loc.manusora.com")
    app = create_app(settings, engine=FakeEngine(), llm_factory=FakeLLM,
                     verifier=Verifier(settings, signing_key=lambda t: KEY.public_key()), start_worker=False)
    client = TestClient(app)
    data = {"action": "save", "email": "a@x.com", "name": "A"}
    ok = client.post("/admin/users", data=data, headers={**as_user("boss@x.com"), "origin": "https://loc.manusora.com"})
    assert ok.status_code == 200 and app.state.db.user("a@x.com")
    bad = client.post("/admin/users", data=data, headers={**as_user("boss@x.com"), "origin": "https://loc.evil.com"})
    assert bad.status_code == 403


def test_served_under_the_adc_domain(tmp_path):
    # adc.manusora.com/chuyen-ngu/* is routed by the ADC Worker to this server.
    from ualoc.server.settings import normalize_base_path
    assert normalize_base_path("chuyen-ngu/") == "/chuyen-ngu" and normalize_base_path("/") == ""
    settings = Settings(data_dir=tmp_path / "d", cf_team_domain=TEAM, cf_access_aud=AUD, dev_email="",
                        bootstrap_admins=("boss@x.com",), retention_days=30, max_upload_mb=5, min_free_gb=0,
                        tts_engine="fake", host="127.0.0.1", port=8090, public_host="adc.manusora.com",
                        base_path="/chuyen-ngu", parent_url="/", parent_name="ADC Report")
    app = create_app(settings, engine=FakeEngine(), llm_factory=FakeLLM,
                     verifier=Verifier(settings, signing_key=lambda t: KEY.public_key()), start_worker=False)
    client = TestClient(app, follow_redirects=False)
    h = as_user("boss@x.com")
    r = client.get("/chuyen-ngu", headers=h)
    assert r.status_code == 307 and r.headers["location"] == "/chuyen-ngu/"     # relative: stays on adc.manusora.com
    page = client.get("/chuyen-ngu/", headers=h).text
    assert 'data-base="/chuyen-ngu"' in page and 'href="/chuyen-ngu/static/style.css' in page
    assert 'href="/chuyen-ngu/admin/users"' in page and "← ADC Report" in page
    assert 'href="/cdn-cgi/access/logout"' in page                                # Cloudflare's, at the root
    assert client.get("/chuyen-ngu/static/app.js").status_code == 200
    root = client.get("/", headers=h)                                             # on the PC itself only
    assert root.status_code == 307 and root.headers["location"] == "/chuyen-ngu/"
    assert client.get("/admin/users", headers=h).status_code == 404               # nothing outside the prefix
    assert client.get("/healthz").status_code == 200
    assert client.get("/chuyen-ngu/api/voices").json()["error"]                  # API: JSON 403
    assert client.get("/chuyen-ngu/api/voices", headers=h).status_code == 200
    job_id = queued_job(app.state.db, settings)
    app.state.db.update_job(job_id, status="failed")
    r = client.post(f"/chuyen-ngu/jobs/{job_id}/retry", headers={**h, "origin": "https://adc.manusora.com"})
    assert r.status_code == 303 and r.headers["location"] == f"/chuyen-ngu/jobs/{job_id}"


# ------------------------------------------------------------ edit and add
def finished_job(app, db, settings, monkeypatch, calls=None, **kw):
    monkeypatch.setattr(worker_mod.pipeline, "localize", fake_localize(calls=calls))
    job_id = queued_job(db, settings, **kw)
    app.state.worker.run_job(job_id)
    assert db.job(job_id)["status"] == "done"
    return job_id


def test_script_edit_rerenders_one_language_word_for_word(env, monkeypatch):
    app, client, db, settings, _ = env
    calls = []
    job_id = finished_job(app, db, settings, monkeypatch, calls)
    h = {**as_user("ua1@x.com"), **ORIGIN}
    url = f"/api/jobs/{job_id}/langs/es-MX-DaliaNeural/script"
    page = client.get(f"/jobs/{job_id}", headers=h).text
    assert "Sửa lời" in page and 'data-cap="5"' in page and 'data-cap="7"' in page   # 4/(0.8x1); len("Bájala")/0.9

    assert client.post(url, json={"lines": {"1": "Hola", "2": "Bájala"}}, headers=h).status_code == 400  # no change
    assert "trống" in client.post(url, json={"lines": {"1": " ", "2": "x"}}, headers=h).json()["error"]
    assert client.post(url, json={"lines": {"1": "a", "2": "b"}}, headers=as_user("ua1@x.com")).status_code == 403
    assert client.post(url, json={"lines": {"1": "a", "2": "b"}},
                       headers={**as_user("ua2@x.com"), **ORIGIN}).status_code == 404   # not their job

    r = client.post(url, json={"lines": {"1": "¡Hola,\n   amigo!", "2": "Bájala"}}, headers=h)
    assert r.status_code == 200 and r.json()["redirect"] == f"/jobs/{job_id}"
    job = db.job(job_id)
    by_voice = {l["voice"]: l for l in job["langs"]}
    assert job["status"] == "queued" and by_voice["es-MX-DaliaNeural"]["status"] == "queued"
    assert by_voice["es-MX-DaliaNeural"]["script"] == {1: "¡Hola, amigo!", 2: "Bájala"}
    assert by_voice["de-DE-KatjaNeural"]["status"] == "done"                           # untouched
    waiting = client.get(f"/jobs/{job_id}", headers=h).text
    assert "<title>[1/2] ad.mp4" in waiting and 'data-dang-chay="1"' in waiting and "Sửa lời" not in waiting
    # While it waits, nothing else can change the job.
    assert client.post(url, json={"lines": {"1": "x", "2": "y"}}, headers=h).status_code == 409

    app.state.worker.run_job(job_id)
    last = calls[-1]
    assert last["voices"] == ["es-MX-DaliaNeural"] and last["keep_script_text"] is True
    assert last["scripts"] == {"es-MX-DaliaNeural": {1: "¡Hola, amigo!", 2: "Bájala"}}
    assert set(last["all_locales"]) == {"es-MX", "de-DE"}
    assert db.job(job_id)["status"] == "done"
    page = client.get(f"/jobs/{job_id}", headers=h).text
    assert "¡Hola, amigo!" in page and "Lời đã sửa tay" in page
    assert "script_edit" in [a["action"] for a in db.audit()]
    # A retry of that language later still speaks the edited words.
    db.update_lang(job_id, "es-MX-DaliaNeural", status="failed")
    db.update_job(job_id, status="partial")
    client.post(f"/jobs/{job_id}/retry", headers=h)
    app.state.worker.run_job(job_id)
    assert calls[-1]["scripts"] == {"es-MX-DaliaNeural": {1: "¡Hola, amigo!", 2: "Bájala"}}


def test_cancelling_a_rerender_keeps_the_old_video(env, monkeypatch):
    app, client, db, settings, _ = env
    job_id = finished_job(app, db, settings, monkeypatch)
    h = {**as_user("ua1@x.com"), **ORIGIN}
    client.post(f"/api/jobs/{job_id}/langs/es-MX-DaliaNeural/script", json={"lines": {"1": "Hey", "2": "Ya"}},
                headers=h)
    assert client.post(f"/jobs/{job_id}/cancel", headers=h).status_code == 200
    job = db.job(job_id)
    assert job["status"] == "done" and {l["status"] for l in job["langs"]} == {"done"}
    assert client.get(f"/jobs/{job_id}/files/es-MX-DaliaNeural", headers=h).status_code == 200


def test_add_languages_and_change_a_voice(env, monkeypatch):
    app, client, db, settings, _ = env
    calls = []
    job_id = finished_job(app, db, settings, monkeypatch, calls)
    h = {**as_user("ua1@x.com"), **ORIGIN}
    db.update_lang(job_id, "es-MX-DaliaNeural", script=json.dumps({"1": "Mi lema", "2": "Ya"}))
    old_out = settings.jobs_dir / job_id / "out" / "ad_es-MX.mp4"
    assert old_out.is_file()
    page = client.get(f"/jobs/{job_id}", headers=h).text
    assert "Thêm ngôn ngữ hoặc đổi giọng" in page and "es-MX-DaliaNeural" in page

    r = client.post(f"/jobs/{job_id}/langs", data={"voices": ["xx-XX-Nobody"]}, headers=h)
    assert r.status_code == 400 and "xx-XX-Nobody" in r.text
    r = client.post(f"/jobs/{job_id}/langs", data={"voices": ["es-MX-DaliaNeural"]}, headers=h)
    assert r.status_code == 400                                                       # nothing new
    r = client.post(f"/jobs/{job_id}/langs", data={"voices": ["es-MX-JorgeNeural", "en-US-AvaNeural"]}, headers=h)
    assert r.status_code == 200, r.text
    job = db.job(job_id)
    by_voice = {l["voice"]: l for l in job["langs"]}
    assert job["status"] == "queued" and "es-MX-DaliaNeural" not in by_voice
    assert by_voice["es-MX-JorgeNeural"]["status"] == "queued"
    assert by_voice["es-MX-JorgeNeural"]["script"] == {1: "Mi lema", 2: "Ya"}           # the edit carries over
    assert by_voice["en-US-AvaNeural"]["script"] is None
    assert not old_out.exists()                                                       # old voice's video gone

    app.state.worker.run_job(job_id)
    assert sorted(calls[-1]["voices"]) == ["en-US-AvaNeural", "es-MX-JorgeNeural"]
    assert calls[-1]["scripts"] == {"es-MX-JorgeNeural": {1: "Mi lema", 2: "Ya"}}
    job = db.job(job_id)
    assert job["status"] == "done" and len(job["langs"]) == 3
    assert "job_add_langs" in [a["action"] for a in db.audit()]
    # Someone else's job, or a purged one, cannot be changed.
    assert client.post(f"/jobs/{job_id}/langs", data={"voices": ["en-US-AvaNeural"]},
                       headers={**as_user("ua2@x.com"), **ORIGIN}).status_code == 404
    db.update_job(job_id, status="purged")
    assert client.post(f"/jobs/{job_id}/langs", data={"voices": ["en-US-AvaNeural"]}, headers=h).status_code == 400


# ----------------------------------------------------------------- presets
def test_presets_are_shared_but_only_their_creator_changes_them(env):
    app, client, db, *_ = env
    h1, h2, boss = ({**as_user(e), **ORIGIN} for e in ("ua1@x.com", "ua2@x.com", "boss@x.com"))
    body = {"name": "Manusora PDF", "voices": ["es-MX-DaliaNeural", "de-DE-KatjaNeural"],
            "style_notes": "thân mật", "glossary": "Manusora\nPDF"}
    r = client.post("/api/presets", json=body, headers=h1)
    assert r.status_code == 200, r.text
    preset = r.json()["presets"][0]
    assert preset["glossary"] == ["Manusora", "PDF"] and preset["can_edit"]
    assert client.post("/api/presets", json={**body, "voices": []}, headers=h1).status_code == 400
    assert client.post("/api/presets", json={**body, "voices": ["xx-XX-Nobody"]}, headers=h1).status_code == 400
    assert client.post("/api/presets", json={**body, "name": " "}, headers=h1).status_code == 400
    assert client.post("/api/presets", json=body, headers=as_user("ua1@x.com")).status_code == 403  # no Origin

    # The whole team sees it; only the creator (or an admin) can overwrite or delete it.
    seen = client.get("/api/presets", headers=as_user("ua2@x.com")).json()["presets"]
    assert seen[0]["name"] == "Manusora PDF" and not seen[0]["can_edit"]
    assert "Manusora PDF" in client.get("/", headers=as_user("ua2@x.com")).text
    r = client.post("/api/presets", json={**body, "name": "manusora pdf", "voices": ["en-US-AvaNeural"]}, headers=h2)
    assert r.status_code == 403 and "Minh" in r.json()["error"]
    assert client.post(f"/api/presets/{preset['id']}/delete", headers=h2).status_code == 403
    r = client.post("/api/presets", json={**body, "voices": ["en-US-AvaNeural"]}, headers=h1)
    assert r.status_code == 200 and r.json()["presets"][0]["voices"] == ["en-US-AvaNeural"]
    assert len(db.presets()) == 1
    assert client.post(f"/api/presets/{preset['id']}/delete", headers=boss).json()["presets"] == []
    actions = [a["action"] for a in db.audit()]
    assert {"preset_add", "preset_update", "preset_delete"} <= set(actions)


# ------------------------------------------------------------------- usage
def test_usage_counts_rerenders_and_downloads_are_logged(env, monkeypatch):
    app, client, db, settings, _ = env
    job_id = finished_job(app, db, settings, monkeypatch)                 # 2 languages x 100 chars
    h = {**as_user("ua1@x.com"), **ORIGIN}
    client.post(f"/api/jobs/{job_id}/langs/es-MX-DaliaNeural/script", json={"lines": {"1": "Hey", "2": "Ya"}},
                headers=h)
    app.state.worker.run_job(job_id)                                      # +100 chars, +1 render
    assert db.tts_chars_since(0) == 300
    assert db.job_usage(job_id)["renders"] == 3
    [mine] = db.usage_by_user(0)
    assert mine["email"] == "ua1@x.com" and mine["name"] == "Minh" and mine["renders"] == 3 and mine["jobs"] == 1

    client.get(f"/jobs/{job_id}/files/es-MX-DaliaNeural?xem=1", headers=h)    # watching is not a download
    client.get(f"/jobs/{job_id}/files/es-MX-DaliaNeural", headers=h)
    client.get(f"/jobs/{job_id}/all.zip", headers=h)
    actions = [a["action"] for a in db.audit()]
    assert actions.count("download") == 1 and "download_zip" in actions

    page = client.get("/admin/users", headers=as_user("boss@x.com")).text
    assert "Sử dụng tháng này" in page and "Minh" in page and "300" in page
    job_page = client.get(f"/jobs/{job_id}", headers=as_user("boss@x.com")).text
    assert "Chi phí của job" in job_page
    assert "Chi phí của job" not in client.get(f"/jobs/{job_id}", headers=as_user("ua1@x.com")).text


def test_old_database_is_upgraded(tmp_path):
    import sqlite3
    from ualoc.server.db import DB
    path = tmp_path / "old.sqlite3"
    c = sqlite3.connect(path)
    c.executescript("""
        CREATE TABLE jobs (id TEXT PRIMARY KEY, owner_email TEXT NOT NULL, source_name TEXT NOT NULL,
            video_file TEXT NOT NULL, status TEXT NOT NULL, style_notes TEXT NOT NULL DEFAULT '',
            glossary TEXT NOT NULL DEFAULT '[]', source_lang TEXT, lines INTEGER, duration_s REAL, error TEXT,
            summary TEXT, cancel INTEGER NOT NULL DEFAULT 0, attempts INTEGER NOT NULL DEFAULT 0,
            created_at REAL NOT NULL, started_at REAL, finished_at REAL);
        CREATE TABLE job_langs (job_id TEXT NOT NULL, voice TEXT NOT NULL, locale TEXT NOT NULL,
            language TEXT NOT NULL, status TEXT NOT NULL, output TEXT, error TEXT, result TEXT,
            PRIMARY KEY (job_id, voice));
        INSERT INTO jobs (id, owner_email, source_name, video_file, status, summary, created_at, finished_at)
            VALUES ('j1', 'ua1@x.com', 'a.mp4', 'a.mp4', 'done',
                    '{"llm": {"calls": 2, "input_tokens": 1500, "output_tokens": 300}}', 100, 200);
        INSERT INTO job_langs VALUES ('j1', 'es-MX-DaliaNeural', 'es-MX', 'Spanish', 'done', 'a_es.mp4', NULL,
                                      '{"tts_chars": 900}');
    """)
    c.commit()
    c.close()
    db = DB(path)
    assert db.job("j1")["langs"][0]["script"] is None
    assert db.tts_chars_since(0) == 900
    assert db.job_usage("j1") == {"tts_chars": 900, "renders": 1, "llm_calls": 2, "llm_in": 1500, "llm_out": 300}
    DB(path)                                                              # opening again adds nothing twice
    assert db.tts_chars_since(0) == 900


# ------------------------------------------------ user list shared with ADC
class FakeADC:
    """ADC's /api/toi: who holds this JWT, by its own user list."""

    def __init__(self, users=None):
        self.users = dict(users or {})      # email -> (vai_tro, ten); missing = refused
        self.down = False
        self.calls = 0

    def __call__(self, token):
        self.calls += 1
        if self.down:
            raise AdcUnavailable("HTTP 404")
        email = jwt.decode(token, options={"verify_signature": False})["email"]
        if email not in self.users:
            return None
        role, name = self.users[email]
        return {"email": email, "ten": name, "vai_tro": role}


def shared_env(tmp_path, adc, ttl=0.0):
    settings = Settings(data_dir=tmp_path / "d", cf_team_domain=TEAM, cf_access_aud=AUD, dev_email="",
                        bootstrap_admins=("boss@x.com",), retention_days=30, max_upload_mb=5, min_free_gb=0,
                        tts_engine="fake", host="127.0.0.1", port=8090, parent_url="/", parent_name="ADC Report",
                        adc_api="https://adc.example")
    verifier = Verifier(settings, signing_key=lambda t: KEY.public_key(), adc_lookup=adc, adc_ttl=ttl)
    app = create_app(settings, engine=FakeEngine(), llm_factory=FakeLLM, verifier=verifier, start_worker=False)
    return TestClient(app), app.state.db


def test_users_come_from_the_adc_list(tmp_path):
    adc = FakeADC({"af@x.com": ("UA", "AF"), "huy@x.com": ("ADMIN", "Huy"), "boss@x.com": ("UA", "Tuan")})
    client, db = shared_env(tmp_path, adc)
    db.save_user("old@x.com", "Old", "UA")                # only in the tool's own list
    # In ADC: in, with ADC's name and role, without being added here.
    r = client.get("/", headers=as_user("af@x.com"))
    assert r.status_code == 200 and "AF" in r.text and db.user("af@x.com")["role"] == "UA"
    assert client.get("/admin/users", headers=as_user("af@x.com")).status_code == 403
    assert client.get("/admin/users", headers=as_user("huy@x.com")).status_code == 200
    assert client.get("/admin/users", headers=as_user("boss@x.com")).status_code == 200   # UALOC_ADMINS stays admin
    # Not in ADC: out, even though the tool's own list has them.
    r = client.get("/", headers=as_user("old@x.com"))
    assert r.status_code == 403 and "ADC Report" in r.text
    # Role changes and switching someone off in ADC carry over.
    adc.users["af@x.com"] = ("ADMIN", "AF")
    assert client.get("/admin/users", headers=as_user("af@x.com")).status_code == 200
    del adc.users["af@x.com"]
    assert client.get("/", headers=as_user("af@x.com")).status_code == 403
    adc.users["af@x.com"] = ("UA", "AF")
    # The Users page points to ADC; blocking here only blocks this tool.
    page = client.get("/admin/users", headers=as_user("huy@x.com")).text
    assert "Dùng chung danh sách người dùng" in page and 'value="save"' not in page
    admin_post = {**as_user("huy@x.com"), **ORIGIN}
    r = client.post("/admin/users", data={"action": "lock", "email": "af@x.com"}, headers=admin_post)
    assert r.status_code == 200 and "vẫn vào ADC Report" in r.text
    r = client.get("/", headers=as_user("af@x.com"))
    assert r.status_code == 403 and "bị chặn" in r.text
    r = client.post("/admin/users", data={"action": "save", "email": "new@x.com", "name": "N", "role": "UA"},
                    headers=admin_post)
    assert r.status_code == 400 and db.user("new@x.com") is None
    assert any(a["action"] == "user_from_adc" for a in db.audit(50))


def test_own_list_is_used_while_adc_cannot_answer(tmp_path):
    adc = FakeADC()
    adc.down = True                                        # e.g. ADC's /api/toi not deployed yet
    client, db = shared_env(tmp_path, adc, ttl=60)
    db.save_user("ua1@x.com", "Minh", "UA")
    assert client.get("/", headers=as_user("ua1@x.com")).status_code == 200
    assert client.get("/", headers=as_user("nobody@x.com")).status_code == 403
    # An answer is reused for a minute: a job page polls every 4 seconds.
    adc.down, adc.users = False, {"ua2@x.com": ("UA", "Lan")}
    before = adc.calls
    for _ in range(3):
        assert client.get("/", headers=as_user("ua2@x.com")).status_code == 200
    assert adc.calls == before + 1


def test_asking_adc(tmp_path, monkeypatch):
    settings = Settings(data_dir=tmp_path, cf_team_domain=TEAM, cf_access_aud=AUD, dev_email="",
                        bootstrap_admins=(), retention_days=30, max_upload_mb=5, min_free_gb=0,
                        tts_engine="fake", host="127.0.0.1", port=8090, adc_api="https://adc.example")
    verifier = Verifier(settings)
    replies, seen = [], []

    def fake_get(url, headers, **kw):
        seen.append((url, headers["Cf-Access-Jwt-Assertion"]))
        reply = replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return httpx.Response(reply[0], json=reply[1], request=httpx.Request("GET", url))

    monkeypatch.setattr(httpx, "get", fake_get)
    replies.append((200, {"email": "a@x.com", "ten": "A", "vai_tro": "UA"}))
    assert verifier._ask_adc("tok")["ten"] == "A"
    assert seen[-1] == ("https://adc.example/api/toi", "tok")
    replies.append((403, {"error": "no"}))
    assert verifier._ask_adc("tok") is None
    for reply in ((404, {"detail": "Not Found"}), (500, {}), httpx.ConnectError("down")):
        replies.append(reply)
        with pytest.raises(AdcUnavailable):
            verifier._ask_adc("tok")
    with pytest.raises(SettingsError):
        Settings(data_dir=tmp_path, cf_team_domain=TEAM, cf_access_aud=AUD, dev_email="", bootstrap_admins=(),
                 retention_days=30, max_upload_mb=5, min_free_gb=0, tts_engine="fake", host="127.0.0.1",
                 port=8090, adc_api="http://adc.example").check()
