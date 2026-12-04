"""Background worker: runs queued jobs one at a time, in the web process.

One job at a time because the bottlenecks are shared anyway (the Azure quota,
the CPU for speech recognition); inside a job the pipeline already runs up to
four languages in parallel. Running in the web process means job TTS and voice
previews go through the same Azure rate limiter.
"""

from __future__ import annotations

import os
import re
import shutil
import threading
import time
import traceback
from pathlib import Path
from typing import Callable

from ..core import pipeline, transcreate
from ..core.tts import TTSEngine
from .db import DB
from .settings import Settings
from .voices import Catalog

_SECRET_RE = re.compile(r"sk-[A-Za-z0-9_\-*.]{6,}")


def redact(text: str) -> str:
    """Error texts end up on the job page and in its log, which UAs read. OpenAI's
    401 message quotes part of the key; never let any of it through."""
    text = _SECRET_RE.sub("sk-***", text or "")
    for name in ("OPENAI_API_KEY", "AZURE_SPEECH_KEY"):
        value = (os.environ.get(name) or "").strip()
        if len(value) >= 8:
            text = text.replace(value, "***")
    return text


# Errors a UA can fix themselves, said in their language. Anything else is shown
# as it is (redacted), for the admin to look into.
_FRIENDLY = (
    (re.compile(r"^no speech found"), "Không nghe thấy lời thoại nào trong video (chỉ có nhạc hoặc im lặng), "
                                      "nên không có gì để chuyển ngữ."),
    (re.compile(r"has no audio track"), "Video không có tiếng: không có lời thoại để chuyển ngữ."),
    (re.compile(r"has no video stream"), "File này không có hình: hãy tải lên đúng file video."),
    (re.compile(r"^script for .* has no text for lines"), "Lời đã sửa thiếu câu: mở phần Lời thoại, sửa lại rồi lưu."),
)


def friendly(message: str) -> str:
    for pattern, text in _FRIENDLY:
        if pattern.search(message or ""):
            return text
    return message


MIN_FREE_GB = 3       # hard stop: never start a job with less than this free
PURGE_EVERY_S = 6 * 3600
MAX_ATTEMPTS = 2       # a job interrupted by a restart is re-run once, then marked failed


def job_dir(settings: Settings, job_id: str) -> Path:
    return settings.jobs_dir / job_id


