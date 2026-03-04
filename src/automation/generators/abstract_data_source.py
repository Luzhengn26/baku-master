# Python Standard Library
from abc import ABC, abstractmethod
from logging import Logger

# Baku Dependencies
from api.logger import get_logger

automation_logger = get_logger("api")


class AbstractDataSource(ABC):
    """
    Abstract class for every interaction with the various data sources
    """

    SOURCE_TYPE = ""

    def __init__(self, logger: Logger = automation_logger):
        self.logger = logger

    @property
    @abstractmethod
    def source_object_name(self) -> str:
        """
        Returns the name of the pipeline
        """

    @abstractmethod
    def get_primary_key_columns(self) -> list[str]:
        """
        Get the primary keys in the specified source
        """

    @abstractmethod
    def get_columns(self) -> list[dict[str, str | int]]:
        """
        Get the data related to the columns in the specified source table, if it exists
        """

    @abstractmethod
    def cast_column_data_type_to_redshift(self, column_data: dict[str, str | int]) -> str:
        """
        Cast datatype to Redshift
        """

    def column_data_formatter(self, columns_data: list[dict[str, str | int]]) -> list[dict[str, str | int]]:

        max_column_name_length = max([19] + [len(c["column_name"]) for c in columns_data])

        return [
            {
                "column_name": column["column_name"],
                "column_type": self.cast_column_data_type_to_redshift(column),
                "column_default": column["column_default"],
                "column_indent": max_column_name_length - len(column["column_name"]),
            }
            for column in columns_data
        ]
