
import json
from pathlib import Path


# Locate the project directory
PROJECT_ROOT = Path(__file__).resolve().parents[2]

# Load raw SEC Company Facts
file_path = PROJECT_ROOT / "data" / "raw" / "nike_companyfacts.json"

with file_path.open("r", encoding="utf-8") as file:
    company_facts = json.load(file)


# Select the revenue concept
revenue_tag = "RevenueFromContractWithCustomerExcludingAssessedTax"

revenue_data = company_facts["facts"]["us-gaap"][revenue_tag]

print("COMPANY:", company_facts["entityName"])
print("TAG:", revenue_tag)
print("LABEL:", revenue_data["label"])

# Inspect available measurement units
print("\nAVAILABLE UNITS:")

for unit in revenue_data["units"]:
    print(unit)

# Display recent observations
for unit, observations in revenue_data["units"].items():

    print(f"\nOBSERVATIONS ({unit}):")

    observations = sorted(
        observations,
        key=lambda x: x.get("end", ""),
        reverse=True,
    )

    for observation in observations[:15]:
        print(observation)
