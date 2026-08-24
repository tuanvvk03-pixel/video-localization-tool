"""Phase H — the desktop shell must survive a machine with no working .NET.

The native window is pywebview -> WinForms -> pythonnet -> .NET Framework. On a
machine missing that runtime, `webview.start()` raises

    RuntimeError: Failed to resolve Python.Runtime.Loader.Initialize from
    ...\pythonnet\runtime\Python.Runtime.dll

and, before this, the whole app died with a raw traceback dialog. Nothing the app
does needs a native window — it is a local HTTP server serving an SPA — so the
shell falls back to the browser instead of refusing to run.

The packaging check (scripts/verify_desktop_build.py) cannot catch this: it
exercises --server-only, which never touches pywebview, and the build machine
has .NET anyway.
"""
from __future__ import annotations

import sys
import types
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

NET_ERROR = (
    "Failed to resolve Python.Runtime.Loader.Initialize from "
    r"C:\Users\x\Desktop\VLTool\_internal\pythonnet\runtime\Python.Runtime.dll"
)


class NativeFallbackTest(unittest.TestCase):
    def _run_with_broken_webview(self, exc: Exception):
        """Drive main() with a webview that raises, and no Chromium available,
        so the assertions land on the browser-tab tier deterministically rather
        than depending on whether the test machine happens to have Edge."""
        from desktop import native

        broken = types.ModuleType("webview")

        def boom(*_a, **_k):
            raise exc

        broken.create_window = boom  # type: ignore[attr-defined]
        broken.start = boom  # type: ignore[attr-defined]

        calls: dict[str, object] = {}

        def fake_fallback(url: str, reason: str) -> None:
            calls["url"] = url
            calls["reason"] = reason

        with mock.patch.dict(sys.modules, {"webview": broken}), \
             mock.patch.object(native, "_app_mode_browser", lambda: ""), \
             mock.patch.object(native, "_browser_fallback", fake_fallback):
            rc = native.main(["--port", "0"])
        return rc, calls

    def test_dotnet_failure_falls_back_instead_of_crashing(self):
        rc, calls = self._run_with_broken_webview(RuntimeError(NET_ERROR))
        self.assertEqual(rc, 0, "the shell must not exit non-zero over a missing window")
        self.assertIn("http://127.0.0.1:", str(calls.get("url")))
        self.assertIn("Python.Runtime.Loader.Initialize", str(calls.get("reason")))

    def test_any_backend_failure_is_covered(self):
        # Not just .NET: a missing WebView2 runtime lands in the same place.
        rc, calls = self._run_with_broken_webview(ImportError("no WebView2 runtime"))
        self.assertEqual(rc, 0)
        self.assertIn("WebView2", str(calls.get("reason")))

    def test_app_window_is_preferred_over_a_browser_tab(self):
        """Without .NET there is no native window to be had, but Edge ships with
        Windows and its --app mode gives a frameless window with its own taskbar
        icon. That is what the user asked for, so it must be tried before
        dropping to a plain browser tab."""
        from desktop import native

        broken = types.ModuleType("webview")

        def boom(*_a, **_k):
            raise RuntimeError(NET_ERROR)

        broken.create_window = boom  # type: ignore[attr-defined]
        broken.start = boom  # type: ignore[attr-defined]

        launched: dict[str, object] = {}

        class FakeProc:
            def wait(self):
                launched["waited"] = True
                return 0

        def fake_launch(browser, url, width, height):
            launched.update(browser=browser, url=url, size=(width, height))
            return FakeProc()

        tab_used = []
        with mock.patch.dict(sys.modules, {"webview": broken}),              mock.patch.object(native, "_app_mode_browser", lambda: r"C:\edge\msedge.exe"),              mock.patch.object(native, "_launch_app_window", fake_launch),              mock.patch.object(native, "_browser_fallback",
                               lambda *a: tab_used.append(a)):
            rc = native.main(["--port", "0"])

        self.assertEqual(rc, 0)
        self.assertIn("http://127.0.0.1:", str(launched.get("url")))
        self.assertTrue(launched.get("waited"), "must wait on the window to keep serving")
        self.assertEqual(tab_used, [], "browser tab is a last resort, not the first")

    def test_browser_tab_only_when_no_chromium_exists(self):
        from desktop import native

        broken = types.ModuleType("webview")

        def boom(*_a, **_k):
            raise RuntimeError(NET_ERROR)

        broken.create_window = boom  # type: ignore[attr-defined]
        broken.start = boom  # type: ignore[attr-defined]
        tab_used = []
        with mock.patch.dict(sys.modules, {"webview": broken}),              mock.patch.object(native, "_app_mode_browser", lambda: ""),              mock.patch.object(native, "_browser_fallback",
                               lambda *a: tab_used.append(a)):
            rc = native.main(["--port", "0"])
        self.assertEqual(rc, 0)
        self.assertEqual(len(tab_used), 1)

    def test_server_only_never_imports_a_window_backend(self):
        """--server-only is the documented escape hatch for exactly this case,
        so it must not depend on the backend that is broken."""
        src = (ROOT / "desktop" / "native.py").read_text(encoding="utf-8")
        head = src[: src.index("if ns.server_only:")]
        self.assertIn("--server-only", src)
        # The only webview import before the server-only branch is the guarded
        # probe whose failure is recorded rather than raised.
        self.assertIn("webview_error", head)


if __name__ == "__main__":  # pragma: no cover
    unittest.main()
