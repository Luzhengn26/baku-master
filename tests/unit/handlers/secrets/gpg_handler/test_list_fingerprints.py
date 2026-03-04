# Baku Dependencies
from baku.handlers.secrets import GPGHandler


def test_list_fingerprints(gpg_agent, gpg_agent_result, mocker):
    GPGHandler.gpg = gpg_agent
    handler = GPGHandler()

    # Define expected interface in the GPG agent so can be tested.
    gpg_agent.list_keys.return_value = [
        {"fingerprint": "registered-fingerprint1"},
        {"fingerprint": "registered-fingerprint2"},
    ]

    result = handler.list_fingerprints()

    gpg_agent.list_keys.assert_called()

    assert result == ["registered-fingerprint1", "registered-fingerprint2"]
