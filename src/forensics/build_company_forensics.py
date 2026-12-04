"""
Single-Company Forensic Analysis Runner (re-run or update one ticker without rebuilding universe).

Usage:
  python src/forensics/build_company_forensics.py MSFT
"""
from __future__ import annotations

import sys
from pathlib import Path
import yaml

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from erp_core.forensics.reality_checks import RealityCheckThresholds
from erp_core.forensics.universe import run_forensic_panel
from erp_core.forensics.report import render_company_report
from src.forensics.build_us_universe import build_universe


def run_single_company(ticker: str) -> Path:
    cfg = yaml.safe_load((ROOT / "config/forensic_universe.yaml").read_text(encoding="utf-8"))
    th = RealityCheckThresholds(**cfg.get("thresholds", {}))
    panel_df, _ = build_universe(tickers=[ticker])
    if panel_df.empty:
        raise ValueError(f"No data ingested for ticker '{ticker}'.")
    res = run_forensic_panel(panel_df, thresholds=th)
    out_dir = ROOT / "data/processed/forensics"
    (out_dir / "company_results").mkdir(parents=True, exist_ok=True)
    (out_dir / "reports").mkdir(parents=True, exist_ok=True)
    res["panel"].to_csv(out_dir / f"company_results/{ticker}_forensics.csv", index=False)
    md = render_company_report(ticker, panel_df, res["beneish"], res["sloan"], res["piotroski"], res["altman"], res["reality_checks"])
    rep_p = out_dir / f"reports/company_{ticker}.md"
    rep_p.write_text(md, encoding="utf-8")
    return rep_p


if __name__ == "__main__":
    tk = sys.argv[1] if len(sys.argv) > 1 else "MSFT"
    p = run_single_company(tk)
    print(f"Single-company forensics complete -> {p}")
