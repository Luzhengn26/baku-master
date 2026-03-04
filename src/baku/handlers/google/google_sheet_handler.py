"""
Handler that fetches data from Google Sheets with python gspread api.

The API works asynchronously and requires a basic HTTP authentication, to fetch the data.

@see: https://docs.gspread.org/en/latest/api.html
"""

# Python Standard Library
import base64
import json
import logging

# Third Party Dependencies
import gspread
from oauth2client.service_account import ServiceAccountCredentials

# Baku Dependencies
from baku import exceptions


class GoogleSheetsHandler:
    """Handle Google Sheets related issues."""

    driver = "GoogleSheets"

    def __init__(self, keyfile_dict: bytes):
        """
        Initialize GoogleSheetsHandler class.

        Args:
        ----
        - keyfile_dict (bytes): gspread credentials as a bytes object
        Kwargs:

        """
        # initialize
        self.logger = logging.getLogger(__name__)
        self.keyfile_dict = keyfile_dict
        # init lazy loading of creds and client
        self._creds = None
        self._client = None

    @property
    def creds(self):
        """Get credentials from encrypted secret."""
        if self._creds is None:
            self._creds = json.loads(base64.b64decode(self.keyfile_dict))
        return self._creds

    @property
    def client(self):
        """Create google sheet client."""
        if self._client is None:
            self._client = gspread.authorize(
                ServiceAccountCredentials.from_json_keyfile_dict(
                    self.creds,
                    scopes=["https://spreadsheets.google.com/feeds", "https://www.googleapis.com/auth/drive"],
                )
            )
        return self._client

    def get_permission_type(self, sheet_id):
        """
        Get sheet permission type.

        Args:
            sheet_id (str): sheet id of the google sheet

        Returns:
            permission_type (str): permission type: reader/writer/owner
        """
        account = self.creds["client_email"]
        permissions = self.get_sheet_permissions(sheet_id)
        for permission in permissions:
            if permission.get("emailAddress") == account:
                return permission["role"]
        return "reader"

    def get_sheet_permissions(self, sheet_id):
        """List permissions for a particular google sheet."""
        try:
            return self.client.list_permissions(sheet_id)
        except gspread.exceptions.APIError as exc:
            raise exceptions.ResourceQueryError(f"Baku doesn't have permission to this Sheet: {sheet_id}") from exc

    def get_sheet_metadata(self, sheet_id):
        """Get sheet metadata."""
        sheet_object = self.client.open_by_key(sheet_id)
        return {
            "sheet_id": sheet_object.id,
            "sheet_title": sheet_object.title,
            "sheet_url": sheet_object.url,
        }

    def get_tab_metadata(self, sheet_id, tab_name):
        """Get tab metadata."""
        try:
            sheet_object = self.client.open_by_key(sheet_id)
            tab_object = sheet_object.worksheet(tab_name)
            return {
                "tab_id": tab_object.id,
                "tab_title": tab_object.title,
                "row_count": tab_object.row_count,
                "col_count": tab_object.col_count,
                "frozen_row_count": tab_object.frozen_row_count,
                "frozen_col_count": tab_object.frozen_col_count,
            }
        except gspread.exceptions.APIError as exc:
            err_msg = exc.response.json()["error"]["message"]
            raise exceptions.BakuError(f"Couldn't fetch sheet tab metadata: {err_msg}") from exc

    def get_sheet_tab_names(self, sheet_id):
        """Get back tab names."""
        try:
            sheet_object = self.client.open_by_key(sheet_id)
            return [tab.title for tab in sheet_object.worksheets()]
        except gspread.exceptions.APIError as exc:
            err_msg = exc.response.json()["error"]["message"]
            raise exceptions.BakuError(f"Couldn't fetch tab names: {err_msg}") from exc

    def add_tab_to_sheet(self, sheet_id, tab_name):
        """Add a tab in sheet."""
        try:
            sheet_object = self.client.open_by_key(sheet_id)
            sheet_object.add_worksheet(title=tab_name, rows="100", cols="100")
        except gspread.exceptions.APIError as exc:
            err_msg = exc.response.json()["error"]["message"]
            raise exceptions.BakuError(f"Couldn't add a new tab: {err_msg}") from exc

    def update_cell_in_tab(self, sheet_id, tab_name, a1_cell_id, content):
        """Update tab cell in sheet."""
        try:
            sheet_object = self.client.open_by_key(sheet_id)
            tab_object = sheet_object.worksheet(tab_name)
            tab_object.update(a1_cell_id, content)
        except gspread.exceptions.APIError as exc:
            err_msg = exc.response.json()["error"]["message"]
            raise exceptions.BakuError(f"Couldn't update the cell in the tab: {err_msg}") from exc

    def update_tab_by_batch(self, sheet_id, requests):
        """Update sheet in batches."""
        try:
            sheet_object = self.client.open_by_key(sheet_id)
            sheet_object.batch_update(requests)
        except gspread.exceptions.APIError as exc:
            err_msg = exc.response.json()["error"]["message"]
            raise exceptions.BakuError(f"Couldn't format the tab by batches: {err_msg}") from exc

    def format_cell_in_tab(self, sheet_id, tab_name, a1_cell_id, request):
        """Update sheet in batches."""
        try:
            sheet_object = self.client.open_by_key(sheet_id)
            tab_object = sheet_object.worksheet(tab_name)
            tab_object.format(a1_cell_id, request)
        except gspread.exceptions.APIError as exc:
            err_msg = exc.response.json()["error"]["message"]
            raise exceptions.BakuError(f"Couldn't format the cell in the tab: {err_msg}") from exc

    def get_tab_records(self, sheet_id, tab_name):
        """Update sheet in batches."""
        try:
            sheet_object = self.client.open_by_key(sheet_id)
            tab_object = sheet_object.worksheet(tab_name)
            return tab_object.get_all_records()
        except gspread.exceptions.APIError as exc:
            err_msg = exc.response.json()["error"]["message"]
            raise exceptions.BakuError(f"Couldn't get tab records: {err_msg}") from exc
