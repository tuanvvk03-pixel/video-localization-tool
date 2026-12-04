"""Routes. Every page and API call needs a signed-in, active user; POSTs must also
come from this site (Origin check), as in the ADC web."""

from __future__ import annotations

import json
import os
import re
import shutil
import sys
import time
import unicodedata
import uuid
import zipfile
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Callable
from urllib.parse import urlparse

from fastapi import APIRouter, Body, FastAPI, File, Form, Request, UploadFile
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, RedirectResponse, Response
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from starlette.background import BackgroundTask

from ..core import media, transcreate, tts
from .auth import Denied, User, Verifier
from .db import DB, EDITABLE, Busy
from .settings import Settings, load
from .voices import VI_NAMES, Catalog, Previews, display_name
from .worker import Worker, job_dir, redact

HERE = Path(__file__).resolve().parent
VIDEO_EXTS = {".mp4", ".mov", ".m4v"}
MAX_VOICES = 40
MAX_GLOSSARY = 50
MAX_STYLE_CHARS = 1000
MAX_LINE_CHARS = 400
MAX_PRESET_NAME = 60
# Rough prices for the admin's monthly estimate (USD per 1M characters / tokens).
PRICE_TTS = float(os.environ.get("UALOC_PRICE_TTS_PER_M") or 16)
PRICE_LLM_IN = float(os.environ.get("UALOC_PRICE_LLM_IN_PER_M") or 2.5)
PRICE_LLM_OUT = float(os.environ.get("UALOC_PRICE_LLM_OUT_PER_M") or 15)
EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$")

STATUS_VI = {
    "queued": "Đang chờ", "running": "Đang chạy", "done": "Xong", "partial": "Xong một phần",
    "failed": "Lỗi", "cancelled": "Đã dừng", "purged": "Đã xoá file",
}
STATUS_CLASS = {
    "queued": "cho", "running": "chay", "done": "ok", "partial": "cho", "failed": "loi",
    "cancelled": "tat", "purged": "tat",
}


class BadInput(Exception):
    pass


def safe_file_name(filename: str) -> str:
    """Keep the source name (outputs are named after it) but only safe characters."""
    name = Path(filename or "video.mp4").name
    stem, ext = os.path.splitext(name)
    stem = stem.replace("đ", "d").replace("Đ", "D")
    stem = unicodedata.normalize("NFKD", stem).encode("ascii", "ignore").decode()
    stem = re.sub(r"[^A-Za-z0-9._-]+", "_", stem).strip("._-") or "video"
    return stem[:80] + ext.lower()


def parse_glossary(raw: str) -> list[str]:
    seen, out = set(), []
    for item in re.split(r"[\n,;]+", raw or ""):
        term = item.strip()[:60]
        if term and term.lower() not in seen:
            seen.add(term.lower())
            out.append(term)
    return out[:MAX_GLOSSARY]


def quality(result: dict | None) -> dict:
    """What a UA should listen to before running the video."""
    if not result:
        return {"level": "", "notes": []}
    notes = []
    if result.get("squeezed"):
        notes.append(f"{result['squeezed']} câu phải nén nhanh (tới x{result['max_speed']:.2f})")
    elif result.get("max_speed", 1) > 1.15 + 1e-9:
        notes.append(f"có câu nói nhanh x{result['max_speed']:.2f}")
    if result.get("min_fill", 1) < 0.7:
        notes.append("có câu kết thúc sớm hơn khẩu hình")
    if result.get("shorten_errors"):
        notes.append("có câu không rút gọn được")
    return {"level": "cho" if notes else "ok", "notes": notes}


def line_capacity(row: dict) -> int:
    """About how many characters fit the line's slot at the voice's normal pace,
    measured from the take that was rendered (chars / (fill x speed))."""
    chars, fill, speed = row.get("chars") or len(row.get("text") or ""), row.get("fill"), row.get("speed")
    if chars and fill and speed:
        return max(4, round(chars / (fill * speed)))
    return int(row.get("target_chars") or 0)


