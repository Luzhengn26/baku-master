"""Tests for :mod:`scripts.iam_automation.main`."""

from __future__ import annotations

# Python Standard Library
import argparse
import subprocess

# Baku Dependencies
from scripts.iam_automation.main import build_parser, run
from scripts.iam_automation.models import RoleAssignment, UserProvisionRequest


class TestBuildParser:
    def test_no_args_returns_empty_ticket_keys(self):
        parser = build_parser()
        args = parser.parse_args([])

        assert args.ticket_keys == []
        assert args.dry_run is False
        assert args.skip_1password is False
        assert args.skip_gchat is False
        assert args.skip_redshift is True
        assert args.jql is None

    def test_ticket_keys_captured(self):
        parser = build_parser()
        args = parser.parse_args(["DWH-6354", "DWH-6355"])

        assert args.ticket_keys == ["DWH-6354", "DWH-6355"]

    def test_dry_run_flag(self):
        parser = build_parser()
        args = parser.parse_args(["--dry-run"])

        assert args.dry_run is True

    def test_skip_flags(self):
        parser = build_parser()
        args = parser.parse_args(["--skip-1password", "--skip-gchat"])

        assert args.skip_1password is True
        assert args.skip_gchat is True

    def test_skip_redshift_defaults_to_true(self):
        parser = build_parser()
        args = parser.parse_args([])

        assert args.skip_redshift is True

    def test_no_skip_redshift_enables_redshift(self):
        parser = build_parser()
        args = parser.parse_args(["--no-skip-redshift"])

        assert args.skip_redshift is False

    def test_custom_jql(self):
        parser = build_parser()
        args = parser.parse_args(["--jql", "project = DWH AND status = Open"])

        assert args.jql == "project = DWH AND status = Open"

    def test_repo_dir_default(self):
        parser = build_parser()
        args = parser.parse_args([])

        assert args.repo_dir == "."


