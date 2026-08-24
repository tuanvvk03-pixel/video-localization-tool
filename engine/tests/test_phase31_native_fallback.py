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
