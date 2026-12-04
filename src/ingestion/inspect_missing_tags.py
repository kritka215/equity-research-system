
import json
import csv
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[2]

COMPANY_FACTS_PATH = (
    PROJECT_ROOT / "data" / "raw" / "nike_companyfacts.json"
)

OUTPUT_PATH = (
    PROJECT_ROOT / "data" / "processed" / "missing_tag_candidates.csv"
)


SEARCH_TERMS = {
    "research_and_development": [
        "research",
        "development",
        "product development",
    ],
    "operating_income": [
        "operating income",
        "operating profit",
        "income from operations",
    ],
    "interest_expense": [
        "interest expense",
        "interest income",
        "interest (income) expense",
    ],
    "total_liabilities": [
        "total liabilities",
        "liabilities",
    ],
}


def load_company_facts():
    with open(COMPANY_FACTS_PATH, "r", encoding="utf-8") as file:
        return json.load(file)


def search_tags(company_facts):
    results = []

    all_facts = company_facts.get("facts", {})

    for taxonomy, taxonomy_facts in all_facts.items():

        for tag, details in taxonomy_facts.items():

            # Some SEC tags have no label. Treat those labels as empty strings.
            label = details.get("label") or ""
            tag_name = tag.lower()
            label_lower = label.lower()

            searchable_text = f"{tag_name} {label_lower}"

            for metric, terms in SEARCH_TERMS.items():

                matched_terms = [
                    term
                    for term in terms
                    if term in searchable_text
                ]

                if matched_terms:
                    units = list(details.get("units", {}).keys())

                    results.append({
                        "metric_to_investigate": metric,
                        "taxonomy": taxonomy,
                        "xbrl_tag": tag,
                        "sec_label": label,
                        "matched_terms": ", ".join(matched_terms),
                        "available_units": ", ".join(units),
                    })

    return results


def save_results(results):
    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)

    fieldnames = [
        "metric_to_investigate",
        "taxonomy",
        "xbrl_tag",
        "sec_label",
        "matched_terms",
        "available_units",
    ]

    with open(OUTPUT_PATH, "w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(results)

    print(f"\nCandidate report saved to:\n{OUTPUT_PATH}")


def print_results(results):
    for metric in SEARCH_TERMS:

        print("\n" + "=" * 75)
        print(f"SEARCH RESULTS: {metric.upper()}")
        print("=" * 75)

        matches = [
            result for result in results
            if result["metric_to_investigate"] == metric
        ]

        if not matches:
            print("No matching tags found.")
            continue

        for result in matches:
            print(f'Taxonomy: {result["taxonomy"]}')
            print(f'Tag:      {result["xbrl_tag"]}')
            print(f'Label:    {result["sec_label"] or "(no SEC label)"}')
            print(f'Units:    {result["available_units"]}')
            print("-" * 75)


def main():
    print("Loading Nike Company Facts...")
    company_facts = load_company_facts()

    print("Searching all available XBRL taxonomies...")
    results = search_tags(company_facts)

    print_results(results)
    save_results(results)

    print(f"\nTotal candidate matches: {len(results)}")


if __name__ == "__main__":
    main()
