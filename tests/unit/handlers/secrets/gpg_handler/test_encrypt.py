# Python Standard Library
from unittest.mock import patch

# Third Party Dependencies
import pytest

# Baku Dependencies
from baku import exceptions
from baku.handlers.secrets import GPGHandler


def test_encrypt(gpg_agent, gpg_agent_result, mocker):
    GPGHandler.gpg = gpg_agent
    handler = GPGHandler()

    # Define expected interface in the GPG agent so can be tested.
    gpg_agent_result.ok = True
    gpg_agent_result.__str__ = lambda *args: "encrypted_content"
    gpg_agent.encrypt_file.return_value = gpg_agent_result

    with patch("io.BytesIO", autospec=True) as MockBytesIO:
        file_like_input = MockBytesIO.return_value

        raw_content = "fake_content"
        result = handler.encrypt(raw_content, "test-recipient@n26.com")

        MockBytesIO.assert_called_with("fake_content".encode("ascii"))
        gpg_agent.encrypt_file.assert_called_with(file_like_input, "test-recipient@n26.com")

    assert result == "encrypted_content"


def test_encrypt_with_error(gpg_agent, gpg_agent_result, mocker):
    GPGHandler.gpg = gpg_agent
    handler = GPGHandler()

    # Define expected interface in the GPG agent so can be tested.
    gpg_agent_result.ok = False
    gpg_agent_result.stderr = "Some error"
    gpg_agent.encrypt_file.return_value = gpg_agent_result

    with pytest.raises(exceptions.BakuError, match=r"Encrypt file failed: Some error"):
        raw_content = "fake_content"
        handler.encrypt(raw_content, "test-recipient@n26.com")
