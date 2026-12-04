"""Shared configuration and data-loading helpers for Phase 9."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pandas as pd
import yaml

DEFAULT_BACKTESTING_CONFIG = Path("config/backtesting.yaml")


def load_backtesting_config(config_path: str | Path = DEFAULT_BACKTESTING_CONFIG) -> dict[str, Any]:
    """Load Phase 9 YAML configuration."""
    path = Path(config_path)
    if not path.exists():
        raise FileNotFoundError(f"Backtesting config not found: {path}")
    with path.open("r", encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


def load_universe_metadata(config: dict[str, Any] | None = None) -> pd.DataFrame:
    """Load company metadata from forensic_universe.yaml without hardcoded tickers."""
    cfg = config if config is not None else load_backtesting_config()
    uni_cfg = cfg.get("universe", {})
    source_path = Path(uni_cfg.get("source_config", "config/forensic_universe.yaml"))
    if not source_path.exists():
        raise FileNotFoundError(f"Universe config not found: {source_path}")
    with source_path.open("r", encoding="utf-8") as f:
        raw = yaml.safe_load(f) or {}
    companies = raw.get("companies", raw) if isinstance(raw, dict) else raw
    df = pd.DataFrame(companies)
    selected = uni_cfg.get("tickers") or []
    if selected:
        df = df[df["ticker"].isin(set(selected))].reset_index(drop=True)
    return df


def load_universe_tickers(config: dict[str, Any] | None = None) -> list[str]:
    """Return ordered list of configured universe tickers."""
    df = load_universe_metadata(config)
    return df["ticker"].astype(str).tolist()


def resolve_latest_cached_csv(directory: str | Path, stem: str) -> Path:
    """Resolve the most recent cached CSV matching <stem>_*.csv or <stem>.csv."""
    d = Path(directory)
    matches = sorted(d.glob(f"{stem}_*.csv"))
    if not matches:
        exact = d / f"{stem}.csv"
        if exact.exists():
            return exact
        raise FileNotFoundError(f"No cached CSV found for {stem} in {d}")
    return matches[-1]


def ensure_dir(path: str | Path) -> Path:
    """Create directory if missing and return Path."""
    p = Path(path)
    p.mkdir(parents=True, exist_ok=True)
    return p
