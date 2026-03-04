"""Tests for :mod:`scripts.iam_automation.jira_client`."""

from __future__ import annotations

# Python Standard Library
import json

# Third Party Dependencies
import pytest

# Baku Dependencies
from scripts.iam_automation.jira_client import (
    assign_ticket,
    assign_tickets,
    derive_username,
    fetch_tickets,
    group_by_email,
    parse_ticket,
    transition_ticket,
    transition_tickets,
)
from scripts.iam_automation.models import RoleAssignment, TicketInfo, UserProvisionRequest

# ---------------------------------------------------------------------------
# parse_ticket
# ---------------------------------------------------------------------------


class TestParseTicket:
    def test_valid_summary(self, sample_ticket_raw, sample_ticket_info):
        # Given a raw ticket with a well-formed summary
        raw = sample_ticket_raw

        # When we parse it
        result = parse_ticket(raw)

        # Then we get the expected TicketInfo
        assert result == sample_ticket_info

    def test_invalid_summary_raises_value_error(self):
        # Given a raw ticket whose summary does not match the expected pattern
        raw = {
            "key": "DWH-9999",
            "fields": {
                "summary": "Completely unrelated summary",
                "status": {"name": "Open"},
            },
        }

        # When we try to parse it
        # Then a ValueError is raised
        with pytest.raises(ValueError, match="does not match expected pattern"):
            parse_ticket(raw)

    def test_email_whitespace_is_stripped(self):
        # Given a raw ticket with trailing whitespace in the email
        raw = {
            "key": "DWH-7000",
            "fields": {
                "summary": "[Grant] [redshift_data_warehouse_(dwh)] (n26_users):   alex.smith@example.com   ",
                "status": {"name": "Open"},
            },
        }

        # When we parse it
        result = parse_ticket(raw)

        # Then the email has no leading/trailing whitespace
        assert result.email == "alex.smith@example.com"


# ---------------------------------------------------------------------------
# derive_username
# ---------------------------------------------------------------------------


class TestDeriveUsername:
    def test_single_dot(self):
        # Given an email with one dot in the local part
        # When we derive the username
        result = derive_username("jane.doe@example.com")

        # Then dots are replaced with underscores and _reader is appended
        assert result == "jane_doe_reader"

    def test_multiple_dots(self):
        # Given an email with multiple dots
        # When we derive the username
        result = derive_username("first.middle.last@example.com")

        # Then all dots are replaced
        assert result == "first_middle_last_reader"

    def test_no_dots(self):
        # Given an email with no dots in the local part
        # When we derive the username
        result = derive_username("robin@example.com")

        # Then _reader is simply appended
        assert result == "robin_reader"


# ---------------------------------------------------------------------------
# group_by_email
# ---------------------------------------------------------------------------


class TestGroupByEmail:
    def test_multiple_tickets_same_email(self, sample_ticket_info, sample_ticket_info_credit, sample_user_request):
        # Given two tickets for the same email address
        tickets = [sample_ticket_info, sample_ticket_info_credit]

        # When we group by email
        result = group_by_email(tickets)

        # Then we get a single UserProvisionRequest with both roles
        assert len(result) == 1
        assert result[0] == sample_user_request

    def test_different_emails_sorted(self):
        # Given tickets for two different emails (unsorted)
        tickets = [
            TicketInfo(
                ticket_key="DWH-1001",
                email="quinn@example.com",
                role="n26_users",
                application="redshift_data_warehouse_(dwh)",
            ),
            TicketInfo(
                ticket_key="DWH-1002",
                email="robin@example.com",
                role="credit_risk",
                application="redshift_data_warehouse_(dwh)",
            ),
        ]

        # When we group by email
        result = group_by_email(tickets)

        # Then we get separate requests sorted alphabetically by email
        assert len(result) == 2
        assert result[0] == UserProvisionRequest(
            email="quinn@example.com",
            redshift_username="quinn_reader",
            roles=[RoleAssignment(role="n26_users", ticket_key="DWH-1001")],
        )
        assert result[1] == UserProvisionRequest(
            email="robin@example.com",
            redshift_username="robin_reader",
            roles=[RoleAssignment(role="credit_risk", ticket_key="DWH-1002")],
        )

    def test_empty_list(self):
        # Given an empty list of tickets
        # When we group by email
        result = group_by_email([])

        # Then we get an empty list
        assert result == []


# ---------------------------------------------------------------------------
# fetch_tickets (subprocess mocked)
# ---------------------------------------------------------------------------


