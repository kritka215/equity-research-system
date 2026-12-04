
import json
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[2]

COMPANY_FACTS_PATH = (
    PROJECT_ROOT / "data" / "raw" / "nike_companyfacts.json"
)

TAGS_TO_INSPECT = {
    "InterestIncomeExpenseNonoperatingNet": "Interest income/expense, net",
    "LiabilitiesAndStockholdersEquity": "Liabilities and equity",
    "StockholdersEquity": "Shareholders' equity",
    "Assets": "Total assets",
    "GrossProfit": "Gross profit",
    "SellingGeneralAndAdministrativeExpense": "SG&A expense",
    "OperatingIncomeLoss": "Operating income",
}


def load_company_facts():
    with open(COMPANY_FACTS_PATH, "r", encoding="utf-8") as file:
        return json.load(file)


def get_observations(company_facts, tag):
    taxonomy_facts = company_facts.get("facts", {}).get("us-gaap", {})
    tag_data = taxonomy_facts.get(tag)

    if not tag_data:
        return []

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
                "fy": record.get("fy", ""),
                "fp": record.get("fp", ""),
                "accn": record.get("accn", ""),
            })

    return observations


def main():
    company_facts = load_company_facts()

    for tag, description in TAGS_TO_INSPECT.items():
        print("\n" + "=" * 85)
        print(f"{description} | {tag}")
        print("=" * 85)

        observations = get_observations(company_facts, tag)

        if not observations:
            print("No observations available in Company Facts.")
            continue

        # Display the latest 12 filed observations
        observations.sort(
            key=lambda item: item["filed"],
            reverse=True
        )

        for item in observations[:12]:
            period = (
                f'{item["start"]} to {item["end"]}'
                if item["start"]
                else item["end"]
            )

            print(
                f'Period: {period} | '
                f'Value: {item["value"]:,} | '
                f'Unit: {item["unit"]} | '
                f'Form: {item["form"]} | '
                f'Filed: {item["filed"]} | '
                f'FY: {item["fy"]} | '
                f'FP: {item["fp"]}'
            )


if __name__ == "__main__":
    main()
