"""Check a built dist/VLTool the way a fresh machine would see it.

A build that runs on the machine that produced it proves very little: the repo
is still on disk, a virtualenv is active, FFMPEG_BIN may be exported, and an
app_settings.json already exists. This script asserts the bundle carries what it
needs on its own, then boots the packaged server in a scrubbed environment from
an unrelated working directory and renders a real video through it.

    python scripts/verify_desktop_build.py [--dist dist/VLTool]

Exits non-zero on the first failed check.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path

for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[union-attr]
    except (AttributeError, ValueError):
        pass

_failures: list[str] = []


def check(label: str, ok: bool, detail: str = "") -> bool:
    print(f"  [{'PASS' if ok else 'FAIL'}] {label}{('  -- ' + detail) if detail else ''}")
    if not ok:
        _failures.append(label)
    return ok


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def post(url: str, body: dict, timeout: float = 90.0) -> dict:
    req = urllib.request.Request(
        url, data=json.dumps(body).encode("utf-8"),
        headers={"Content-Type": "application/json"}, method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


def inspect_bundle(dist: Path) -> Path:
    """Assert the bundle is self-contained. Returns the data root."""
    print("=" * 64)
    print("BUNDLE CONTENTS")
    print("=" * 64)
    check("VLTool.exe present", (dist / "VLTool.exe").is_file())

    # PyInstaller 6 onedir puts data under _internal/, which is also what
    # sys._MEIPASS points at, so that is where ffmpeg_bins looks.
    internal = dist / "_internal"
    root = internal if internal.is_dir() else dist

    for rel in ("bin/ffmpeg.exe", "bin/ffprobe.exe", "bin/yt-dlp.exe"):
        p = root / rel
        check(f"{rel} bundled", p.is_file(),
              f"{p.stat().st_size / 1e6:.0f} MB" if p.is_file() else "MISSING")

    static = root / "desktop" / "static"
    check("static SPA bundled", (static / "index.html").is_file())
    check("composite screen bundled", (static / "next" / "composite.js").is_file())
    check("reel screen bundled", (static / "next" / "reel.js").is_file())
    for lang in ("vi", "en"):
        p = static / "i18n" / f"{lang}.json"
        ok = p.is_file()
        keys = len(json.loads(p.read_text(encoding="utf-8"))) if ok else 0
        check(f"i18n/{lang}.json bundled", ok and keys > 50, f"{keys} keys")

    # Present and populated is not the same as working. The composite screen
    # shipped rendering raw key names ("composite.assets.title") while both
    # dictionaries looked perfectly healthy to the check above - the keys were
    # there, and only lookup() disagreed about how to spell them. So run every
    # key the UI asks for through the bundle's own i18n.js.
    _check_i18n_resolves(static / "i18n")

    # Machine config and, worse, a live login cookie must never ship.
    for name in ("app_settings.json", ".cloud_session.json", ".env"):
        leaked = list(dist.rglob(name))
        check(f"{name} NOT shipped", not leaked, str(leaked[0]) if leaked else "")

    size = sum(f.stat().st_size for f in dist.rglob("*") if f.is_file())
    print(f"  bundle size: {size / 1024 ** 3:.2f} GB")
    return root


def _check_i18n_resolves(dict_dir: Path) -> None:
    """Resolve every key the UI uses against the bundled dictionaries."""
    script = Path(__file__).parent / "check_i18n.mjs"
    if not script.is_file():
        check("i18n keys resolve", False, "scripts/check_i18n.mjs missing")
        return
    try:
        r = subprocess.run(
            ["node", str(script), str(dict_dir)],
            capture_output=True, text=True, timeout=120,
            cwd=str(Path(__file__).resolve().parent.parent),
        )
    except (OSError, subprocess.TimeoutExpired) as e:
        # node is a build-time dependency (Vite), but a bundle can be verified
        # on a machine that only has Python. Say so rather than failing.
        print(f"  [SKIP] i18n keys resolve  -- node unavailable ({e})")
        return
    summary = " / ".join(
        line.strip() for line in r.stdout.splitlines() if "resolve" in line
    )
    check("i18n keys resolve in every language", r.returncode == 0,
          summary or (r.stdout + r.stderr).strip()[:200])


def make_media(ff: str, media: Path) -> None:
    (media / "ai").mkdir(parents=True, exist_ok=True)
    (media / "vo").mkdir(parents=True, exist_ok=True)

    def run(args: list[str]) -> None:
        subprocess.run([ff, "-y", "-v", "error", "-nostdin", *args],
                       check=True, capture_output=True)

    run(["-f", "lavfi", "-i", "testsrc=s=540x960:r=30:d=2",
         "-c:v", "libx264", "-pix_fmt", "yuv420p", str(media / "bg.mp4")])
    run(["-f", "lavfi", "-i", "color=c=black:s=300x600:r=30:d=2",
         "-vf", "drawbox=x=60:y=150:w=180:h=300:color=red@1.0:t=fill",
         "-c:v", "libx264", "-pix_fmt", "yuv420p", str(media / "ai" / "p1.mp4")])
    run(["-f", "lavfi", "-i", "sine=f=440:d=4", "-c:a", "aac",
         str(media / "vo" / "lang_a.m4a")])


def cold_boot(dist: Path, root: Path, keep: bool) -> None:
    print()
    print("=" * 64)
    print("COLD BOOT  (scrubbed env, unrelated working directory)")
    print("=" * 64)
    work = Path(tempfile.mkdtemp(prefix="vltool_fresh_"))
    proc = None
    try:
        # Strip everything the dev machine leaks in: the repo on PYTHONPATH, the
        # ffmpeg overrides, the active virtualenv. What is left is what a new
        # machine actually has.
        env = {k: v for k, v in os.environ.items()
               if k.upper() not in {"FFMPEG_BIN", "FFPROBE_BIN", "PYTHONPATH",
                                    "VIRTUAL_ENV", "VL_CLOUD_BASE_URL"}}
        env["PYTHONIOENCODING"] = "utf-8"
        port = free_port()
        proc = subprocess.Popen(
            [str(dist / "VLTool.exe"), "--server-only",
             "--host", "127.0.0.1", "--port", str(port)],
            cwd=str(work), env=env,
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            text=True, encoding="utf-8", errors="replace",
        )
        base = f"http://127.0.0.1:{port}"
        deadline, up = time.time() + 120, False
        while time.time() < deadline and proc.poll() is None:
            try:
                urllib.request.urlopen(base + "/", timeout=3).read()
                up = True
                break
            except (urllib.error.URLError, OSError, TimeoutError):
                time.sleep(1.0)
        if not check("packaged server boots", up, "" if up else f"exit={proc.poll()}"):
            if proc.poll() is not None and proc.stdout:
                print((proc.stdout.read() or "")[-2000:])
            return

        d = post(base + "/api/composite/machine", {})["data"]
        working = d.get("working_encoders") or []
        check("ffmpeg usable from the bundle", bool(working), ", ".join(working))
        cpu, mem = d["machine"]["cpu"], d["machine"]["memory"]
        check("hardware scan works", bool(cpu["logical_cores"]),
              f"{cpu['logical_cores']} threads, {mem['total_gb']:.1f} GB RAM")

        s = post(base + "/api/composite/defaults", {})["data"]["settings"]
        check("composite defaults served",
              s["overlay_key"] == "auto" and s["group_by"] == "voice",
              f"key={s['overlay_key']}, group={s['group_by']}, "
              f"sim={s['overlay_key_similarity']}, bgm={s['bgm_gain_db']}dB")

        media = work / "assets"
        make_media(str(root / "bin" / "ffmpeg.exe"), media)
        out = work / "out"
        body = {
            "background": str(media / "bg.mp4"),
            "overlays": str(media / "ai"),
            "voices": str(media / "vo"),
            "out_dir": str(out),
            "settings": {"output_width": 540, "output_height": 960},
        }
        plan = post(base + "/api/composite/plan", body)["data"]
        check("plan works", plan["total"] == 1, f"{plan['total']} planned")

        started = post(base + "/api/composite/start", {**body, "max_workers": 1})["data"]
        if not check("batch queued", bool(started.get("queued"))):
            return
        state, deadline = "", time.time() + 240
        while time.time() < deadline:
            time.sleep(2)
            state = post(base + "/api/composite/progress",
                         {"out_dir": str(out)})["data"].get("state", "")
            if state in ("succeeded", "failed", "cancelled"):
                break
        check("batch renders inside the packaged app", state == "succeeded", state)

        made = list(out.rglob("*.mp4"))
        check("output written, grouped by voice-over",
              len(made) == 1 and made[0].parent.name == "lang_a",
              str(made[0].relative_to(out)) if made else "nothing written")
        if made:
            probe = subprocess.run(
                [str(root / "bin" / "ffprobe.exe"), "-v", "error",
                 "-show_entries", "format=duration", "-of", "csv=p=0", str(made[0])],
                capture_output=True, text=True).stdout.strip()
            check("duration follows the voice-over",
                  abs(float(probe or 0) - 4.0) < 0.2, f"{probe}s vs 4.0s expected")

        # The reel generator is a separate pipeline with its own filtergraph, so
        # "its screen is in the bundle" proves nothing about whether it runs.
        # Cut one for real, through the packaged server.
        reel_out = work / "reel_out"
        reel_body = {
            "presenters": str(media / "ai"),
            "voices": str(media / "vo"),
            "broll": str(media / "bg.mp4"),
            "out_dir": str(reel_out),
            "settings": {"output_width": 540, "output_height": 960},
        }
        rp = post(base + "/api/reel/plan", reel_body)["data"]
        check("reel plan works", rp["total"] == 1, f"{rp['total']} planned")

        preview = post(base + "/api/reel/preview", reel_body)["data"]
        check("reel cut schedule computed",
              len(preview["segments"]) >= 2
              and abs(preview["total_sec"] - 4.0) < 0.2,
              f"{len(preview['segments'])} shots, {preview['total_sec']}s")

        rs = post(base + "/api/reel/start", {**reel_body, "max_workers": 1})["data"]
        if check("reel batch queued", bool(rs.get("queued"))):
            state, deadline = "", time.time() + 240
            while time.time() < deadline:
                time.sleep(2)
                state = post(base + "/api/reel/progress",
                             {"out_dir": str(reel_out)})["data"].get("state", "")
                if state in ("succeeded", "failed", "cancelled"):
                    break
            check("reel renders inside the packaged app", state == "succeeded", state)
            reels = list(reel_out.rglob("*.mp4"))
            check("reel output written", len(reels) == 1,
                  str(reels[0].relative_to(reel_out)) if reels else "nothing written")
    finally:
        if proc and proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                proc.kill()
        if keep:
            print(f"  workspace kept at {work}")
        else:
            shutil.rmtree(work, ignore_errors=True)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dist", default="dist/VLTool")
    ap.add_argument("--keep", action="store_true")
    ns = ap.parse_args()

    dist = Path(ns.dist).expanduser().resolve()
    if not dist.is_dir():
        print(f"no bundle at {dist}", file=sys.stderr)
        return 2

    root = inspect_bundle(dist)
    cold_boot(dist, root, ns.keep)

    print()
    print("=" * 64)
    if _failures:
        print(f"FAILED ({len(_failures)}): " + "; ".join(_failures))
        return 1
    print("Bundle behaves correctly on a clean machine.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
