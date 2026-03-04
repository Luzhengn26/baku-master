# Python Standard Library
from unittest.mock import Mock

# Third Party Dependencies
import pytest

# Baku Dependencies
from baku.handlers.salesforce_v2 import SalesforceHandlerV2


@pytest.fixture
def salesforce_handler(mocker):
    mocker.patch.object(
        SalesforceHandlerV2,
        "__init__",
        return_value=None,
        spec=True,
    )

    handler = SalesforceHandlerV2()
    handler.client = Mock()
    handler.logger = Mock()
    return handler
