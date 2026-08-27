.PHONY: clean test test-pytest install install-dev desktop desktop-native install-desktop build-desktop check-i18n preflight doctor doctor-download doctor-render doctor-ocr

# Remove __pycache__, *.pyc, caches, run.log (does not delete workspace/jobs).
clean:
	powershell -NoProfile -ExecutionPolicy Bypass -File scripts/clean_runtime.ps1

# Base runtime deps for browser mode / backend flows.
install:
	python -m pip install -r engine/requirements.txt

# Default: use the stdlib unittest runner. No extra deps required.
test:
	python -m unittest discover -s engine/tests -v

# Quiet suite + clean caches (run before packaging smoke).
preflight: clean
	python -m unittest discover -s engine/tests -p "test_*.py" -q

# Optional pytest runner (install engine/requirements-dev.txt first).
test-pytest:
	python -m pytest engine/tests -v

install-dev:
	python -m pip install -r engine/requirements-dev.txt

# Runtime doctor helpers.
doctor:
	python scripts/backend_smoke.py preflight

doctor-download:
	python scripts/backend_smoke.py preflight --require-download

doctor-render:
	python scripts/backend_smoke.py preflight --require-render

doctor-ocr:
	python scripts/backend_smoke.py preflight --require-render --require-ocr --ocr-provider paddleocr

# Start the local desktop HTTP shell on 127.0.0.1:8765 (opens default browser).
desktop:
	python -m desktop.server

# Start the native desktop shell (pywebview window — no browser needed).
desktop-native:
	python -m desktop.native

# Install native-shell + packaging deps.
install-desktop:
	python -m pip install -r engine/requirements-desktop.txt

# Every key the UI asks for must resolve, in every language, through the real
# i18n.js. The composite screen once shipped rendering raw key names because the
# dictionaries were fine and only lookup() disagreed with them.
check-i18n:
	node scripts/check_i18n.mjs

# Build the distributable via PyInstaller (writes dist/VLTool/).
build-desktop: check-i18n
	python scripts/fetch_build_binaries.py
	python -m PyInstaller packaging/vltool.spec --noconfirm
	python scripts/verify_desktop_build.py

# Check an existing dist/VLTool the way a fresh machine would see it:
# self-contained bundle, no leaked secrets, boots and renders with the
# repo's env scrubbed out.
.PHONY: verify-desktop
verify-desktop:
	python scripts/verify_desktop_build.py
