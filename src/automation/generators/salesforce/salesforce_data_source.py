# Python Standard Library
import os
import re
from functools import cached_property, lru_cache
from logging import Logger
from typing import override

# Third Party Dependencies
from simple_salesforce import Salesforce

# Baku Dependencies
from api.logger import get_logger
from automation.generators import AbstractDataSource
from automation.generators.exceptions import (
    DataSourceConnectionError,
    DataSourceCredentialsError,
    DataSourceException,
    DataSourceMissingFetchColumnException,
    DataSourceMissingPrimaryKeyException,
    DataSourceMissingTable,
)

automation_logger = get_logger("api")


class SalesforceDataSource(AbstractDataSource):
    """
    Class that manages every interaction with the Salesforce data source
    """

    SOURCE_TYPE = "salesforce"
    SF_API_VERSION = "53.0"

    def __init__(
        self,
        table_name: str,
        logger: Logger = automation_logger,
    ):
        super().__init__(logger)
        self.table_name = table_name

        self.sf_client = None

    @property
    def sf(self):
        if self.sf_client is None:
            try:
                return Salesforce(**self._get_db_credentials)
            except Exception as e:
                raise DataSourceConnectionError("Could not connect to Salesforce") from e
        else:
            return self.sf_client

    @property
    def source_object_name(self) -> str:
        return self.table_name

    @cached_property
    def _get_db_credentials(self) -> dict[str, str]:
        credentials = {
            "domain": os.getenv("SF_DOMAIN_PREFIX") or "login",
            "username": os.getenv("SF_USER"),
            "password": os.getenv("SF_PASSWORD"),
            "security_token": os.getenv("SF_SECURITY_TOKEN", ""),
            "consumer_key": os.getenv("SF_CONSUMER_KEY"),
            "consumer_secret": os.getenv("SF_CONSUMER_SECRET"),
            "version": SalesforceDataSource.SF_API_VERSION,
        }

        if not all(credentials.values()):
            raise DataSourceCredentialsError("There are some credentials missing for Salesforce")

        return credentials

    @lru_cache(maxsize=500)  # noqa: B019
    def _probe_salesforce_columns(self) -> list[dict[str, str | int]]:
        """
        Probes the salesforce object metadata to get the columns and their types
        Returns:
            list[dict[str, str | int]]: [{
                                    "name": column_name,
                                    "soapType": salesforce_column_type,
                                    "length": column_length,
                                    ...
                                    }]
        Raises:
            DataSourceMissingTable: If table does not exist
        """
        if not self.source_exists():
            raise DataSourceMissingTable(f"The object {self.source_object_name} does not exist")

        try:
            return getattr(self.sf, self.table_name).describe()["fields"]
        except Exception as exc:
            raise DataSourceException(f"Something unexpected went wrong with  {self.source_object_name} ") from exc

    @lru_cache(maxsize=500)  # noqa: B019
    def get_columns(self) -> list[dict[str, str | int]]:
        """
        Get the data related to the columns in the specified source object.

        Returns:
            list[dict[str, str | int]]: [{
                                    "column_name": column_name,
                                    "column_alias": column_alias,
                                    "column_type": redshift_column_type,
                                    "source_column_type": salesforce_column_type,
                                    "column_length": column_length,
                                    "column_description": column_description,
                                    }]
        Raises:
            DataSourceMissingTable: If table does not exist, exception is raised by _probe_salesforce_columns
        """
        # retrieve attributes metadata form salesforce
        salesforce_columns = self._probe_salesforce_columns()

        # remove columns which's salesforce type begins with "urn:". Those are computed fields using
        # other columns of the table. For example Address would concatinate street, city, state, postal code.
        salesforce_columns = [column for column in salesforce_columns if "urn:" not in column["soapType"]]

        # get a set of columns that resolve to the same alias, for example userId and user_id would
        # would both resolve to user_id and cause column colision in the etl_reporting and public views.
        alias_conflicts = self._get_conflicting_aliases(columns=[x["name"] for x in salesforce_columns])

        columns_data = []

        for sc in salesforce_columns:
            column_alias = self._get_column_alias(sc["name"])
            if column_alias in alias_conflicts:
                column_alias = f"{column_alias}#{sc['name']}"

            column = {
                "column_name": sc["name"],
                "column_alias": column_alias,
                "column_type": None,
                "source_column_type": sc["soapType"].lower(),
                "column_length": sc["length"],
                "column_description": sc["label"],
            }
            columns_data.append(column)

        return self.column_data_formatter(columns_data)

    def _get_conflicting_aliases(self, columns: list[str]) -> set:
        """
        Get the conflicting aliases for the given columns. For example, if we have
        ["UserId", "user_id", "account_id"], we would return {"user_id"}
        Args:
            columns (list[str]): The list of columns to check for conflicts
        Returns:
            set: A set of conflicting aliases
        """
        columns_aliases = [self._get_column_alias(x) for x in columns]
        conflicts = [alias for alias in columns_aliases if columns_aliases.count(alias) > 1]
        return set(conflicts)

    def _get_column_alias(self, column_name: str) -> str:
        """
        Produces an alias based on provided Salesforce column name.
        Since Salesforce columns can be in diverse forms such as Capitalized_Snake_Case, PascalCase,
        excessive use of underscores, CAPITALIZED parts, other mixed weird cases, or all of the above really.

        Args:
            column_name (str): The original column name from Salesforce.

        Returns:
            str: The converted column name in snake_case format.
        """

        # Special case because everything is possible in salesforce
        if column_name == "ETL_updated__pc":
            return "salesforce_etl_updated_pc"

        # Add an underscore between a lowercase/number and an uppercase letter followed by lowercase letters
        alias = re.sub("(.)([A-Z][a-z]+)", r"\1_\2", column_name)
        # Replace double underscores followed by a letter with a single underscore and the letter
        alias = re.sub("__([A-Z]|[a-z])", r"_\1", alias)
        # Add an underscore between a lowercase/number and an uppercase letter
        alias = re.sub("([a-z0-9])([A-Z])", r"\1_\2", alias)
        # Replace any remaining double underscores with a single underscore
        alias = alias.replace("__", "_")

        return alias.lower()

    @lru_cache(maxsize=100)
    def get_primary_key_columns(self) -> list[str]:
        """
        Get the salesforce object primary key, there always happens to be only one though
        Returns:
            list[str]: The primary key columns
        Raises:
            DataSourceMissingTable: If table does not exist, exception is raised by _probe_salesforce_columns
            DataSourceMissingPrimaryKey: If no primary key is found
        """

        fields = self._probe_salesforce_columns()
        primary_keys = [field["name"] for field in fields if field["type"] == "id"]

        if len(primary_keys) == 0:
            raise DataSourceMissingPrimaryKeyException(f"Couldn't determine primary key for {self.source_object_name}")

        return primary_keys

    @lru_cache(maxsize=100)
    def get_fetch_column(self) -> str:
        """
        Get the fetch column for the salesforce object. For Salesforce pipelines we would only consider
        using SystemModstamp. For some "log" tables without SystemModstamp we would use CreatedDate.
        If none of these columns are found, we raise an exception.
        Returns:
            str: The fetch column name
        Raises:
            DataSourceMissingTable: If table does not exist, exception is raised by _probe_salesforce_columns
            DataSourceMissingFetchColumn: If no fetch column is found
        """
        columns = {column["column_name"] for column in self.get_columns()}

        # SystemModstamp takes preceedence (system column)
        for preferred_column in ("SystemModstamp", "CreatedDate"):
            if preferred_column in columns:
                return preferred_column

        raise DataSourceMissingFetchColumnException(
            f"Could not find a known fetch column for {self.source_object_name}"
        )

    @lru_cache(maxsize=100)
    def source_exists(self) -> bool:
        """
        Checks if the given object exists in Salesforce
        Returns:
            bool: True if the object exists, False otherwise
        """
        try:
            _ = getattr(self.sf, self.table_name).describe()["fields"]
            # If we reach this point, the object exists
            self.logger.info(f"The table {self.source_object_name} exists in Salesforce!")
            return True
        except Exception:
            self.logger.error(f"The table {self.source_object_name} does not exist in Salesforce!")
            return False

    @override
    def cast_column_data_type_to_redshift(self, column_data: dict) -> str:
        """
        A character can take up to 4 bytes in Redshift. However, most characters fit 1 Byte. Giving us a bit of
        headroom by allocating 30% more Bytes on top of Salesforce length.
        We're capping the length to 10k Bytes. Longer columns than this should be rather an exception - not a rule.'
        """
        column_type = column_data.get("source_column_type", "")
        column_byte_size = min(int(column_data.get("column_length", 0) * 1.3), 10000)

        match column_type:
            case "xsd:string" | "tns:id":
                redshift_datatype = f"VARCHAR({column_byte_size})"
            case "xsd:boolean":
                redshift_datatype = "BOOLEAN"
            case "xsd:double":
                redshift_datatype = "FLOAT"
            case "xsd:int":
                redshift_datatype = "INT"
            case "xsd:date":
                redshift_datatype = "DATE"
            case "xsd:datetime":
                redshift_datatype = "TIMESTAMP WITH TIME ZONE"
            case _:
                self.logger.info(f"Unknown {column_type} of {column_data['column_name']} defaulting to VARCHAR(10000)")
                redshift_datatype = "VARCHAR(10000)"

        return redshift_datatype

    def column_data_formatter(self, columns_data: dict) -> list[dict[str, str | int]]:
        """
        Prepares the columns data to be used in the SQL templates. Also resolves the source column type to the
        redshift column type. Unless column_type is already set, in which case we don't want to override it.
        -> this can be case during schema evolution when we can no longer retrieve column metadata from salesforce
        but we get them from table's DDL instead.
        """

        max_column_name_length = max([19] + [len(column["column_name"]) for column in columns_data])

        return [
            {
                "column_name": column.get("column_name"),
                "column_alias": column.get("column_alias"),
                "column_type": (
                    self.cast_column_data_type_to_redshift(column)
                    if not column.get("column_type")
                    else column.get("column_type")
                ),
                "column_default": column.get("column_default"),
                "column_indent": max_column_name_length - len(column["column_name"]),
                "column_description": column.get("column_description"),
            }
            for column in columns_data
        ]
