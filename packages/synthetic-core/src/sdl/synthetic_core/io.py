"""Write generated datasets: Parquet tables, separate ground-truth folder, provenance manifest."""

from __future__ import annotations

from pathlib import Path

from sdl.synthetic_core.interfaces import GenerationResult


def write_result(result: GenerationResult, root: str | Path) -> Path:
    root = Path(root)
    (root / "raw").mkdir(parents=True, exist_ok=True)
    (root / "ground_truth").mkdir(parents=True, exist_ok=True)
    for name, df in result.tables.items():
        df.to_parquet(root / "raw" / f"{name}.parquet", index=False)
    for name, df in result.ground_truth.items():
        df.to_parquet(root / "ground_truth" / f"{name}.parquet", index=False)
    if result.provenance is not None:
        (root / "provenance.json").write_text(result.provenance.to_json(), encoding="utf-8")
    return root
