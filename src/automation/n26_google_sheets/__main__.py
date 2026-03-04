"""Create main module for google sheets."""

# Python Standard Library
import argparse

# Baku Dependencies
from automation.n26_google_sheets import generate_pipeline

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="")
    parser.add_argument("--sheet_url", required=True, help="shhet id from url")
    parser.add_argument("--tab_name", required=True, help="tab name that is imported")
    parser.add_argument("--owner", required=False, help="the person owns the pipeline")
    parser.add_argument("--region", required=False, choices=["fra"], default="fra", help="")

    # get variables from args
    args = parser.parse_args()
    sheet_url = args.sheet_url
    tab_name = args.tab_name
    region = args.region
    owner = args.owner

    generate_pipeline(sheet_url, tab_name, region, owner)
