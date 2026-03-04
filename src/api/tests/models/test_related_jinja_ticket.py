# Third Party Dependencies
import pytest
from pydantic import ValidationError

# Baku Dependencies
from api.models import RelatedJiraTicket


# Positive Scenarios: Happy Days
@pytest.mark.parametrize(
    "related_jira_ticket",
    [
        # Valid cases
        ("JIRA-123"),
        ("ABC-456"),
        # Edge cases
        ("A-1"),
    ],
)
def test_pipeline_owner_email_happy_paths(related_jira_ticket):
    base_user_input = RelatedJiraTicket(
        related_jira_ticket=related_jira_ticket,
    )
    assert base_user_input.related_jira_ticket == related_jira_ticket


# Negative Scenarios: Sad Days
@pytest.mark.parametrize(
    "related_jira_ticket",
    [
        # Invalid related_jira_ticket cases (regex violation)
        ("jira-123"),
        ("123-ABC"),
    ],
)
def test_base_user_input_unhappy_path(related_jira_ticket):
    with pytest.raises(ValidationError):
        RelatedJiraTicket(
            related_jira_ticket=related_jira_ticket,
        )
