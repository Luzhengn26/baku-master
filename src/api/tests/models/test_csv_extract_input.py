# Third Party Dependencies
import pytest
from pydantic import ValidationError

# Baku Dependencies
from api.models import CsvExtractUserInput


@pytest.mark.parametrize(
    "s3_file_url, table_name, delimiter, related_jira_ticket, pipeline_owner_email",
    [
        # Valid cases
        (
            "s3://my-bucket/my-file.txt",
            "valid_table",
            ",",
            "JIRA-123",
            "owner@n26.com",
        ),
        # Edge cases
        (
            "s3://my-bucket/my-file.txt",
            "t",
            "\t",
            "A-1",
            "user@n26.com",
        ),  # Valid with tab delimiter and short table name
        (
            "s3://bucket.with.multiple.dots/valid_path/file.csv",
            "valid_table",
            "|",
            "DEF-789",
            "admin@n26.com",
        ),  # Valid with different delimiter
    ],
)
def test_csv_extract_input_happy_paths(
    s3_file_url,
    table_name,
    delimiter,
    related_jira_ticket,
    pipeline_owner_email,
):

    csv_extract_input = CsvExtractUserInput(
        s3_file_url=s3_file_url,
        table_name=table_name,
        delimiter=delimiter,
        related_jira_ticket=related_jira_ticket,
        pipeline_owner_email=pipeline_owner_email,
    )

    assert csv_extract_input.s3_file_url == s3_file_url
    assert csv_extract_input.table_name == table_name
    assert csv_extract_input.delimiter == delimiter
    assert csv_extract_input.related_jira_ticket == related_jira_ticket
    assert csv_extract_input.pipeline_owner_email == pipeline_owner_email


@pytest.mark.parametrize(
    "s3_file_url, table_name, delimiter, related_jira_ticket, pipeline_owner_email",
    [
        # Invalid s3_file_url cases (pattern violation)
        (
            "https://my-bucket.s3.amazonaws.com/my-file.txt",
            "valid_table",
            ",",
            "JIRA-123",
            "owner@n26.com",
        ),  # Wrong URI scheme
        (
            "s3:/my-bucket/my-file.txt",
            "valid_table",
            ",",
            "JIRA-123",
            "owner@n26.com",
        ),  # Missing second slash
        (
            "s3://",
            "valid_table",
            ",",
            "JIRA-123",
            "owner@n26.com",
        ),  # Incomplete s3 URI
        # Invalid table_name cases (min_length violation)
        (
            "s3://my-bucket/my-file.txt",
            "",
            ",",
            "JIRA-123",
            "owner@n26.com",
        ),  # Empty table name
        # Invalid related_jira_ticket cases (regex violation)
        (
            "s3://my-bucket/my-file.txt",
            "valid_table",
            ",",
            "ticket-123",
            "owner@n26.com",
        ),  # Lowercase and wrong format
        (
            "s3://my-bucket/my-file.txt",
            "valid_table",
            ",",
            "123-ABC",
            "owner@n26.com",
        ),  # Numbers before the dash
        # Invalid pipeline_owner_email cases (wrong domain)
        (
            "s3://my-bucket/my-file.txt",
            "valid_table",
            ",",
            "JIRA-123",
            "owner@NotN26.com",
        ),  # Wrong email domain
    ],
)
def test_csv_extract_input_unhappy_path(s3_file_url, table_name, delimiter, related_jira_ticket, pipeline_owner_email):

    with pytest.raises(ValidationError):
        CsvExtractUserInput(
            s3_file_url=s3_file_url,
            table_name=table_name,
            delimiter=delimiter,
            related_jira_ticket=related_jira_ticket,
            pipeline_owner_email=pipeline_owner_email,
        )
