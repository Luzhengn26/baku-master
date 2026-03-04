# Python Standard Library
import csv
import logging
import re
import time
from collections.abc import Generator
from datetime import datetime

# Third Party Dependencies
import pytz
import requests
import stripe

# Baku Dependencies
from baku import exceptions


class StripeHandler:
    driver = "Stripe"

    def __init__(
        self,
        platform_account: str,
        connected_account: str,
        secret_key: str,
        timeout=30,
        host: str = "api.stripe.com",
    ):
        self.host = host
        self.platform_account = platform_account
        self.connected_account = connected_account
        self.secret_key = secret_key
        self.logger = logging.getLogger(__name__)

    def read_report(self, url, timestamp_field_name) -> Generator:
        timestamp_field_index = 0

        try:
            response = requests.get(
                url,
                headers={
                    "Authorization": f"Bearer {self.secret_key}",
                    "Stripe-Account": self.platform_account,
                },
            )

            if response.status_code == 200:
                decoded = response.content.decode("utf-8")
                header = True

                for line in csv.reader(decoded.splitlines()):
                    if header:
                        timestamp_field_index = line.index(timestamp_field_name)
                        yield line
                        header = False
                    else:
                        try:
                            line[timestamp_field_index] = self._parse_timestamp(line[timestamp_field_index])
                            yield line
                        except exceptions.ParsingError as err:
                            self.logger.error(err)
                            continue
            else:
                raise exceptions.BakuError(f"GET {url} returned status {response.status_code}: " f"{response.reason}")
        except requests.exceptions.ConnectionError as exc:
            raise exceptions.ResourceQueryError(f"GET {url} failed.") from exc

    def create_report(
        self,
        report_type: str,
        start: datetime | None = None,
        stop: datetime | None = None,
        columns=None,
        use_connected_account=True,
    ) -> dict:
        """Reports are generated in the /reporting/report_runs API and there are asynchronous.

        This method will request for a new report and return its ID, this ID must
        be used to fetch the results in a second request.

        @returns a dict containing the report ID, i.e:
            {'id': 'frr_1Hr2VD2eZvKYlo2C8VajsiAK'}

        @see: https://stripe.com/docs/api/reporting/report_run/create?lang=python
        """
        if columns is None:
            columns = []

        path = stripe.reporting.ReportRun.class_url()
        parameters = {
            "interval_start": int(time.mktime(start.timetuple())),
            "interval_end": int(time.mktime(stop.timetuple())),
            "columns": columns,
        }

        if use_connected_account:
            parameters["connected_account"] = self.connected_account

        try:
            response = stripe.reporting.ReportRun.create(
                api_key=self.secret_key,
                stripe_account=self.platform_account,
                report_type=report_type,
                parameters=parameters,
            )
        except stripe.error.StripeError as exc:
            raise exceptions.BakuError(f"POST https://{self.host}/{path} failed.") from exc

        if response.get("id"):
            self.logger.debug(f"Stripe report {response.get('id')} created.")
            return {
                "request": {
                    "url": f"https://{self.host}/{path}",
                    "body": {"report_type": report_type, "parameters": parameters},
                },
                "response": {
                    "body": response,
                },
            }
        else:
            raise exceptions.BakuError(f"POST https://{self.host}/{path} failed: {str(response['error'])}")

    def fetch_report_status(self, id: str) -> dict:
        """Check the status of an report.

        @returns a dict containing the status of an report and possible errors, i.e:
            {'id': '12345', 'error': 'Could not find report log with ID 12345'}

        @see: https://stripe.com/docs/api/reporting/report_run/retrieve?lang=python
        """
        try:
            path = stripe.reporting.ReportRun.class_url()
            response = stripe.reporting.ReportRun.retrieve(
                id,
                api_key=self.secret_key,
                stripe_account=self.platform_account,
            )
        except stripe.error.StripeError as exc:
            raise exceptions.BakuError(f"GET https://{self.host}/{path} failed.") from exc

        if response.get("id"):
            self.logger.debug(f"Stripe report {response.get('id')} status: {response.get('status')}.")
            return {
                "request": {
                    "url": f"https://{self.host}/{path}/{id}",
                    "body": {},
                },
                "response": {
                    "body": response,
                },
            }
        else:
            raise exceptions.BakuError(f"GET https://{self.host}/{path}/{id} failed: {response['error']}")

    def _parse_timestamp(self, str_timestamp) -> datetime:
        """Parses the timestamp and make sure they are returned with timezone."""
        timestamp = "[0-9]{4}-[0-9]{2}-[0-9]{2}.[0-9]{2}:[0-9]{2}:[0-9]{2}"
        timezone = "[-+].*?\\[.*?\\]"

        if re.match(f"{timestamp}{timezone}", str_timestamp):
            return datetime.strptime(str_timestamp[0:25], "%Y-%m-%dT%H:%M:%S%z")

        if re.match(timestamp, str_timestamp):
            parsed = datetime.strptime(str_timestamp, "%Y-%m-%d %H:%M:%S")
            return pytz.utc.localize(parsed)

        raise exceptions.ParsingError(f"Can't parse timestamp: {str_timestamp}")
