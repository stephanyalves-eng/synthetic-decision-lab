"""Layered YAML configuration: base < environment < project < explicit overrides."""

from __future__ import annotations

import copy
import hashlib
import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

VALID_MODES = ("dev", "demo", "stress")


def deep_merge(base: dict[str, Any], override: dict[str, Any]) -> dict[str, Any]:
    out = copy.deepcopy(base)
    for key, value in override.items():
        if isinstance(value, dict) and isinstance(out.get(key), dict):
            out[key] = deep_merge(out[key], value)
        else:
            out[key] = copy.deepcopy(value)
    return out


def _read(path: Path) -> dict[str, Any]:
    with path.open(encoding="utf-8") as fh:
        return yaml.safe_load(fh) or {}


@dataclass(frozen=True)
class GenerationConfig:
    raw: dict[str, Any] = field(default_factory=dict)

    @property
    def seed(self) -> int:
        return int(self.raw["generation"]["seed"])

    @property
    def mode(self) -> str:
        return str(self.raw["generation"]["mode"])

    @property
    def scale(self) -> float:
        return float(self.raw["generation"]["scale"])

    @property
    def start_date(self) -> str:
        return str(self.raw["generation"]["start_date"])

    @property
    def end_date(self) -> str:
        return str(self.raw["generation"]["end_date"])

    def count(self, demo_count: int, minimum: int = 1) -> int:
        """Scale a demo-mode entity count to the active mode. Always configurable."""
        return max(minimum, round(demo_count * self.scale))

    def fingerprint(self) -> str:
        blob = json.dumps(self.raw, sort_keys=True, default=str).encode()
        return hashlib.sha256(blob).hexdigest()[:16]

    def validate(self) -> None:
        if self.mode not in VALID_MODES:
            raise ValueError(f"generation.mode must be one of {VALID_MODES}, got {self.mode!r}")
        if self.scale <= 0:
            raise ValueError("generation.scale must be > 0")
        if self.start_date >= self.end_date:
            raise ValueError("generation.start_date must be before end_date")


def load_config(
    *paths: str | Path,
    overrides: dict[str, Any] | None = None,
) -> GenerationConfig:
    """Merge YAML files left-to-right, then apply overrides, then validate."""
    merged: dict[str, Any] = {}
    for p in paths:
        merged = deep_merge(merged, _read(Path(p)))
    if overrides:
        merged = deep_merge(merged, overrides)
    cfg = GenerationConfig(merged)
    cfg.validate()
    return cfg
