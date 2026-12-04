"""Shared utilities, epistemic labels, and configuration loaders for Phase 10."""

from __future__ import annotations

from datetime import datetime, timezone
import hashlib
from pathlib import Path
from typing import Any

import yaml

DEFAULT_INTEGRATED_CONFIG = Path("config/integrated_research.yaml")

EPISTEMIC_LABELS = (
    "FACT",
    "MANAGEMENT GUIDANCE",
    "EXTERNAL ESTIMATE",
    "MODEL ESTIMATE",
    "ANALYST JUDGMENT",
)


def load_integrated_config(config_path: str | Path = DEFAULT_INTEGRATED_CONFIG) -> dict[str, Any]:
    """Load Phase 10 integrated research configuration."""
    path = Path(config_path)
    if not path.exists():
        raise FileNotFoundError(f"Phase 10 config not found: {path}")
    with path.open("r", encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


def normalize_ticker_key(ticker: str) -> str:
    """Normalize ticker string for directory and lookup usage."""
    return ticker.strip().upper()


def ticker_slug(ticker: str) -> str:
    """Return filesystem-safe folder name for a ticker (e.g., HINDUNILVR.NS -> HINDUNILVR)."""
    t = normalize_ticker_key(ticker)
    return t.split(".")[0]


def make_stable_id(*parts: Any, prefix: str = "", length: int = 12) -> str:
    """Create deterministic identifier from parts."""
    raw = "|".join("" if p is None else str(p) for p in parts)
    digest = hashlib.sha1(raw.encode("utf-8")).hexdigest()[:length]
    return f"{prefix}{digest}" if prefix else digest


def utc_timestamp() -> str:
    """Return ISO-8601 UTC timestamp string."""
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def ensure_dir(path: str | Path) -> Path:
    """Ensure directory exists and return Path."""
    p = Path(path)
    p.mkdir(parents=True, exist_ok=True)
    return p
