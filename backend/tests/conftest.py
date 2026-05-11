"""Shared test fixtures.

Most tests target pure-math modules and need neither DB nor Redis.
Integration tests (commit 13) plug in a DB fixture on top.
"""
from __future__ import annotations

import os

# Set a stub DATABASE_URL *before* any app.* import. Pydantic Settings
# fails at import time if DATABASE_URL is missing, which would break
# test collection — the URL itself is never connected to in unit tests.
os.environ.setdefault(
    "DATABASE_URL",
    "postgresql+asyncpg://stub:stub@stub:5432/stub",
)

import numpy as np
import pytest


@pytest.fixture
def returns_normal() -> np.ndarray:
    """252 reproducible daily returns: μ=0.001, σ=0.015."""
    rng = np.random.default_rng(42)
    return rng.normal(0.001, 0.015, 252)


@pytest.fixture
def returns_flat() -> np.ndarray:
    return np.zeros(252)


@pytest.fixture
def prices_uptrend() -> np.ndarray:
    """Strictly increasing — max drawdown should be 0."""
    return np.linspace(100.0, 200.0, 252)


@pytest.fixture
def prices_with_drawdown() -> np.ndarray:
    """100 → 200 → 150 → 250: peak=200, trough=150 → 25% drawdown."""
    return np.concatenate(
        [
            np.linspace(100.0, 200.0, 100),
            np.linspace(200.0, 150.0, 50),
            np.linspace(150.0, 250.0, 102),
        ]
    )
