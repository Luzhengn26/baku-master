# Third Party Dependencies
import pytest
from pydantic import ValidationError

# Baku Dependencies
from api.models import SalesforceUserInput


# Positive Scenarios: Happy Days
@pytest.mark.parametrize(
    "source_table, related_jira_ticket, pipeline_owner_email",
    [
        # Valid cases
        ("account", "JIRA-123", "owner@n26.com"),
        ("opportunity", "ABC-456", "user@n26.com"),
        # Edge cases
        ("table", "A-1", "valid@n26.com"),  # Minimum valid input
        ("customtable", "DEF-789", "admin@n26.com"),  # Valid longer input
    ],
)
def test_salesforce_input_happy_paths(source_table, related_jira_ticket, pipeline_owner_email):
    salesforce_input = SalesforceUserInput(
        source_table=source_table,
        related_jira_ticket=related_jira_ticket,
        pipeline_owner_email=pipeline_owner_email,
    )
    assert salesforce_input.source_table == source_table
    assert salesforce_input.related_jira_ticket == related_jira_ticket
    assert salesforce_input.pipeline_owner_email == pipeline_owner_email


# Negative Scenarios: Sad Days
@pytest.mark.parametrize(
    "source_table, related_jira_ticket, pipeline_owner_email",
    [
        # Invalid source_table cases (pattern violation)
        ("123Table", "JIRA-123", "owner@n26.com"),  # Contains numbers
        ("Table-Name", "JIRA-123", "owner@n26.com"),  # Contains special characters
        ("", "JIRA-123", "owner@n26.com"),  # Empty source_table
        # Invalid related_jira_ticket cases (regex violation)
        ("Account", "jira-123", "owner@n26.com"),  # Lowercase and wrong format
        ("Account", "123-ABC", "owner@n26.com"),  # Numbers before the dash
        # Invalid pipeline_owner_email cases (wrong domain)
        ("Account", "JIRA-123", "owner@NotN26.com"),  # Wrong email domain
    ],
)
def test_salesforce_input_unhappy_path(source_table, related_jira_ticket, pipeline_owner_email):
    with pytest.raises(ValidationError):
        SalesforceUserInput(
            source_table=source_table,
            related_jira_ticket=related_jira_ticket,
            pipeline_owner_email=pipeline_owner_email,
        )
