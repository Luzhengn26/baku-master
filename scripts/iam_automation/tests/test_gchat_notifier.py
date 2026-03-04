# Python Standard Library
from unittest.mock import MagicMock

# Baku Dependencies
from scripts.iam_automation.gchat_notifier import format_notification, notify_user
from scripts.iam_automation.models import RoleAssignment, UserProvisionRequest


class TestFormatNotification:
    def test_formats_message_with_multiple_roles(self, sample_user_request):
        # Given
        share_link = "https://share.1password.com/s#AwRfxVyZZhkw3LLGCMLdEZMrGpURAfMzelkfpQV7AMs"

        # When
        result = format_notification(sample_user_request, share_link)

        # Then
        assert result.startswith("Hi Jane! 👋\n")
        assert "Your Redshift DWH access has been provisioned." in result
        assert "Username: jane_doe_reader" in result
        assert "Groups: n26_users, credit_risk" in result
        assert "Next steps:" in result
        assert "1Password" in result
        assert share_link in result
        assert "https://chat.google.com/room/AAAAHR4VlB4/GQUcLc1xtk4/GQUcLc1xtk4?cls=10" in result

    def test_formats_message_with_single_role(self):
        # Given
        request = UserProvisionRequest(
            email="robin@example.com",
            redshift_username="robin_reader",
            roles=[RoleAssignment(role="n26_users", ticket_key="DWH-9999")],
        )
        share_link = "https://share.1password.com/s#abc123"

        # When
        result = format_notification(request, share_link)

        # Then
        assert result.startswith("Hi Robin! 👋\n")
        assert "Groups: n26_users" in result
        assert ", " not in result.split("Groups: ")[1].split("\n")[0]


class TestNotifyUser:
    def test_returns_false_and_prints_fallback_when_env_var_not_set(self, monkeypatch, capsys):
        # Given
        monkeypatch.delenv("GOOGLE_SERVICE_ACCOUNT_FILE", raising=False)
        email = "jane.doe@example.com"
        message = "Hello, your access is ready."

        # When
        result = notify_user(email, message)

        # Then
        assert result is False
        captured = capsys.readouterr()
        assert "[Google Chat notification failed:" in captured.out
        assert f"To: {email}" in captured.out
        assert message in captured.out

    def test_returns_true_when_api_call_succeeds(self, mocker, monkeypatch):
        # Given
        monkeypatch.setenv("GOOGLE_SERVICE_ACCOUNT_FILE", "/fake/sa.json")
        mock_service = MagicMock()
        mock_service.spaces().setup().execute.return_value = {"name": "spaces/abc123"}
        mock_service.spaces().messages().create().execute.return_value = {}
        mocker.patch("scripts.iam_automation.gchat_notifier._build_chat_service", return_value=mock_service)

        # When
        result = notify_user("jane.doe@example.com", "Hello")

        # Then
        assert result is True

    def test_returns_false_and_prints_error_with_exception_detail(self, mocker, monkeypatch, capsys):
        # Given
        monkeypatch.setenv("GOOGLE_SERVICE_ACCOUNT_FILE", "/fake/sa.json")
        mocker.patch(
            "scripts.iam_automation.gchat_notifier._build_chat_service",
            side_effect=Exception("API error"),
        )
        email = "jane.doe@example.com"
        message = "Hello, your access is ready."

        # When
        result = notify_user(email, message)

        # Then
        assert result is False
        captured = capsys.readouterr()
        assert "API error" in captured.out
        assert f"To: {email}" in captured.out
        assert message in captured.out
