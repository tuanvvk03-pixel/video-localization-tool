"""Native desktop shell for the video localization tool (Phase N).

Wraps `desktop.server` in an OS-native window via pywebview so the app no
longer depends on the user's default browser. The HTTP server still runs
locally (127.0.0.1 on a free port) and serves the same static SPA and
JSON API.

Run:
    python -m desktop.native

Options:
    --host 127.0.0.1        bind host (default 127.0.0.1)
    --port 0                explicit port, 0 picks a free port (default 0)
    --title "VL Tool"       window title
    --width / --height      initial window size
    --dev                   also open DevTools (pywebview)

The window exposes `window.pywebview.api` with:
    pick_file(filters?)     -> {ok, path | cancelled | error}
    pick_folder()           -> {ok, path | cancelled | error}

Frontend code should prefer these when available and fall back to
`<input type="file">` otherwise — see `desktop/static/api.js`.
"""
from __future__ import annotations

import argparse
import socket
import subprocess
import sys
import threading
import time
from http.server import ThreadingHTTPServer
from pathlib import Path


def _suppress_child_consoles() -> None:
    """On Windows GUI builds, prevent child console apps (ffmpeg, yt-dlp, python)
    from flashing a cmd window. Injects CREATE_NO_WINDOW into every
    subprocess.Popen unless the caller already set a console-management flag.
    Also covers asyncio subprocesses (windows_utils.Popen subclasses Popen)."""
    if sys.platform != "win32":
        return
    create_no_window = 0x08000000
    keep_mask = 0x00000010 | 0x00000200 | 0x00000008  # NEW_CONSOLE | NEW_PROCESS_GROUP | DETACHED
    original_init = subprocess.Popen.__init__

    def patched_init(self, *args, **kwargs):  # type: ignore[no-untyped-def]
        flags = int(kwargs.get("creationflags") or 0)
        if not (flags & keep_mask):
            kwargs["creationflags"] = flags | create_no_window
        return original_init(self, *args, **kwargs)

    subprocess.Popen.__init__ = patched_init  # type: ignore[method-assign]


_suppress_child_consoles()


REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from desktop.server import _Handler, _ping_server  # noqa: E402


def _pick_free_port(host: str) -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind((host, 0))
        return s.getsockname()[1]


def _start_server(host: str, port: int) -> tuple[ThreadingHTTPServer, threading.Thread]:
    httpd = ThreadingHTTPServer((host, port), _Handler)
    thread = threading.Thread(
        target=httpd.serve_forever,
        name="vltool-server",
        daemon=True,
    )
    thread.start()
    return httpd, thread


def _wait_for_ready(url: str, timeout: float = 20.0) -> bool:
    deadline = time.time() + timeout
    while time.time() < deadline:
        if _ping_server(url, timeout=1.0):
            return True
        time.sleep(0.15)
    return False


class NativeApi:
    """Bridge exposed to the renderer as `window.pywebview.api`.

    Each method returns a plain dict so the frontend can distinguish
    "user cancelled" from "error" without relying on exceptions.
    """

    def __init__(self) -> None:
        self._window = None

    def bind(self, window) -> None:
        self._window = window

    def pick_file(self, filters=None):
        try:
            import webview  # type: ignore
        except Exception as e:  # noqa: BLE001
            return {"ok": False, "error": f"pywebview_unavailable: {e}"}
        if self._window is None:
            return {"ok": False, "error": "window_not_ready"}
        try:
            file_types = _coerce_file_types(filters)
            result = self._window.create_file_dialog(
                webview.OPEN_DIALOG,
                allow_multiple=False,
                file_types=file_types,
            )
        except Exception as e:  # noqa: BLE001
            return {"ok": False, "error": str(e)}
        if not result:
            return {"ok": True, "cancelled": True}
        path = result[0] if isinstance(result, (list, tuple)) else str(result)
        return {"ok": True, "path": str(path)}

    def pick_files(self, filters=None):
        try:
            import webview  # type: ignore
        except Exception as e:  # noqa: BLE001
            return {"ok": False, "error": f"pywebview_unavailable: {e}"}
        if self._window is None:
            return {"ok": False, "error": "window_not_ready"}
        try:
            file_types = _coerce_file_types(filters)
            result = self._window.create_file_dialog(
                webview.OPEN_DIALOG,
                allow_multiple=True,
                file_types=file_types,
            )
        except Exception as e:  # noqa: BLE001
            return {"ok": False, "error": str(e)}
        if not result:
            return {"ok": True, "cancelled": True}
        paths = [str(p) for p in result] if isinstance(result, (list, tuple)) else [str(result)]
        return {"ok": True, "paths": paths}

    def pick_folder(self):
        try:
            import webview  # type: ignore
        except Exception as e:  # noqa: BLE001
            return {"ok": False, "error": f"pywebview_unavailable: {e}"}
        if self._window is None:
            return {"ok": False, "error": "window_not_ready"}
        try:
            result = self._window.create_file_dialog(webview.FOLDER_DIALOG)
        except Exception as e:  # noqa: BLE001
            return {"ok": False, "error": str(e)}
        if not result:
            return {"ok": True, "cancelled": True}
        path = result[0] if isinstance(result, (list, tuple)) else str(result)
        return {"ok": True, "path": str(path)}