class TestRunDryRun:
    def test_dry_run_prints_plan_without_side_effects(self, mocker, capsys, sample_user_request):
        # Given: mock fetch_tickets to return sample data, no real side effects
        mocker.patch(
            "scripts.iam_automation.main.fetch_tickets",
            return_value=[
                mocker.Mock(
                    ticket_key="DWH-6354",
                    email="jane.doe@example.com",
                    role="n26_users",
                    application="redshift_data_warehouse_(dwh)",
                ),
            ],
        )
        mocker.patch(
            "scripts.iam_automation.main.group_by_email",
            return_value=[sample_user_request],
        )
        mock_assign = mocker.patch("scripts.iam_automation.main.assign_tickets")
        mock_transition = mocker.patch("scripts.iam_automation.main.transition_tickets")
        mock_yaml = mocker.patch("scripts.iam_automation.main.add_user_to_groups")
        mock_pr = mocker.patch("scripts.iam_automation.main.create_pr")
        mock_op = mocker.patch("scripts.iam_automation.main.store_and_share")
        mock_gchat = mocker.patch("scripts.iam_automation.main.notify_user")
        mocker.patch("scripts.iam_automation.main._check_prerequisites")
        mocker.patch("scripts.iam_automation.main.load_groups", return_value=({}, {"n26_users": []}))
        mocker.patch("scripts.iam_automation.main.user_exists", return_value=False)

        args = argparse.Namespace(
            ticket_keys=["DWH-6354"],
            dry_run=True,
            skip_1password=False,
            skip_gchat=False,
            skip_redshift=True,
            jql=None,
            repo_dir=".",
        )

        # When
        run(args)

        # Then: no real side effects
        mock_assign.assert_not_called()
        mock_transition.assert_not_called()
        mock_yaml.assert_not_called()
        mock_pr.assert_not_called()
        mock_op.assert_not_called()
        mock_gchat.assert_not_called()

        # And: output includes dry-run markers
        output = capsys.readouterr().out
        assert "[DRY RUN]" in output
        assert "jane_doe_reader" in output

    def test_dry_run_with_redshift_prints_sql_preview(self, mocker, capsys, sample_user_request):
        # Given
        mocker.patch(
            "scripts.iam_automation.main.fetch_tickets",
            return_value=[mocker.Mock()],
        )
        mocker.patch(
            "scripts.iam_automation.main.group_by_email",
            return_value=[sample_user_request],
        )
        mocker.patch("scripts.iam_automation.main._check_prerequisites")
        mocker.patch("scripts.iam_automation.main.load_groups", return_value=({}, {"n26_users": []}))
        mocker.patch("scripts.iam_automation.main.user_exists", return_value=False)

        args = argparse.Namespace(
            ticket_keys=["DWH-6354"],
            dry_run=True,
            skip_1password=False,
            skip_gchat=False,
            skip_redshift=False,
            jql=None,
            repo_dir=".",
        )

        # When
        run(args)

        # Then
        output = capsys.readouterr().out
        assert "CREATE USER" in output
        assert "jane_doe_reader" in output
        assert "ALTER USER" in output
        assert "enable_case_sensitive_super_attribute" in output

    def test_dry_run_existing_user_skips_1password_and_gchat(self, mocker, capsys, sample_user_request):
        # Given: user already exists in a group
        mocker.patch(
            "scripts.iam_automation.main.fetch_tickets",
            return_value=[mocker.Mock()],
        )
        mocker.patch(
            "scripts.iam_automation.main.group_by_email",
            return_value=[sample_user_request],
        )
        mocker.patch("scripts.iam_automation.main._check_prerequisites")
        mocker.patch("scripts.iam_automation.main.load_groups", return_value=({}, {"n26_users": ["jane_doe_reader"]}))
        mocker.patch("scripts.iam_automation.main.user_exists", return_value=True)

        args = argparse.Namespace(
            ticket_keys=["DWH-6354"],
            dry_run=True,
            skip_1password=False,
            skip_gchat=False,
            skip_redshift=True,
            jql=None,
            repo_dir=".",
        )

        # When
        run(args)

        # Then: dry-run output does NOT mention 1Password or Google Chat
        output = capsys.readouterr().out
        assert "[DRY RUN]" in output
        assert "existing user" in output
        assert "1Password" not in output
        assert "Google Chat" not in output

    def test_no_tickets_found_prints_message(self, mocker, capsys):
        # Given: no tickets returned
        mocker.patch("scripts.iam_automation.main.fetch_tickets", return_value=[])
        mocker.patch("scripts.iam_automation.main._check_prerequisites")

        args = argparse.Namespace(
            ticket_keys=None,
            dry_run=False,
            skip_1password=False,
            skip_gchat=False,
            skip_redshift=True,
            jql=None,
            repo_dir=".",
        )

        # When
        run(args)

        # Then
        output = capsys.readouterr().out
        assert "No matching tickets found" in output


class TestRunSkipRedshiftPrintsSQL:
    def test_skip_redshift_prints_sql_for_manual_execution(self, mocker, capsys, sample_user_request):
        # Given: full live flow with skip_redshift=True, 1Password returns credentials
        mocker.patch(
            "scripts.iam_automation.main.fetch_tickets",
            return_value=[mocker.Mock()],
        )
        mocker.patch(
            "scripts.iam_automation.main.group_by_email",
            return_value=[sample_user_request],
        )
        mocker.patch("scripts.iam_automation.main._check_prerequisites")
        mocker.patch("scripts.iam_automation.main._reset_yaml")
        mocker.patch("scripts.iam_automation.main.load_groups", return_value=({}, {"n26_users": []}))
        mocker.patch("scripts.iam_automation.main.user_exists", return_value=False)
        mocker.patch("scripts.iam_automation.main.assign_tickets")
        mocker.patch("scripts.iam_automation.main.transition_tickets")
        mocker.patch("scripts.iam_automation.main.add_user_to_groups", return_value=["n26_users"])
        mocker.patch("scripts.iam_automation.main.create_pr", return_value="https://github.com/n26/baku/pull/99")
        password_md5 = "md5d8578edf8458ce06fbc5bb76a58c5ca4"
        mocker.patch(
            "scripts.iam_automation.main.store_and_share",
            return_value=(password_md5, "https://share.link", "plaintext-pw"),
        )
        mocker.patch("scripts.iam_automation.main.format_notification", return_value="msg")
        mocker.patch("scripts.iam_automation.main.notify_user", return_value=True)

        args = argparse.Namespace(
            ticket_keys=["DWH-6354"],
            dry_run=False,
            skip_1password=False,
            skip_gchat=False,
            skip_redshift=True,
            jql=None,
            repo_dir=".",
        )

        # When
        run(args)

        # Then: SQL is printed with real password hash
        output = capsys.readouterr().out
        assert "Redshift: skipped (run manually):" in output
        assert 'CREATE USER "jane_doe_reader"' in output
        assert password_md5 in output
        assert 'ALTER USER "jane_doe_reader"' in output
        assert "enable_case_sensitive_super_attribute" in output


