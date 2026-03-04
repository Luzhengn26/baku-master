# Third Party Dependencies
import pytest

# Baku Dependencies
from baku import exceptions
from baku.handlers.salesforce import SalesforceHandler


@pytest.mark.parametrize("side_effect", [None, Exception("Boom!")])
@pytest.mark.parametrize(
    "input_creds, expected",
    [
        (
            {
                "username": "test_user",
                "password": "test_password",
                "consumer_key": "test_key",
                "consumer_secret": "test_secret",
                "security_token": "test_token",
                "host": "test_host",
                "timeout": 0,
            },
            {
                "username": "test_user",
                "password": "test_passwordtest_token",
                "client_id": "test_key",
                "client_secret": "test_secret",
                "login_url": "test_host",
                "timeout": 0,
            },
        ),
        (
            {
                "username": "test_user",
                "password": "test_password",
                "consumer_key": "test_key",
                "consumer_secret": "test_secret",
            },
            {
                "username": "test_user",
                "password": "test_password",
                "client_id": "test_key",
                "client_secret": "test_secret",
                "login_url": "login.salesforce.com",
                "timeout": 30,
            },
        ),
        (
            {
                "username": "test_user",
                "password": "test_password",
                "consumer_key": "test_key",
                "consumer_secret": "test_secret",
            },
            {
                "username": "test_user",
                "password": "test_password",
                "client_id": "test_key",
                "client_secret": "test_secret",
                "login_url": "login.salesforce.com",
                "timeout": 30,
            },
        ),
    ],
)
def test_salesforce_handler(input_creds, expected, side_effect, mocker):
    # patch salesforce library
    client_fn_mock = mocker.patch("SalesforcePy.client", spec=True)
    client_return_mock = mocker.MagicMock()
    client_fn_mock.return_value = client_return_mock
    client_return_mock.login = mocker.MagicMock(side_effect=side_effect)

    # instantiate a new handler
    handler = SalesforceHandler(**input_creds)

    # assert that the library has been correctly called with expected parameters
    client_fn_mock.assert_called_once_with(**expected)

    # if we patched SalesforcePy.client.login() with an exception side-effect, assert
    # that it's properly handled & contextualized
    if side_effect:
        with pytest.raises(exceptions.ResourceQueryError):
            # attempt to perform a login operation
            handler.login()
    else:
        handler.login()

    # assert that the login method has been correctly called
    client_return_mock.login.assert_called_once()
