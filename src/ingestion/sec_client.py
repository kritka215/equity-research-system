

from pathlib import Path
import json

import requests


# SEC API configuration
BASE_URL = "https://data.sec.gov"

HEADERS = {
    "User-Agent": "EquityResearchSystem Kritika Bharadia kritikabharadia215@gmail.com",
    "Accept-Encoding": "gzip, deflate",
}


def fetch_company_submissions(cik: str) -> dict:
    """
    Retrieve a company's SEC filing history.
    """
    formatted_cik = str(cik).zfill(10)

    url = f"{BASE_URL}/submissions/CIK{formatted_cik}.json"

    response = requests.get(
        url,
        headers=HEADERS,
        timeout=30,
    )

    response.raise_for_status()

    return response.json()


def fetch_company_facts(cik: str) -> dict:
    """
    Retrieve standardized financial facts reported by a company.
    """
    formatted_cik = str(cik).zfill(10)

    url = f"{BASE_URL}/api/xbrl/companyfacts/CIK{formatted_cik}.json"

    response = requests.get(
        url,
        headers=HEADERS,
        timeout=30,
    )

    response.raise_for_status()

    return response.json()


def save_raw_json(data: dict, filename: str) -> Path:
    """
    Save the original SEC response in the raw data directory.
    """
    project_root = Path(__file__).resolve().parents[2]

    output_dir = project_root / "data" / "raw"
    output_dir.mkdir(parents=True, exist_ok=True)

    output_path = output_dir / filename

    with output_path.open("w", encoding="utf-8") as file:
        json.dump(data, file, indent=2)

    return output_path


if __name__ == "__main__":
    nike_cik = "0000320187"

    print("Connecting to SEC EDGAR...")

    # 1. Retrieve filing history
    submissions = fetch_company_submissions(nike_cik)

    print("Company:", submissions["name"])

    submissions_path = save_raw_json(
        submissions,
        "nike_submissions.json",
    )

    print("Saved filing history to:", submissions_path)

    # 2. Retrieve financial facts
    facts = fetch_company_facts(nike_cik)

    print("Company facts retrieved:", facts["entityName"])

    facts_path = save_raw_json(
        facts,
        "nike_companyfacts.json",
    )

    print("Saved company facts to:", facts_path)
