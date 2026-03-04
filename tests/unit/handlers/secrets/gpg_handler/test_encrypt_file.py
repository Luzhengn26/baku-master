# Python Standard Library
import io

# Third Party Dependencies
import pytest

# Baku Dependencies
from baku import exceptions
from baku.handlers.secrets import GPGHandler


def test_encrypt_file(gpg_agent, gpg_agent_result, mocker):
    GPGHandler.gpg = gpg_agent
    handler = GPGHandler()

    # Define expected interface in the GPG agent so can be tested.
    gpg_agent_result.ok = True
    gpg_agent_result.__str__ = lambda *args: "encrypted_content"
    gpg_agent.encrypt_file.return_value = gpg_agent_result

    raw_file = io.BytesIO("fake_file_content".encode("ascii"))
    result = handler.encrypt_file(raw_file, "test-recipient@n26.com")

    gpg_agent.encrypt_file.assert_called_with(raw_file, "test-recipient@n26.com")

    assert result == "encrypted_content"


def test_encrypt_file_with_error(gpg_agent, gpg_agent_result, mocker):
    GPGHandler.gpg = gpg_agent
    handler = GPGHandler()

    # Define expected interface in the GPG agent so can be tested.
    gpg_agent_result.ok = False
    gpg_agent_result.stderr = "Some error"
    gpg_agent.encrypt_file.return_value = gpg_agent_result

    with pytest.raises(exceptions.BakuError, match=r"Encrypt file failed: Some error"):
        raw_file = io.BytesIO("fake_file_content".encode("ascii"))
        handler.encrypt_file(raw_file, "test-recipient@n26.com")
