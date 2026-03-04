"""Qualtrix handler for exporting surveys."""

# Python Standard Library
import io
import json
import logging
import tempfile
import time
import zipfile
from datetime import datetime
from typing import AnyStr

# Third Party Dependencies
import requests

# Baku Dependencies
from baku import exceptions


class QualtricsHandler:
    driver = "Qualtrics"
    api_path = "/API/v3"

    def __init__(
        self,
        api_token: str,
        host: str = "https://fra1.qualtrics.com",
    ):
        # Ensure host has https:// prefix and no trailing slash
        if not host.startswith(("https://", "http://")):
            host = f"https://{host}"
        self.host = host.rstrip("/")
        self.api_url = f"{self.host}{self.api_path}"

        self.api_token = api_token
        self.logger = logging.getLogger(__name__)

    def get_survey(self, survey_id: AnyStr):
        """Get survey inputs."""

        # Setting static parameters
        custom_path = f"survey-definitions/{survey_id}"
        custom_url = "/".join([self.api_url, custom_path])
        headers = {
            "x-api-token": self.api_token,
        }

        response = requests.get(custom_url, headers=headers)
        if response.status_code == 200:
            self.logger.info("Request authenticated")
        else:
            raise exceptions.BakuError(
                f"POST {custom_url} returned status {response.status_code}: " f"{response.reason}."
            )

        return response

    def create_export(self, survey_id: AnyStr, start: datetime | None = None, end: datetime | None = None):
        """Get survey export by file format."""
        # Setting static parameters
        custom_path = f"surveys/{survey_id}/export-responses"
        custom_url = "/".join([self.api_url, custom_path])
        headers = {
            "content-type": "application/json",
            "x-api-token": self.api_token,
        }

        # Step 1: Creating Data Export
        payload = {
            "format": "json",
            "startDate": start.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "endDate": end.strftime("%Y-%m-%dT%H:%M:%SZ"),
        }
        response = requests.post(custom_url, data=json.dumps(payload), headers=headers)
        if response.status_code == 200:
            self.logger.info("Request authenticated")
            return {
                "url": custom_url,
                "query": payload,
                "request_headers": headers,
                "response_body": response.json(),
            }
        else:
            raise exceptions.BakuError(
                f"POST {custom_url} returned status {response.status_code}: " f"{response.reason}."
            )

    def download_export(self, survey_id, progress_id, max_retry, retry_timeout):
        """Download survey report."""
        # Setting static parameters
        custom_path = f"surveys/{survey_id}/export-responses/"
        custom_url = "/".join([self.api_url, custom_path])
        headers = {
            "content-type": "application/json",
            "x-api-token": self.api_token,
        }

        # Step 2: Checking on Data Export Progress and waiting until export is ready
        progress_status = "inProgress"
        create_report_url = "/".join([custom_url, progress_id])

        for i in range(max_retry):
            response = requests.get(create_report_url, headers=headers)

            if progress_status == "complete":
                break
            elif progress_status == "failed":
                raise exceptions.BakuError("export failed!")
            else:
                if response.status_code == 200:
                    response_content = json.loads(response.text)
                    check_progress = response_content["result"]["percentComplete"]
                    self.logger.info(f"Download is {str(check_progress)}% complete")
                    progress_status = response_content["result"]["status"]
                if i == (max_retry - 1):  # Last try
                    raise exceptions.TimeoutError(f"export report timeout! status: {progress_status}")
                else:
                    self.logger.debug(f"Attempt number {i}! Report with status: {progress_status}")
                    time.sleep(retry_timeout)

        file_id = response_content["result"]["fileId"]

        # Step 3: Downloading file
        download_report_url = "/".join([custom_url, file_id, "file"])
        downloaded_report = requests.get(download_report_url, headers=headers)

        # Step 4: Unzipping the file
        temp_dir = tempfile.mkdtemp()
        zipfile.ZipFile(io.BytesIO(downloaded_report.content)).extractall(temp_dir)
        self.logger.info("Download Complete")

        return temp_dir
