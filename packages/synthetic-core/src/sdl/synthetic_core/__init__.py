"""Reusable synthetic data generation framework (deterministic, provenance-aware)."""

from sdl.synthetic_core.anomalies import (
    AnomalyKind,
    inject_collective,
    inject_contextual,
    inject_point,
)
from sdl.synthetic_core.calendar import build_calendar
from sdl.synthetic_core.config import GenerationConfig, load_config
from sdl.synthetic_core.interfaces import DatasetGenerator, GenerationContext, GenerationResult
from sdl.synthetic_core.io import write_result
from sdl.synthetic_core.patterns import linear_trend, seasonal_index
from sdl.synthetic_core.provenance import Provenance, dataframe_fingerprint
from sdl.synthetic_core.rng import SeedFactory

__all__ = [
    "AnomalyKind",
    "DatasetGenerator",
    "GenerationConfig",
    "GenerationContext",
    "GenerationResult",
    "Provenance",
    "SeedFactory",
    "build_calendar",
    "dataframe_fingerprint",
    "inject_collective",
    "inject_contextual",
    "inject_point",
    "linear_trend",
    "load_config",
    "seasonal_index",
    "write_result",
]
