# Python Standard Library
import logging

# Third Party Dependencies
import requests
from requests.models import Response

# Baku Dependencies
from baku.exceptions import ApiError, KhorosError
from baku.handlers.utils import sanitize_headers
from baku.utils import retry


class KhorosCareHandler:
    driver = "Khoros"
    api_path = "api/public/reports/report"

    def __init__(
        self,
        username: str,
        password: str,
        host: str = "https://analytics-api-emea.app.lithium.com",  # EU host
    ):
        # Ensure host has https:// prefix and no trailing slash
        if not host.startswith(("https://", "http://")):
            host = f"https://{host}"
        self.host = host.rstrip("/")

        # session definition
        self.session = requests.Session()
        self.session.auth = requests.auth.HTTPBasicAuth(username, password)
        self.session.headers = {"accept": "application/json"}

        # logger instance
        self._logger: None | logging.Logger = None

    @property
    def logger(self) -> logging.Logger:
        if self._logger is None:
            self._logger = logging.getLogger(__name__)
            self.logger.setLevel(logging.INFO)
        return self._logger

    @logger.setter
    def logger(self, custom_logger: logging.Logger) -> None:
        self._logger = custom_logger

    def process_response(self, response: Response) -> Response:
        """
        Validates if a response has a valid status code and an expected Khoros structure

        Parameters:
            :param response: requests.models.Response - api response
        """
        if not response.ok or response.json().get("status") != "PASS":
            raise ApiError(f"Unexpected response from Khoros API\nEndpoint:{response.url}\nResponse: {response.text}")
        response.headers = sanitize_headers(response.headers)
        return response

    def generate_report(self, report_name: str, query_params: dict, body_params: None | dict = None) -> Response:
        """
        Initiate report generation on Khoros side and returns URL with status check

        Parameters:
            :param report_name: str - Report endpoint name from Khoros docs
            :param query_params: dict - Request query parameters
            :param body_params: dict - Request body parameters
        """
        return self.process_response(
            self.session.post(
                f"{self.host}/{self.api_path}/{report_name}",
                data=body_params,
                params=query_params,
            )
        )

    @retry(retries=360, delay=30, exceptions_to_handle=KhorosError)
    def get_report_download_url(self, status_url: str) -> Response:
        """
        Check for report job status until it return download link or fail with timeout

        Parameters:
             :param status_url: str - url where status can be checked
        """
        response = self.process_response(self.session.get(status_url))
        job_status = response.json()["result"]["result"]
        if job_status["runnerState"] == "CLOSED" and job_status["detail"] == "COMPLETED":
            return response
        raise KhorosError(f"Report is not ready. Response: {response.json()}")

    def get_report_stream(self, download_url: str) -> Response:
        return self.session.get(download_url, stream=True)
