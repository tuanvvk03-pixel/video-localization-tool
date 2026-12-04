"""SQLite store: users, jobs, per-language rows, presets, usage, audit log.

One connection per call (WAL mode), so the web threads and the worker thread
never share a connection object.
"""

from __future__ import annotations

import json
import sqlite3
import time
import uuid
from contextlib import contextmanager
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    email       TEXT PRIMARY KEY,
    name        TEXT NOT NULL,
    role        TEXT NOT NULL CHECK (role IN ('UA', 'ADMIN')),
    active      INTEGER NOT NULL DEFAULT 1,
    created_at  REAL NOT NULL,
    updated_at  REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS jobs (
    id            TEXT PRIMARY KEY,
    owner_email   TEXT NOT NULL,
    source_name   TEXT NOT NULL,
    video_file    TEXT NOT NULL,
    status        TEXT NOT NULL,          -- queued | running | done | partial | failed | cancelled | purged
    style_notes   TEXT NOT NULL DEFAULT '',
    glossary      TEXT NOT NULL DEFAULT '[]',
    source_lang   TEXT,
    lines         INTEGER,
    duration_s    REAL,
    error         TEXT,
    summary       TEXT,                   -- JSON: run time, LLM and TTS usage
    cancel        INTEGER NOT NULL DEFAULT 0,
    attempts      INTEGER NOT NULL DEFAULT 0,
    created_at    REAL NOT NULL,
    started_at    REAL,
    finished_at   REAL
);
CREATE INDEX IF NOT EXISTS jobs_owner ON jobs (owner_email, created_at);
CREATE INDEX IF NOT EXISTS jobs_status ON jobs (status, created_at);
CREATE TABLE IF NOT EXISTS job_langs (
    job_id      TEXT NOT NULL REFERENCES jobs (id) ON DELETE CASCADE,
    voice       TEXT NOT NULL,
    locale      TEXT NOT NULL,
    language    TEXT NOT NULL,
    status      TEXT NOT NULL,            -- queued | running | done | failed | cancelled
    output      TEXT,                     -- file name inside the job's out/ folder
    error       TEXT,
    result      TEXT,                     -- JSON from pipeline.localize_one
    script      TEXT,                     -- JSON {line id: text} the UA edited; spoken as written
    PRIMARY KEY (job_id, voice)
);
CREATE TABLE IF NOT EXISTS presets (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    name        TEXT NOT NULL UNIQUE COLLATE NOCASE,
    voices      TEXT NOT NULL DEFAULT '[]',
    style_notes TEXT NOT NULL DEFAULT '',
    glossary    TEXT NOT NULL DEFAULT '[]',
    created_by  TEXT NOT NULL,
    updated_by  TEXT NOT NULL,
    updated_at  REAL NOT NULL
);
-- What each run actually used, kept even after a language is re-rendered (its
-- result is then overwritten) or its job is purged.
CREATE TABLE IF NOT EXISTS usage (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    at          REAL NOT NULL,
    job_id      TEXT NOT NULL,
    email       TEXT NOT NULL,
    voice       TEXT NOT NULL DEFAULT '',  -- '' for a run's model calls
    tts_chars   INTEGER NOT NULL DEFAULT 0,
    llm_calls   INTEGER NOT NULL DEFAULT 0,
    llm_in      INTEGER NOT NULL DEFAULT 0,
    llm_out     INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS usage_at ON usage (at);
CREATE INDEX IF NOT EXISTS usage_job ON usage (job_id);
CREATE TABLE IF NOT EXISTS audit (
    id      INTEGER PRIMARY KEY AUTOINCREMENT,
    at      REAL NOT NULL,
    email   TEXT NOT NULL,
    action  TEXT NOT NULL,
    target  TEXT NOT NULL DEFAULT '',
    detail  TEXT NOT NULL DEFAULT ''
);
"""

FINISHED = ("done", "partial", "failed", "cancelled", "purged")
EDITABLE = ("done", "partial", "failed", "cancelled")   # job states a UA may change and re-run


class Busy(Exception):
    """The job is queued or running (or its files are gone): it cannot be changed now."""


def _settle(c: sqlite3.Connection, job_id: str) -> str:
    """Job status from its languages, once none of them is waiting or running."""
    statuses = [r[0] for r in c.execute("SELECT status FROM job_langs WHERE job_id = ?", (job_id,))]
    if statuses and all(s == "done" for s in statuses):
        return "done"
    if any(s == "done" for s in statuses):
        return "partial"
    return "cancelled"


class DB:
    def __init__(self, path: Path):
        self.path = path
        path.parent.mkdir(parents=True, exist_ok=True)
        with self.conn() as c:
            c.execute("PRAGMA journal_mode=WAL")
            had_usage = c.execute("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'usage'").fetchone()
            had_jobs = c.execute("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'jobs'").fetchone()
            c.executescript(SCHEMA)
            self._migrate(c, backfill_usage=bool(had_jobs and not had_usage))

    @staticmethod
    def _migrate(c: sqlite3.Connection, *, backfill_usage: bool) -> None:
        """Bring a database made by an older version up to date."""
        cols = {r["name"] for r in c.execute("PRAGMA table_info(job_langs)")}
        if "script" not in cols:
            c.execute("ALTER TABLE job_langs ADD COLUMN script TEXT")
        if backfill_usage:
            for row in c.execute("SELECT l.job_id, l.voice, l.result, j.owner_email, "
                                 "COALESCE(j.finished_at, j.created_at) AS at "
                                 "FROM job_langs l JOIN jobs j ON j.id = l.job_id WHERE l.result IS NOT NULL").fetchall():
                chars = int((json.loads(row["result"]) or {}).get("tts_chars") or 0)
                c.execute("INSERT INTO usage (at, job_id, email, voice, tts_chars) VALUES (?, ?, ?, ?, ?)",
                          (row["at"], row["job_id"], row["owner_email"], row["voice"], chars))
            for row in c.execute("SELECT id, owner_email, summary, COALESCE(finished_at, created_at) AS at "
                                 "FROM jobs WHERE summary IS NOT NULL").fetchall():
                llm = (json.loads(row["summary"]) or {}).get("llm") or {}
                c.execute("INSERT INTO usage (at, job_id, email, llm_calls, llm_in, llm_out) VALUES (?, ?, ?, ?, ?, ?)",
                          (row["at"], row["id"], row["owner_email"], int(llm.get("calls") or 0),
                           int(llm.get("input_tokens") or 0), int(llm.get("output_tokens") or 0)))

    @contextmanager
    def conn(self):
        c = sqlite3.connect(self.path, timeout=30)
        c.row_factory = sqlite3.Row
        c.execute("PRAGMA foreign_keys=ON")
        try:
            yield c
            c.commit()
        finally:
            c.close()

    # ------------------------------------------------------------------ users
    def user(self, email: str) -> dict | None:
        with self.conn() as c:
            row = c.execute("SELECT * FROM users WHERE email = ?", (email.lower(),)).fetchone()
        return dict(row) if row else None

    def users(self) -> list[dict]:
        with self.conn() as c:
            rows = c.execute("SELECT * FROM users ORDER BY active DESC, role, name").fetchall()
        return [dict(r) for r in rows]

    def save_user(self, email: str, name: str, role: str) -> bool:
        """Insert or update name/role. Returns True when the user is new."""
        now = time.time()
        email = email.strip().lower()
        with self.conn() as c:
            exists = c.execute("SELECT 1 FROM users WHERE email = ?", (email,)).fetchone()
            if exists:
                c.execute("UPDATE users SET name = ?, role = ?, updated_at = ? WHERE email = ?",
                          (name, role, now, email))
            else:
                c.execute("INSERT INTO users (email, name, role, active, created_at, updated_at) "
                          "VALUES (?, ?, ?, 1, ?, ?)", (email, name, role, now, now))
        return not exists

    def sync_user(self, email: str, name: str, role: str) -> str:
        """Mirror someone from the ADC user list: add them (active) or refresh name and
        role. `active` is left alone, so a block set in this tool stays. Returns what
        changed ("" when nothing did)."""
        now = time.time()
        email = email.strip().lower()
        with self.conn() as c:
            row = c.execute("SELECT name, role FROM users WHERE email = ?", (email,)).fetchone()
            if row is None:
                c.execute("INSERT INTO users (email, name, role, active, created_at, updated_at) "
                          "VALUES (?, ?, ?, 1, ?, ?)", (email, name, role, now, now))
                return f"new: {name} {role}"
            if (row["name"], row["role"]) == (name, role):
                return ""
            c.execute("UPDATE users SET name = ?, role = ?, updated_at = ? WHERE email = ?",
                      (name, role, now, email))
            return f"{row['name']} {row['role']} -> {name} {role}"

    def set_active(self, email: str, active: bool) -> None:
        with self.conn() as c:
            c.execute("UPDATE users SET active = ?, updated_at = ? WHERE email = ?",
                      (1 if active else 0, time.time(), email.lower()))

    def active_admins(self) -> int:
        with self.conn() as c:
            return c.execute("SELECT COUNT(*) FROM users WHERE role = 'ADMIN' AND active = 1").fetchone()[0]

    def ensure_admins(self, emails: tuple[str, ...]) -> None:
        """Bootstrap: make sure the configured admins exist. Never re-activates a locked one."""
        for email in emails:
            if not self.user(email):
                self.save_user(email, email.split("@")[0], "ADMIN")
                self.log(email, "bootstrap_admin", email)

    # ------------------------------------------------------------------- jobs
    @staticmethod
    def new_job_id() -> str:
        return time.strftime("%Y%m%d-%H%M%S-") + uuid.uuid4().hex[:6]

    def create_job(self, job_id: str, *, owner: str, source_name: str, video_file: str, style_notes: str,
                   glossary: list[str], voices: list[dict]) -> str:
        """Queue a job. Call it only once the video is saved in the job's folder:
        the worker may pick the job up immediately."""
        with self.conn() as c:
            c.execute(
                "INSERT INTO jobs (id, owner_email, source_name, video_file, status, style_notes, glossary, "
                "created_at) VALUES (?, ?, ?, ?, 'queued', ?, ?, ?)",
                (job_id, owner, source_name, video_file, style_notes, json.dumps(glossary, ensure_ascii=False),
                 time.time()),
            )
            c.executemany(
                "INSERT INTO job_langs (job_id, voice, locale, language, status) VALUES (?, ?, ?, ?, 'queued')",
                [(job_id, v["name"], v["locale"], v["language"]) for v in voices],
            )
        return job_id

    def job(self, job_id: str) -> dict | None:
        with self.conn() as c:
            row = c.execute("SELECT * FROM jobs WHERE id = ?", (job_id,)).fetchone()
            if not row:
                return None
            langs = c.execute("SELECT * FROM job_langs WHERE job_id = ? ORDER BY language, voice",
                              (job_id,)).fetchall()
        job = dict(row)
        job["glossary"] = json.loads(job["glossary"] or "[]")
        job["summary"] = json.loads(job["summary"]) if job["summary"] else None
        job["langs"] = [dict(l, result=json.loads(l["result"]) if l["result"] else None,
                             script={int(k): v for k, v in json.loads(l["script"]).items()} if l["script"] else None)
                        for l in langs]
        return job

    def jobs(self, *, owner: str | None = None, limit: int = 50) -> list[dict]:
        sql = ("SELECT j.*, u.name AS owner_name, "
               "(SELECT COUNT(*) FROM job_langs l WHERE l.job_id = j.id) AS n_langs, "
               "(SELECT COUNT(*) FROM job_langs l WHERE l.job_id = j.id AND l.status = 'done') AS n_done "
               "FROM jobs j LEFT JOIN users u ON u.email = j.owner_email")
        args: tuple = ()
        if owner:
            sql += " WHERE j.owner_email = ?"
            args = (owner,)
        sql += " ORDER BY j.created_at DESC LIMIT ?"
        with self.conn() as c:
            return [dict(r) for r in c.execute(sql, args + (limit,)).fetchall()]

    def next_queued(self) -> str | None:
        with self.conn() as c:
            row = c.execute("SELECT id FROM jobs WHERE status = 'queued' ORDER BY created_at LIMIT 1").fetchone()
        return row["id"] if row else None

    def queue_position(self, job_id: str) -> int:
        """How many queued or running jobs are ahead of this one."""
        with self.conn() as c:
            row = c.execute("SELECT created_at FROM jobs WHERE id = ?", (job_id,)).fetchone()
            if not row:
                return 0
            return c.execute(
                "SELECT COUNT(*) FROM jobs WHERE status IN ('queued', 'running') AND created_at < ?",
                (row["created_at"],),
            ).fetchone()[0]

    def update_job(self, job_id: str, **fields) -> None:
        if not fields:
            return
        if "summary" in fields and fields["summary"] is not None:
            fields["summary"] = json.dumps(fields["summary"], ensure_ascii=False)
        cols = ", ".join(f"{k} = ?" for k in fields)
        with self.conn() as c:
            c.execute(f"UPDATE jobs SET {cols} WHERE id = ?", (*fields.values(), job_id))

    def update_lang(self, job_id: str, voice: str, **fields) -> None:
        if "result" in fields and fields["result"] is not None:
            fields["result"] = json.dumps(fields["result"], ensure_ascii=False)
        cols = ", ".join(f"{k} = ?" for k in fields)
        with self.conn() as c:
            c.execute(f"UPDATE job_langs SET {cols} WHERE job_id = ? AND voice = ?", (*fields.values(), job_id, voice))

    def request_cancel(self, job_id: str) -> None:
        with self.conn() as c:
            c.execute("UPDATE jobs SET cancel = 1 WHERE id = ?", (job_id,))
            # A job still waiting in the queue is cancelled on the spot. A language
            # queued for a re-render keeps the video it already had.
            if c.execute("SELECT status FROM jobs WHERE id = ?", (job_id,)).fetchone()[0] == "queued":
                c.execute("UPDATE job_langs SET status = CASE WHEN output IS NULL THEN 'cancelled' ELSE 'done' END "
                          "WHERE job_id = ? AND status = 'queued'", (job_id,))
                c.execute("UPDATE jobs SET status = ?, finished_at = ? WHERE id = ?",
                          (_settle(c, job_id), time.time(), job_id))

    def _reopen(self, c: sqlite3.Connection, job_id: str) -> None:
        """Put a finished job back in the queue, or raise Busy. Call first in the
        transaction: the worker must not pick the job up halfway through a change."""
        n = c.execute(
            "UPDATE jobs SET status = 'queued', cancel = 0, error = NULL, finished_at = NULL "
            f"WHERE id = ? AND status IN ({', '.join('?' * len(EDITABLE))})", (job_id, *EDITABLE),
        ).rowcount
        if not n:
            raise Busy(job_id)

    def set_script(self, job_id: str, voice: str, script: dict[int, str]) -> None:
        """Save a UA's edit of one language and queue that language to be re-rendered."""
        with self.conn() as c:
            self._reopen(c, job_id)
            c.execute("UPDATE job_langs SET script = ?, status = 'queued', error = NULL WHERE job_id = ? AND voice = ?",
                      (json.dumps({str(k): v for k, v in script.items()}, ensure_ascii=False), job_id, voice))

    def add_langs(self, job_id: str, voices: list[dict]) -> list[dict]:
        """Queue more languages on a finished job. A voice for a locale the job
        already has replaces that language (and inherits its edited script).
        Returns the rows that were replaced, so their files can be deleted."""
        with self.conn() as c:
            self._reopen(c, job_id)
            replaced = []
            for v in voices:
                old = c.execute("SELECT * FROM job_langs WHERE job_id = ? AND locale = ?",
                                (job_id, v["locale"])).fetchone()
                if old:
                    replaced.append(dict(old))
                    c.execute("DELETE FROM job_langs WHERE job_id = ? AND voice = ?", (job_id, old["voice"]))
                c.execute("INSERT INTO job_langs (job_id, voice, locale, language, status, script) "
                          "VALUES (?, ?, ?, ?, 'queued', ?)",
                          (job_id, v["name"], v["locale"], v["language"], old["script"] if old else None))
        return replaced

    def cancel_requested(self, job_id: str) -> bool:
        with self.conn() as c:
            row = c.execute("SELECT cancel FROM jobs WHERE id = ?", (job_id,)).fetchone()
        return bool(row and row["cancel"])

    def requeue_unfinished(self, job_id: str) -> int:
        """Put the languages that did not finish back in the queue. Returns how many."""
        with self.conn() as c:
            n = c.execute("UPDATE job_langs SET status = 'queued', error = NULL "
                          "WHERE job_id = ? AND status IN ('failed', 'cancelled', 'running', 'queued')",
                          (job_id,)).rowcount
            if n:
                c.execute("UPDATE jobs SET status = 'queued', cancel = 0, error = NULL, finished_at = NULL "
                          "WHERE id = ?", (job_id,))
        return n

    def interrupted_jobs(self) -> list[dict]:
        with self.conn() as c:
            return [dict(r) for r in c.execute("SELECT id, attempts FROM jobs WHERE status = 'running'").fetchall()]

    # ------------------------------------------------------------------ usage
    def add_usage(self, job_id: str, email: str, *, voice: str = "", tts_chars: int = 0, llm_calls: int = 0,
                  llm_in: int = 0, llm_out: int = 0) -> None:
        if not (tts_chars or llm_calls or llm_in or llm_out or voice):
            return
        with self.conn() as c:
            c.execute("INSERT INTO usage (at, job_id, email, voice, tts_chars, llm_calls, llm_in, llm_out) "
                      "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                      (time.time(), job_id, email, voice, tts_chars, llm_calls, llm_in, llm_out))

    def tts_chars_since(self, since: float) -> int:
        """Azure characters used since `since` (for the free-tier quota)."""
        with self.conn() as c:
            return c.execute("SELECT COALESCE(SUM(tts_chars), 0) FROM usage WHERE at >= ?", (since,)).fetchone()[0]

    def job_usage(self, job_id: str) -> dict:
        """Everything a job has used, re-renders included."""
        with self.conn() as c:
            row = c.execute(
                "SELECT COALESCE(SUM(tts_chars), 0) AS tts_chars, COUNT(NULLIF(voice, '')) AS renders, "
                "COALESCE(SUM(llm_calls), 0) AS llm_calls, COALESCE(SUM(llm_in), 0) AS llm_in, "
                "COALESCE(SUM(llm_out), 0) AS llm_out FROM usage WHERE job_id = ?", (job_id,),
            ).fetchone()
        return dict(row)

    def usage_by_user(self, since: float) -> list[dict]:
        """Per person since `since`: jobs created, language versions rendered, Azure
        characters and model tokens."""
        with self.conn() as c:
            rows = c.execute(
                "SELECT u.email, COALESCE(us.name, u.email) AS name, "
                "SUM(u.tts_chars) AS tts_chars, COUNT(NULLIF(u.voice, '')) AS renders, "
                "SUM(u.llm_in) AS llm_in, SUM(u.llm_out) AS llm_out, "
                "(SELECT COUNT(*) FROM jobs j WHERE j.owner_email = u.email AND j.created_at >= ?) AS jobs "
                "FROM usage u LEFT JOIN users us ON us.email = u.email WHERE u.at >= ? "
                "GROUP BY u.email ORDER BY SUM(u.tts_chars) DESC", (since, since),
            ).fetchall()
        return [dict(r) for r in rows]

    # ---------------------------------------------------------------- presets
    @staticmethod
    def _preset(row) -> dict:
        return dict(row, voices=json.loads(row["voices"]), glossary=json.loads(row["glossary"]))

    def presets(self) -> list[dict]:
        with self.conn() as c:
            rows = c.execute("SELECT * FROM presets ORDER BY name COLLATE NOCASE").fetchall()
        return [self._preset(r) for r in rows]

    def preset(self, preset_id: int) -> dict | None:
        with self.conn() as c:
            row = c.execute("SELECT * FROM presets WHERE id = ?", (preset_id,)).fetchone()
        return self._preset(row) if row else None

    def preset_by_name(self, name: str) -> dict | None:
        with self.conn() as c:
            row = c.execute("SELECT * FROM presets WHERE name = ? COLLATE NOCASE", (name.strip(),)).fetchone()
        return self._preset(row) if row else None

    def save_preset(self, name: str, *, voices: list[str], style_notes: str, glossary: list[str],
                    email: str) -> int:
        """Create, or overwrite the preset with this name. Returns its id."""
        now = time.time()
        args = (json.dumps(voices), style_notes, json.dumps(glossary, ensure_ascii=False), email, now)
        with self.conn() as c:
            row = c.execute("SELECT id FROM presets WHERE name = ? COLLATE NOCASE", (name,)).fetchone()
            if row:
                c.execute("UPDATE presets SET name = ?, voices = ?, style_notes = ?, glossary = ?, updated_by = ?, "
                          "updated_at = ? WHERE id = ?", (name, *args, row["id"]))
                return row["id"]
            return c.execute("INSERT INTO presets (name, voices, style_notes, glossary, updated_by, updated_at, "
                             "created_by) VALUES (?, ?, ?, ?, ?, ?, ?)", (name, *args, email)).lastrowid

    def delete_preset(self, preset_id: int) -> None:
        with self.conn() as c:
            c.execute("DELETE FROM presets WHERE id = ?", (preset_id,))

    def expired_jobs(self, older_than: float) -> list[str]:
        with self.conn() as c:
            rows = c.execute(
                "SELECT id FROM jobs WHERE status IN ('done', 'partial', 'failed', 'cancelled') "
                "AND COALESCE(finished_at, created_at) < ? ORDER BY COALESCE(finished_at, created_at)",
                (older_than,),
            ).fetchall()
        return [r["id"] for r in rows]

    # ------------------------------------------------------------------ audit
    def log(self, email: str, action: str, target: str = "", detail: str = "") -> None:
        with self.conn() as c:
            c.execute("INSERT INTO audit (at, email, action, target, detail) VALUES (?, ?, ?, ?, ?)",
                      (time.time(), email, action, target, detail[:500]))

    def audit(self, limit: int = 100) -> list[dict]:
        with self.conn() as c:
            return [dict(r) for r in c.execute("SELECT * FROM audit ORDER BY id DESC LIMIT ?", (limit,)).fetchall()]
