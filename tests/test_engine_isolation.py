"""The engine must stay a pure package: it may not import FastAPI or the API layer."""

import subprocess
import sys

FORBIDDEN_MODULES = ("fastapi", "starlette", "hexplore_api")


def test_engine_does_not_import_web_modules() -> None:
    # A fresh interpreter avoids false positives from modules other tests already loaded.
    script = (
        "import sys\n"
        "import hexplore_engine\n"
        f"loaded = [m for m in {FORBIDDEN_MODULES!r} if m in sys.modules]\n"
        "print(','.join(loaded))\n"
    )
    result = subprocess.run(
        [sys.executable, "-c", script], capture_output=True, text=True, check=True
    )
    assert result.stdout.strip() == ""


def test_engine_exposes_version() -> None:
    import hexplore_engine

    assert isinstance(hexplore_engine.ENGINE_VERSION, str)
    assert hexplore_engine.ENGINE_VERSION.count(".") == 2
