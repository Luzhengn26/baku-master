# Third Party Dependencies
import pytest


@pytest.mark.parametrize(
    "test_set",
    [
        {
            "users": [[["userA"]]],
            "expected_result": ["userA"],
        },
        {
            "users": [[["userA", "userB"]]],
            "expected_result": ["userA", "userB"],
        },
        {
            "users": [[["userA", "userB", "userC"]]],
            "expected_result": ["userA", "userB", "userC"],
        },
    ],
)
def test_get_users_not_in_groups(mocker, test_set, manage_user_groups_job, redshift_dwh):
    # Mock job's Redshift handler
    manage_user_groups_job.handler = redshift_dwh
    # Patch handler's execute method so we could observe whether it was executed
    mocker.patch.object(
        manage_user_groups_job.handler,
        "execute",
        return_value=test_set["users"],
    )

    result = manage_user_groups_job._get_users_not_in_group(redshift_dwh)

    # Verify executed queries vs. expected
    assert list(result)[0] == test_set["expected_result"]
