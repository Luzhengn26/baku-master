# Python Standard Library
import csv
import logging
import time

# Third Party Dependencies
import requests
import SalesforcePy

# Baku Dependencies
from baku import exceptions


class SalesforceHandler:
    driver = "Salesforce"

    _SF_NEWLINE_MAPPING = {
        "\n": "LF",
        "\r\n": "CRLF",
    }

    _SF_JOB_STATES = ["Open", "UploadComplete", "Aborted", "JobComplete", "Failed"]
    _SF_JOB_FINAL_STATES = ["Aborted", "JobComplete", "Failed"]

    def __init__(
        self,
        username,
        password,
        consumer_key,
        consumer_secret,
        security_token=None,
        host="login.salesforce.com",
        timeout=30,
    ):
        self.logger = logging.getLogger(__name__)
        self.is_logged_in = False

        # Remove with DWH-2566
        if security_token:
            password = f"{password}{security_token}"

        self.client = SalesforcePy.client(
            username=username,
            password=password,
            client_id=consumer_key,
            client_secret=consumer_secret,
            login_url=host,
            timeout=timeout,
        )

    def login(self) -> None:
        """Authenticate with the Salesforce API.

        Raises:
            exceptions.ResourceQueryError: raised when unable to authenticate.
        """

        try:
            self.logger.info("Authenticating with Salesforce")
            # perform api auth call
            self.client.login()
            self.is_logged_in = True
        except Exception as err:
            raise exceptions.ResourceQueryError(f"Unable to authenticate with Salesforce: {err}.") from err

    def upsert(
        self,
        data: str,
        object_name: str,
        external_id_field_name: str,
        content_type: str = "CSV",
        line_ending: str = "\n",
        timeout: int = 600,
        polling_interval: int = 3,
    ) -> (str, str):
        """Perform an upsert ingest job via Saleforce Bulk 2.0 API.

        Args:
            data (str): Data to be upserted. This should be the raw text contents of a CSV file.
                It *should* contain a header with matching Salesforce field names.
                For more info, refer to
                https://developer.salesforce.com/docs/atlas.en-us.api_bulk_v2.meta/api_bulk_v2/datafiles_prepare_csv.htm
            object_name (str): Name of the Salesforce object to receive data.
            external_id_field_name (str): Field of the Salesforce object to be used as primary key.
            content_type (str, optional): The content type for the job. The only valid value (and
                the default) is `"CSV"`.
            line_ending (str, optional): The line ending used for CSV job data, marking the end of
                a data row. The default is `"\n"`. Valid values are:
                    "\n" - linefeed character
                    "\r\n" - carriage return character followed by a linefeed character.
            timeout (int, optional): Maximum amount in seconds to wait for a job to complete.
                Defaults to 600.
            polling_interval (int, optional): Polling interval time in seconds when waiting for job
                to complete. Defaults to 3.

        Returns:
            (str, str): job ID and final job state, respectively
        """

        # create new job
        self.logger.info("Creating Bulk ingest job")
        job_id = self._create_ingest_job(
            object_name,
            "upsert",
            external_id_field_name=external_id_field_name,
            content_type=content_type,
            line_ending=self._SF_NEWLINE_MAPPING[line_ending],
        )

        # upload data to be upserted
        self.logger.info(f"Uploading CSV data into Bulk ingest job (job ID: {job_id})")
        self._upload_job_data(job_id, data)

        # wait for job to finish
        self.logger.info(f"Waiting for Bulk job (job ID: {job_id}) to finish")
        final_state = self._wait_for_job(job_id, timeout, polling_interval)

        return job_id, final_state

    def get_job_info(self, job_id: str) -> dict:
        """Fetch complete job info, including metrics and statistics.

        Args:
            job_id (str): ID of job to get info from

        Raises:
            AttributeError: raised when fetching job info fails

        Returns:
            dict: complete job info. Spec:
            https://developer.salesforce.com/docs/atlas.en-us.api_bulk_v2.meta/api_bulk_v2/get_job_info.htm
        """

        job_status = self.client.jobs.ingest.get(job_id=job_id)

        if job_status[1].status != 200:
            raise exceptions.ResourceQueryError(
                f"Error fetching Salesforce Bulk API job status. "
                f"Response code: {job_status[1].status}. "
                f"Response: {job_status[0]}. "
                f"Reasons: {', '.join([e.reason for e in job_status[1].exceptions]) or None}"
            )

        return job_status[0]

    def _create_ingest_job(
        self,
        object_name: str,
        operation: str,
        external_id_field_name: str | None = None,
        content_type: str = "CSV",
        line_ending: str = "LF",
    ) -> str:
        """Create new ingest job on Salesforce Bulk 2.0 API.

        Args:
            object_name (str): Salesforce object name
            operation (str): Operation to be performed. One of `"insert"`, `"delete"`, `"update"`,
                `"upsert"`.
            external_id_field_name (str): Salesforce object field name to be used as primary key
                on upsert operations. Must be supplied iff operation is `"upsert"`.
            content_type (str): The content type for the job. The only valid value (and the
                default) is "CSV".
            line_ending (str): The line ending used for CSV job data, marking the end of a data
                row. The default is "LF". Valid values are:
                    "LF" - linefeed character
                    "CRLF" - carriage return character followed by a linefeed character

        Raises:
            exceptions.ResourceQueryError: raised when the API call creating the job fails

        Returns:
            str: ID of the created job
        """

        job_resource = {
            "object": object_name,
            "contentType": content_type,
            "lineEnding": line_ending,
            "operation": operation,
        }

        if operation == "upsert":
            if not external_id_field_name:
                raise exceptions.InvalidArgumentError(
                    "external_id_field_name must be supplied when operation is upsert"
                )
            job_resource.update({"externalIdFieldName": external_id_field_name})

        created_job = self.client.jobs.ingest.create(job_resource=job_resource)

        if created_job[1].status != 200:
            raise exceptions.ResourceQueryError(
                f"Error creating batch job on Salesforce Bulk API job. "
                f"Response code: {created_job[1].status}. "
                f"Response: {created_job[0]}. "
                f"Reasons: {', '.join([e.reason for e in created_job[1].exceptions]) or None}"
            )

        job_id = created_job[0].get("id")

        # if for some reason job_id is null despite no bad status code, raise exception
        if not job_id:
            raise exceptions.ResourceQueryError(
                f"Unknown error creating batch job on Salesforce Bulk API job: {created_job[0]}"
            )

        return created_job[0].get("id")

    # TODO: unit test
    def _wait_for_job(self, job_id: str, timeout: int, polling_interval: int) -> str:
        """Block until a batch job is finished, aborted or reaches timeout.

        In the event that the timeout is reached, it will also try to abort the job on Salesforce.

        Args:
            job_id (str): ID of job to wait for
            timeout (int): Maximum amount in seconds to wait for.
            polling_interval (int): Polling interval time in seconds when waiting for job
                to complete.

        Raises:
            exceptions.ProgrammingError: raised when trying to wait for a job that is in `Open`
                state. `Open` state means the job is waiting to receive data.
            exceptions.TimeoutError: raised when the specified timeout is reached.
        """

        curr_state = self.get_job_state(job_id)

        if curr_state == "Open":
            raise exceptions.ProgrammingError(
                f"Cannot wait for job {job_id}: job is currently waiting for data to be uploaded."
            )

        t0 = time.time()

        # loop while job is queued or in progress
        while curr_state in ("UploadComplete", "InProgress"):
            if int(time.time() - t0) > timeout:
                try:
                    # abort job if timeout was reached
                    self._abort_job(job_id)
                finally:
                    # always raise an exception regardless whether aborting the job succeeds or not
                    raise exceptions.TimeoutError(
                        f"Timeout reached after {timeout} seconds while waiting for job {job_id} "
                        f"(job state: {curr_state})"
                    )

            time.sleep(polling_interval)

            curr_state = self.get_job_state(job_id)

        return curr_state

    def _upload_job_data(self, job_id: str, data: str) -> None:
        """PUT data to be processed by the job.

        This will perform a PUT request that only has a response body if the request fails.
        Salesforce internally will split this data into batches.

        https://help.salesforce.com/articleView?id=monitoring_async_api_jobs_details.htm&type=5

        Args:
            job_id (str): ID of the job to PUT data onto.
            data (str): raw CSV data to be posted.

        Raises:
            exceptions.ResourceQueryError: raised when an error occurs when trying to PUT data.
        """

        # PUT csv data onto a job batch
        batch_result = self.client.jobs.ingest.batches(job_id=job_id, csv_file=data.encode("utf-8"))

        if batch_result[1].status != 201:  # 201 Created
            try:
                # if something goes wrong, abort the job
                self._abort_job(job_id)
            finally:
                raise exceptions.ResourceQueryError(
                    f"Unexpected error while posting data to Salesforce Bulk API ingest job. "
                    f"Response code: {batch_result[1].status}. "
                    f"Response: {batch_result[0]}. "
                    f"Reasons: {', '.join([e.reason for e in batch_result[1].exceptions]) or None}"
                )

        # set job state to UploadComplete
        self._set_job_state(job_id, "UploadComplete")

    def _abort_job(self, job_id: str) -> None:
        """Abort a job. Set job state to `"Aborted"`.

        Args:
            job_id (str): ID of job to be aborted
        """

        curr_state = self.get_job_state(job_id)

        # can't abort a job that's in a final state
        if curr_state not in self._SF_JOB_FINAL_STATES:
            self._set_job_state(job_id, "Aborted")

    def get_job_state(self, job_id: str) -> str:
        """Fetch current job state.

        Args:
            job_id (str): ID of job to fetch state from

        Returns:
            str: current job state. One of `"Open"`, `"UploadComplete"`, `"Aborted"`,
                `"JobComplete"`, `"Failed"`.
        """

        job_info = self.get_job_info(job_id)

        return job_info["state"]

    def get_job_failures(self, job_id: str) -> str:
        """
        The SalesforcePy is not working to fetch failures in batch jobs.
        Here we get a sample request with proper headers and formatted url to recreate the "get failures request".

        @see: https://developer.salesforce.com/docs/atlas.en-us.api_asynch.meta/api_asynch/get_job_failed_results.htm
        """
        request = self.client.jobs.ingest.get(job_id=job_id, failures=True)[1]
        response = requests.get(url=request.get_request_url(), headers=request.get_headers())

        reader = csv.reader(response.content.decode("utf-8").splitlines())
        header = next(reader)
        id_index = header.index("sf__Id")
        error_index = header.index("sf__Error")

        for line in reader:
            yield {"sf__Id": line[id_index], "sf__Error": line[error_index]}

    def _set_job_state(self, job_id: str, state: str) -> None:
        """Sets the state of a given job to the specified state.

        Args:
            job_id (str): ID of job to set state
            state (str): state to be set. One of `"Open"`, `"UploadComplete"`, `"Aborted"`,
                `"JobComplete"`, `"Failed"`.

        Raises:
            exceptions.ProgrammingError: raised when trying to set job state to an invalid value.
            exceptions.ResourceQueryError: raised when the operation has an unsuccessful status
                code.
        """

        if state not in self._SF_JOB_STATES:
            raise exceptions.ProgrammingError(f"Attempting to set job state to an invalid value ({state}).")

        # attempt to update job state
        update_result = self.client.jobs.ingest.update(job_id=job_id, state=state)

        if update_result[1].status != 200:  # 200 OK
            raise exceptions.ResourceQueryError(
                f"Error setting Salesforce Bulk API job state to {state}. "
                f"Response code: {update_result[1].status}. "
                f"Response: {update_result[0]}. "
                f"Reasons: {', '.join([e.reason for e in update_result[1].exceptions]) or None}"
            )
