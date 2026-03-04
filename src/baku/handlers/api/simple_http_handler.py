# Python Standard Library
import logging
from functools import cached_property
from typing import Any

# Third Party Dependencies
import requests
from requests import Response

# Baku Dependencies
from baku.exceptions import ApiError, InvalidArgumentError
from baku.handlers.utils import sanitize_headers
from baku.utils import retry


class SimpleHTTPHandler:
    driver = "HTTP"

    def __init__(
        self,
        host: str,
        username: str | None = None,
        password: str | None = None,
        logger: logging.Logger | None = None,
        allow_insecure_http: bool = False,
    ):
        if (username and not password) or (not username and password):
            raise InvalidArgumentError("Either username or password are empty, be sure that both are provided")
        if not allow_insecure_http and host.startswith("http://"):
            raise InvalidArgumentError(
                f"Job uses insecure HTTP ({host}) host. If this is intended, define allow_insecure_http: true."
            )

        self.host = host
        self._username = username
        self._password = password
        self.logger = logger if logger else logging.getLogger(__name__)

    @cached_property
    def session(self):
        session = requests.Session()
        if self._username:
            session.auth = (self._username, self._password)
        return session

    @retry(retries=3, delay=30, exceptions_to_handle=ApiError)
    def get(self, path: str, query_params: dict[str, Any] | None = None) -> Response:
        """
        Requests the data by report path

        Parameters
        ----------
        path: path to the resource
        query_params: params that will be passed to the request.get method

        Returns
        -------

        """

        url = "/".join([self.host, path])
        return self.process_response(self.session.get(url, params=query_params))

    def process_response(self, response: Response) -> Response:
        if not response.ok:
            raise ApiError(f"Unexpected response from endpoint: {response.url}, response: {response.text}")
        response.headers = sanitize_headers(response.headers)
        response.request.headers = sanitize_headers(response.request.headers)
        return response
