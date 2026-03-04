"""Wrapper around the ``acli`` CLI tool for fetching and parsing Jira tickets
related to Redshift DWH access provisioning."""

from __future__ import annotations

# Python Standard Library
import json
import subprocess
from itertools import groupby

# Baku Dependencies
from scripts.iam_automation.config import JQL_OPEN_GRANTS, SUMMARY_PATTERN
from scripts.iam_automation.models import RoleAssignment, TicketInfo, UserProvisionRequest


def _run_cmd(cmd: list[str], **kwargs) -> subprocess.CompletedProcess:
    """Run a subprocess command, re-raising with stderr included on failure."""
    try:
        return subprocess.run(cmd, **kwargs)
    except subprocess.CalledProcessError as exc:
        stderr = (exc.stderr or "").strip()
        raise subprocess.CalledProcessError(
            exc.returncode,
            exc.cmd,
            output=exc.output,
            stderr=f"{exc}\nstderr: {stderr}" if stderr else str(exc),
        ) from exc


def fetch_tickets(
    ticket_keys: list[str] | None = None,
    jql_override: str | None = None,
) -> list[TicketInfo]:
    """Fetch Jira tickets via *acli* and return parsed :class:`TicketInfo` objects.

    When *ticket_keys* is ``None`` the configured open-grants JQL query is used
    (or *jql_override* if provided).  Otherwise each key is fetched individually.
    """
    if ticket_keys is None:
        jql = jql_override if jql_override is not None else JQL_OPEN_GRANTS
        raw_tickets = _run_jql(jql)
    else:
        raw_tickets = []
        for key in ticket_keys:
            raw_tickets.extend(_run_jql(f'key = "{key}"'))

    return [parse_ticket(raw) for raw in raw_tickets]


def parse_ticket(raw: dict) -> TicketInfo:
    """Parse a raw acli JSON object into a :class:`TicketInfo`.

    Raises :class:`ValueError` when the summary does not match the expected
    pattern.
    """
    summary: str = raw["fields"]["summary"]
    match = SUMMARY_PATTERN.search(summary)
    if not match:
        raise ValueError(f"Summary does not match expected pattern: {summary}")

    application = match.group(1)
    role = match.group(2)
    email = match.group(3).strip()

    return TicketInfo(
        ticket_key=raw["key"],
        email=email,
        role=role,
        application=application,
    )


def derive_username(email: str) -> str:
    """Derive a Redshift username from an e-mail address.

    Takes the local part (before ``@``), replaces dots with underscores, and
    appends ``_reader``.
    """
    local_part = email.split("@")[0]
    return local_part.replace(".", "_") + "_reader"


def group_by_email(tickets: list[TicketInfo]) -> list[UserProvisionRequest]:
    """Group tickets by e-mail and return a sorted list of provision requests."""
    sorted_tickets = sorted(tickets, key=lambda t: t.email)
    results: list[UserProvisionRequest] = []
    for email, group in groupby(sorted_tickets, key=lambda t: t.email):
        roles = [RoleAssignment(role=t.role, ticket_key=t.ticket_key) for t in group]
        results.append(
            UserProvisionRequest(
                email=email,
                redshift_username=derive_username(email),
                roles=roles,
            )
        )
    return results


def transition_ticket(ticket_key: str, status: str) -> None:
    """Transition a Jira ticket to the given *status* via *acli*."""
    _run_cmd(
        [
            "acli",
            "jira",
            "workitem",
            "transition",
            "--key",
            ticket_key,
            "--status",
            status,
            "--yes",
        ],
        capture_output=True,
        text=True,
        check=True,
    )


def transition_tickets(request: UserProvisionRequest, status: str) -> None:
    """Transition all tickets in a provision request to the given *status*."""
    for ticket_key in request.ticket_keys:
        transition_ticket(ticket_key, status)


def assign_ticket(ticket_key: str) -> None:
    """Assign a Jira ticket to the current user via *acli*."""
    _run_cmd(
        ["acli", "jira", "workitem", "assign", "--key", ticket_key, "--assignee", "@me", "--yes"],
        capture_output=True,
        text=True,
        check=True,
    )


def assign_tickets(request: UserProvisionRequest) -> None:
    """Assign all tickets in a provision request to the current user."""
    for ticket_key in request.ticket_keys:
        assign_ticket(ticket_key)


# --- private helpers --------------------------------------------------------


def _run_jql(jql: str) -> list[dict]:
    """Execute *acli* with the given JQL and return parsed JSON."""
    result = _run_cmd(
        [
            "acli",
            "jira",
            "workitem",
            "search",
            "--jql",
            jql,
            "--json",
            "--fields",
            "key,summary,status",
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    try:
        return json.loads(result.stdout)
    except json.JSONDecodeError as exc:
        raw_preview = result.stdout[:200] if result.stdout else "(empty)"
        raise ValueError(f"Failed to parse acli output as JSON for JQL: {jql}\nRaw output: {raw_preview}") from exc