class TestRunErrorHandling:
    def test_continues_to_next_user_on_failure(self, mocker, capsys):
        # Given: two users, first one fails at PR creation
        user1 = UserProvisionRequest(
            email="fail@example.com",
            redshift_username="fail_reader",
            roles=[RoleAssignment(role="n26_users", ticket_key="DWH-1001")],
        )
        user2 = UserProvisionRequest(
            email="success@example.com",
            redshift_username="success_reader",
            roles=[RoleAssignment(role="n26_users", ticket_key="DWH-1002")],
        )

        mocker.patch("scripts.iam_automation.main.fetch_tickets", return_value=[mocker.Mock()])
        mocker.patch("scripts.iam_automation.main.group_by_email", return_value=[user1, user2])
        mocker.patch("scripts.iam_automation.main._check_prerequisites")
        mocker.patch("scripts.iam_automation.main._reset_yaml")
        mocker.patch("scripts.iam_automation.main.load_groups", return_value=({}, {"n26_users": []}))
        mocker.patch("scripts.iam_automation.main.user_exists", return_value=False)

        mocker.patch("scripts.iam_automation.main.assign_tickets")
        mock_transition = mocker.patch("scripts.iam_automation.main.transition_tickets")
        mocker.patch(
            "scripts.iam_automation.main.add_user_to_groups",
            side_effect=[["n26_users"], ["n26_users"]],
        )
        mocker.patch(
            "scripts.iam_automation.main.create_pr",
            side_effect=[
                subprocess.CalledProcessError(1, "gh"),
                "https://github.com/n26/baku/pull/1",
            ],
        )
        mocker.patch("scripts.iam_automation.main.store_and_share", return_value=("pw", "link"))
        mocker.patch("scripts.iam_automation.main.notify_user", return_value=True)
        mocker.patch("scripts.iam_automation.main.format_notification", return_value="msg")

        args = argparse.Namespace(
            ticket_keys=None,
            dry_run=False,
            skip_1password=True,
            skip_gchat=True,
            skip_redshift=True,
            jql=None,
            repo_dir=".",
        )

        # When
        run(args)

        # Then: output shows user1 failed but user2 succeeded
        output = capsys.readouterr().out
        assert "ERROR" in output
        assert "FAILED: fail@example.com" in output
        assert "success@example.com" in output

        # And: transition was called to revert user1's tickets to Open
        revert_calls = [c for c in mock_transition.call_args_list if c[0][1] == "Open"]
        assert len(revert_calls) == 1
        assert revert_calls[0][0][0] == user1

    def test_jql_override_passed_to_fetch_tickets(self, mocker, capsys):
        # Given: a JQL override
        mock_fetch = mocker.patch("scripts.iam_automation.main.fetch_tickets", return_value=[])
        mocker.patch("scripts.iam_automation.main._check_prerequisites")

        custom_jql = 'project = DWH AND status = "Review"'
        args = argparse.Namespace(
            ticket_keys=None,
            dry_run=False,
            skip_1password=False,
            skip_gchat=False,
            skip_redshift=True,
            jql=custom_jql,
            repo_dir=".",
        )

        # When
        run(args)

        # Then: fetch_tickets is called with the JQL override
        mock_fetch.assert_called_once_with(None, jql_override=custom_jql)


