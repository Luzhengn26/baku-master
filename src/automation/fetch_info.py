# Python Standard Library
import base64
import json
import os
import sys

# Third Party Dependencies
import gspread
from oauth2client.service_account import ServiceAccountCredentials

sys.path.append("..")


def get_google_sheet_creds():
    creds = {
        "keyfile_dict": os.environ.get("GOOGLE_SHEETS_KEYFILE_DICT"),
    }
    if not all(creds.values()):
        print("[ERROR] Could not fetch credentials from ENVs.")
    return creds


def get_google_sheet_headers(creds, sheet_url, tab_name):
    try:
        creds = json.loads(base64.b64decode(creds["keyfile_dict"]))
        client = gspread.authorize(
            ServiceAccountCredentials.from_json_keyfile_dict(
                creds, scopes=["https://spreadsheets.google.com/feeds", "https://www.googleapis.com/auth/drive"]
            )
        )
    except Exception as err:
        print(f"[ERROR] Could not decode credentials: {err}")
        return False

    try:
        sheet_object = client.open_by_url(sheet_url)
    except Exception as err:
        print(f"[ERROR] facing permission issue with the google sheet: {err}")
        return False

    try:
        tab_object = sheet_object.worksheet(tab_name)
        sheet_id = sheet_object.id
        return tab_object.get_all_records()[0:3], sheet_id
    except Exception as err:
        print(f"[ERROR] tab name: {tab_name} does not exist: {err}")
        return False


def get_aws_credentials():
    credentials = {
        "aws_access_key_id": os.environ.get("AWS_ACCESS_KEY_ID"),
        "aws_secret_access_key": os.environ.get("AWS_SECRET_ACCESS_KEY"),
        "region_name": os.environ.get("AWS_REGION", default="eu-central-1"),
        "aws_session_token": os.environ.get("AWS_SESSION_TOKEN"),
    }

    env = os.environ.get("N26_ENV", default="local")

    if "local" in env:
        credentials["endpoint_url"] = "http://localstack:4566"
    elif "live" in env:
        credentials["endpoint_url"] = "https://s3.eu-central-1.amazonaws.com"

    if not credentials["aws_access_key_id"] and not credentials["aws_secret_access_key"]:
        print("[ERROR] Could not fetch credentials from ENVs.")
    return credentials
