# Third Party Dependencies
import gnupg
import pytest


@pytest.fixture
def gpg_agent(mocker):
    return mocker.Mock()


@pytest.fixture
def gpg_agent_result(mocker):
    return mocker.Mock(spec=gnupg.ImportResult)
