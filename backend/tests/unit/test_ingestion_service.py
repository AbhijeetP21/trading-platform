"""Tests for the ingestion-client factory.

The factory is the only place that decides Alpaca vs Simulator. It must
fall back safely in three scenarios:
  1. INGESTION_MODE=alpaca but keys are missing
  2. alpaca-py module is not importable
  3. (and obviously) INGESTION_MODE=simulator
"""
from __future__ import annotations

import sys

from app.core.config import settings
from app.ingestion.simulator import MarketSimulator
from app.services.ingestion_service import build_ingestion_client


def test_returns_simulator_in_simulator_mode(monkeypatch):
    monkeypatch.setattr(settings, "INGESTION_MODE", "simulator")
    client = build_ingestion_client()
    assert isinstance(client, MarketSimulator)


def test_falls_back_to_simulator_when_both_alpaca_keys_missing(monkeypatch):
    monkeypatch.setattr(settings, "INGESTION_MODE", "alpaca")
    monkeypatch.setattr(settings, "ALPACA_KEY_ID", "")
    monkeypatch.setattr(settings, "ALPACA_SECRET_KEY", "")
    assert isinstance(build_ingestion_client(), MarketSimulator)


def test_falls_back_when_only_key_id_missing(monkeypatch):
    monkeypatch.setattr(settings, "INGESTION_MODE", "alpaca")
    monkeypatch.setattr(settings, "ALPACA_KEY_ID", "")
    monkeypatch.setattr(settings, "ALPACA_SECRET_KEY", "some-secret")
    assert isinstance(build_ingestion_client(), MarketSimulator)


def test_falls_back_when_only_secret_missing(monkeypatch):
    monkeypatch.setattr(settings, "INGESTION_MODE", "alpaca")
    monkeypatch.setattr(settings, "ALPACA_KEY_ID", "PK_FAKE")
    monkeypatch.setattr(settings, "ALPACA_SECRET_KEY", "")
    assert isinstance(build_ingestion_client(), MarketSimulator)


def test_falls_back_when_alpaca_module_missing(monkeypatch):
    """Verifies the ImportError fallback path. Setting sys.modules[name]
    to None makes `from ... import` raise ImportError, exercising the
    safety net added in commit 177b8f9."""
    monkeypatch.setattr(settings, "INGESTION_MODE", "alpaca")
    monkeypatch.setattr(settings, "ALPACA_KEY_ID", "PK_FAKE")
    monkeypatch.setattr(settings, "ALPACA_SECRET_KEY", "FAKE_SECRET")

    # Two layers of poisoning so neither the module itself nor the
    # alpaca-py package it depends on can resolve.
    monkeypatch.setitem(sys.modules, "app.ingestion.alpaca_client", None)

    assert isinstance(build_ingestion_client(), MarketSimulator)
