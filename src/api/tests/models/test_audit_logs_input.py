# Third Party Dependencies
import pytest
from pydantic import ValidationError

# Baku Dependencies
from api.models import AuditLogUserInput


@pytest.mark.parametrize(
    "related_jira_ticket, source_database, source_schema, source_table, pipeline_owner_email",
    [
        (
            "JIR-999",
            "test26",
            "public",
            "table1",
            "foo@n26.com",
        ),
        # Edge cases
        (
            "A-1",
            "a",
            "a",
            "a",
            "short@n26.com",
        ),  # Minimum length constraints
        (
            "JIRA-9999",
            "a" * 62,
            "a" * 62,
            "a" * 62,
            "longemail@n26.com",
        ),  # Maximum allowed length
    ],
)
def test_audit_log_input_happy_path(
    related_jira_ticket,
    source_database,
    source_schema,
    source_table,
    pipeline_owner_email,
):

    audit_log_input = AuditLogUserInput(
        related_jira_ticket=related_jira_ticket,
        source_database=source_database,
        source_schema=source_schema,
        source_table=source_table,
        pipeline_owner_email=pipeline_owner_email,
    )

    assert audit_log_input.related_jira_ticket == related_jira_ticket
    assert audit_log_input.source_database == source_database
    assert audit_log_input.source_schema == source_schema
    assert audit_log_input.source_table == source_table
    assert audit_log_input.pipeline_owner_email == pipeline_owner_email


@pytest.mark.parametrize(
    "related_jira_ticket, source_database, source_schema, source_table, pipeline_owner_email",
    [
        # Invalid cases for source fields (pattern violations)
        (
            "TICKET-123",
            "InvalidDb",
            "valid_schema",
            "valid_table",
            "owner@n26.com",
        ),  # Invalid source_database
        ("valid_db", "schema#", "valid_table", "TICKET-123", "owner@n26.com"),  # Invalid source_schema
        (
            "TICKET-123",
            "valid_db",
            "valid_schema",
            "Table-Name",
            "owner@n26.com",
        ),  # Invalid source_table
        # Invalid case for related_jira_ticket (regex mismatch)
        (
            "ticket123",
            "valid_db",
            "valid_schema",
            "valid_table",
            "owner@n26.com",
        ),  # Invalid related_jira_ticket
        # Invalid case for pipeline_owner_email (invalid domain)
        (
            "TICKET-123",
            "valid_db",
            "valid_schema",
            "valid_table",
            "owner@NotN26.com",
        ),  # Invalid email domain
    ],
)
def test_audit_log_input_unhappy_path(
    source_database, source_schema, source_table, related_jira_ticket, pipeline_owner_email
):
    with pytest.raises(ValidationError):
        AuditLogUserInput(
            source_database=source_database,
            source_schema=source_schema,
            source_table=source_table,
            related_jira_ticket=related_jira_ticket,
            pipeline_owner_email=pipeline_owner_email,
        )
