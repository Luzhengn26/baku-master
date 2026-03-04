# Python Standard Library
import hashlib
import subprocess

# Baku Dependencies
from scripts.iam_automation.onepassword import (
    _item_title,
    generate_password,
    md5_hash_password,
    run_op,
    share_credentials,
    store_and_share,
    store_credentials,
)


class TestItemTitle:
    def test_formats_title(self):
        assert _item_title("jane_doe_reader") == "Redshift - Live - Fra - jane_doe_reader"


class TestRunOp:
    def test_constructs_correct_command_and_returns_stripped_stdout(self, mocker):
        # Given
        mock_run = mocker.patch("scripts.iam_automation.onepassword.subprocess.run")
        mock_run.return_value.stdout = "  some output\n"

        # When
        result = run_op("item", "list", "--vault", "Employee")

        # Then
        mock_run.assert_called_once_with(
            ["op", "item", "list", "--vault", "Employee"],
            capture_output=True,
            text=True,
            check=True,
        )
        assert result == "some output"

    def test_propagates_called_process_error(self, mocker):
        # Given
        mock_run = mocker.patch("scripts.iam_automation.onepassword.subprocess.run")
        mock_run.side_effect = subprocess.CalledProcessError(1, "op")

        # When / Then
        try:
            run_op("item", "get", "nonexistent")
            assert False, "Expected CalledProcessError"
        except subprocess.CalledProcessError:
            pass


class TestGeneratePassword:
    def test_returns_string_of_reasonable_length(self):
        # Given / When
        password = generate_password()

        # Then
        assert isinstance(password, str)
        assert len(password) >= 20


class TestStoreCredentials:
    def test_calls_run_op_with_correct_args(self, mocker):
        # Given
        mock_run_op = mocker.patch("scripts.iam_automation.onepassword.run_op")
        username = "jane_doe_reader"
        password = "s3cret-passw0rd"

        # When
        store_credentials(username, password)

        # Then
        mock_run_op.assert_called_once_with(
            "item",
            "create",
            "--category",
            "database",
            "--title",
            f"Redshift - Live - Fra - {username}",
            "--vault",
            "Employee",
            "type=postgresql",
            "server=n26-dwh.teleport.access26.de",
            "port=80",
            "database=n26",
            f"username={username}",
            f"password={password}",
        )


class TestShareCredentials:
    def test_calls_run_op_with_correct_args_and_returns_share_url(self, mocker):
        # Given
        share_url = "https://share.1password.com/s#abc123"
        mock_run_op = mocker.patch("scripts.iam_automation.onepassword.run_op", return_value=share_url)
        username = "jane_doe_reader"
        email = "jane.doe@example.com"

        # When
        result = share_credentials(username, email)

        # Then
        mock_run_op.assert_called_once_with(
            "item",
            "share",
            f"Redshift - Live - Fra - {username}",
            "--vault",
            "Employee",
            "--emails",
            email,
            "--expires-in",
            "7d",
        )
        assert result == share_url


class TestMd5HashPassword:
    def test_returns_md5_prefixed_hash(self):
        # Given
        password = "s3cret"
        username = "jane_doe"

        # When
        result = md5_hash_password(password, username)

        # Then
        expected_digest = hashlib.md5((password + username).encode("utf-8")).hexdigest()
        assert result == f"md5{expected_digest}"
        assert result.startswith("md5")
        assert len(result) == 35  # "md5" + 32 hex chars

    def test_hash_includes_username(self):
        # Given — same password, different usernames
        password = "same-password"

        # When
        hash_a = md5_hash_password(password, "user_a")
        hash_b = md5_hash_password(password, "user_b")

        # Then — different usernames produce different hashes
        assert hash_a != hash_b


class TestStoreAndShare:
    def test_calls_all_steps_and_returns_md5_share_url_and_password(self, mocker):
        # Given
        expected_password = "generated-password-abc123"
        expected_share_url = "https://share.1password.com/s#xyz789"
        mocker.patch("scripts.iam_automation.onepassword.generate_password", return_value=expected_password)
        mock_store = mocker.patch("scripts.iam_automation.onepassword.store_credentials")
        mocker.patch("scripts.iam_automation.onepassword.share_credentials", return_value=expected_share_url)

        username = "jane_doe_reader"
        email = "jane.doe@example.com"

        # When
        password_md5, share_url, password = store_and_share(username, email)

        # Then
        expected_md5 = md5_hash_password(expected_password, username)
        assert password_md5 == expected_md5
        assert share_url == expected_share_url
        assert password == expected_password
        mock_store.assert_called_once_with(username, expected_password)

    def test_prints_password_and_reraises_when_share_fails(self, mocker, capsys):
        # Given: store succeeds but share fails
        mocker.patch("scripts.iam_automation.onepassword.generate_password", return_value="the-password")
        mocker.patch("scripts.iam_automation.onepassword.store_credentials")
        mocker.patch(
            "scripts.iam_automation.onepassword.share_credentials",
            side_effect=subprocess.CalledProcessError(1, "op"),
        )

        # When / Then: the error is re-raised
        try:
            store_and_share("test_user", "test@example.com")
            assert False, "Expected CalledProcessError"
        except subprocess.CalledProcessError:
            pass

        # And: the password is printed for manual recovery
        captured = capsys.readouterr()
        assert "the-password" in captured.out
        assert "share failed" in captured.out.lower()