def _coerce_file_types(filters):
    if not filters:
        return ("Video files (*.mp4;*.mov;*.mkv;*.webm;*.avi)", "All files (*.*)")
    if isinstance(filters, str):
        return (filters,)
    if isinstance(filters, (list, tuple)):
        return tuple(str(f) for f in filters)
    return ("All files (*.*)",)


def _app_mode_browser() -> str:
    """Path to a Chromium browser that can host a frameless app window.

    Edge ships with every Windows 10/11 install, so this is available where the
    .NET-based native window is not.
    """
    import os

    candidates = []
    for env in ("PROGRAMFILES(X86)", "PROGRAMFILES", "LOCALAPPDATA"):
        base = os.environ.get(env)
        if not base:
            continue
        candidates.append(Path(base) / "Microsoft" / "Edge" / "Application" / "msedge.exe")
        candidates.append(Path(base) / "Google" / "Chrome" / "Application" / "chrome.exe")
    for c in candidates:
        if c.is_file():
            return str(c)
    return ""


def _launch_app_window(browser: str, url: str, width: int, height: int):
    """Open the SPA in a Chromium app window: no tabs, no address bar, own icon.

    A dedicated --user-data-dir is not cosmetic. Without it Chromium hands the
    URL to an already-running instance and the process we spawned exits
    immediately, so there is nothing left to wait on and the server would shut
    down while the window is still open.
    """
    import os
    import subprocess as sp

    base = os.environ.get("LOCALAPPDATA") or os.environ.get("TEMP") or "."
    profile = Path(base) / "VLTool" / "window-profile"
    profile.mkdir(parents=True, exist_ok=True)
    args = [
        browser,
        "--app=" + url,
        "--window-size=" + str(width) + "," + str(height),
        "--user-data-dir=" + str(profile),
        "--no-first-run",
        "--no-default-browser-check",
        "--disable-features=Translate,AutofillServerCommunication",
    ]
    return sp.Popen(args, stdin=sp.DEVNULL, stdout=sp.DEVNULL, stderr=sp.DEVNULL)


def _browser_fallback(url: str, reason: str) -> None:
    """Serve in the user's browser when the native window cannot start.

    The window is pywebview on top of WinForms on top of pythonnet, which needs
    a working .NET Framework. On a machine without one the whole app died at
    ``webview.start()`` with a raw traceback dialog - even though nothing the app
    actually does needs a native window: it is a local HTTP server serving an
    SPA, and a browser renders it identically.

    A small tkinter window acts as the quit control. Without it a windowed build
    has no console and no way to stop the server short of Task Manager.
    """
    import webbrowser

    print("[desktop.native] falling back to a browser tab at " + url, file=sys.stderr)
    try:
        webbrowser.open(url)
    except Exception as e:  # noqa: BLE001
        print("[desktop.native] could not open a browser: " + str(e), file=sys.stderr)

    try:
        import tkinter as tk
        from tkinter import scrolledtext
    except Exception:  # noqa: BLE001 - no tkinter: serve until the process is killed
        print("[desktop.native] no tkinter; serving until stopped.", file=sys.stderr)
        try:
            while True:
                time.sleep(3600)
        except KeyboardInterrupt:
            pass
        return

    hint = (
        "Reason: " + reason + "\n\n"
        + "To get the native window back, install the Microsoft .NET Framework 4.8 "
        "runtime on this machine. If the app was copied out of a ZIP, also "
        "right-click VLTool.exe > Properties > Unblock - Windows blocks DLLs that "
        "came from the internet, which breaks the same .NET load."
    )
    root = tk.Tk()
    root.title("Video Localization Tool - browser mode")
    root.geometry("660x330")
    tk.Label(root, text="Running in your browser",
             font=("Segoe UI", 13, "bold")).pack(pady=(14, 2))
    tk.Label(root, text=url, fg="#1a5fb4", font=("Consolas", 11)).pack()
    for line in ("The built-in window could not start on this machine, so the app",
                 "opened in your default browser instead. Everything works the same.",
                 "Closing this window stops the app."):
        tk.Label(root, text=line).pack()
    box = scrolledtext.ScrolledText(root, height=6, wrap="word", font=("Consolas", 8))
    box.insert("1.0", hint)
    box.configure(state="disabled")
    box.pack(fill="both", expand=True, padx=12, pady=(8, 8))
    tk.Button(root, text="Open in browser again",
              command=lambda: webbrowser.open(url)).pack(pady=(0, 10))
    root.mainloop()


