# Python Standard Library
import math
import re
from abc import ABC
from functools import cached_property

# Baku Dependencies
from baku.handlers.catalog import CatalogHandler
from baku.handlers.db import RedshiftHandler
from baku.jobs import JobInterface


class VarcharLengthOptimisationJobInterface(JobInterface, ABC):
    # Merge pattern tables suffixes
    mp_current_suffix = "_current"
    mp_history_suffix = "_history"
    mp_landing_suffix = "_landing"

    def __init__(self, **kwargs):
        super().__init__(**kwargs)

    @cached_property
    def redshift_handler(self) -> RedshiftHandler:
        handler = self.secrets_handler.get_service(service_name=self.service, env_config=self.env_config)
        assert isinstance(handler, RedshiftHandler)
        handler.update_labels(
            app="baku",
            pipeline_name=self.pipeline_name,
            pipeline_id=self.pipeline_id,
            job_name=self.name,
            job_id=self.id,
            **self.db_labels,
        )
        return handler

    @cached_property
    def catalog_handler(self) -> CatalogHandler:
        return CatalogHandler(
            self.env_config,
            self.metadata_handler,
            self.pipeline_name,
            self.pipeline_id,
            self.pipeline_lock_key,
            self.name,
            self.id,
        )

    @staticmethod
    def get_closest_pow2(
        val: int, max_increase: int = 5120, increase_factor: float = 1.5, max_value: int = 65535
    ) -> int:
        """
        Returns the closest power of 2 to provided value multiplied by increase_factor
        Example:
            >>> VarcharLengthOptimisationJobInterface.get_closest_pow2(63, increase_factor=1.2)

            returns 128
        """
        closest_pow2 = min(int(2 ** math.ceil(math.log2(val * increase_factor))), max_value)
        if closest_pow2 - val > max_increase:
            return val + max_increase
        return closest_pow2

    def _get_column_length(self, schema: str, table: str, column: str) -> None | int:
        """Returns a columns varchar length if column exists. Returns None otherwise."""
        column_length_query = f"""
                SELECT character_maximum_length
                FROM information_schema.columns
                WHERE table_schema = '{schema}'
                    AND table_name = '{table}'
                    AND column_name = '{column}';
                """
        if column_length_tup := self.redshift_handler.execute(column_length_query):
            return next(column_length_tup)[0][0]

    def _alter_column_length(
        self,
        schema: str,
        table: str,
        column: str,
        new_max_length: int,
        ddl_max_length: int,
        actual_max_length: int | None,
    ) -> None:
        """
        Performs alterations on columns varchar length and add corresponding records to the baku catalog
        """
        alter_column_query = 'ALTER TABLE {table} ALTER COLUMN "{column}" TYPE VARCHAR({new_varchar_len});'.format(
            table=f'"{schema}"."{table}"',
            column=column,
            new_varchar_len=new_max_length,
        )
        self.logger.info(
            f"Changing the type of the '{column}' column in the {schema}.{table} table "
            f"from VARCHAR({ddl_max_length}) to VARCHAR({new_max_length})"
        )
        self.redshift_handler.execute(alter_column_query, transactional_mode=False)

        self.catalog_handler.write_catalog_entry_without_mapping(
            destination_metadata={
                "catalog_type": "Redshift_Varchar_Lengths",
                "table_schema": schema,
                "table_name": table,
                "column_name": column,
                "original_character_maximum_length": ddl_max_length,
                "applied_character_maximum_length": new_max_length,
                "actual_character_maximum_length": actual_max_length,
            },
            check_pipeline_lock=False,
        )

    @classmethod
    def _get_base_table_name(cls, table_name: str) -> str:
        """Returns a base table name for merge pattern tables"""
        try:
            return re.match(
                rf"(.*?)({cls.mp_current_suffix}|{cls.mp_history_suffix}|{cls.mp_landing_suffix})$", table_name
            ).group(1)
        except AttributeError as exc:
            raise AttributeError(f"Could not extract a base table name from '{table_name}'") from exc
