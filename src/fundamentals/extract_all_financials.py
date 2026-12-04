
import json
import csv
from pathlib import Path

import yaml


# --------------------------------------------------
# PATHS
# --------------------------------------------------

PROJECT_ROOT = Path(__file__).resolve().parents[2]

CONFIG_PATH = PROJECT_ROOT / "config" / "financial_tags.yaml"

COMPANY_FACTS_PATH = (
    PROJECT_ROOT / "data" / "raw" / "nike_companyfacts.json"
)

OUTPUT_PATH = (
    PROJECT_ROOT / "data" / "processed" / "nike_all_financial_facts.csv"
)


# --------------------------------------------------
# LOAD INPUT FILES
# --------------------------------------------------

def load_config():
    with open(CONFIG_PATH, "r", encoding="utf-8") as file:
        return yaml.safe_load(file)


def load_company_facts():
    with open(COMPANY_FACTS_PATH, "r", encoding="utf-8") as file:
        return json.load(file)


# --------------------------------------------------
# EXTRACT REPORTED FINANCIAL OBSERVATIONS
# --------------------------------------------------

def extract_financial_observations(config, company_facts):

    results = []

    ticker = config["company"]["ticker"]
    default_taxonomy = config["company"].get("taxonomy", "us-gaap")

    all_facts = company_facts.get("facts", {})

    sections = [
        "income_statement",
        "balance_sheet",
        "cash_flow",
    ]

    for section in sections:

        metrics = config.get(section, {})

        for metric_key, metric_config in metrics.items():

            # Derived and undisclosed metrics do not have source tags.
            if metric_config.get("status") != "reported":
                continue

            label = metric_config.get("label", metric_key)

            taxonomy = metric_config.get(
                "taxonomy",
                default_taxonomy
            )

            configured_tags = metric_config.get("tags", [])

            taxonomy_facts = all_facts.get(taxonomy, {})

            for tag in configured_tags:

                tag_data = taxonomy_facts.get(tag)

                if tag_data is None:
                    print(
                        f"WARNING: Tag not found: "
                        f"{taxonomy}:{tag}"
                    )
                    continue

                units_data = tag_data.get("units", {})

                for unit, observations in units_data.items():

                    for observation in observations:

                        results.append({

                            "ticker": ticker,

                            "section": section,

                            "metric": metric_key,

                            "metric_label": label,

                            "status": "reported",

                            "taxonomy": taxonomy,

                            "xbrl_tag": tag,

                            "unit": unit,

                            "value": observation.get("val"),

                            "period_start": observation.get(
                                "start", ""
                            ),

                            "period_end": observation.get(
                                "end", ""
                            ),

                            "fiscal_year": observation.get(
                                "fy", ""
                            ),

                            "fiscal_period": observation.get(
                                "fp", ""
                            ),

                            "form": observation.get(
                                "form", ""
                            ),

                            "filed_date": observation.get(
                                "filed", ""
                            ),

                            "accession_number": observation.get(
                                "accn", ""
                            ),

                            "frame": observation.get(
                                "frame", ""
                            ),

                        })

    return results


# --------------------------------------------------
# SAVE EXTRACTED DATA
# --------------------------------------------------

def save_financial_data(results):

    OUTPUT_PATH.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    fieldnames = [
        "ticker",
        "section",
        "metric",
        "metric_label",
        "status",
        "taxonomy",
        "xbrl_tag",
        "unit",
        "value",
        "period_start",
        "period_end",
        "fiscal_year",
        "fiscal_period",
        "form",
        "filed_date",
        "accession_number",
        "frame",
    ]

    with open(
        OUTPUT_PATH,
        "w",
        newline="",
        encoding="utf-8"
    ) as file:

        writer = csv.DictWriter(
            file,
            fieldnames=fieldnames
        )

        writer.writeheader()
        writer.writerows(results)

    print(f"\nFinancial data saved to:\n{OUTPUT_PATH}")


# --------------------------------------------------
# SUMMARY
# --------------------------------------------------

def print_summary(results):

    print("\n" + "=" * 65)
    print("FINANCIAL DATA EXTRACTION SUMMARY")
    print("=" * 65)

    print(f"Total observations extracted: {len(results)}")

    sections = [
        "income_statement",
        "balance_sheet",
        "cash_flow",
    ]

    for section in sections:

        section_results = [
            row for row in results
            if row["section"] == section
        ]

        unique_metrics = len({
            row["metric"] for row in section_results
        })

        print(f"\n{section.upper()}")
        print(f"Metrics extracted: {unique_metrics}")
        print(f"Observations: {len(section_results)}")

    print("\n" + "=" * 65)


# --------------------------------------------------
# MAIN
# --------------------------------------------------

def main():

    print("Loading financial tag configuration...")
    config = load_config()

    print("Loading Nike Company Facts...")
    company_facts = load_company_facts()

    print("Extracting reported financial observations...")

    results = extract_financial_observations(
        config,
        company_facts
    )

    if not results:
        print("No financial observations extracted.")
        return

    print_summary(results)

    save_financial_data(results)


if __name__ == "__main__":
    main()
