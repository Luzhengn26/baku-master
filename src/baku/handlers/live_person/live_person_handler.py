# Python Standard Library
import logging
from functools import cached_property

# Third Party Dependencies
import requests
from requests import Response
from requests_oauthlib import OAuth1

# Baku Dependencies
from baku.exceptions import ApiError, LivePersonError
from baku.handlers.utils import sanitize_headers
from baku.utils import retry

# This mapping is created based on the LivePerson API docs (see "Reporting"): https://developers.liveperson.com/
LIVE_PERSON_DOMAIN_API_TO_SERVICE_MAPPING = {
    "Agent Activity API": "agentActivityDomain",
    "Agent Metrics API": "msgHist",
    "Messaging Operations API": "leDataReporting",
    "Messaging Interactions API": "msgHist",
    "Skills API": "accountConfigReadOnly",
    "Engagement History API": "engHistDomain",
    "Operational Realtime API": "leDataReporting",
    "Key Messaging Metrics API": "agentManagerWorkspace",
}


class LivePersonHandler:
    driver = "LivePerson"
    # Reference: https://developers.liveperson.com/domain-api.html
    domain_retrieval_path = "/api/account/{account_id}/service/{service}/baseURI?version=1.0"

    def __init__(
        self,
        account_id: int,
        app_key: str,
        app_secret: str,
        access_token: str,
        access_token_secret: str,
        host: str = "https://api.liveperson.net",
        logger: logging.Logger | None = None,
    ):
        # Ensure host has https:// prefix and no trailing slash
        if not host.startswith(("https://", "http://")):
            host = f"https://{host}"
        self.host = host.rstrip("/")

        self.account_id = account_id
        self._app_key = app_key
        self._app_secret = app_secret
        self._access_token = access_token
        self._access_token_secret = access_token_secret
        self.logger = logger if logger else logging.getLogger(__name__)

    @cached_property
    def session(self) -> requests.Session:
        session = requests.Session()
        session.auth = OAuth1(
            client_key=self._app_key,
            client_secret=self._app_secret,
            resource_owner_key=self._access_token,
            resource_owner_secret=self._access_token_secret,
        )
        return session

    @staticmethod
    def process_response(response: Response) -> Response:
        """
        Validates if a response has a valid status code and an expected Live Person structure

        Parameters:
            :param response: requests.models.Response - api response
        """
        if not response.ok:
            # In case of a bad request or lack of permissions there is no need to do retry
            if response.status_code in (400, 401, 403):
                raise LivePersonError(
                    f"Client error occurred. API respond with the status_code={response.status_code} "
                    f"for {response.request.method} {response.url}, "
                    f"response: {response.text}"
                )
            raise ApiError(
                f"LivePerson respond with the status_code={response.status_code} "
                f"for {response.request.method} {response.url}, "
                f"response: {response.text}"
            )

        # Some LivePerson API methods may respond with status code 200 even if the request is invalid
        if isinstance(metadata := response.json().get("meta"), dict):
            if metadata.get("responseCode", 200) >= 300:
                raise LivePersonError(
                    f"Unexpected response from the LivePerson API: {response.request.method} {response.url}, "
                    f"response: {response.json()}"
                )

        response.headers = sanitize_headers(response.headers)
        response.request.headers = sanitize_headers(response.request.headers)
        return response

    @retry(retries=3, delay=5, exponential_backoff=True, exceptions_to_handle=ApiError)
    def get_domain_uri(self, domain_api_name: str) -> str:
        """
        This function returns the base URI for the service name according to the account_id value
        """
        try:
            service = LIVE_PERSON_DOMAIN_API_TO_SERVICE_MAPPING[domain_api_name]
        except KeyError as exc:
            raise LivePersonError(
                f"Domain name '{domain_api_name}' does not exist in the domain-to-service mapping dictionary"
            ) from exc

        url = f"{self.host}{self.domain_retrieval_path}".format(account_id=self.account_id, service=service)
        response = self.process_response(self.session.get(url))
        return response.json()["baseURI"]

    @retry(retries=3, delay=5, exponential_backoff=True, exceptions_to_handle=ApiError)
    def get(self, endpoint: str, query_params: dict | None = None, **kwargs) -> Response:
        return self.process_response(self.session.get(endpoint, params=query_params, **kwargs))

    @retry(retries=3, delay=5, exponential_backoff=True, exceptions_to_handle=ApiError)
    def post(
        self, endpoint: str, query_params: dict | None = None, body_params: dict | None = None, **kwargs
    ) -> Response:
        return self.process_response(self.session.post(endpoint, params=query_params, json=body_params, **kwargs))
