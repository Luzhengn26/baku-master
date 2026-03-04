# Python Standard Library
import logging
import time
import traceback
import uuid
from abc import ABC, abstractmethod
from datetime import UTC, datetime

# Baku Dependencies
from baku import exceptions, state
from baku.handlers.db import RDBHandlerInterface
from baku.handlers.secrets import SecretsHandlerInterface
from baku.logger import wrap_logger


class JobInterface(ABC):
    """Job interface with common logic for all jobs.

    A job shouldn't be responsible for handling exceptions beyond raising the exception itself.
    If a job fails due to any reason, such as not being able to connect to a database, it updates
    it's state to state.FAILED and returns a result object with the failed state and exception
    for the Pipeline to handle. This logic is implemented in the run() method in this interface.

    Q: How much state do we want to have inside a Job instance?
    Q: Do we want to manipulate state here? Or maybe in the pipeline scheduler (& then just
    have jobs be as atomic as possible with zero state)?
    """

    # schema must be defined by the job class
    schema: dict

    def __init__(
        self,
        name: str,
        pipeline_id: str,
        pipeline_name: str,
        pipeline_lock_key: str,
        params: dict,
        env_config: dict,
        secrets_handler: SecretsHandlerInterface,
        metadata_handler: RDBHandlerInterface,
        logger: logging.LoggerAdapter,
        pipeline_base_directory: str,
        id: str | None = None,
    ):
        self.type: str
        self.id = id or str(uuid.uuid4())
        self.created = int(time.time() * 1e6)
        self.pipeline_id = pipeline_id
        self.pipeline_name = pipeline_name
        self.pipeline_lock_key = pipeline_lock_key
        self.params = params
        self.env_config = env_config
        self.name = name
        self.exception = None
        self.secrets_handler = secrets_handler
        self.metadata_handler = metadata_handler
        self.event_info = {}
        self.metrics = {}
        self.pipeline_base_directory = pipeline_base_directory

        # setup contextualized job logger, adding job_id, job_name and context
        self.logger = wrap_logger(logger, context=self.__class__.__module__, job_id=self.id, job_name=self.name)

        self._update_job_state(state.NOT_STARTED)

    def _update_job_state(self, state: state.BakuState):
        self.logger.debug(f"Setting job state to {state} (event_info: {self.event_info})")

        stmt, vars = self._build_event_log_statement(state)

        # if pushing an event to the metadata store fails, the pipeline also fails.
        # the reason for this has been discussed in here:
        #   https://number26-jira.atlassian.net/wiki/spaces/DATA/pages/1629325619?focusedCommentId=1630438601#comment-1630438601
        self.metadata_handler.execute(stmt, vars, statement_timeout=None)

        self.state = state

    @abstractmethod
    def _parse_input(self):
        """Perform any logic relevant to parsing received input.

        For example, when downloading a CSV file from an url, authentication, download,
        validation/cleanup would go here.
        """
        pass

    @abstractmethod
    def _run(self):
        """Perform the actual logic of the job itself here.

        This method gets called in the public wrapper run() and should be overwritten when
        using this interface.
        """
        pass

    def _build_result(self) -> dict:
        # TODO: Abstract this into a Result object in the future, supporting maybe even Protobuf
        """Build job result object.

        The result object should always contain *at least* state and result
        as keys, and is what is used for passing input/output between jobs.
        """
        return {
            "pipeline_id": self.pipeline_id,
            "job_id": self.id,
            "job_type": self.type,
            "name": self.name,
            "state": self.state,
            "exception": self.exception,
        }

    def _build_event_log_statement(self, state):
        stmt = """
        INSERT INTO {schema}.{table} (
            id,
            created,
            job_id,
            job_name,
            job_type,
            pipeline_id,
            job_state,
            event_info,
            metrics)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s);
        """.format(
            schema=self.env_config["metadata_schema"], table=self.env_config["metadata_job_table"]
        )

        vars = (
            str(uuid.uuid4()),
            datetime.now(UTC),
            self.id,
            self.name,
            self.type,
            self.pipeline_id,
            state.code,
            self.event_info,
            self.metrics,
        )

        return stmt, vars

    def _update_event_info(self, **kwargs) -> dict:
        """Convenience method used to update a job's event_info.

        If there are conflicting keys, these will be updated.

        Example usage:
            >>> self._update_event_info(rows_processed=1000, rows_failed=10)
        """

        self.logger.debug(f"Updating event_info with {kwargs}")
        self.event_info.update(**kwargs)

    def _update_metrics(self, **kwargs) -> dict:
        """Convenience method used to update a job's metrics.

        If there are conflicting keys, these will be updated.

        Example usage:
            >>> self._update_metrics(run_time=1000)
        """

        self.logger.debug(f"Updating metrics with {kwargs}")
        self.metrics.update(**kwargs)

    def run(self) -> dict:
        """Wrapper method that calls the job's _run() method.

        State and exception handling is abstracted here.
        """
        start_time = time.perf_counter()

        if self.params.get("skip_job", False):
            self.logger.info(f"Skipping job {self.name} (skip_job: True)")
            job_state = state.SKIPPED_INACTIVE
        else:
            job_state = state.IN_PROGRESS
            self._update_job_state(job_state)
            try:
                self.logger.debug("Parsing input")
                self._parse_input()

                self.logger.debug("Executing main logic")
                self._run()

            except Exception as err:
                # always add exception info to event_info
                self._update_event_info(
                    exception_class=str(err.__class__),
                    exception_object=err.__dict__,
                    exception_message=str(err),
                    exception_traceback=traceback.format_exc(),
                )

                # omit exception message from logs when it may contain sensitive info
                if isinstance(err, exceptions.SQLQueryError):
                    err = err.__class__(
                        "Error occurred while trying to execute a query. "
                        "Check 'job_event_log' system table for details.",
                        sql_state=err.sql_state,
                    )

                self.exception = err
                job_state = state.FAILED
            else:
                job_state = state.SUCCESS

        end_time = time.perf_counter()
        self._update_metrics(job_run_time=end_time - start_time)
        self._update_job_state(job_state)
        return self._build_result()
