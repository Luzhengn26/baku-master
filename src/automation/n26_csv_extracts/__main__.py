"""Create main module for csv extracts."""

# Python Standard Library
import argparse

# Baku Dependencies
from automation.n26_csv_extracts import generate_pipeline

if __name__ == "__main__":
    # get variables from args
    parser = argparse.ArgumentParser(description="")

    parser.add_argument("--s3_file_url", required=True, help="file url in s3")
    parser.add_argument("--table_name", required=True, help="target table name in DWH")
    parser.add_argument("--delimiter", required=True, help="delimiter of the file that is imported")
    parser.add_argument("--owner", required=False, help="the person owns the pipeline")
    parser.add_argument("--region", required=False, choices=["fra"], default="fra", help="")

    # get variables from args
    args = parser.parse_args()
    s3_file_url = args.s3_file_url
    table_name = args.table_name
    delimiter = args.delimiter
    region = args.region
    owner = args.owner

    generate_pipeline(table_name, s3_file_url, delimiter, region, owner)
