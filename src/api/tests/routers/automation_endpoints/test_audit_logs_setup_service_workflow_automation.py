# Python Standard Library
from unittest.mock import ANY, patch

# Third Party Dependencies
import pytest
from starlette.testclient import TestClient

# Baku Dependencies
from api.main import app


@pytest.mark.parametrize(
    "related_jira_ticket, source_database, source_schema, source_table, requester_email,"
    "pipeline_owner_email, expected_status_code, expected_partial_response_body",
    [
        ################################################################################################################
        # Everything is ideal
        ################################################################################################################
        (
            "JIR-999",
            "test26",
            "public",
            "test_table",
            "abc@n26.com",
            "foo@n26.com",
            201,
            "Database is not setup! Please make sure the following PRs are deployed before",
        ),
        (
            "JIR-999",
            "test26",
            "public",
            "test_table",
            "abc@n26.com",
            "",
            201,
            "Database is not setup! Please make sure the following PRs are deployed before",
        ),
    ],
)
@patch("automation.handlers.github.GithubRepo.__init__")
@patch("automation.handlers.github.GithubRepo.clone")
@patch("automation.workflows.audit_logs.SetupServiceWorkflow.__init__")
@patch("automation.generators.audit_logs.ConfigGenerator.__init__")
@patch("automation.workflows.audit_logs.SetupServiceWorkflow.needs_to_run")
@patch("automation.workflows.audit_logs.SetupServiceWorkflow.run")
def test_audit_logs_setup_service_workflow_automation(
    patched_setup_service_workflow_run,
    patched_setup_service_workflow_needs_to_run,
    patched_config_generator__init__,
    patched_setup_service_workflow__init__,
    patched_github_repo_clone,
    patched_github_repo__init__,
    related_jira_ticket,
    source_database,
    source_schema,
    source_table,
    requester_email,
    pipeline_owner_email,
    expected_status_code,
    expected_partial_response_body,
):

    patched_github_repo__init__.return_value = None
    patched_github_repo_clone.return_value = None

    patched_setup_service_workflow__init__.return_value = None
    patched_setup_service_workflow_needs_to_run.return_value = True
    patched_setup_service_workflow_run.return_value = expected_partial_response_body

    patched_config_generator__init__.return_value = None

    client = TestClient(app)
    data = {
        "related_jira_ticket": related_jira_ticket,
        "source_database": source_database,
        "source_schema": source_schema,
        "source_table": source_table,
        "pipeline_owner_email": pipeline_owner_email,
    }
    response = client.post(
        "/automation/v2/audit_logs",
        data=data,
        headers={"x-forwarded-email": requester_email},
    )

    assert response.status_code == expected_status_code

    # Here I use ANY as it's hard to refer to THE SAME object as inside the endpoint:
    #   -     'baku_repo': <automation.handlers.github.github_repo.GithubRepo object at 0x4030b77910>,
    #   +     'baku_repo': <automation.handlers.github.github_repo.GithubRepo object at 0x40307e88d0>,
    #                                                                                         ^^^^^^
    patched_setup_service_workflow__init__.assert_called_with(
        related_jira_ticket=related_jira_ticket,
        database_name=source_database,
        baku_repo=ANY,
        pipeline_owner_email=pipeline_owner_email,
        requester_email=requester_email,
        # logger=ANY,
    )
    assert response.json() == expected_partial_response_body
