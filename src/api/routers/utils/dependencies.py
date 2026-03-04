# Python Standard Library
import os

# Third Party Dependencies
from fastapi import Header, HTTPException
from starlette import status

# Baku Dependencies
from api.logger import get_logger
from api.routers.utils import validations

logger = get_logger("api")


async def get_requester_email(x_forwarded_email: str | None = Header(include_in_schema=False, default=None)) -> str:
    """
    The method tries to extract the x-forwarded-email from the headers and applies some basic email validations.
    It is highly suggested to use this method as argument in the dependant endpoints as a Dependency injection
    rather than duplicate the same logic in the endpoints.
    Dependency injection example:

    async def endpoint(requester_email: str = Depends(get_requester_email))
        pass

    Parameters
    ----------
    x_forwarded_email an HTTP header that contains the current user email

    Returns the string value of x_forwarded_email
    -------

    """
    env = os.getenv("N26_ENV").lower()
    # For the local and dev environment we artificially generate "Fake/Dummy" values,
    # so the tests & local queries do not fail
    default = env + "_user@n26.com" if env in ("local", "dev") else None
    requester_email = x_forwarded_email if x_forwarded_email is not None else default
    logger.info(f'extracted the requester email: "{requester_email}"')
    try:
        validations.is_valid_email(requester_email)
        return requester_email
    except ValueError as exc:
        logger.error(str(exc), exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Access denied due to invalid email. Please contact DWH team for more information. {exc}",
        ) from exc


async def get_days_of_historical_data(days_of_historical_data: int = 30) -> int:
    """Validates the days_of_historical_data."""
    try:
        validations.is_valid_access_statistics_time_window(days_of_historical_data)
        return days_of_historical_data
    except ValueError as exc:
        logger.error(str(exc), exc_info=True)
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=f"{exc}") from exc
