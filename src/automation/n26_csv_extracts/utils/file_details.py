# Python Standard Library
import csv
from pathlib import Path
from urllib.parse import urlparse

# Third Party Dependencies
import boto3
from smart_open import open as smart_open

# Baku Dependencies
from automation.fetch_info import get_aws_credentials


def _clean_delimiter(delimiter):
    # string quotes
    delimiter = delimiter.strip('"')

    # clean tab delimiter
    if delimiter == "\\t":
        delimiter = "\t"

    return delimiter


def get_file_headers(s3_file_path, delimiter):
    # get credentials
    credentials = get_aws_credentials()
    hmac_credentials = {
        k: credentials[k]
        for k in ["aws_access_key_id", "aws_secret_access_key", "aws_session_token", "region_name"]
        if k in credentials
    }

    # create session
    session = boto3.Session(**hmac_credentials)
    client = session.client("s3", endpoint_url=credentials["endpoint_url"])
    transport_params = {"client": client}

    # clean delimiter from input
    delimiter = _clean_delimiter(delimiter)

    # open the file to read the headers
    with smart_open(uri=s3_file_path, mode="rb", encoding="utf-8", transport_params=transport_params) as f:
        try:
            reader = csv.DictReader(f, delimiter=delimiter)
            header = next(reader)
            header_cols = list(header.keys())
            return header_cols
        except TypeError as exc:
            raise Exception(f"{delimiter} isn't expected") from exc


def get_upload_type(s3_file_path):
    # get upload type @data_uploads/@data_services
    extension = Path(s3_file_path).suffix
    s3_file_path = urlparse(s3_file_path, allow_fragments=False)
    prefix = s3_file_path.path.lstrip("/")
    url_parts = prefix.split("/")
    upload_type = url_parts[0].replace("@", "") + "_s3"
    url_regex = '".*/' + "/".join(url_parts[1:-1]) + f'/.*{extension}$"'
    return upload_type, url_regex, extension
