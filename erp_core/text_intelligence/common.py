"""Shared utilities for Phase 8 NLP & Text Intelligence Engine."""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Any

import yaml


DEFAULT_CONFIG_PATH = Path("config/text_intelligence.yaml")


def load_text_intelligence_config(config_path: str | Path = DEFAULT_CONFIG_PATH) -> dict[str, Any]:
    """Load Phase 8 configuration YAML."""
    path = Path(config_path)
    if not path.exists():
        raise FileNotFoundError(f"Phase 8 config not found: {path}")
    with path.open("r", encoding="utf-8") as f:
        data = yaml.safe_load(f) or {}
    return data


def load_universe_companies(config: dict[str, Any] | None = None) -> list[dict[str, Any]]:
    """Load company metadata from forensic_universe.yaml filtered by configured tickers."""
    cfg = config if config is not None else load_text_intelligence_config()
    uni_cfg = cfg.get("universe", {})
    source_path = Path(uni_cfg.get("source_config", "config/forensic_universe.yaml"))
    if not source_path.exists():
        raise FileNotFoundError(f"Universe config not found: {source_path}")
    with source_path.open("r", encoding="utf-8") as f:
        raw = yaml.safe_load(f) or {}
    companies = raw.get("companies", raw) if isinstance(raw, dict) else raw
    selected_tickers = set(uni_cfg.get("tickers", []))
    if selected_tickers:
        companies = [c for c in companies if c.get("ticker") in selected_tickers]
    return companies


def make_deterministic_id(*parts: Any, length: int = 16) -> str:
    """Create a stable SHA-1 hex identifier from ordered string parts."""
    joined = "|".join("" if p is None else str(p) for p in parts)
    return hashlib.sha1(joined.encode("utf-8")).hexdigest()[:length]


def ensure_dir(path: str | Path) -> Path:
    """Ensure directory exists and return Path."""
    p = Path(path)
    p.mkdir(parents=True, exist_ok=True)
    return p
