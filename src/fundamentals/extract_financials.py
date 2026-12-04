
import json
from pathlib import Path

import pandas as pd


# --------------------------------------------------
# PROJECT CONFIGURATION
# --------------------------------------------------

PROJECT_ROOT = Path(__file__).resolve().parents[2]

RAW_DATA_PATH = PROJECT_ROOT / "data" / "raw"
PROCESSED_DATA_PATH = PROJECT_ROOT / "data" / "processed"

COMPANY_FACTS_FILE = RAW_DATA_PATH / "nike_companyfacts.json"


# --------------------------------------------------
# XBRL TAG MAPPING
# --------------------------------------------------

FINANCIAL_TAGS = {
    "revenue": {
        "taxonomy": "us-gaap",
        "tag": "RevenueFromContractWithCustomerExcludingAssessedTax",
    },
}


# --------------------------------------------------
# LOAD COMPANY FACTS
# --------------------------------------------------

def load_company_facts(file_path: Path) -> dict:
    """
    Load raw SEC Company Facts JSON.
    """

    with file_path.open("r", encoding="utf-8") as file:
        return json.load(file)


# --------------------------------------------------
# EXTRACT A FINANCIAL METRIC
# --------------------------------------------------

def extract_metric(
    company_facts: dict,
    metric_name: str,
    taxonomy: str,
    tag: str,
) -> pd.DataFrame:
    """
    Extract observations for one XBRL financial metric.

    Preserves the original reporting and filing metadata.
    """

    try:
        metric_data = company_facts["facts"][taxonomy][tag]
    except KeyError as error:
        raise KeyError(
            f"Could not find XBRL tag '{tag}' "
            f"in taxonomy '{taxonomy}'."
        ) from error

    records = []

    for unit, observations in metric_data["units"].items():

        for observation in observations:

            record = {
                "company": company_facts["entityName"],
                "metric": metric_name,
                "taxonomy": taxonomy,
                "xbrl_tag": tag,
                "unit": unit,
                "value": observation.get("val"),
                "period_start": observation.get("start"),
                "period_end": observation.get("end"),
                "fiscal_year": observation.get("fy"),
                "fiscal_period": observation.get("fp"),
                "form": observation.get("form"),
                "filed_date": observation.get("filed"),
                "accession_number": observation.get("accn"),
                "frame": observation.get("frame"),
            }

            records.append(record)

    return pd.DataFrame(records)


# --------------------------------------------------
# MAIN EXECUTION
# --------------------------------------------------

def main():

    print("Loading Nike Company Facts...")

    company_facts = load_company_facts(COMPANY_FACTS_FILE)

    print("Company:", company_facts["entityName"])

    all_metrics = []

    for metric_name, mapping in FINANCIAL_TAGS.items():

        print(f"Extracting: {metric_name}")

        metric_df = extract_metric(
            company_facts=company_facts,
            metric_name=metric_name,
            taxonomy=mapping["taxonomy"],
            tag=mapping["tag"],
        )

        all_metrics.append(metric_df)

    financial_data = pd.concat(
        all_metrics,
        ignore_index=True,
    )

    PROCESSED_DATA_PATH.mkdir(
        parents=True,
        exist_ok=True,
    )

    output_file = PROCESSED_DATA_PATH / "nike_financial_facts.csv"

    financial_data.to_csv(
        output_file,
        index=False,
    )
    print("\nDATASET PREVIEW:")
    print(financial_data.head(10).to_string(index=False))

    print("\nOBSERVATIONS BY FORM:")
    print(financial_data["form"].value_counts())

    print("\nOBSERVATIONS BY FISCAL PERIOD:")
    print(financial_data["fiscal_period"].value_counts())

    print("\nDATE RANGE:")
    print("Earliest:", financial_data["period_end"].min())
    print("Latest:", financial_data["period_end"].max())
    print("\nExtraction completed.")
    print("Total observations:", len(financial_data))
    print("Saved to:", output_file)


if __name__ == "__main__":
    main()
