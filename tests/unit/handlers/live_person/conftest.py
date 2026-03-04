# Third Party Dependencies
import pytest

# Baku Dependencies
from baku.handlers.live_person import LivePersonHandler


@pytest.fixture
def live_person_handler():
    return LivePersonHandler(
        account_id=11111,
        app_key="test_app_key",
        app_secret="app_secret",
        access_token="access_token",
        access_token_secret="access_token_secret",
    )
