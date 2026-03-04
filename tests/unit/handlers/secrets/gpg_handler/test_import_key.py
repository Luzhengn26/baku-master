# Third Party Dependencies
import pytest

# Baku Dependencies
from baku import exceptions
from baku.handlers.secrets import GPGHandler


def test_import_key(gpg_agent, gpg_agent_result, mocker):
    GPGHandler.gpg = gpg_agent
    handler = GPGHandler()

    # Define expected interface in the GPG agent so can be tested.
    gpg_agent_result.count = 1
    gpg_agent_result.fingerprints = ["registered-fingerprint"]
    gpg_agent.import_keys.return_value = gpg_agent_result

    result = handler.import_key(source="text", text="fake-key")

    gpg_agent.import_keys.assert_called_with("fake-key")

    assert result == "registered-fingerprint"


def test_import_key_with_error(gpg_agent, gpg_agent_result, mocker):
    GPGHandler.gpg = gpg_agent
    handler = GPGHandler()

    # Define expected interface in the GPG agent so can be tested.
    gpg_agent_result.count = 0
    gpg_agent_result.fingerprints = []
    gpg_agent_result.stderr = "Some error"
    gpg_agent.import_keys.return_value = gpg_agent_result

    with pytest.raises(exceptions.BakuError, match=r"Import key failed: Some error"):
        handler.import_key(source="text", text="fake-key")


def test_import_and_trust_key(gpg_agent, gpg_agent_result, mocker):
    GPGHandler.gpg = gpg_agent
    handler = GPGHandler()

    # Define expected interface in the GPG agent so can be tested.
    gpg_agent_result.count = 1
    gpg_agent_result.fingerprints = ["registered-fingerprint"]
    gpg_agent.import_keys.return_value = gpg_agent_result

    result = handler.import_key(source="text", text="fake-key", trust=True)

    gpg_agent.import_keys.assert_called_with("fake-key")
    gpg_agent.trust_keys.assert_called_with(["registered-fingerprint"], "TRUST_ULTIMATE")

    assert result == "registered-fingerprint"
