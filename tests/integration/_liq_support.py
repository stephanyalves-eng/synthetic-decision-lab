"""Shared, cached builds for the SDL Liquidity integration tests (a plain module, not a conftest)."""

import importlib.util
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
_CACHE: dict = {}


def build_module():
    name = "sdl_liquidity_build_session"
    if name not in sys.modules:
        path = ROOT / "projects/08-sdl-liquidity/src/generation/build_dataset.py"
        spec = importlib.util.spec_from_file_location(name, path)
        mod = importlib.util.module_from_spec(spec)
        sys.modules[name] = mod
        spec.loader.exec_module(mod)
    return sys.modules[name]


def dev_build():
    """One dev build (generator, curated layer, forecast, scenarios) shared by the tests, which only read it.

    Returns (cfg, result, report, derived, out)."""
    if "dev" not in _CACHE:
        out = Path(tempfile.mkdtemp(prefix="liq_dev_shared_"))
        cfg, result, report, derived = build_module().build("dev", out=out)
        _CACHE["dev"] = (cfg, result, report, derived, out)
    return _CACHE["dev"]
