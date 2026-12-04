"""
Phase 7 Full-Universe Forensic Accounting Pipeline.

Reads config/forensic_universe.yaml, ingests SEC EDGAR (point-in-time
earliest 10-K vintage) + historical FYE market caps, executes all 5 forensic
components across all companies, and writes outputs to data/processed/forensics/.
"""
from __future__ import annotations

import sys
from pathlib import Path
import pandas as pd
import yaml

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from erp_core.forensics.reality_checks import RealityCheckThresholds
from erp_core.forensics.universe import run_forensic_panel
from erp_core.forensics.report import render_company_report, render_universe_report
from src.forensics.build_us_universe import build_universe


def save_forensic_outputs(panel_df: pd.DataFrame, prov_df: pd.DataFrame, res: dict[str, pd.DataFrame]) -> Path:
    out_dir = ROOT / "data/processed/forensics"
    for sub in ("company_results", "universe", "components", "reality_checks", "data_quality", "reports"):
        (out_dir / sub).mkdir(parents=True, exist_ok=True)

    panel_df.to_csv(out_dir / "universe/raw_canonical_panel.csv", index=False)
    res["panel"].to_csv(out_dir / "universe/forensic_panel.csv", index=False)
    prov_df.to_csv(out_dir / "data_quality/sec_source_provenance.csv", index=False)

    res["beneish"].to_csv(out_dir / "components/beneish_scores.csv", index=False)
    res["sloan"].to_csv(out_dir / "components/sloan_accruals.csv", index=False)
    res["piotroski"].to_csv(out_dir / "components/piotroski_scores.csv", index=False)
    res["altman"].to_csv(out_dir / "components/altman_scores.csv", index=False)
    res["reality_checks"].to_csv(out_dir / "reality_checks/reality_check_flags.csv", index=False)

    # Data quality summary per company
    dq_rows = []
    for tk, grp in res["panel"].groupby("ticker"):
        dq_rows.append({
            "ticker": tk,
            "company_name": grp["company_name"].iloc[0],
            "sector": grp["sector"].iloc[0],
            "years_count": len(grp),
            "fy_min": int(grp["fiscal_year"].min()),
            "fy_max": int(grp["fiscal_year"].max()),
            "valid_beneish_years": int(grp["m_score"].notna().sum()) if "m_score" in grp else 0,
            "valid_sloan_years": int(grp["accrual_ratio"].notna().sum()) if "accrual_ratio" in grp else 0,
            "complete_piotroski_years": int(grp["f_score_total"].notna().sum()) if "f_score_total" in grp else 0,
            "valid_altman_years": int(grp["z_score"].notna().sum()) if "z_score" in grp else 0,
            "reality_flags_total": int(grp["reality_check_flag_count"].sum()),
        })
    pd.DataFrame(dq_rows).to_csv(out_dir / "data_quality/universe_coverage_summary.csv", index=False)

    # Per-company CSV + Markdown reports
    for tk in sorted(res["panel"]["ticker"].unique()):
        sub_p = res["panel"][res["panel"]["ticker"] == tk]
        sub_p.to_csv(out_dir / f"company_results/{tk}_forensics.csv", index=False)
        md_txt = render_company_report(
            ticker=tk,
            raw_hist=panel_df,
            beneish=res["beneish"],
            sloan=res["sloan"],
            piotroski=res["piotroski"],
            altman=res["altman"],
            reality=res["reality_checks"],
        )
        (out_dir / f"reports/company_{tk}.md").write_text(md_txt, encoding="utf-8")

    (out_dir / "reports/universe_forensic_report.md").write_text(render_universe_report(res), encoding="utf-8")
    return out_dir


def main() -> None:
    cfg = yaml.safe_load((ROOT / "config/forensic_universe.yaml").read_text(encoding="utf-8"))
    th = RealityCheckThresholds(**cfg.get("thresholds", {}))
    panel_df, prov_df = build_universe()
    res = run_forensic_panel(panel_df, thresholds=th)
    out_dir = save_forensic_outputs(panel_df, prov_df, res)
    print(f"Phase 7 Forensic Pipeline Complete -> {out_dir}")
    print(f"  Companies: {res['panel']['ticker'].nunique()} | Company-Years: {len(res['panel'])} | Reality Flags: {len(res['reality_checks'])}")


if __name__ == "__main__":
    main()