class TestFetchTickets:
    def test_fetch_without_keys_uses_open_grants_jql(self, mocker, sample_ticket_raw):
        # Given the acli CLI returns a JSON array with one ticket
        mock_run = mocker.patch("subprocess.run")
        mock_run.return_value.stdout = json.dumps([sample_ticket_raw])

        # When we fetch tickets without specifying keys
        result = fetch_tickets()

        # Then acli is called with the open-grants JQL
        args = mock_run.call_args_list[0]
        cmd = args[0][0]
        assert cmd[0] == "acli"
        assert "--jql" in cmd
        jql_index = cmd.index("--jql") + 1
        assert "Grant" in cmd[jql_index]
        assert "redshift_data_warehouse" in cmd[jql_index]
        assert "Open" in cmd[jql_index]
        assert "To Do" in cmd[jql_index]
        assert "currentUser()" in cmd[jql_index]

        # And the result is correctly parsed
        assert len(result) == 1
        assert result[0].ticket_key == "DWH-6354"

    def test_fetch_with_specific_keys(self, mocker, sample_ticket_raw, sample_ticket_raw_credit):
        # Given acli returns different results for each key
        mock_run = mocker.patch("subprocess.run")
        mock_run.return_value.stdout = json.dumps([sample_ticket_raw])

        # First call returns sample_ticket_raw, second returns sample_ticket_raw_credit
        mock_run.side_effect = [
            mocker.Mock(stdout=json.dumps([sample_ticket_raw])),
            mocker.Mock(stdout=json.dumps([sample_ticket_raw_credit])),
        ]

        # When we fetch two specific ticket keys
        result = fetch_tickets(ticket_keys=["DWH-6354", "DWH-6355"])

        # Then acli is called twice, once per key
        assert mock_run.call_count == 2

        first_cmd = mock_run.call_args_list[0][0][0]
        jql_index = first_cmd.index("--jql") + 1
        assert 'key = "DWH-6354"' == first_cmd[jql_index]

        second_cmd = mock_run.call_args_list[1][0][0]
        jql_index = second_cmd.index("--jql") + 1
        assert 'key = "DWH-6355"' == second_cmd[jql_index]

        # And both tickets are returned
        assert len(result) == 2
        assert result[0].ticket_key == "DWH-6354"
        assert result[1].ticket_key == "DWH-6355"

    def test_fetch_with_jql_override(self, mocker, sample_ticket_raw):
        # Given the acli CLI returns a JSON array with one ticket
        mock_run = mocker.patch("subprocess.run")
        mock_run.return_value.stdout = json.dumps([sample_ticket_raw])
        custom_jql = 'project = DWH AND status = "Review"'

        # When we fetch tickets with a JQL override
        result = fetch_tickets(jql_override=custom_jql)

        # Then acli is called with the custom JQL
        cmd = mock_run.call_args_list[0][0][0]
        jql_index = cmd.index("--jql") + 1
        assert cmd[jql_index] == custom_jql

        # And the result is correctly parsed
        assert len(result) == 1

    def test_fetch_with_invalid_json_raises_value_error(self, mocker):
        # Given acli returns non-JSON output
        mock_run = mocker.patch("subprocess.run")
        mock_run.return_value.stdout = "<html>Error</html>"

        # When we try to fetch tickets
        # Then a ValueError is raised with context
        with pytest.raises(ValueError, match="Failed to parse acli output"):
            fetch_tickets()


# ---------------------------------------------------------------------------
# transition_ticket (subprocess mocked)
# ---------------------------------------------------------------------------


class TestTransitionTicket:
    def test_correct_acli_command(self, mocker):
        # Given a mocked subprocess
        mock_run = mocker.patch("subprocess.run")

        # When we transition a ticket to "In Progress"
        transition_ticket("DWH-6354", "In Progress")

        # Then acli is called with the correct arguments
        mock_run.assert_called_once()
        cmd = mock_run.call_args[0][0]
        assert cmd == [
            "acli",
            "jira",
            "workitem",
            "transition",
            "--key",
            "DWH-6354",
            "--status",
            "In Progress",
            "--yes",
        ]

        # And check=True is set
        assert mock_run.call_args[1]["check"] is True


class TestTransitionTickets:
    def test_transitions_all_tickets_in_request(self, mocker, sample_user_request):
        # Given a mocked subprocess
        mock_run = mocker.patch("subprocess.run")

        # When we transition all tickets
        transition_tickets(sample_user_request, "Done")

        # Then acli is called once per ticket
        assert mock_run.call_count == 2
        first_cmd = mock_run.call_args_list[0][0][0]
        assert first_cmd[5] == "DWH-6354"
        assert first_cmd[7] == "Done"
        second_cmd = mock_run.call_args_list[1][0][0]
        assert second_cmd[5] == "DWH-6355"


# ---------------------------------------------------------------------------
# assign_ticket (subprocess mocked)
# ---------------------------------------------------------------------------


class TestAssignTicket:
    def test_correct_acli_command(self, mocker):
        # Given a mocked subprocess
        mock_run = mocker.patch("subprocess.run")

        # When we assign a ticket to the current user
        assign_ticket("DWH-6354")

        # Then acli is called with the correct arguments
        mock_run.assert_called_once()
        cmd = mock_run.call_args[0][0]
        assert cmd == [
            "acli",
            "jira",
            "workitem",
            "assign",
            "--key",
            "DWH-6354",
            "--assignee",
            "@me",
            "--yes",
        ]

        # And check=True is set
        assert mock_run.call_args[1]["check"] is True


class TestAssignTickets:
    def test_assigns_all_tickets_in_request(self, mocker, sample_user_request):
        # Given a mocked subprocess
        mock_run = mocker.patch("subprocess.run")

        # When we assign all tickets
        assign_tickets(sample_user_request)

        # Then acli is called once per ticket
        assert mock_run.call_count == 2
        first_cmd = mock_run.call_args_list[0][0][0]
        assert first_cmd[5] == "DWH-6354"
        assert first_cmd[7] == "@me"
        second_cmd = mock_run.call_args_list[1][0][0]
        assert second_cmd[5] == "DWH-6355"
