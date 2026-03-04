"""Zip Hq handler for API extracts."""

# Python Standard Library
import logging
from collections.abc import Generator

# Third Party Dependencies
import requests

# Baku Dependencies
from baku import exceptions
from baku.utils.utils import retry


class ZiphqHandler:
    driver = "Zip"

    def __init__(self, api_token: str, host: str = "api.ziphq.com"):
        self.host = host
        self.api_token = api_token
        self.logger = logging.getLogger(__name__)

        self.session = requests.Session()
        self.session.headers.update(
            {
                "accept": "application/json",
                "Zip-Api-Key": self.api_token,
            }
        )

    def yield_records(self, endpoint: str) -> Generator[list]:
        """
        Makes a request to the Zip API and yields the response data in chunks.
        Args:
            endpoint (str): The API endpoint to fetch data from, e.g., "approvals", "budgets".
        Yields:
            list: A list of records for the specified endpoint.
        Raises:
            exceptions.ApiError: If an error occurs while fetching data from the API.
        """
        params = {}
        url = f"https://{self.host}/{endpoint}"

        while True:
            response = self._get_with_retry(url=url, params=params)
            records = response.get("list", [])
            yield records

            # Update next_page_token for the next iteration
            params["page_token"] = response.get("next_page_token")
            # If there's no next page token, we break the loop and effectively end the generator
            if params["page_token"] is None:
                break

    @retry(retries=10, delay=1, exponential_backoff=True)
    def _get_with_retry(self, url: str, params: dict) -> dict:
        """
        Makes a GET request with retry logic.
        Args:
            url (str): The URL to make the GET request to.
            params (dict): The parameters to include in the GET request.
        Returns:
            dict: The JSON response from the API.
        Raises:
            exceptions.ApiError: If the API call fails or returns a non-200 status code.
        """
        # Catch exceptions such as when API is completely down or network issues occur
        try:
            response = self.session.get(url, params=params, timeout=10)
        except requests.exceptions.RequestException as e:
            error_message = f"API call failed: {e}"
            self.logger.error(error_message)
            raise exceptions.ApiError(error_message) from e

        # When the API returns a non-200 status code, we log the error and raise an exception
        if not response.ok:
            error_message = (
                f"API responded with status code {response.status_code}: {response.text}, reason: {response.reason}"
            )
            self.logger.error(error_message)
            raise exceptions.ApiError(error_message)

        return response.json()
