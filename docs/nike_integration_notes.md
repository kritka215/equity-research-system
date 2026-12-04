# Nike integration notes

## Canonical data access

`erp_core.adapters.get_statement("NKE", "annual", basis="latest", as_of=None)` returns
one row per fiscal year, USD millions, with fiscal year as the integer index. It reads
`data/processed/nike_normalized_financial_facts.csv` and supplements missing facts from
`data/raw/nike_companyfacts.json` using the same filing accession and exact economic period.

`as_of="YYYY-MM-DD"` uses `data/processed/nike_normalized_observation_history.csv` and
selects the latest available vintage for each metric-period. Only `basis="latest"` is
implemented; the adapter refuses to guess an original basis.

## Mappings

| Canonical | Normalized metric / SEC concept |
|---|---|
| revenue | revenue |
| cost_of_revenue | cost_of_revenue |
| gross_profit | gross_profit |
| sga | selling_general_and_administrative |
| operating_income | derived by schema as gross_profit - sga |
| pretax_income | income_before_tax |
| tax_expense | income_tax |
| net_income | net_income |
| cash | cash_and_equivalents |
| receivables | accounts_receivable |
| inventory | inventory |
| current_assets | current_assets |
| current_liabilities | current_liabilities |
| long_term_debt | long_term_debt |
| equity | shareholders_equity |
| total_assets | total_assets |
| cfo | operating_cash_flow |
| capex | capital_expenditure (absolute value) |
| da | depreciation_amortization |
| sbc | stock_based_compensation |
| ppe_net | CompanyFacts `PropertyPlantAndEquipmentNet` |
| current_debt | CompanyFacts `LongTermDebtCurrent` |
| lease_liabilities | CompanyFacts `OperatingLeaseLiability` |
| dividends | CompanyFacts `PaymentsOfDividendsCommonStock` |
| buybacks | CompanyFacts `PaymentsForRepurchaseOfCommonStock` |
| shares_diluted | CompanyFacts `WeightedAverageNumberOfDilutedSharesOutstanding` |
| short_term_investments | CompanyFacts `ShortTermInvestments` when reported |

Monetary data and share counts are converted from raw units to millions. EPS remains dollars
per share. `total_liabilities` is derived by `schema.finalize()` as total_assets - equity;
that is a derived identity, not an independent liabilities check.

## Important limitations

- `shares_diluted` is a weighted-average diluted share count for EPS / forecast mechanics,
  not a substitute for verifying current Class A + Class B shares outstanding for the DCF bridge.
- `market_snapshot()` may use yfinance shares outstanding if no verified override is supplied.
- The `current_debt` and `lease_liabilities` supplements are from US-GAAP CompanyFacts tags.
  US GAAP operating leases remain excluded from net debt because rent is already in EBIT/FCFF.
- Short-term investments may be absent in later years; optional zero-fill is not evidence that
  no separately classified investment balance exists. Verify the filing presentation.
- `forecast.derive_default_assumptions()` and `default_scenarios()` are mechanical starting
  points, not analyst forecasts. Replace them with guidance and documented scenario narratives.
- Comps are only calculated if `data/processed/peer_fundamentals.csv` exists. The runner does
  not fabricate comparable-company fundamentals from yfinance.
- ERP and pre-tax cost of debt in `config/NKE.yaml` are provisional inputs requiring dated sources.
