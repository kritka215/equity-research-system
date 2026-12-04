"""
Configurable Financial Reality-Check Diagnostic Engine (company-agnostic).

Examines economic consistency across receivables, inventory, cash conversion,
margins, working capital, asset capitalization, debt/interest, SBC/dilution,
and tax/capex volatility. Flags are investigative prompts, never conclusions
of misconduct.
"""
from __future__ import annotations

from dataclasses import dataclass
import numpy as np
import pandas as pd

from .common import STATUS_VALID, is_valid_num, safe_div, safe_growth


@dataclass(frozen=True)
class RealityCheckThresholds:
    """Configurable diagnostic thresholds with documented analytical rationale."""

    ar_vs_rev_growth_spread: float = 0.10    # >10pp AR growth over rev signals collection stretch
    dso_increase_days: float = 10.0          # >10-day DSO jump
    inv_vs_cogs_growth_spread: float = 0.12  # >12pp inventory growth over COGS
    dio_increase_days: float = 12.0          # >12-day DIO jump
    min_cash_conversion: float = 0.70        # CFO / NI_cont < 70%
    margin_up_min: float = 0.01              # +100 bps GM or EBIT margin expansion
    cash_conv_drop_min: float = -0.15        # -15pp drop in CFO / NI_cont
    ccc_increase_days: float = 15.0          # >15-day Cash Conversion Cycle worsening
    asset_vs_rev_growth_spread: float = 0.15 # >15pp asset growth over revenue growth
    gw_intang_growth_max: float = 0.25       # >25% Goodwill+Intangibles surge
    debt_growth_high: float = 0.25           # >25% gross debt jump
    min_interest_coverage: float = 2.5       # EBIT / Interest < 2.5x
    max_sbc_pct_rev: float = 0.05            # SBC > 5% of revenue
    max_share_dilution: float = 0.03         # >3% YoY diluted share count growth
    max_etr_swing: float = 0.10              # >10pp effective tax rate swing