def _parse_args(argv: list[str] | None) -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Native desktop shell (pywebview).")
    p.add_argument("--host", default="127.0.0.1")
    p.add_argument("--port", type=int, default=0, help="0 = pick a free port")
    p.add_argument("--title", default="Video Localization Tool")
    p.add_argument("--width", type=int, default=1400)
    p.add_argument("--height", type=int, default=900)
    p.add_argument("--dev", action="store_true", help="open DevTools")
    p.add_argument(
        "--server-only",
        action="store_true",
        help="Run the local HTTP server without opening a native window "
        "(headless / browser mode; also used for packaging smoke tests).",
    )
    return p.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    ns = _parse_args(argv)

    # Importing pywebview is allowed to fail: the browser fallback below covers
    # it, and a missing native window is not a reason to refuse to run at all.
    webview_error = ""
    if not ns.server_only:
        try:
            import webview  # type: ignore  # noqa: F401
        except Exception as e:  # noqa: BLE001
            webview_error = f"{type(e).__name__}: {e}"

    host = ns.host
    port = ns.port or _pick_free_port(host)
    httpd, _thread = _start_server(host, port)
    url = f"http://{host}:{port}"
    print(f"[desktop.native] serving on {url}", file=sys.stderr)

    if not _wait_for_ready(url):
        httpd.shutdown()
        httpd.server_close()
        print("[desktop.native] server failed to respond to /api/ping", file=sys.stderr)
        return 3

    if ns.server_only:
        print(f"[desktop.native] server-only mode; open {url} in a browser. Ctrl+C to stop.", file=sys.stderr)
        try:
            _thread.join()
        except KeyboardInterrupt:
            pass
        finally:
            httpd.shutdown()
            httpd.server_close()
        return 0

    try:
        if webview_error:
            raise RuntimeError(webview_error)
        import webview  # type: ignore

        api = NativeApi()
        window = webview.create_window(
            ns.title,
            url=url,
            js_api=api,
            width=ns.width,
            height=ns.height,
            min_size=(960, 600),
        )
        api.bind(window)
        webview.start(debug=ns.dev)
    except Exception as e:  # noqa: BLE001
        # Anything from "pythonnet cannot load the CLR" to "no WebView2 runtime"
        # lands here. None of it stops the app from being useful.
        reason = webview_error or f"{type(e).__name__}: {e}"
        print("[desktop.native] native window unavailable: " + reason, file=sys.stderr)
        # Tier 2: a Chromium app window. Every pywebview backend on Windows goes
        # through pythonnet/.NET, so when that is missing there is no native
        # window to be had - but Edge ships with the OS and its --app mode gives
        # a frameless window with its own taskbar icon, which is what the user
        # actually wants. Only if that is missing too do we fall back to a plain
        # browser tab.
        browser = _app_mode_browser()
        if browser:
            try:
                print("[desktop.native] opening an app window via "
                      + Path(browser).name, file=sys.stderr)
                proc = _launch_app_window(browser, url, ns.width, ns.height)
                proc.wait()
                return 0
            except Exception as e2:  # noqa: BLE001
                print("[desktop.native] app window failed: " + str(e2), file=sys.stderr)
        try:
            _browser_fallback(url, reason)
        except Exception as e2:  # noqa: BLE001
            print(f"[desktop.native] browser fallback failed: {e2}", file=sys.stderr)
            return 4
    finally:
        try:
            httpd.shutdown()
        except Exception:  # noqa: BLE001
            pass
        httpd.server_close()
    return 0


if __name__ == "__main__":
    # Required for PyInstaller-frozen apps that use multiprocessing (torch /
    # Demucs spawn workers on Windows); without this a worker re-runs the entry
    # script instead of doing its job.
    import multiprocessing

    multiprocessing.freeze_support()
    raise SystemExit(main())
