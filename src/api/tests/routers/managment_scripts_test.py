# Python Standard Library
from unittest.mock import patch

# Third Party Dependencies
import pytest
from fastapi import status
from fastapi.testclient import TestClient

# Baku Dependencies
from api.main import app


@pytest.mark.parametrize(
    "pipeline_name, run_after_in_minutes, status_code",
    [
        (
            "Debugging_Demo",
            None,
            status.HTTP_201_CREATED,
        ),
        (
            "Debugging_Demo",
            10,
            status.HTTP_201_CREATED,
        ),
    ],
)
@patch("api.tasks.get_pipeline_path_by_name")
def test_schedule_pipeline(
    get_pipeline_path_by_name,
    pipeline_name,
    run_after_in_minutes,
    status_code,
):
    get_pipeline_path_by_name.return_value = "pipelines/debugging-demo/debugging-demo.yaml"

    client = TestClient(app)
    response = client.post(
        "/management/schedule_pipeline",
        data={
            "pipeline_name": pipeline_name,
            "run_after_in_minutes": run_after_in_minutes,
        },
        headers={"x-forwarded-email": "current-user@n26.com"},
    )

    get_pipeline_path_by_name.assert_called_once_with(pipeline_name)

    assert response.status_code == status_code

    if not run_after_in_minutes:
        assert response.content.decode("utf-8") == f'"{pipeline_name} is added to the execution queue."'
    else:
        assert response.content.decode("utf-8") == (
            f'"{pipeline_name} is added to the execution queue. '
            f'Pipeline run will take place in {run_after_in_minutes} minutes"'
        )


@pytest.mark.parametrize(
    "pipeline_name, run_after_in_minutes, status_code, requester_email",
    [
        (
            "PG_DWH_Vacuum_Analyze",
            10,
            status.HTTP_403_FORBIDDEN,
            "test_user@n26.com",
        ),
        (
            "PG_DWH_Vacuum_Analyze",
            10,
            status.HTTP_201_CREATED,
            "dataengineering-dwh@n26.com",
        ),
        (
            "Debugging_Demo",
            10,
            status.HTTP_201_CREATED,
            "dataengineering-dwh@n26.com",
        ),
        (
            "Debugging_Demo",
            None,
            status.HTTP_403_FORBIDDEN,
            "excluded@n26.com",
        ),
    ],
)
def test_schedule_pipeline_by_specific_user_type(
    pipeline_name,
    run_after_in_minutes,
    status_code,
    requester_email,
):
    client = TestClient(app)
    response = client.post(
        "/management/schedule_pipeline",
        data={
            "pipeline_name": pipeline_name,
            "run_after_in_minutes": run_after_in_minutes,
        },
        headers={"x-forwarded-email": requester_email},
    )

    assert response.status_code == status_code
