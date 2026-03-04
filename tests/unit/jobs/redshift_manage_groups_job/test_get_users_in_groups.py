# Third Party Dependencies
import pytest


@pytest.mark.parametrize(
    "test_set",
    [
        {
            "chunks": [[["admins", "userA"]]],
            "expected_result": {"admins": ["userA"]},
        },
        {
            "chunks": [[["admins", "userA"]], [["readers", "userB"]]],
            "expected_result": {"admins": ["userA"], "readers": ["userB"]},
        },
        {
            "chunks": [[["admins", "userA"], ["admins", "userB"]], [["readers", "userB"]]],
            "expected_result": {"admins": ["userA", "userB"], "readers": ["userB"]},
        },
    ],
)
def test_get_users_in_groups(mocker, test_set, manage_user_groups_job, redshift_dwh):
    # Mock job's Redshift handler
    manage_user_groups_job.handler = redshift_dwh
    # Patch handler's execute method so we could observe whether it was executed
    mocker.patch.object(
        manage_user_groups_job.handler,
        "execute",
        return_value=test_set["chunks"],
    )

    result = manage_user_groups_job._get_users_in_groups(redshift_dwh)

    # Verify executed queries vs. expected
    assert result == test_set["expected_result"]
