# Python Standard Library
import logging
from collections import OrderedDict

# Third Party Dependencies
from simple_salesforce import Salesforce

# Baku Dependencies
from baku import exceptions


class SalesforceHandlerV2:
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
        organization_id=None,
        security_token=None,
        domain_prefix=None,
        version="53.0",
    ):
        """
        Handler's constructor initializing connection to to Salesforce.

        Allowe parameter combinations for different auth methods:
            - username
            - password
            - security_token
            - consumer_key

        Or:
            - username
            - password
            - consumer_key
            - domain
        """
        self.logger = logging.getLogger(__name__)

        self.client = Salesforce(
            username=username,
            password=password,
            security_token=security_token,
            organizationId=organization_id,
            client_id="baku",
            consumer_key=consumer_key,
            consumer_secret=consumer_secret,
            domain=domain_prefix,
            version=version,
        )

    def _construct_query(
        self,
        columns,
        entity,
        field_to_fetch_column,
        fetch_start,
        fetch_end,
        max_batch_size,
    ):
        """
        Constructs SalesForce query based on provided parameters.

        Parameters:
            - columns (list): Columns to include in the projection
            - entity (str): SalesForce entity
            - field_to_fetch_column (str): Column in the data source to perform search on. For example "LastModifiedDate"
            - fetch_start (datetime): Extract window lower bound.
            - fetch_end (datetime): Extract window upper bound.
            - max_batch_size (int): Maximum batch size

        Returns:
            - query (str): Constructed query
        """

        fetch_start_formated = fetch_start.strftime("%Y-%m-%dT%H:%M:%S%z")
        fetch_end_formated = fetch_end.strftime("%Y-%m-%dT%H:%M:%S%z")

        query = (
            f"SELECT {', '.join(columns)} "
            + f"FROM {entity} "
            + f"WHERE {field_to_fetch_column} >= {fetch_start_formated} "
            + f"AND {field_to_fetch_column} < {fetch_end_formated} "
            + f"ORDER BY {field_to_fetch_column} "
            + f"LIMIT {max_batch_size}"
        )

        self.logger.debug(f"SalesForce query: {query}")
        return query

    def extract_data(
        self,
        columns,
        entity,
        field_to_fetch_column,
        fetch_start,
        fetch_end,
        max_batch_size,
    ):
        """
        Submits a query to retrive all results from SalesForce.

        Parameters:
            - columns (list): Columns to include in the projection
            - entity (str): SalesForce entity
            - field_to_fetch_column (str): Column to use for extraction window
            - fetch_start (datetime): Datetime with Timezone for extraction window lower bound
            - fetch_end (datetime): Datetime with Timezone for extraction window upper bound
            - max_batch_size (int): Maximum batch size

        Returns:
            - result (list(tuple(**columns))): Record granularity list of dictionaries
        """

        query = self._construct_query(
            columns,
            entity,
            field_to_fetch_column,
            fetch_start,
            fetch_end,
            max_batch_size,
        )

        try:
            self.logger.debug("Starting extracting data from SalesForce")
            done = False
            result = []

            query_function = self.client.query
            kwargs = {"query": query, "include_deleted": True}

            while not done:
                response = query_function(**kwargs)
                records = response["records"]

                # Parse returned dictionary to tuple
                parsed_intermediate_result = self._records_to_list_of_tuples(records)
                result.extend(parsed_intermediate_result)

                # Prepare for the next batch:
                #   - switch query function (use query_more instead of query function)
                #   - set appropriate key arguments
                # Will only be actually used if there's another batch - since we're dealing with thousands
                # of records in a single batch, there's always to be more than one :)
                query_function = self.client.query_more
                kwargs = {"next_records_identifier": response.get("nextRecordsUrl"), "identifier_is_url": True}

                done = response["done"]

            self.logger.info("Finished extracting data from SalesForce")
            return result

        # SalesforceResourceNotFound
        except Exception as exc:
            raise exceptions.QueryError("Querying Salesforce failed.") from exc

    def _records_to_list_of_tuples(self, records: list[OrderedDict]) -> list[tuple]:
        result = []

        # Take values from the records OrderedDict an put them in a single tuple
        # Ignore attributes key containing Salesforce metadata
        for r in records:
            intermediate_result = tuple([v for k, v in r.items() if k != "attributes"])
            result.append(intermediate_result)

        return result

    def probe_table_columns(self, table: str) -> list:
        """Get table's column list from the Salesforce's endpoint"""
        api_response = getattr(self.client, table).describe()

        columns = [column_data["name"] for column_data in api_response["fields"]]

        self.logger.info(f"Found and extracting the following columns: {', '.join(columns)}")

        return columns
