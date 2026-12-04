
import json
import csv
from pathlib import Path

import yaml


# Resolve the project root from this script's location
PROJECT_ROOT = Path(__file__).resolve().parents[2]

CONFIG_PATH = PROJECT_ROOT / "config" / "financial_tags.yaml"
COMPANY_FACTS_PATH = PROJECT_ROOT / "data" / "raw" / "nike_companyfacts.json"
OUTPUT_PATH = PROJECT_ROOT / "data" / "processed" / "financial_tag_validation.csv"


def load_config():
    """Load the financial tag mapping configuration."""
    with open(CONFIG_PATH, "r", encoding="utf-8") as file:
        return yaml.safe_load(file)


def load_company_facts():
    """Load the SEC Company Facts JSON."""
    with open(COMPANY_FACTS_PATH, "r", encoding="utf-8") as file:
        return json.load(file)


def validate_tags(config, company_facts):
    """Check whether configured XBRL tags exist in SEC Company Facts."""

    default_taxonomy = config["company"].get("taxonomy", "us-gaap")
    facts = company_facts.get("facts", {})

    results = []

    sections = [
        "income_statement",
        "balance_sheet",
        "cash_flow",
    ]

    for section in sections:
        metrics = config.get(section, {})

        for metric_key, metric_config in metrics.items():
            label = metric_config.get("label", metric_key)
            taxonomy = metric_config.get("taxonomy", default_taxonomy)
            configured_tags = metric_config.get("tags", [])

            taxonomy_facts = facts.get(taxonomy, {})

            for tag in configured_tags:
                tag_data = taxonomy_facts.get(tag)

                if tag_data:
                    units = list(tag_data.get("units", {}).keys())
                    sec_label = tag_data.get("label", "")

                    status = "AVAILABLE"
                else:
                    units = []
                    sec_label = ""
                    status = "MISSING"

                results.append({
                    "section": section,
                    "metric": metric_key,
                    "metric_label": label,
                    "taxonomy": taxonomy,
                    "xbrl_tag": tag,
                    "status": status,
                    "sec_label": sec_label,
                    "available_units": ", ".join(units),
                })

    return results


def save_report(results):
    """Save validation results to CSV."""

    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)

    if not results:
        print("No tags were found in the configuration.")
        return

    fieldnames = results[0].keys()

    with open(OUTPUT_PATH, "w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(results)

    print(f"\nValidation report saved to:\n{OUTPUT_PATH}")


def print_summary(results):
    """Display a summary of validation results."""

    available = sum(
        1 for result in results
        if result["status"] == "AVAILABLE"
    )

    missing = sum(
        1 for result in results
        if result["status"] == "MISSING"
    )

    print("\n" + "=" * 55)
    print("FINANCIAL TAG VALIDATION REPORT")
    print("=" * 55)

    for result in results:
        print(
            f'{result["status"]:10} | '
            f'{result["metric_label"]:35} | '
            f'{result["xbrl_tag"]}'
        )

    print("\n" + "-" * 55)
    print(f"Total configured tags: {len(results)}")
    print(f"Available tags:        {available}")
    print(f"Missing tags:          {missing}")
    print("-" * 55)


def main():
    print("Loading financial tag configuration...")
    config = load_config()

    print("Loading Nike Company Facts...")
    company_facts = load_company_facts()

    print("Validating configured XBRL tags...")
    results = validate_tags(config, company_facts)

    print_summary(results)
    save_report(results)


if __name__ == "__main__":
    main()
