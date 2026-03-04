# Python Standard Library
import base64
import json
import re
from contextlib import contextmanager
from typing import Any

# Third Party Dependencies
import gspread
from oauth2client.service_account import ServiceAccountCredentials

DOCS_SCOPES = ["https://spreadsheets.google.com/feeds", "https://www.googleapis.com/auth/drive"]


def is_valid_email(email: str):
    """Checks if the email ends with '@n26.com'"""
    regex = re.compile(".*(?<!@n26.com)$")
    if regex.search(email):
        raise ValueError(f"'{email}' is not a valid email")


def is_valid_access_statistics_time_window(days_of_historical_data: int):

    if not isinstance(days_of_historical_data, int):
        raise ValueError(
            "Please provide an integer number of days of relevant historical data (i.e. 7, 10, 30, 60, etc)"
        )

    if days_of_historical_data > 365:
        raise ValueError("Please define a time window shorter than one year")


def validate_sheet_permissions(sheet_creds: dict[str, Any], sheet_url: str):
    try:
        with _google_sheet_client(sheet_creds) as client:
            client.open_by_url(sheet_url)
    except Exception:
        ValueError(f"facing permission issue while accessing '{sheet_url}'")


def validate_tab_name(sheet_creds: dict[str, Any], sheet_url: str, tab_name: str):
    try:
        with _google_sheet_client(sheet_creds) as client:
            sheet_object = client.open_by_url(sheet_url)
            sheet_object.worksheet(tab_name)
    except Exception:
        ValueError(f"tab: '{tab_name}' doesn't exist")


@contextmanager
def _google_sheet_client(credentials: dict[str, Any]):
    credentials = json.loads(base64.b64decode(credentials["keyfile_dict"]))
    client = gspread.authorize(ServiceAccountCredentials.from_json_keyfile_dict(credentials, scopes=DOCS_SCOPES))
    return client
