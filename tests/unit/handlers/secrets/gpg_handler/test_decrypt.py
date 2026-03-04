# Python Standard Library
import io

# Third Party Dependencies
import pytest

# Baku Dependencies
from baku import exceptions
from baku.handlers.secrets import GPGHandler


def test_decrypt(gpg_agent, gpg_agent_result, mocker):
    GPGHandler.gpg = gpg_agent
    handler = GPGHandler()

    # Define expected interface in the GPG agent so can be tested.
    gpg_agent_result.ok = True
    gpg_agent_result.__str__ = lambda *args: "decrypted_content"
    gpg_agent.decrypt.return_value = gpg_agent_result

    raw_file = io.BytesIO("fake_encrypted_content".encode("ascii"))
    result = handler.decrypt(raw_file, passphrase="fake-passphrase")

    gpg_agent.decrypt.assert_called_with(raw_file, passphrase="fake-passphrase")

    assert result == "decrypted_content"


def test_decrypt_with_error(gpg_agent, gpg_agent_result, mocker):
    GPGHandler.gpg = gpg_agent
    handler = GPGHandler()

    # Define expected interface in the GPG agent so can be tested.
    gpg_agent_result.ok = False
    gpg_agent_result.stderr = "Some error"
    gpg_agent.decrypt.return_value = gpg_agent_result

    with pytest.raises(exceptions.BakuError, match=r"Decrypt failed: Some error"):
        raw_file = io.BytesIO("fake_encrypted_content".encode("ascii"))
        handler.decrypt(raw_file, passphrase="fake-passphrase")
