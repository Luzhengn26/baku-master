# Python Standard Library
import asyncio

# Third Party Dependencies
import pytest
from fastapi import HTTPException

# Baku Dependencies
from api.routers.utils.dependencies import get_days_of_historical_data, get_requester_email


@pytest.mark.parametrize(
    "header, env, expected_user",
    [
        ("baku.test@n26.com", "live", "baku.test@n26.com"),
        (None, "local", "local_user@n26.com"),
        (None, "dev", "dev_user@n26.com"),
    ],
)
def test_get_requester_email_positive(header, env, expected_user, customize_envs):
    with customize_envs({"N26_ENV": env}):
        assert asyncio.run(get_requester_email(header)) == expected_user


@pytest.mark.parametrize(
    "env, header",
    [
        ("live", "baku.test@M26.com"),
        ("live", ""),
        ("local", ""),
        ("local", "baku.local@G26.com"),
        ("dev", ""),
        ("dev", "baku.dev@PP26.com"),
    ],
)
def test_get_requester_email_negative(env, header, customize_envs):
    with pytest.raises(HTTPException):
        with customize_envs({"N26_ENV": env}):
            asyncio.run(get_requester_email(header))


@pytest.mark.parametrize(
    "days_of_historical_data, is_valid",
    [
        (366, False),
        (0.1, False),
        ("abc", False),
        ("30", False),
        (10, True),
    ],
)
def test_get_days_of_historical_data(days_of_historical_data, is_valid):
    if is_valid:
        assert asyncio.run(get_days_of_historical_data(days_of_historical_data)) == days_of_historical_data
    else:
        with pytest.raises(HTTPException):
            asyncio.run(get_days_of_historical_data(days_of_historical_data))
