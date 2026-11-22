"""Contracts every project generator implements."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field

import pandas as pd

from sdl.synthetic_core.config import GenerationConfig
from sdl.synthetic_core.provenance import Provenance
from sdl.synthetic_core.rng import SeedFactory


@dataclass
class GenerationContext:
    config: GenerationConfig
    seeds: SeedFactory

    @classmethod
    def from_config(cls, config: GenerationConfig) -> GenerationContext:
        return cls(config=config, seeds=SeedFactory(config.seed))


@dataclass
class GenerationResult:
    """Model-visible tables are kept apart from ground-truth labels by construction."""

    tables: dict[str, pd.DataFrame]
    ground_truth: dict[str, pd.DataFrame] = field(default_factory=dict)
    provenance: Provenance | None = None


class DatasetGenerator(ABC):
    """One project's end-to-end synthetic dataset generator."""

    project: str = ""

    @abstractmethod
    def generate(self, ctx: GenerationContext) -> GenerationResult:
        """Return tables (analysis inputs) and ground_truth (labels, never features)."""

    def run(self, ctx: GenerationContext) -> GenerationResult:
        result = self.generate(ctx)
        overlap = set(result.tables) & set(result.ground_truth)
        if overlap:
            raise ValueError(f"tables and ground_truth must not share names: {sorted(overlap)}")
        prov = Provenance(
            project=self.project,
            dataset_version=str(ctx.config.raw.get("sdl", {}).get("dataset_version", "0")),
            seed=ctx.config.seed,
            mode=ctx.config.mode,
            config_fingerprint=ctx.config.fingerprint(),
            synthetic_notice=str(ctx.config.raw.get("labels", {}).get("synthetic_notice", "")),
        )
        for name, df in {**result.tables, **result.ground_truth}.items():
            prov.add_table(name, df)
        result.provenance = prov.stamp()
        return result