class TestRunExistingVsNewUser:
    def _make_args(self, *, skip_1password=False, skip_gchat=False):
        return argparse.Namespace(
            ticket_keys=None,
            dry_run=False,
            skip_1password=skip_1password,
            skip_gchat=skip_gchat,
            skip_redshift=True,
            jql=None,
            repo_dir=".",
        )

    def _setup_common_mocks(self, mocker, sample_user_request, *, user_exists_return):
        mocker.patch("scripts.iam_automation.main.fetch_tickets", return_value=[mocker.Mock()])
        mocker.patch("scripts.iam_automation.main.group_by_email", return_value=[sample_user_request])
        mocker.patch("scripts.iam_automation.main._check_prerequisites")
        mocker.patch("scripts.iam_automation.main._reset_yaml")
        mocker.patch("scripts.iam_automation.main.load_groups", return_value=({}, {"n26_users": []}))
        mocker.patch("scripts.iam_automation.main.user_exists", return_value=user_exists_return)
        mocker.patch("scripts.iam_automation.main.assign_tickets")
        mocker.patch("scripts.iam_automation.main.transition_tickets")
        mocker.patch("scripts.iam_automation.main.add_user_to_groups", return_value=["n26_users"])
        mocker.patch("scripts.iam_automation.main.create_pr", return_value="https://github.com/n26/baku/pull/1")
        mock_op = mocker.patch("scripts.iam_automation.main.store_and_share", return_value=("md5pw", "link", "pw"))
        mocker.patch("scripts.iam_automation.main.format_notification", return_value="msg")
        mock_gchat = mocker.patch("scripts.iam_automation.main.notify_user", return_value=True)
        return mock_op, mock_gchat

    def test_existing_user_skips_1password_and_gchat(self, mocker, capsys, sample_user_request):
        # Given: user already exists
        mock_op, mock_gchat = self._setup_common_mocks(mocker, sample_user_request, user_exists_return=True)

        # When
        run(self._make_args())

        # Then: 1Password and Google Chat are skipped
        mock_op.assert_not_called()
        mock_gchat.assert_not_called()
        output = capsys.readouterr().out
        assert "1Password: skipped (existing user)" in output
        assert "Google Chat: skipped (existing user)" in output

    def test_new_user_gets_full_flow(self, mocker, capsys, sample_user_request):
        # Given: new user
        mock_op, mock_gchat = self._setup_common_mocks(mocker, sample_user_request, user_exists_return=False)

        # When
        run(self._make_args())

        # Then: 1Password and Google Chat are called
        mock_op.assert_called_once()
        mock_gchat.assert_called_once()

    def test_new_user_with_skip_flags_still_skips(self, mocker, capsys, sample_user_request):
        # Given: new user, but skip flags set
        mock_op, mock_gchat = self._setup_common_mocks(mocker, sample_user_request, user_exists_return=False)

        # When
        run(self._make_args(skip_1password=True, skip_gchat=True))

        # Then: flags take precedence — 1Password and Google Chat not called
        mock_op.assert_not_called()
        mock_gchat.assert_not_called()


class TestCheckPrerequisites:
    def test_raises_when_tool_missing(self, mocker):
        # Given: shutil.which returns None for everything
        mocker.patch("scripts.iam_automation.main.shutil.which", return_value=None)

        args = argparse.Namespace(skip_1password=False)

        # When / Then
        # Baku Dependencies
        from scripts.iam_automation.main import _check_prerequisites

        try:
            _check_prerequisites(args)
            assert False, "Expected RuntimeError"
        except RuntimeError as exc:
            assert "acli" in str(exc)

    def test_skips_op_when_skip_1password(self, mocker):
        # Given: all tools exist except 'op'
        def which_side_effect(tool):
            return None if tool == "op" else f"/usr/bin/{tool}"

        mocker.patch("scripts.iam_automation.main.shutil.which", side_effect=which_side_effect)

        args = argparse.Namespace(skip_1password=True)

        # When / Then: no error raised because op is not checked
        # Baku Dependencies
        from scripts.iam_automation.main import _check_prerequisites

        _check_prerequisites(args)
