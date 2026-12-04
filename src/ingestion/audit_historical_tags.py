
import json
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[2]

INPUT_PATH = (
    PROJECT_ROOT / "data" / "raw" / "nike_companyfacts.json"
)

SEARCHES = {
    "Revenue": [
        "RevenueFromContractWithCustomerExcludingAssessedTax",
        "SalesRevenueNet",
        "Revenues",
        "SalesRevenueGoodsNet",
    ],
    "Cost of Revenue": [
        "CostOfRevenue",
        "CostOfGoodsAndServicesSold",
        "CostOfGoodsSold",
        "CostOfRevenueIncludingDepreciationDepletionAndAmortization",
    ],
    "Income Before Tax": [
        "IncomeLossFromContinuingOperationsBeforeIncomeTaxesExtraordinaryItemsNoncontrollingInterest",
        "IncomeLossFromContinuingOperationsBeforeIncomeTaxesMinorityInterestAndIncomeLossFromEquityMethodInvestments",
        "IncomeLossFromContinuingOperationsBeforeIncomeTaxesExtraordinaryItems",
        "IncomeLossFromContinuingOperationsBeforeIncomeTaxes",
    ],
}


def load_facts():
    with open(INPUT_PATH, "r", encoding="utf-8") as file:
        return json.load(file)


def inspect_tag(facts, tag):

    taxonomy = facts.get("facts", {}).get("us-gaap", {})
    tag_data = taxonomy.get(tag)

    if not tag_data:
        return None

    observations = []

    for unit, records in tag_data.get("units", {}).items():
        for record in records:

            observations.append({
                "unit": unit,
                "start": record.get("start", ""),
                "end": record.get("end", ""),
                "value": record.get("val"),
                "form": record.get("form", ""),
                "filed": record.get("filed", ""),
                "fiscal_year": record.get("fy", ""),
                "fiscal_period": record.get("fp", ""),
            })

    return {
        "label": tag_data.get("label") or "",
        "observations": observations,
    }


def main():

    facts = load_facts()

    for metric, tags in SEARCHES.items():

        print("\n" + "=" * 75)
        print(f"HISTORICAL TAG AUDIT: {metric.upper()}")
        print("=" * 75)

        for tag in tags:

            result = inspect_tag(facts, tag)

            print(f"\nTAG: {tag}")

            if result is None:
                print("Status: NOT FOUND")
                continue

            observations = result["observations"]

            annual = [
                row for row in observations
                if row["form"] == "10-K"
                and row["fiscal_period"] == "FY"
            ]

            quarterly = [
                row for row in observations
                if row["form"] == "10-Q"
            ]

            annual_years = sorted({
                row["fiscal_year"] for row in annual
                if row["fiscal_year"] is not None
            })

            quarterly_years = sorted({
                row["fiscal_year"] for row in quarterly
                if row["fiscal_year"] is not None
            })

            print(f"Label: {result['label']}")
            print(f"Total observations: {len(observations)}")
            print(f"Annual observations: {len(annual)}")
            print(f"Annual fiscal years: {annual_years}")
            print(f"Quarterly observations: {len(quarterly)}")
            print(f"Quarterly fiscal years: {quarterly_years}")

            print("Latest observations:")

            for row in sorted(
                observations,
                key=lambda x: x["filed"],
                reverse=True
            )[:3]:

                print(
                    f"  FY{row['fiscal_year']} "
                    f"{row['fiscal_period']} | "
                    f"{row['end']} | "
                    f"{row['value']} {row['unit']} | "
                    f"Filed: {row['filed']}"
                )


if __name__ == "__main__":
    main()
