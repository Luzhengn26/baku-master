# Third Party Dependencies
import pytest
from pydantic import ValidationError

# Baku Dependencies
from api.models import GoogleSheetsUserInput


@pytest.mark.parametrize(
    "sheet_url, tab_name, related_jira_ticket, pipeline_owner_email",
    [
        # Valid cases
        (
            "https://docs.google.com/spreadsheets/d/abcDEFGHIJKLMNOPQRSTuvwXYZ0123456789-",
            "Sheet1",
            "JIRA-123",
            "owner@n26.com",
        ),
        (
            "https://docs.google.com/spreadsheets/d/ABCDEFGHIJKLMNOPQRSTUVWX0123456789abcd",
            "TabName",
            "ABC-456",
            "user@n26.com",
        ),
        # Edge cases
        (
            "https://docs.google.com/spreadsheets/d/ABCDEFGHIJKLMNO0123456789abcdefghijk",
            "S",
            "A-1",
            "valid@n26.com",
        ),  # Minimum valid lengths
        (
            "https://docs.google.com/spreadsheets/d/ABCabcDEFdefGHIghiJKLklmNOP123456789-/edit?pli=1#gid=0",
            "ValidTab",
            "DEF-789",
            "admin@n26.com",
        ),  # Valid longer input
    ],
)
def test_google_sheets_input_happy_paths(sheet_url, tab_name, related_jira_ticket, pipeline_owner_email):
    google_sheets_input = GoogleSheetsUserInput(
        sheet_url=sheet_url,
        tab_name=tab_name,
        related_jira_ticket=related_jira_ticket,
        pipeline_owner_email=pipeline_owner_email,
    )
    assert google_sheets_input.sheet_url == sheet_url
    assert google_sheets_input.tab_name == tab_name
    assert google_sheets_input.related_jira_ticket == related_jira_ticket
    assert google_sheets_input.pipeline_owner_email == pipeline_owner_email


@pytest.mark.parametrize(
    "sheet_url, tab_name, related_jira_ticket, pipeline_owner_email",
    [
        # Invalid sheet_url cases (pattern violation)
        (
            "https://docs.google.com/spreadsheets/d/short",
            "Sheet1",
            "JIRA-123",
            "owner@n26.com",
        ),  # Too short sheet_url
        (
            f"https://docs.google.com/spreadsheets/d/{'A' * 51}",
            "Sheet1",
            "JIRA-123",
            "owner@n26.com",
        ),  # Too long sheet_url
        (
            "@#https://docs.google.com/spreadsheets/d/invalid_url_with_special!/edit?pli=1#gid=0",
            "Sheet1",
            "JIRA-123",
            "owner@n26.com",
        ),  # Invalid characters in sheet_url
        # Invalid tab_name cases (min_length violation)
        (
            "https://docs.google.com/spreadsheets/d/ABCabcDEFdefGHIghiJKLklmNOP123456789-/edit?pli=1#gid=0",
            "",
            "JIRA-123",
            "owner@n26.com",
        ),
        (
            "https://docs.doondle.com/spreadsheets/d/12345678/edit?pli=1#gid=0",
            "",
            "JIRA-123",
            "owner@n26.com",
        ),  # Empty tab name
        # Invalid related_jira_ticket cases (regex violation)
        (
            "https://docs.google.com/spreadsheets/d/ABCabcDEFdefGHIghiJKLklmNOP123456789-/edit?pli=1#gid=0",
            "Sheet1",
            "ticket-123",
            "owner@n26.com",
        ),  # Lowercase and wrong format
        (
            "https://docs.google.com/spreadsheets/d/ABCabcDEFdefGHIghiJKLklmNOP123456789-/edit?pli=1#gid=0",
            "Sheet1",
            "123-ABC",
            "owner@n26.com",
        ),  # Numbers before the dash
        # Invalid pipeline_owner_email cases (wrong domain)
        (
            "https://docs.google.com/spreadsheets/d/ABCabcDEFdefGHIghiJKLklmNOP123456789-/edit?pli=1#gid=0",
            "Sheet1",
            "JIRA-123",
            "owner@NotN26.com",
        ),  # Wrong email domain
    ],
)
def test_google_sheets_input_unhappy_path(sheet_url, tab_name, related_jira_ticket, pipeline_owner_email):
    with pytest.raises(ValidationError):
        GoogleSheetsUserInput(
            sheet_url=sheet_url,
            tab_name=tab_name,
            related_jira_ticket=related_jira_ticket,
            pipeline_owner_email=pipeline_owner_email,
        )