def run_reality_checks(
    df: pd.DataFrame,
    ticker: str,
    thresholds: RealityCheckThresholds | None = None,
) -> pd.DataFrame:
    th = thresholds or RealityCheckThresholds()
    d = df.sort_values("fiscal_year").reset_index(drop=True)
    flags: list[dict] = []

    def _add(fy: int, rid: str, name: str, val: float, thr: float, sev: str, exp: str) -> None:
        flags.append({
            "ticker": ticker,
            "fiscal_year": fy,
            "rule_id": rid,
            "rule_name": name,
            "metric_value": round(float(val), 4),
            "threshold": round(float(thr), 4),
            "deviation": round(float(val - thr), 4),
            "severity": sev,
            "explanation": exp,
            "data_quality_status": STATUS_VALID,
        })

    for i in range(1, len(d)):
        c, p = d.iloc[i], d.iloc[i - 1]
        fy = int(c["fiscal_year"])
        if fy - int(p["fiscal_year"]) != 1:
            continue

        rev_g, _ = safe_growth(c.get("revenue"), p.get("revenue"))
        cogs_g, _ = safe_growth(c.get("cost_of_revenue"), p.get("cost_of_revenue"))
        ar_g, _ = safe_growth(c.get("receivables"), p.get("receivables"))
        inv_g, _ = safe_growth(c.get("inventory"), p.get("inventory"))
        ta_g, _ = safe_growth(c.get("total_assets"), p.get("total_assets"))

        dso_c, _ = safe_div(c.get("receivables"), c.get("revenue"), allow_negative_den=False)
        dso_p, _ = safe_div(p.get("receivables"), p.get("revenue"), allow_negative_den=False)
        dso_d = (dso_c - dso_p) * 365.0 if (is_valid_num(dso_c) and is_valid_num(dso_p)) else np.nan

        dio_c, _ = safe_div(c.get("inventory"), c.get("cost_of_revenue"), allow_negative_den=False)
        dio_p, _ = safe_div(p.get("inventory"), p.get("cost_of_revenue"), allow_negative_den=False)
        dio_d = (dio_c - dio_p) * 365.0 if (is_valid_num(dio_c) and is_valid_num(dio_p)) else np.nan

        dpo_c, _ = safe_div(c.get("accounts_payable"), c.get("cost_of_revenue"), allow_negative_den=False)
        dpo_p, _ = safe_div(p.get("accounts_payable"), p.get("cost_of_revenue"), allow_negative_den=False)
        dpo_d = (dpo_c - dpo_p) * 365.0 if (is_valid_num(dpo_c) and is_valid_num(dpo_p)) else np.nan

        # A. Receivables vs Revenue
        if is_valid_num(ar_g) and is_valid_num(rev_g) and (ar_g - rev_g) > th.ar_vs_rev_growth_spread:
            spread = ar_g - rev_g
            _add(fy, "RC-A1", "Receivables Growth Exceeds Revenue Growth", spread, th.ar_vs_rev_growth_spread,
                 "HIGH" if spread > 0.25 else "MEDIUM",
                 f"AR grew {ar_g:.1%} vs Revenue {rev_g:.1%} (spread +{spread:.1%}).")
        if is_valid_num(dso_d) and dso_d > th.dso_increase_days:
            _add(fy, "RC-A2", "DSO Expansion", dso_d, th.dso_increase_days, "MEDIUM",
                 f"DSO increased by +{dso_d:.1f} days YoY.")

        # B. Inventory vs Sales / COGS
        if is_valid_num(inv_g) and is_valid_num(cogs_g) and (inv_g - cogs_g) > th.inv_vs_cogs_growth_spread:
            spread = inv_g - cogs_g
            _add(fy, "RC-B1", "Inventory Growth Exceeds COGS Growth", spread, th.inv_vs_cogs_growth_spread,
                 "HIGH" if spread > 0.25 else "MEDIUM",
                 f"Inventory grew {inv_g:.1%} vs COGS {cogs_g:.1%} (spread +{spread:.1%}).")
        if is_valid_num(dio_d) and dio_d > th.dio_increase_days:
            _add(fy, "RC-B2", "DIO Expansion", dio_d, th.dio_increase_days, "MEDIUM",
                 f"DIO increased by +{dio_d:.1f} days YoY.")

        # C & D. Cash Conversion & Margin Divergence
        ni_c = c.get("net_income_continuing") if is_valid_num(c.get("net_income_continuing")) else c.get("net_income")
        ni_p = p.get("net_income_continuing") if is_valid_num(p.get("net_income_continuing")) else p.get("net_income")
        cc_c, st_ccc = safe_div(c.get("cfo"), ni_c, allow_negative_den=False)
        cc_p, st_ccp = safe_div(p.get("cfo"), ni_p, allow_negative_den=False)
        if st_ccc == STATUS_VALID and cc_c < th.min_cash_conversion:
            _add(fy, "RC-C1", "Weak Cash Conversion (CFO / Continuing NI)", cc_c, th.min_cash_conversion,
                 "HIGH" if cc_c < 0.50 else "MEDIUM",
                 f"CFO/NI_cont = {cc_c:.2f}x (below {th.min_cash_conversion:.2f}x threshold).")

        gm_c, _ = safe_div(c.get("gross_profit"), c.get("revenue"), allow_negative_den=False)
        gm_p, _ = safe_div(p.get("gross_profit"), p.get("revenue"), allow_negative_den=False)
        eb_c, _ = safe_div(c.get("operating_income"), c.get("revenue"), allow_negative_den=False)
        eb_p, _ = safe_div(p.get("operating_income"), p.get("revenue"), allow_negative_den=False)
        if (is_valid_num(gm_c) and is_valid_num(gm_p) and (gm_c - gm_p) > th.margin_up_min) or (
            is_valid_num(eb_c) and is_valid_num(eb_p) and (eb_c - eb_p) > th.margin_up_min
        ):
            if st_ccc == STATUS_VALID and st_ccp == STATUS_VALID and (cc_c - cc_p) < th.cash_conv_drop_min:
                _add(fy, "RC-D1", "Margin Expansion with Deteriorating Cash Conversion", cc_c - cc_p, th.cash_conv_drop_min,
                     "HIGH", f"Margins expanded while CFO/NI fell by {(cc_c - cc_p):.2f}x.")

        # E. Working Capital CCC Deterioration
        if is_valid_num(dso_d) and is_valid_num(dio_d) and is_valid_num(dpo_d):
            ccc_d = dso_d + dio_d - dpo_d
            if ccc_d > th.ccc_increase_days:
                _add(fy, "RC-E1", "Cash Conversion Cycle Deterioration", ccc_d, th.ccc_increase_days, "MEDIUM",
                     f"CCC lengthened by +{ccc_d:.1f} days YoY.")

        # F. Asset Quality & Capitalization
        if is_valid_num(ta_g) and is_valid_num(rev_g) and (ta_g - rev_g) > th.asset_vs_rev_growth_spread:
            _add(fy, "RC-F1", "Asset Growth Outpaces Revenue Growth", ta_g - rev_g, th.asset_vs_rev_growth_spread,
                 "LOW", f"Total assets grew {ta_g:.1%} vs Revenue {rev_g:.1%}.")
        gw_i_c = (float(c.get("goodwill", 0) or 0) + float(c.get("intangibles", 0) or 0))
        gw_i_p = (float(p.get("goodwill", 0) or 0) + float(p.get("intangibles", 0) or 0))
        if gw_i_p > 0 and ((gw_i_c - gw_i_p) / gw_i_p) > th.gw_intang_growth_max:
            g_gi = (gw_i_c - gw_i_p) / gw_i_p
            _add(fy, "RC-F2", "Goodwill & Intangibles Surge", g_gi, th.gw_intang_growth_max, "MEDIUM",
                 f"Goodwill+Intangibles rose {g_gi:.1%} YoY (M&A / capitalization review).")

        # G. Debt & Interest Burden
        d_c = float(c.get("short_term_debt", 0) or 0) + float(c.get("long_term_debt", 0) or 0)
        d_p = float(p.get("short_term_debt", 0) or 0) + float(p.get("long_term_debt", 0) or 0)
        icov, st_ic = safe_div(c.get("operating_income"), c.get("interest_expense"), allow_negative_den=False)
        if st_ic == STATUS_VALID and icov < th.min_interest_coverage:
            _add(fy, "RC-G1", "Low Interest Coverage", icov, th.min_interest_coverage, "HIGH",
                 f"EBIT / Interest Expense = {icov:.2f}x (< {th.min_interest_coverage:.1f}x).")
        if d_p > 0 and ((d_c - d_p) / d_p) > th.debt_growth_high and (st_ic == STATUS_VALID and icov < 5.0):
            _add(fy, "RC-G2", "Rapid Debt Expansion with Moderate Coverage", (d_c - d_p) / d_p, th.debt_growth_high,
                 "MEDIUM", f"Gross debt rose {(d_c - d_p)/d_p:.1%} with {icov:.1f}x coverage.")

        # H. SBC & Shareholder Dilution
        sbc_pct, st_sbc = safe_div(c.get("sbc"), c.get("revenue"), allow_negative_den=False)
        if st_sbc == STATUS_VALID and sbc_pct > th.max_sbc_pct_rev:
            _add(fy, "RC-H1", "Elevated SBC Intensity", sbc_pct, th.max_sbc_pct_rev, "LOW",
                 f"SBC = {sbc_pct:.1%} of revenue.")
        sh_g, _ = safe_growth(c.get("shares_diluted"), p.get("shares_diluted"))
        if is_valid_num(sh_g) and sh_g > th.max_share_dilution:
            _add(fy, "RC-H2", "Material Diluted Share Expansion", sh_g, th.max_share_dilution, "MEDIUM",
                 f"Diluted shares grew +{sh_g:.1%} YoY.")

        # I. Effective Tax Rate Volatility
        etr_c, st_ec = safe_div(c.get("tax_expense"), c.get("pretax_income"), allow_negative_den=False)
        etr_p, st_ep = safe_div(p.get("tax_expense"), p.get("pretax_income"), allow_negative_den=False)
        if st_ec == STATUS_VALID and st_ep == STATUS_VALID and abs(etr_c - etr_p) > th.max_etr_swing:
            _add(fy, "RC-I1", "Effective Tax Rate Volatility", abs(etr_c - etr_p), th.max_etr_swing, "LOW",
                 f"ETR shifted from {etr_p:.1%} to {etr_c:.1%}.")

    return pd.DataFrame(flags)
