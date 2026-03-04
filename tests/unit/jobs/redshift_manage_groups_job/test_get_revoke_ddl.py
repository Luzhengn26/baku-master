# Third Party Dependencies
import pytest


@pytest.mark.parametrize(
    "test_set",
    [
        {
            "users_to_revoke": ["UserA"],
            "chunk": [[[]]],
            "expected_result_query_log": [],
            "dry_run": False,
        },
        {
            "users_to_revoke": ["userA"],
            "chunk": [[["REVOKE ALL ON TableA FROM userA;"]]],
            "expected_result_query_log": ["REVOKE ALL ON TableA FROM userA;"],
            "dry_run": False,
        },
        {
            "users_to_revoke": ["userA"],
            "chunk": [[["REVOKE ALL ON TableA FROM userA;", "REVOKE ALL ON TableB FROM userA;"]]],
            "expected_result_query_log": ["REVOKE ALL ON TableA FROM userA;", "REVOKE ALL ON TableB FROM userA;"],
            "dry_run": False,
        },
        {
            "users_to_revoke": ["userA", "UserB"],
            "chunk": [
                [
                    [
                        "REVOKE ALL ON TableA FROM userA;",
                        "REVOKE ALL ON TableB FROM userA;",
                        "REVOKE ALL ON TableB FROM userB;",
                    ]
                ]
            ],
            "expected_result_query_log": [
                "REVOKE ALL ON TableA FROM userA;",
                "REVOKE ALL ON TableB FROM userA;",
                "REVOKE ALL ON TableB FROM userB;",
            ],
            "dry_run": False,
        },
    ],
)
def test_get_revoke_ddl(mocker, test_set, manage_user_groups_job, redshift_dwh):
    # Mock job's Redshift handler
    manage_user_groups_job.handler = redshift_dwh
    # Patch handler's execute method so we could observe whether it was executed
    mocker.patch.object(
        manage_user_groups_job.handler,
        "execute",
        return_value=test_set["chunk"],
    )

    revoke_sql = manage_user_groups_job._get_revoke_ddl(redshift_dwh, test_set["dry_run"])

    # Verify executed queries vs. expected
    assert list(revoke_sql)[0] == test_set["expected_result_query_log"]

    # Make sure no query gets executed if dry_run is enabled
    if test_set["dry_run"]:
        assert not manage_user_groups_job.handler.execute.called
