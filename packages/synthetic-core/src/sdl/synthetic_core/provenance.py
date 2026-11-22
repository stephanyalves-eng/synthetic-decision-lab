"""Provenance metadata and content fingerprints for generated datasets."""

from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime

import pandas as pd


def dataframe_fingerprint(df: pd.DataFrame) -> str:
    """Order-sensitive, value-based hash. Equal frames always give equal hashes."""
    normalized = df.copy()
    normalized.columns = [str(c) for c in normalized.columns]
    hashed = pd.util.hash_pandas_object(normalized, index=False).to_numpy()
    h = hashlib.sha256()
    h.update("|".join(normalized.columns).encode())
    h.update(hashed.tobytes())
    return h.hexdigest()


@dataclass
class Provenance:
    project: str
    dataset_version: str
    seed: int
    mode: str
    config_fingerprint: str
    synthetic_notice: str
    tables: dict[str, dict[str, object]] = field(default_factory=dict)
    generated_at: str = ""

    def add_table(self, name: str, df: pd.DataFrame) -> None:
        self.tables[name] = {"rows": int(len(df)), "sha256": dataframe_fingerprint(df)}

    def stamp(self) -> Provenance:
        self.generated_at = datetime.now(UTC).isoformat(timespec="seconds")
        return self

    def to_json(self) -> str:
        return json.dumps(asdict(self), indent=2, sort_keys=True)

    def content_hash(self) -> str:
        """Hash of everything except the wall-clock timestamp (reproducibility check)."""
        d = asdict(self)
        d.pop("generated_at")
        return hashlib.sha256(json.dumps(d, sort_keys=True).encode()).hexdigest()
