# Python Standard Library
import logging
import time
from collections.abc import Generator
from functools import cached_property

# Third Party Dependencies
import boto3

# Baku Dependencies
from baku.exceptions import QueryError, TimeoutError
from baku.handlers.db import DBHandlerInterface


class AthenaHandler(DBHandlerInterface):
    driver: str = "Athena"
    workgroup: str = "dwh_baku_wg"
    QUERY_TIMEOUT: int = 1200

    def __init__(
        self,
        *args,
        logger: logging.Logger | None = None,
        **kwargs,
    ):
        super().__init__(*args, **kwargs)
        self.catalog = kwargs.get("catalog")
        self.database = kwargs.get("database")
        self.logger = logger if logger else logging.getLogger(__name__)
        self.labels = {}

    def connect(self):
        pass

    def close(self):
        self.client.close()

    @cached_property
    def client(self):
        return boto3.client(
            "athena", region_name=self.kwargs.get("aws_region"), endpoint_url=self.kwargs.get("endpoint_url")
        )

    def update_labels(self, **kwargs):
        for k, v in kwargs.items():
            self.labels[k] = v
        return self.labels

    def _chunkify(self, chunksize: int, query_execution_id: str) -> Generator[tuple[str]]:
        self.logger.info("Starting to fetch the query results")
        results_paginator = self.client.get_paginator(
            "get_query_results",
        )
        page_iterator = results_paginator.paginate(QueryExecutionId=query_execution_id, MaxResults=chunksize)
        for page in page_iterator:
            for row in page["ResultSet"]["Rows"]:
                values = tuple(col.get("VarCharValue") for col in row["Data"])
                yield values

    def _wait_for_query_execution(self, query_execution_id: str, timer: int = 5, timeout: int | None = None):
        started = time.time()
        if not timeout:
            timeout = self.QUERY_TIMEOUT
        while True:
            query_status = self.client.get_query_execution(QueryExecutionId=query_execution_id)
            status = query_status["QueryExecution"]["Status"]
            state, state_change_reason = status["State"], status.get("StateChangeReason")

            if state in ["SUCCEEDED", "FAILED", "CANCELLED"]:
                self.logger.info(f"Query has finished the execution with state: {state}")
                return state, state_change_reason

            self.logger.info(f"Query is still running, waiting for {timer} seconds...")
            time.sleep(timer)

            if time.time() - started > timeout:
                raise TimeoutError(f"The query execution exceeded an expected timeout of {timeout} seconds")

    def execute(
        self, query: str, statement_timeout: int | None = None, transactional_mode: bool = False, chunksize: int = 1000
    ) -> Generator[tuple[str]]:

        self.logger.debug("AthenaHandler execute method called")
        if not query:
            raise ValueError(f"The query: {query} is empty, nothing to execute")
        if chunksize > 1000:
            raise ValueError("The batch size in athena can't exceed 1000")

        query_context = {}
        if self.catalog:
            query_context["Catalog"] = self.catalog
        if self.database:
            query_context["Database"] = self.database

        try:
            # 1. trigger the query
            resp = self.client.start_query_execution(
                QueryString=query, WorkGroup=self.workgroup, QueryExecutionContext=query_context
            )
            query_execution_id = resp["QueryExecutionId"]

            # 2. wait for execution
            state, state_change_reason = self._wait_for_query_execution(
                query_execution_id, timer=5, timeout=statement_timeout
            )

            self.logger.info(f"Query execution state: {state}, {state_change_reason}")

            # 3. Fetch query results if succeeded
            if state == "SUCCEEDED":
                return self._chunkify(chunksize, query_execution_id)
            else:
                self.logger.error(f"Query finished with {state=}, {state_change_reason=}")
                raise QueryError(f"Query finished without success: {state_change_reason}")

        except self.client.exceptions.InvalidRequestException as e:
            self.logger.exception("Something is wrong in query request", exc_info=e)
            raise e

        except self.client.exceptions.InternalServerException as e:
            self.logger.exception("Error on the server side", exc_info=e)
            raise e

        except self.client.exceptions.TooManyRequestsException as e:
            self.logger.exception("Too many requests to athena", exc_info=e)
            raise e
        finally:
            self.close()
