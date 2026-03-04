# Third Party Dependencies
import pytest


@pytest.fixture
def input_creds():
    return {"platform_user": "test_user", "api_token": "test_token"}


@pytest.fixture
def valid_updates():
    return ["reporter", "created", "assignee", "status"]


@pytest.fixture
def users():
    return {"test_user_1@n26.com": "unique_id_1", "test_user_2@n26.com": "unique_id_2"}


@pytest.fixture
def projects():
    return ["proj_1", "proj_2"]


@pytest.fixture
def extract_fields():
    return ["reporter", "created", "assignee", "status"]


@pytest.fixture
def current_page():
    return 0


@pytest.fixture
def page_size():
    return 100
