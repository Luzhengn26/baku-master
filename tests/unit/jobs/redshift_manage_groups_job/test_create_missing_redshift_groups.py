# Third Party Dependencies
import pytest


@pytest.mark.parametrize(
    "test_set",
    [
        {
            "current_groups": [["admins"]],
            "desired_groups": set(["admins"]),
            "expected_result_query_log": [],
            "expected_result_groups": [],
            "dry_run": False,
        },
        {
            "current_groups": [[""]],
            "desired_groups": set(["admins"]),
            "expected_result_query_log": ["CREATE GROUP admins;"],
            "expected_result_groups": ["admins"],
            "dry_run": True,
        },
        {
            "current_groups": [["admins"]],
            "desired_groups": set([]),
            "expected_result_query_log": [],
            "expected_result_groups": [],
            "dry_run": False,
        },
    ],
)
def test_create_missing_redshift_groups(mocker, test_set, manage_user_groups_job, redshift_dwh):
    # Patch self._get_groups to mimic current cluster group state
    mocker.patch.object(
        manage_user_groups_job,
        "_get_groups",
        return_value=test_set["current_groups"],
    )

    # Mock job's Redshift handler
    manage_user_groups_job.handler = redshift_dwh
    # Patch handler's execute method so we could observe whether it was executed
    mocker.patch.object(
        manage_user_groups_job.handler,
        "execute",
        return_value=None,
    )

    query_log, created_groups = manage_user_groups_job._create_missing_redshift_groups(
        redshift_dwh, test_set["desired_groups"], test_set["dry_run"]
    )

    # Verify executed queries vs. expected
    assert query_log == test_set["expected_result_query_log"]
    assert created_groups == test_set["expected_result_groups"]

    # Make sure no query gets executed if dry_run is enabled
    if test_set["dry_run"]:
        assert not manage_user_groups_job.handler.execute.called