class Worker:
    def __init__(self, db: DB, settings: Settings, catalog: Catalog, engine: TTSEngine,
                 llm_factory: Callable[[], transcreate.LLM], *, asr_model: str = "small",
                 poll_s: float = 2.0):
        self.db = db
        self.settings = settings
        self.catalog = catalog
        self.engine = engine
        self.llm_factory = llm_factory
        self.asr_model = asr_model
        self.poll_s = poll_s
        self._stop = threading.Event()
        self._wake = threading.Event()
        self._thread: threading.Thread | None = None
        self._last_purge = 0.0

    # ------------------------------------------------------------ lifecycle
    def start(self) -> None:
        self.recover()
        self._thread = threading.Thread(target=self._loop, name="ualoc-worker", daemon=True)
        self._thread.start()

    def stop(self, timeout: float = 5.0) -> None:
        self._stop.set()
        self._wake.set()
        if self._thread:
            self._thread.join(timeout)

    def wake(self) -> None:
        """A job was queued: start it now instead of at the next poll."""
        self._wake.set()

    def recover(self) -> None:
        """Jobs left 'running' by a restart: run them again once (the caches make that
        cheap), and give up on a job that keeps getting interrupted."""
        for job in self.db.interrupted_jobs():
            if job["attempts"] < MAX_ATTEMPTS:
                self.db.requeue_unfinished(job["id"])
                self.db.log("system", "job_requeued", job["id"], "server restarted while running")
            else:
                self._fail_unfinished(job["id"], "Máy chủ khởi động lại nhiều lần khi job đang chạy.")

    def _loop(self) -> None:
        while not self._stop.is_set():
            try:
                if time.time() - self._last_purge > PURGE_EVERY_S:
                    self.purge_expired()
                job_id = self.db.next_queued()
                if job_id:
                    self.run_job(job_id)
                    continue
            except Exception:
                traceback.print_exc()
            self._wake.wait(self.poll_s)
            self._wake.clear()

    # ------------------------------------------------------------- one job
    def _fail_unfinished(self, job_id: str, message: str) -> None:
        job = self.db.job(job_id)
        if not job:
            return
        for lang in job["langs"]:
            if lang["status"] in ("queued", "running"):
                self.db.update_lang(job_id, lang["voice"], status="failed", error=message)
        done = sum(l["status"] == "done" for l in job["langs"])
        self.db.update_job(job_id, status="partial" if done else "failed", error=message, finished_at=time.time())

    def run_job(self, job_id: str) -> None:
        job = self.db.job(job_id)
        if not job or job["status"] != "queued":
            return
        folder = job_dir(self.settings, job_id)
        log_path = folder / "log.txt"
        log_lock = threading.Lock()

        def log(msg: str) -> None:
            with log_lock, log_path.open("a", encoding="utf-8") as f:
                f.write(f"[{time.strftime('%H:%M:%S')}] {redact(msg)}\n")

        self.db.update_job(job_id, status="running", started_at=time.time(), attempts=job["attempts"] + 1,
                           error=None)
        todo = [l for l in job["langs"] if l["status"] == "queued"]
        previous_output = {l["voice"]: l["output"] for l in todo}
        owner = job["owner_email"]
        llm = None
        try:
            if self.free_gb() < self.settings.min_free_gb:
                self.purge_for_space()
            free_gb = self.free_gb()
            if free_gb < MIN_FREE_GB:
                raise RuntimeError(f"Ổ đĩa máy chủ chỉ còn {free_gb:.1f} GB trống. Báo quản trị viên dọn bớt.")
            voices = []
            for lang in todo:
                voice = self.catalog.get(lang["voice"])
                if voice is None:
                    self.db.update_lang(job_id, lang["voice"], status="failed",
                                        error="Giọng này không còn trong danh sách của Azure.")
                else:
                    voices.append(voice)
            if not voices:
                raise RuntimeError("Không còn ngôn ngữ nào để chạy.")
            llm = self.llm_factory()

            def on_event(event: dict) -> None:
                if event.get("stage") == "source" and event.get("status") == "done":
                    self.db.update_job(job_id, source_lang=event.get("language"), lines=event.get("lines"))
                    return
                voice_name = event.get("voice")
                if not voice_name:
                    return
                status = event["status"]
                if status == "done":
                    result = event["result"]
                    output = Path(result["output"]).name
                    self.db.update_lang(job_id, voice_name, status="done", error=None, output=output, result=result)
                    self.db.add_usage(job_id, owner, voice=voice_name, tts_chars=int(result.get("tts_chars") or 0))
                    old = previous_output.get(voice_name)
                    if old and old != output:     # renamed by a re-run: don't leave the old copy on disk
                        (folder / "out" / old).unlink(missing_ok=True)
                elif status == "failed":
                    self.db.update_lang(job_id, voice_name, status="failed",
                                        error=friendly(redact(event.get("error", "")))[:2000])
                else:
                    self.db.update_lang(job_id, voice_name, status=status)

            # Scripts the UA edited are spoken word for word; the others are written by the model.
            scripts = {l["voice"]: l["script"] for l in todo if l["script"]}
            edited = f", edited script: {', '.join(sorted(scripts))}" if scripts else ""
            log(f"job {job_id}: {len(voices)} voice(s): {', '.join(v.name for v in voices)}{edited}")
            report = pipeline.localize(
                folder / job["video_file"], voices, out_dir=folder / "out", work_dir=folder / "work",
                engine=self.engine, llm=llm, glossary=job["glossary"], asr_model=self.asr_model,
                speeds_path=self.settings.data_dir / "voice_speeds.json", original_audio=pipeline.MUTE,
                style_notes=job["style_notes"], log=log, on_event=on_event,
                should_cancel=lambda: self.db.cancel_requested(job_id),
                scripts=scripts or None, keep_script_text=True,
                all_locales=[l["locale"] for l in job["langs"]],
            )
            ok = [r for r in report["languages"] if "error" not in r]
            summary = {
                "total_seconds": report["total_seconds"],
                "llm_model": report["llm_model"], "llm": report["llm"],
                "tts_chars": sum(r.get("tts_chars", 0) for r in ok),
                "tts_calls": sum(r.get("tts_calls", 0) for r in ok),
            }
            self.db.update_job(job_id, duration_s=report["duration_s"], summary=summary)
        except Exception as exc:
            log(f"FAILED: {exc}\n{traceback.format_exc()}")
            self._fail_unfinished(job_id, friendly(redact(str(exc)))[:2000])
            return
        finally:
            if llm is not None:
                self.db.add_usage(job_id, owner, llm_calls=llm.calls, llm_in=llm.input_tokens,
                                  llm_out=llm.output_tokens)
            # A language the pipeline never reached (cancelled before it started)
            # must not stay "queued" or "running". One that was queued for a
            # re-render and then cancelled keeps the video it already had.
            cancelled = self.db.cancel_requested(job_id)
            for lang in (self.db.job(job_id) or {}).get("langs", []):
                kept = cancelled and lang["output"] and (folder / "out" / lang["output"]).is_file()
                if lang["status"] in ("queued", "running", "cancelled") and kept:
                    self.db.update_lang(job_id, lang["voice"], status="done")
                elif lang["status"] in ("queued", "running"):
                    self.db.update_lang(job_id, lang["voice"], status="cancelled" if cancelled else "failed")

        final = self.db.job(job_id)
        statuses = [l["status"] for l in final["langs"]]
        if all(s == "done" for s in statuses):
            status = "done"
        elif any(s == "done" for s in statuses):
            status = "partial"
        elif final["cancel"]:
            status = "cancelled"
        else:
            status = "failed"
        self.db.update_job(job_id, status=status, finished_at=time.time())
        log(f"job {job_id}: {status}")

    # ---------------------------------------------------------- retention
    def _purge(self, job_id: str, why: str) -> None:
        shutil.rmtree(job_dir(self.settings, job_id), ignore_errors=True)
        self.db.update_job(job_id, status="purged")
        self.db.log("system", "job_purged", job_id, why)

    def free_gb(self) -> float:
        return shutil.disk_usage(self.settings.data_dir).free / 1e9

    def purge_expired(self) -> list[str]:
        self._last_purge = time.time()
        cutoff = time.time() - self.settings.retention_days * 86400
        purged = []
        for job_id in self.db.expired_jobs(cutoff):
            self._purge(job_id, f"older than {self.settings.retention_days} days")
            purged.append(job_id)
        return purged

    def purge_for_space(self) -> list[str]:
        """Disk below UALOC_MIN_FREE_GB: delete finished jobs, oldest first, until it is not."""
        purged = []
        for job_id in self.db.expired_jobs(time.time()):
            if self.free_gb() >= self.settings.min_free_gb:
                break
            self._purge(job_id, f"disk below {self.settings.min_free_gb:g} GB free")
            purged.append(job_id)
        return purged
