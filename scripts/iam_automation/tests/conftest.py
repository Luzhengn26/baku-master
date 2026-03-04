# Python Standard Library
import textwrap

# Third Party Dependencies
import pytest

# Baku Dependencies
from scripts.iam_automation.models import RoleAssignment, TicketInfo, UserProvisionRequest


@pytest.fixture
def sample_ticket_raw():
    return {
        "key": "DWH-6354",
        "fields": {
            "summary": "[Grant] [redshift_data_warehouse_(dwh)] (n26_users): jane.doe@example.com",
            "status": {"name": "Open"},
        },
    }


@pytest.fixture
def sample_ticket_raw_credit():
    return {
        "key": "DWH-6355",
        "fields": {
            "summary": "[Grant] [redshift_data_warehouse_(dwh)] (credit_risk): jane.doe@example.com",
            "status": {"name": "Open"},
        },
    }


@pytest.fixture
def sample_ticket_info():
    return TicketInfo(
        ticket_key="DWH-6354",
        email="jane.doe@example.com",
        role="n26_users",
        application="redshift_data_warehouse_(dwh)",
    )


@pytest.fixture
def sample_ticket_info_credit():
    return TicketInfo(
        ticket_key="DWH-6355",
        email="jane.doe@example.com",
        role="credit_risk",
        application="redshift_data_warehouse_(dwh)",
    )


@pytest.fixture
def sample_user_request():
    return UserProvisionRequest(
        email="jane.doe@example.com",
        redshift_username="jane_doe_reader",
        roles=[
            RoleAssignment(role="n26_users", ticket_key="DWH-6354"),
            RoleAssignment(role="credit_risk", ticket_key="DWH-6355"),
        ],
    )


@pytest.fixture
def minimal_yaml_content():
    return textwrap.dedent(
        """\
        name: Manage_Redshift_User_Groups
        jobs:
          manage-redshift-user-groups:
            params:
              groups-users:
                admin_redshift:
                  - admin_user
                n26_users:
                  - existing_user_reader
                  - rdsdb
                credit_risk:
                  - pat_kim_reader
                  - sam_lee_reader
                finance_data_analyst: []
    """
    )


@pytest.fixture
def tmp_yaml_file(tmp_path, minimal_yaml_content):
    yaml_file = tmp_path / "user-groups.yaml"
    yaml_file.write_text(minimal_yaml_content)
    return yaml_file