def clean_line(text: str) -> str:
    return re.sub(r"\s+", " ", str(text or "")).strip()


def _fmt_time(ts: float | None) -> str:
    return time.strftime("%d/%m %H:%M", time.localtime(ts)) if ts else "—"


def _fmt_seconds(s: float | None) -> str:
    if s is None:
        return "—"
    s = int(round(s))
    return f"{s // 60} phút {s % 60:02d} giây" if s >= 60 else f"{s} giây"


def create_app(settings: Settings | None = None, *, engine: tts.TTSEngine | None = None,
               llm_factory: Callable[[], transcreate.LLM] | None = None, verifier: Verifier | None = None,
               start_worker: bool = True) -> FastAPI:
    settings = settings or load()
    settings.check()
    settings.jobs_dir.mkdir(parents=True, exist_ok=True)
    db = DB(settings.db_path)
    db.ensure_admins(settings.bootstrap_admins)
    engine = engine or tts.make_engine(settings.tts_engine)
    llm_factory = llm_factory or (lambda: transcreate.LLM())
    catalog = Catalog(engine, settings.data_dir / "voices_v2.json")
    previews = Previews(engine, settings.data_dir / "previews", llm_factory)
    worker = Worker(db, settings, catalog, engine, llm_factory,
                    asr_model=os.environ.get("UALOC_ASR_MODEL") or "small")
    verifier = verifier or Verifier(settings)
    max_seconds = float(os.environ.get("UALOC_MAX_SECONDS") or 180)

    @asynccontextmanager
    async def lifespan(_app):
        if start_worker:
            worker.start()
        yield
        worker.stop()

    # Every page lives under `base` ("" on its own domain, "/chuyen-ngu" under the
    # ADC web's domain). Redirects stay relative so they never point the browser at
    # the tunnel's own hostname.
    base = settings.base_path
    app = FastAPI(title="UA Localizer", docs_url=None, redoc_url=None, openapi_url=None, lifespan=lifespan)
    app.state.db, app.state.worker, app.state.settings = db, worker, settings
    app.mount(f"{base}/static", StaticFiles(directory=HERE / "static"), name="static")
    r = APIRouter()
    templates = Jinja2Templates(directory=HERE / "templates")
    templates.env.filters["ts"] = _fmt_time
    templates.env.filters["secs"] = _fmt_seconds
    templates.env.globals.update(
        STATUS_VI=STATUS_VI, STATUS_CLASS=STATUS_CLASS, base=base,
        vi_name=lambda locale: VI_NAMES.get(locale.split("-")[0].lower(), ""),
        voice_label=lambda name, locale: display_name(tts.Voice(name, locale, "", "")),
    )
    static_ver = str(int(max(p.stat().st_mtime for p in (HERE / "static").iterdir())))

    # ------------------------------------------------------------ helpers
    def current(request: Request) -> User:
        return verifier.user(db, request.headers, request.cookies)

    def same_origin(request: Request) -> None:
        """Forms may only be posted from this site (blocks cross-site form posts)."""
        sent = request.headers.get("origin") or request.headers.get("referer") or ""
        # The site's own names: the Host the request arrived with, and the public name
        # behind the tunnel (in case cloudflared rewrites Host to 127.0.0.1:8090).
        ours = {h.lower() for h in (request.headers.get("host"), request.headers.get("x-forwarded-host"),
                                    settings.public_host) if h}
        if not sent or urlparse(sent).netloc.lower() not in ours:
            raise Denied("Yêu cầu không đến từ trang của công cụ nên đã bị chặn.")

    def admin(request: Request) -> User:
        user = current(request)
        if not user.is_admin:
            raise Denied("Trang này chỉ dành cho quản trị viên.")
        return user

    def render(request: Request, name: str, user: User | None, status_code: int = 200, **ctx) -> HTMLResponse:
        return templates.TemplateResponse(
            request, name, {"user": user, "static_ver": static_ver, "settings": settings,
                            "shared_users": verifier.shares_adc_users, **ctx},
            status_code=status_code,
        )

    def pick_voices(names: list[str]) -> list[tts.Voice]:
        """The voices a form named, checked: known, at most MAX_VOICES, one per locale."""
        chosen = []
        for name in dict.fromkeys(v.strip() for v in names if v and v.strip()):
            voice = catalog.get(name)
            if voice is None:
                raise BadInput(f"Không có giọng {name}.")
            chosen.append(voice)
        if len(chosen) > MAX_VOICES:
            raise BadInput(f"Tối đa {MAX_VOICES} ngôn ngữ mỗi lần.")
        locales = [v.locale for v in chosen]
        dupes = sorted({l for l in locales if locales.count(l) > 1})
        if dupes:
            raise BadInput(f"Mỗi ngôn ngữ chỉ chọn một giọng (đang chọn trùng: {', '.join(dupes)}).")
        return chosen

    def presets_for(user: User) -> list[dict]:
        return [dict(p, can_edit=user.is_admin or p["created_by"] == user.email) for p in db.presets()]

    def owned_job(user: User, job_id: str) -> dict | None:
        job = db.job(job_id) if re.fullmatch(r"[0-9a-f-]{10,40}", job_id or "") else None
        if not job or (job["owner_email"] != user.email and not user.is_admin):
            return None    # 404 either way: don't reveal other people's jobs
        return job

    def not_found(request: Request, user: User) -> HTMLResponse:
        return render(request, "message.html", user, 404, title="Không tìm thấy",
                      message="Không có job này, hoặc bạn không có quyền xem.")

    @app.exception_handler(Denied)
    async def _denied(request: Request, exc: Denied):
        if request.url.path.startswith(f"{base}/api/"):
            return JSONResponse({"error": str(exc)}, status_code=403)
        return render(request, "denied.html", None, 403, reason=str(exc))

    @app.middleware("http")
    async def _limits(request: Request, call_next):
        # Reject an oversized upload before reading it.
        if request.method == "POST" and request.url.path == f"{base}/jobs":
            size = int(request.headers.get("content-length") or 0)
            if size > (settings.max_upload_mb + 1) * 1024 * 1024:
                msg = f"Video quá lớn: tối đa {settings.max_upload_mb} MB."
                return JSONResponse({"error": msg}, status_code=413)
        response = await call_next(request)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("Referrer-Policy", "same-origin")
        response.headers.setdefault("X-Frame-Options", "DENY")
        return response

    # -------------------------------------------------------------- pages
    @app.get("/healthz")
    def healthz():
        return {"ok": True}

    def home_page(request: Request, user: User, *, error: str = "", form: dict | None = None,
                  status_code: int = 200) -> HTMLResponse:
        jobs = db.jobs(owner=None if user.is_admin else user.email, limit=50)
        created = request.query_params.get("da_tao", "")      # after uploading several videos
        return render(request, "home.html", user, status_code, page="home", jobs=jobs, error=error,
                      form=form or {}, max_upload_mb=settings.max_upload_mb, max_seconds=int(max_seconds),
                      presets=presets_for(user), created=created if created.isdigit() else "")

    @r.get("/", response_class=HTMLResponse)
    def home(request: Request):
        return home_page(request, current(request))

    @r.post("/jobs")
    def create_job(request: Request, video: UploadFile | None = File(None), voices: list[str] = Form([]),
                   style_notes: str = Form(""), glossary: str = Form("")):
        user = current(request)
        same_origin(request)
        wants_json = request.headers.get("x-ualoc-upload") == "1"
        form = {"voices": voices, "style_notes": style_notes, "glossary": glossary}
        job_id = db.new_job_id()
        folder = job_dir(settings, job_id)
        try:
            chosen = pick_voices(voices)
            if not chosen:
                raise BadInput("Chọn ít nhất một giọng đọc.")
            locales = [v.locale for v in chosen]
            if style_notes and len(style_notes) > MAX_STYLE_CHARS:
                raise BadInput(f"Ghi chú văn phong tối đa {MAX_STYLE_CHARS} ký tự.")
            if video is None or not video.filename:
                raise BadInput("Chưa chọn video.")
            name = safe_file_name(video.filename)
            if Path(name).suffix not in VIDEO_EXTS:
                raise BadInput("Chỉ nhận video .mp4, .mov hoặc .m4v.")

            folder.mkdir(parents=True)
            target = folder / name
            limit = settings.max_upload_mb * 1024 * 1024
            written = 0
            with target.open("wb") as out:
                while chunk := video.file.read(1024 * 1024):
                    written += len(chunk)
                    if written > limit:
                        raise BadInput(f"Video quá lớn: tối đa {settings.max_upload_mb} MB.")
                    out.write(chunk)
            try:
                info = media.probe(target)
            except Exception as exc:
                try:
                    media.ffprobe()
                except media.MediaError as missing:
                    # The server's fault, not the file's: say so, so nobody re-exports a good video.
                    print(f"error: {missing}", file=sys.stderr, flush=True)
                    raise BadInput("Máy chủ chưa tìm thấy ffprobe nên chưa đọc được video nào. "
                                   "Báo quản trị viên kiểm tra FFPROBE_BIN trong ualoc\\.env.")
                print(f"probe failed for {name}: {redact(str(exc))[:300]}", file=sys.stderr, flush=True)
                raise BadInput("Không đọc được file này như một video.")
            if not info.has_audio:
                raise BadInput("Video không có tiếng: không có lời thoại để chuyển ngữ.")
            if info.duration > max_seconds:
                raise BadInput(f"Video dài {info.duration:.0f} giây; tối đa {max_seconds:.0f} giây.")
        except BadInput as exc:
            shutil.rmtree(folder, ignore_errors=True)
            if wants_json:
                return JSONResponse({"error": str(exc)}, status_code=400)
            return home_page(request, user, error=str(exc), form=form, status_code=400)

        db.create_job(job_id, owner=user.email, source_name=video.filename, video_file=name,
                      style_notes=style_notes.strip(), glossary=parse_glossary(glossary),
                      voices=[{"name": v.name, "locale": v.locale, "language": v.language} for v in chosen])
        db.log(user.email, "job_create", job_id, f"{name} -> {', '.join(locales)}")
        worker.wake()
        url = f"{base}/jobs/{job_id}"
        if wants_json:
            return JSONResponse({"redirect": url})
        return RedirectResponse(url, status_code=303)

    def lines_for(job: dict, voice: str) -> list[dict]:
        path = job_dir(settings, job["id"]) / "work" / voice / "lines.json"
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return []

    def can_change(job: dict) -> bool:
        """Finished, and the source video is still on disk: languages can be edited or added."""
        return job["status"] in EDITABLE and (job_dir(settings, job["id"]) / job["video_file"]).is_file()

    def job_view(request: Request, user: User, job: dict, *, error: str = "", status_code: int = 200):
        editable = can_change(job)
        for lang in job["langs"]:
            lang["quality"] = quality(lang["result"])
            show = lang["status"] == "done" or (editable and lang["status"] in ("failed", "cancelled"))
            lang["lines"] = lines_for(job, lang["voice"]) if show else []
            for row in lang["lines"]:
                row["cap"] = line_capacity(row)
        log_tail = ""
        log_path = job_dir(settings, job["id"]) / "log.txt"
        if log_path.is_file():
            log_tail = "\n".join(log_path.read_text(encoding="utf-8", errors="replace").splitlines()[-40:])
        owner = db.user(job["owner_email"])
        return render(request, "job.html", user, status_code, page="job", job=job, log_tail=log_tail,
                      owner_name=owner["name"] if owner else job["owner_email"],
                      ahead=db.queue_position(job["id"]) if job["status"] == "queued" else 0,
                      can_zip=sum(l["status"] == "done" for l in job["langs"]) > 1,
                      editable=editable, error=error, max_line_chars=MAX_LINE_CHARS,
                      usage=db.job_usage(job["id"]) if user.is_admin else None,
                      n_done=sum(l["status"] == "done" for l in job["langs"]))

    @r.get("/jobs/{job_id}", response_class=HTMLResponse)
    def job_page(request: Request, job_id: str):
        user = current(request)
        job = owned_job(user, job_id)
        if not job:
            return not_found(request, user)
        return job_view(request, user, job)

    @r.post("/api/jobs/{job_id}/langs/{voice}/script")
    def save_script(request: Request, job_id: str, voice: str, payload: dict = Body(...)):
        """A UA's edit of one language: re-render it speaking exactly these words.
        Only the lines that changed are sent to Azure again (the rest hit the cache)."""
        user = current(request)
        same_origin(request)
        job = owned_job(user, job_id)
        lang = next((l for l in job["langs"] if l["voice"] == voice), None) if job else None
        if not lang:
            return JSONResponse({"error": "Không tìm thấy ngôn ngữ này."}, status_code=404)
        if not can_change(job):
            return JSONResponse({"error": "Job đang chạy hoặc file đã bị xoá: chưa sửa được."}, status_code=409)
        rows = lines_for(job, voice)
        if not rows:
            return JSONResponse({"error": "Ngôn ngữ này chưa có lời thoại để sửa."}, status_code=409)
        sent = payload.get("lines") if isinstance(payload, dict) else None
        if not isinstance(sent, dict):
            return JSONResponse({"error": "Dữ liệu gửi lên không đúng."}, status_code=400)
        script, changed = {}, 0
        for row in rows:
            text = clean_line(sent.get(str(row["id"]), ""))
            if not text:
                return JSONResponse({"error": f"Câu {row['id']} đang để trống."}, status_code=400)
            if len(text) > MAX_LINE_CHARS:
                return JSONResponse({"error": f"Câu {row['id']} dài quá {MAX_LINE_CHARS} ký tự."}, status_code=400)
            script[int(row["id"])] = text
            changed += text != clean_line(row.get("text"))
        if not changed and lang["status"] == "done":
            return JSONResponse({"error": "Chưa sửa câu nào."}, status_code=400)
        try:
            db.set_script(job_id, voice, script)
        except Busy:
            return JSONResponse({"error": "Job vừa được chạy lại: tải lại trang rồi sửa tiếp."}, status_code=409)
        db.log(user.email, "script_edit", job_id, f"{voice}: {changed} line(s) changed")
        worker.wake()
        return {"redirect": f"{base}/jobs/{job_id}"}

    @r.post("/jobs/{job_id}/langs", response_class=HTMLResponse)
    def add_langs(request: Request, job_id: str, voices: list[str] = Form([])):
        """More languages on a finished job, or another voice for one it has. The
        speech recognition of the source is cached, so only the new languages run."""
        user = current(request)
        same_origin(request)
        job = owned_job(user, job_id)
        if not job:
            return not_found(request, user)
        try:
            if not can_change(job):
                raise BadInput("Job đang chạy hoặc file đã bị xoá: chưa thêm được ngôn ngữ.")
            have = {l["voice"] for l in job["langs"]}
            chosen = [v for v in pick_voices(voices) if v.name not in have]
            if not chosen:
                raise BadInput("Chưa chọn ngôn ngữ hay giọng mới nào.")
            locales_after = {l["locale"] for l in job["langs"]} | {v.locale for v in chosen}
            if len(locales_after) > MAX_VOICES:
                raise BadInput(f"Một job tối đa {MAX_VOICES} ngôn ngữ.")
            replaced = db.add_langs(job_id, [{"name": v.name, "locale": v.locale, "language": v.language}
                                             for v in chosen])
        except Busy:
            return job_view(request, user, db.job(job_id), error="Job vừa được chạy lại: tải lại trang rồi thử lại.",
                            status_code=409)
        except BadInput as exc:
            return job_view(request, user, job, error=str(exc), status_code=400)
        for old in replaced:
            if old["output"]:
                (job_dir(settings, job_id) / "out" / old["output"]).unlink(missing_ok=True)
        swapped = ", ".join(f"{o['voice']} -> {next(v.name for v in chosen if v.locale == o['locale'])}"
                            for o in replaced)
        db.log(user.email, "job_add_langs", job_id,
               ", ".join(v.locale for v in chosen) + (f" (voice changed: {swapped})" if swapped else ""))
        worker.wake()
        return RedirectResponse(f"{base}/jobs/{job_id}", status_code=303)

    @r.get("/api/jobs/{job_id}")
    def job_status(request: Request, job_id: str):
        user = current(request)
        job = owned_job(user, job_id)
        if not job:
            return JSONResponse({"error": "not found"}, status_code=404)
        return {
            "status": job["status"], "cancel": bool(job["cancel"]),
            "ahead": db.queue_position(job_id) if job["status"] == "queued" else 0,
            "langs": [{"voice": l["voice"], "status": l["status"]} for l in job["langs"]],
        }

    @r.post("/jobs/{job_id}/cancel")
    def cancel_job(request: Request, job_id: str):
        user = current(request)
        same_origin(request)
        job = owned_job(user, job_id)
        if not job:
            return not_found(request, user)
        if job["status"] in ("queued", "running"):
            db.request_cancel(job_id)
            db.log(user.email, "job_cancel", job_id)
        return RedirectResponse(f"{base}/jobs/{job_id}", status_code=303)

    @r.post("/jobs/{job_id}/retry")
    def retry_job(request: Request, job_id: str):
        user = current(request)
        same_origin(request)
        job = owned_job(user, job_id)
        if not job:
            return not_found(request, user)
        if job["status"] in ("partial", "failed", "cancelled"):
            n = db.requeue_unfinished(job_id)
            db.log(user.email, "job_retry", job_id, f"{n} language(s)")
            worker.wake()
        return RedirectResponse(f"{base}/jobs/{job_id}", status_code=303)

    @r.post("/jobs/{job_id}/delete")
    def delete_job(request: Request, job_id: str):
        user = current(request)
        same_origin(request)
        job = owned_job(user, job_id)
        if not job:
            return not_found(request, user)
        if job["status"] in ("queued", "running"):
            return render(request, "message.html", user, 409, title="Chưa xoá được",
                          message="Job đang chạy hoặc đang chờ. Bấm Dừng trước, rồi xoá.")
        shutil.rmtree(job_dir(settings, job_id), ignore_errors=True)
        db.update_job(job_id, status="purged")
        db.log(user.email, "job_delete", job_id)
        return RedirectResponse(f"{base}/", status_code=303)

    def output_path(job: dict, lang: dict) -> Path | None:
        if lang["status"] != "done" or not lang["output"]:
            return None
        path = job_dir(settings, job["id"]) / "out" / lang["output"]
        return path if path.is_file() else None

    @r.get("/jobs/{job_id}/files/{voice}")
    def download(request: Request, job_id: str, voice: str):
        user = current(request)
        job = owned_job(user, job_id)
        lang = next((l for l in job["langs"] if l["voice"] == voice), None) if job else None
        path = output_path(job, lang) if lang else None
        if not path:
            return not_found(request, user)
        inline = request.query_params.get("xem") == "1"
        if not inline:      # the player's range requests would flood the log
            db.log(user.email, "download", job_id, voice)
        return FileResponse(path, media_type="video/mp4", filename=path.name,
                            content_disposition_type="inline" if inline else "attachment")

    @r.get("/jobs/{job_id}/all.zip")
    def download_zip(request: Request, job_id: str):
        user = current(request)
        job = owned_job(user, job_id)
        if not job:
            return not_found(request, user)
        files = [p for p in (output_path(job, l) for l in job["langs"]) if p]
        if not files:
            return not_found(request, user)
        # Built per download and deleted after sending: a stored copy would double
        # the disk use of every job (outputs are as large as the source video).
        stem = Path(job["video_file"]).stem
        archive = job_dir(settings, job_id) / f".zip-{uuid.uuid4().hex[:8]}.zip"
        with zipfile.ZipFile(archive, "w", compression=zipfile.ZIP_STORED) as z:   # mp4 is already compressed
            for p in files:
                z.write(p, arcname=p.name)
        db.log(user.email, "download_zip", job_id, f"{len(files)} file(s)")
        return FileResponse(archive, media_type="application/zip", filename=f"{stem}_{len(files)}_languages.zip",
                            background=BackgroundTask(archive.unlink, missing_ok=True))

    # ---------------------------------------------------------------- voices
    @r.get("/api/voices")
    def voices_api(request: Request):
        current(request)
        try:
            return {"groups": catalog.grouped()}
        except Exception as exc:
            return JSONResponse({"error": f"Không tải được danh sách giọng: {redact(str(exc))}"}, status_code=502)

    @r.get("/api/voices/{name}/preview")
    def voice_preview(request: Request, name: str):
        current(request)
        voice = catalog.get(name)
        if voice is None:
            return JSONResponse({"error": "unknown voice"}, status_code=404)
        try:
            path = previews.clip(voice)
        except Exception as exc:
            return JSONResponse({"error": f"Không tạo được bản nghe thử: {redact(str(exc))}"}, status_code=502)
        return FileResponse(path, media_type="audio/wav", headers={"Cache-Control": "private, max-age=604800"})

    # --------------------------------------------------------------- presets
    # Shared by the whole team: one per app (its voices, style notes, words to keep).
    @r.get("/api/presets")
    def presets_api(request: Request):
        return {"presets": presets_for(current(request))}

    @r.post("/api/presets")
    def save_preset(request: Request, payload: dict = Body(...)):
        user = current(request)
        same_origin(request)
        p = payload if isinstance(payload, dict) else {}
        name = clean_line(p.get("name"))[:MAX_PRESET_NAME]
        style = str(p.get("style_notes") or "").strip()
        try:
            if not name:
                raise BadInput("Đặt tên cho preset (ví dụ tên app).")
            if len(style) > MAX_STYLE_CHARS:
                raise BadInput(f"Ghi chú văn phong tối đa {MAX_STYLE_CHARS} ký tự.")
            raw_voices = p.get("voices") if isinstance(p.get("voices"), list) else []
            voices = pick_voices([str(v) for v in raw_voices])
            if not voices:
                raise BadInput("Chọn ít nhất một giọng trước khi lưu preset.")
        except BadInput as exc:
            return JSONResponse({"error": str(exc)}, status_code=400)
        existing = db.preset_by_name(name)
        if existing and not (user.is_admin or existing["created_by"] == user.email):
            owner = db.user(existing["created_by"])
            who = owner["name"] if owner else existing["created_by"]
            return JSONResponse({"error": f"Preset \"{existing['name']}\" do {who} tạo: đặt tên khác, "
                                          "hoặc nhờ người đó / quản trị viên sửa."}, status_code=403)
        preset_id = db.save_preset(name, voices=[v.name for v in voices], style_notes=style,
                                   glossary=parse_glossary(str(p.get("glossary") or "")), email=user.email)
        db.log(user.email, "preset_update" if existing else "preset_add", name, f"{len(voices)} voice(s)")
        return {"presets": presets_for(user), "id": preset_id}

    @r.post("/api/presets/{preset_id}/delete")
    def delete_preset(request: Request, preset_id: int):
        user = current(request)
        same_origin(request)
        preset = db.preset(preset_id)
        if not preset:
            return JSONResponse({"error": "Không có preset này."}, status_code=404)
        if not (user.is_admin or preset["created_by"] == user.email):
            return JSONResponse({"error": "Chỉ người tạo preset hoặc quản trị viên được xoá."}, status_code=403)
        db.delete_preset(preset_id)
        db.log(user.email, "preset_delete", preset["name"])
        return {"presets": presets_for(user)}

    # ----------------------------------------------------------------- admin
    def month_start() -> float:
        t = time.localtime()
        return time.mktime((t.tm_year, t.tm_mon, 1, 0, 0, 0, 0, 0, -1))

    def users_page(request: Request, user: User, *, notice: str = "", error: str = "", added: str = "",
                   status_code: int = 200) -> HTMLResponse:
        usage = db.usage_by_user(month_start())
        for u in usage:
            u["usd"] = (u["tts_chars"] * PRICE_TTS + u["llm_in"] * PRICE_LLM_IN + u["llm_out"] * PRICE_LLM_OUT) / 1e6
        return render(request, "users.html", user, status_code, page="users", users=db.users(),
                      audit=db.audit(100), notice=notice, error=error, added=added,
                      tts_chars_month=db.tts_chars_since(month_start()), free_gb=worker.free_gb(),
                      usage=usage, prices=(PRICE_TTS, PRICE_LLM_IN, PRICE_LLM_OUT))

    @r.get("/admin/users", response_class=HTMLResponse)
    def users_get(request: Request):
        return users_page(request, admin(request))

    @r.post("/admin/users", response_class=HTMLResponse)
    def users_post(request: Request, action: str = Form(...), email: str = Form(""), name: str = Form(""),
                   role: str = Form("UA")):
        user = admin(request)
        same_origin(request)
        email = email.strip().lower()
        if not EMAIL_RE.match(email):
            return users_page(request, user, error="Email không hợp lệ.", status_code=400)
        target = db.user(email)
        if action == "save":
            if verifier.shares_adc_users:
                return users_page(request, user, status_code=400, error=(
                    f"Danh sách người dùng dùng chung với {settings.parent_name}: "
                    f"thêm người hoặc đổi vai trò ở {settings.parent_name} → Người dùng."))
            name = name.strip()[:60]
            role = role if role in ("UA", "ADMIN") else "UA"
            if not name:
                return users_page(request, user, error="Cần tên hiển thị.", status_code=400)
            if target and target["role"] == "ADMIN" and role != "ADMIN":
                if email == user.email:
                    return users_page(request, user, error="Không tự hạ quyền của chính mình.", status_code=400)
                if target["active"] and db.active_admins() <= 1:
                    return users_page(request, user, error="Phải còn ít nhất một quản trị viên.", status_code=400)
            is_new = db.save_user(email, name, role)
            db.log(user.email, "user_add" if is_new else "user_update", email, f"{name} {role}")
            return users_page(request, user, notice=f"Đã lưu {email}.", added=email if is_new else "")
        if not target:
            return users_page(request, user, error=f"Không có {email}.", status_code=404)
        if action == "lock":
            if email == user.email:
                return users_page(request, user, error="Không tự khoá chính mình.", status_code=400)
            if target["role"] == "ADMIN" and target["active"] and db.active_admins() <= 1:
                return users_page(request, user, error="Không khoá quản trị viên cuối cùng.", status_code=400)
            db.set_active(email, False)
            db.log(user.email, "user_lock", email)
            if verifier.shares_adc_users:
                return users_page(request, user, notice=f"Đã chặn {email} dùng công cụ chuyển ngữ. "
                                                         f"Họ vẫn vào {settings.parent_name} bình thường.")
            return users_page(request, user, notice=f"Đã khoá {email}: từ giờ họ không vào được công cụ.")
        if action == "unlock":
            db.set_active(email, True)
            db.log(user.email, "user_unlock", email)
            return users_page(request, user, notice=f"Đã mở khoá {email}.")
        return users_page(request, user, error="Thao tác không hợp lệ.", status_code=400)

    if base:
        @app.get(base, include_in_schema=False)
        def _base_without_slash():
            return RedirectResponse(f"{base}/", status_code=307)

        @app.get("/", include_in_schema=False)
        def _root():
            # Only reachable on the PC itself (the ADC Worker routes just /chuyen-ngu/*).
            return RedirectResponse(f"{base}/", status_code=307)
    app.include_router(r, prefix=base)
    return app
