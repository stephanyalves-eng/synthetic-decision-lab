"""Deterministic, order-independent random streams.

Each named stream is derived from (root seed, name), so adding a new entity
generator never changes the numbers drawn by existing ones.
"""

from __future__ import annotations

import hashlib

import numpy as np


class SeedFactory:
    def __init__(self, seed: int) -> None:
        self.seed = int(seed)

    def child_seed(self, name: str) -> int:
        digest = hashlib.sha256(f"{self.seed}:{name}".encode()).digest()
        return int.from_bytes(digest[:8], "big")

    def rng(self, name: str) -> np.random.Generator:
        return np.random.default_rng(self.child_seed(name))
