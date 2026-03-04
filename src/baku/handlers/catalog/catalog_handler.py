"""Class to handle all the catalog related functionalities."""

# Python Standard Library
import json
from datetime import datetime
from functools import partial
from itertools import chain
from typing import AnyStr

# Baku Dependencies
from baku import exceptions
from baku.handlers.db import RDBHandlerInterface
from baku.handlers.storage import StorageFileObject


class CatalogHandler:
    def __init__(
        self,
        env_config: dict,
        db_handler: RDBHandlerInterface,
        pipeline_name,
        pipeline_id,
        pipeline_lock_key,
        job_name,
        job_id,
    ):
        self.env_config = env_config

        self.catalog_schema = self.env_config["catalog_schema"]
        self.api_catalog_table = f"{self.catalog_schema}.{self.env_config['api_catalog_table']}"
        self.kinesis_catalog_table = f"{self.catalog_schema}.{self.env_config['kinesis_catalog_table']}"
        self.kafka_catalog_table = f"{self.catalog_schema}.{self.env_config['kafka_catalog_table']}"
        self.s3_catalog_table = f"{self.catalog_schema}.{self.env_config['s3_catalog_table']}"
        self.redshift_copy_table = f"{self.catalog_schema}.{self.env_config['redshift_copy_catalog_table']}"
        self.postgresql_copy_catalog_table = f"{self.catalog_schema}.{self.env_config['postgresql_copy_catalog_table']}"
        self.iceberg_copy_table = f"{self.catalog_schema}.{self.env_config['iceberg_copy_catalog_table']}"
        self.catalog_mapping_table = f"{self.catalog_schema}.{self.env_config['catalog_mapping_table']}"
        self.rdbms_catalog_table = f"{self.catalog_schema}.{self.env_config['rdbms_catalog_table']}"
        self.file_catalog_table = f"{self.catalog_schema}.{self.env_config['file_catalog_table']}"
        self.rdbms_state_table = f"{self.catalog_schema}.{self.env_config['rdbms_state_table']}"
        self.pipeline_lock_table = f"{self.env_config['metadata_schema']}.{self.env_config['metadata_lock_table']}"
        self.job_event_table = f"{self.env_config['metadata_schema']}.{self.env_config['metadata_job_table']}"
        self.run_sql_job_hash_table = f"{self.catalog_schema}.{self.env_config['run_sql_job_hash_table']}"
        self.redshift_varchar_lengths_catalog_table = (
            f"{self.catalog_schema}.{self.env_config['redshift_varchar_lengths_catalog_table']}"
        )
        self.dynamodb_catalog_table = f"{self.catalog_schema}.{self.env_config['dynamodb_catalog_table']}"
        self.data_quality_checks_log_table = f"{self.catalog_schema}.{self.env_config['data_quality_checks_log_table']}"

        self.db_handler = db_handler
        self.pipeline_name = pipeline_name
        self.pipeline_id = pipeline_id
        self.pipeline_lock_key = pipeline_lock_key
        self.job_name = job_name
        self.job_id = job_id

    def commit(self):
        """
        Method allows explicitly commit changes in the catalog if autocommit is disabled
        """
        try:
            self.db_handler.commit()
        except Exception as err:
            self.db_handler.rollback()
            raise exceptions.QueryError(f"Unexpected error committing catalog entries: {err}") from err

    def write_catalog_entry(
        self,
        source_metadata: dict,
        destination_metadata: dict,
        check_pipeline_lock: bool,
        source_ids: list[AnyStr] | None = None,
        label: str | None = None,
        autocommit: bool = True,
    ) -> tuple[bool, list[int], int]:
        """Verbose."""

        if check_pipeline_lock:
            self._check_pipeline_lock()

        # The current setup allows multiple source_ids (can be only one too) to be mapped to a single destination
        # This was implemented for the Redshift copy job that can consume many source files for one output

        # Step 1: write source catalog entries, e.g. kinesis_catalog
        # The ids from entries written to the source catalog are returned to write to the catalog_mapping table
        source_type = source_metadata.get("catalog_type")
        if source_type and not source_ids:
            source_catalog_query, source_query_vars = self.generate_catalog_insert_query(
                source_type, source_metadata, source_type, label
            )
            try:
                result = self.db_handler.execute(query=source_catalog_query, autocommit=False, vars=source_query_vars)
                # need to unpack each tuple already to match type of supplied List[Anystr]
                source_ids = [row[0] for row in chain.from_iterable(result)]
            except Exception as err:
                self.db_handler.rollback()
                raise exceptions.QueryError(f"Unexpected error writing source to catalog: {err}") from err

        # Step 2: write destination catalog entries, e.g. Redshift copy catalog output
        # The id of the destination catalog table will be written to the mapping table
        destination_type = destination_metadata["catalog_type"]
        destination_query, destination_query_vars = self.generate_catalog_insert_query(
            destination_type, destination_metadata, source_type, label
        )

        try:
            result = self.db_handler.execute(query=destination_query, autocommit=False, vars=destination_query_vars)
            destination_id = next(result)[0]
        except Exception as err:
            self.db_handler.rollback()
            raise exceptions.QueryError(f"Unexpected error writing destination to catalog: {err}") from err

        # Step 3: write the mapping between source(s) and destination(s) to catalog_mapping table
        try:
            # only writing N source_id's mapped to a single destination id is supported at the moment
            for source_id in source_ids:
                mapping_query, mapping_query_vars = self.get_catalog_mapping_insert_query(
                    source_type, source_id, destination_type, destination_id
                )
                self.db_handler.execute(query=mapping_query, autocommit=False, vars=mapping_query_vars)
        except Exception as err:
            self.db_handler.rollback()
            raise exceptions.QueryError(f"Unexpected error writing mapping to catalog: {err}") from err

        if autocommit:
            self.commit()

        return True, source_ids, destination_id

    def write_catalog_entry_without_mapping(
        self,
        destination_metadata: dict,
        check_pipeline_lock: bool,
        source_type: str | None = None,
        label: str | None = None,
    ):
        """
        Example:
            RedshiftToFileExportJob -> S3 file
        """
        if check_pipeline_lock:
            self._check_pipeline_lock()
        destination_query, destination_query_vars = self.generate_catalog_insert_query(
            destination_metadata["catalog_type"], destination_metadata, source_type, label
        )
        self.db_handler.execute(query=destination_query, autocommit=True, vars=destination_query_vars)
        return True

    def write_catalog_entry_partitioned_output(
        self,
        source_metadata: dict,
        destination_type: str,
        destination_metadata: list[dict],
        check_pipeline_lock: bool,
        label: str | None = None,
        autocommit: bool = True,
    ):
        """
        (One to Many Jobs)
        Partitioned output means that a single source will be mapped to multiple outputs
        Example:
            RDBMS extracted batch -> 10 files on S3
        """
        if check_pipeline_lock:
            self._check_pipeline_lock()
        source_type = source_metadata["catalog_type"]
        source_catalog_query, source_query_vars = self.generate_catalog_insert_query(
            source_type, source_metadata, source_type, label
        )
        try:
            db_iter = self.db_handler.execute(query=source_catalog_query, autocommit=False, vars=source_query_vars)
            source_id = next(db_iter)[0]
        except Exception as err:
            self.db_handler.rollback()
            raise exceptions.QueryError(f"Unexpected error writing source to catalog: {err}") from err

        # write destination and mapping entry linking to source_id
        for dest in destination_metadata:
            destination_query, destination_query_vars = self.generate_catalog_insert_query(
                destination_type, dest, source_type, label
            )
            try:
                # first write the destination (e.g. output s3 partition)
                db_iter = self.db_handler.execute(
                    query=destination_query, autocommit=False, vars=destination_query_vars
                )
                destination_id = next(db_iter)[0]
                # then write the mapping between source_id above and this destination id
                mapping_query, mapping_query_vars = self.get_catalog_mapping_insert_query(
                    source_type, source_id, destination_type, destination_id
                )
                self.db_handler.execute(query=mapping_query, autocommit=False, vars=mapping_query_vars)
            except Exception as err:
                self.db_handler.rollback()
                raise exceptions.QueryError(
                    f"Unexpected error writing destination and mapping to catalog: {err}"
                ) from err

        if autocommit:
            self.commit()

        return True

    def _check_pipeline_lock(self):
        """Verbose."""
        try:
            lock_query = f"""
                SELECT pipeline_id::text
                FROM {self.pipeline_lock_table}
                WHERE pipeline_id = %s
                    AND pipeline_name = %s
                    AND lock_key = %s
                FOR UPDATE NOWAIT;
            """
            result = self.db_handler.execute(
                query=lock_query,
                autocommit=False,
                vars=(self.pipeline_id, self.pipeline_name, self.pipeline_lock_key),
            )
            pipeline_lock = next(result)[0]  # this will raise a StopIteration error if the lock is not found
        except Exception as err:
            self.db_handler.rollback()
            raise exceptions.PipelineLockError(f"Error fetching lock table data {err}") from err
        if (str(self.pipeline_id) != pipeline_lock[0]) or len(pipeline_lock) != 1:
            self.db_handler.rollback()
            raise exceptions.PipelineLockError(
                f"Pipeline lock not found, query returned: {pipeline_lock}. Current pipeline_id: {self.pipeline_id}"
            )

    def generate_catalog_insert_query(self, catalog_type, metadata, source_type=None, label=None):
        """
        Verbose.

        Args:
            catalog_type: catalog for which query and query variables will be generated
            metadata: used to construct query variables for particular catalog
            source_type: only used for S3 case to be able to pass null
        Returns: generated query and query variables for insert to catalog
        """

        catalog_insert_mapping = {
            "API": partial(self.get_api_catalog_insert_query, metadata),
            "Kinesis": partial(self.get_kinesis_catalog_insert_query, metadata),
            "Kafka": partial(self.get_kafka_catalog_insert_query, metadata),
            "S3": partial(self.get_s3_catalog_insert_query, metadata, source_type, label),
            "Redshift_Copy": partial(self.get_redshift_copy_catalog_insert_query, metadata),
            "Redshift_Varchar_Lengths": partial(self.get_redshift_varchar_lengths_catalog_insert_query, metadata),
            "Postgresql_Copy": partial(self.get_postgresql_copy_catalog_insert_query, metadata),
            "Iceberg_Copy": partial(self.get_iceberg_copy_catalog_insert_query, metadata),
            "RDBMS": partial(self.get_rdbms_catalog_insert_query, metadata),
            "File": partial(self.get_file_catalog_insert_query, metadata, source_type, label),
            "DynamoDB": partial(self.get_dynamodb_catalog_insert_query, metadata),
            "DataQuality": partial(self.get_data_quality_checks_log_insert_query, metadata),
        }

        query, vars = catalog_insert_mapping[catalog_type]()

        return query, vars

    def run_query(
        self,
        query: str,
        query_variables: tuple | dict | None = None,
        first_result_only: bool = False,
        autocommit: bool = True,
    ):
        """
        Run query to fetch data from the catalog.

        Returns a tuple (first_result_only=True) or list of tuples.
        Jobs using the catalog handler should use either of these only for fetching data from the catalog
        """
        try:
            db_iter = self.db_handler.execute(query, autocommit=autocommit, vars=query_variables)
            if first_result_only:
                # there are a few cases where we just want one column from the first row from a catalog table
                # for max / limit 1 queries
                try:
                    query_result = next(db_iter)[0]
                except StopIteration:
                    query_result = None
                except Exception as err:
                    raise err
            else:
                query_result = list(chain.from_iterable(db_iter))
        except Exception as err:
            raise exceptions.QueryError(f"Unexpected error fetching data from catalog: {err}") from err
        return query_result

    def read_last_kinesis_sequence_number(self, stream_name: str, shard_id: str):
        """Verbose."""
        query = f"""
            SELECT max(max_sequence_num)
            FROM {self.kinesis_catalog_table}
            WHERE pipeline_name = %s
                AND job_name = %s
                AND stream_name = %s
                AND shard_id = %s;
        """
        query_variables = (self.pipeline_name, self.job_name, stream_name, shard_id)
        return self.run_query(query=query, query_variables=query_variables, first_result_only=True)

    def get_last_kafka_committed_partition_offset(self, topic: str, group_id: str) -> tuple[list[dict]] | None:
        # TODO Add test
        """Method returns latest committed offsets information for topic and pipeline / job name"""
        query = f"""
            SELECT partition_offset
            FROM {self.kafka_catalog_table}
            WHERE pipeline_name = %s
                AND job_name = %s
                AND topic = %s
                AND entity_type = 'consumer'::kafka_entity_type
                AND entity_id = %s
            ORDER BY id DESC
            LIMIT 1;
        """
        query_variables = (
            self.pipeline_name,
            self.job_name,
            topic,
            group_id,
        )
        return self.run_query(query=query, query_variables=query_variables, first_result_only=True)

    def get_s3_files_to_process(
        self,
        source_pipeline_name: str | list[str],
        source_job_name: list[str],
        max_files_per_batch: int,
        label: str | None = None,
        max_records_per_batch: int | None = None,
        source_file_filter: str | None = None,
        max_file_age_days: int | None = None,
    ):
        """
        Get unprocessed files from catalog for the current pipeline to process.

        Queries the catalog tables to find files that have been created by upstream jobs
        but not yet processed by the current job. Uses a LEFT JOIN to identify unprocessed
        files based on the catalog_mapping table.

        Args:
            source_pipeline_name:     look up source pipeline by `pipeline_name` in the catalog to find files to process
            source_job_name:          look up source pipeline by `job_name` in the catalog to find files to process
            max_files_per_batch:      the maximum number of files to include in the batch
            label                     OPTIONAL the label of the entry in s3 catalog inserted by the job at a previous stage
            max_records_per_batch     OPTIONAL the maximum records from 'metadata field' to be processed
            max_file_age_days         OPTIONAL maximum age in days for files to process from catalog.
                                      Filters catalog queries by 'updated' timestamp to reduce data scanned.

                                      Performance tradeoff: Setting this reduces read IOPS on high-volume catalogs
                                      but may skip legitimate old files if pipelines fail and recover after the
                                      specified number of days. Recommended values:
                                      - Daily pipelines: 7-30 days
                                      - Less frequent pipelines: 60-90 days
                                      - During backfills/versioning: 9999 days (effectively unlimited)

                                      Default: 30 days if not specified in job params

        Returns: list of records from file catalog with files to process
        """

        # fill optional params if exists
        if max_records_per_batch:
            cumulative_record_limit = f"WHERE cumulative_sum <= {max_records_per_batch}"
        else:
            cumulative_record_limit = ""

        if label:
            label_where_clause = f"AND label = '{label}'"
        else:
            label_where_clause = ""

        if source_file_filter:
            source_file_filter_where_clause = f"AND file_path ~ '{source_file_filter}'"
        else:
            source_file_filter_where_clause = ""

        if max_file_age_days is not None:
            # Apply time-based filtering to reduce catalog table scans and improve query performance.
            # The source uses (max_file_age_days + 1) to provide a 1-day buffer, ensuring we don't
            # miss files that were created near the boundary and might be in-flight during processing.
            #
            # For destination filtering, we use "(destination.updated > threshold OR destination.updated IS NULL)"
            # because:
            # 1. Unprocessed files: destination.updated IS NULL (LEFT JOIN with no match) - we keep these
            # 2. Old processed files: destination.updated < threshold - we filter these out for performance
            # 3. Recent processed files: destination.updated > threshold - we keep these for duplicate detection
            #
            # This approach is superior to no destination filter because PostgreSQL can optimize it using
            # partial indexes and null bitmap scans, significantly improving query performance on large
            # catalog tables while maintaining correctness.
            non_processed_files_updated_where_clause = (
                f"AND source.updated > current_timestamp - INTERVAL '{max_file_age_days+1} days' "
                f"AND (destination.updated > current_timestamp - INTERVAL '{max_file_age_days} days' "
                f"OR destination.updated IS NULL)"
            )
            s3_catalog_updated_where_clause = f"AND updated > current_timestamp - INTERVAL '{max_file_age_days} days'"
        else:
            non_processed_files_updated_where_clause = ""
            s3_catalog_updated_where_clause = ""

        if isinstance(source_pipeline_name, list):
            source_pipelines_str = "', '".join(source_pipeline_name)
        else:
            source_pipelines_str = source_pipeline_name

        try:
            # We want this to fail in the case a string passed in
            # The query would still run but would be wrong
            assert isinstance(source_job_name, list)
            # Outer quotes are in query below
            source_job_name_str = "', '".join(source_job_name)
        except Exception as err:
            raise Exception(f"Could not format source job list to query string: {source_job_name}") from err

        query = f"""
            WITH not_processed_files AS (
                SELECT
                    source.destination_id,
                    source.updated
                FROM {self.catalog_mapping_table} source
                LEFT JOIN {self.catalog_mapping_table} destination
                    ON destination.source_id = source.destination_id
                    AND destination.pipeline_name = %(pipeline_name)s
                    AND destination.job_name = %(job_name)s
                WHERE source.pipeline_name IN ('{source_pipelines_str}')
                    AND source.job_name IN ('{source_job_name_str}')
                    AND destination.id IS NULL
                    {non_processed_files_updated_where_clause}
            ),

            all_pipeline_and_dependent_jobs_files AS (
                SELECT
                    id,
                    bucket,
                    file_path,
                    updated,
                    COALESCE((metadata->>'num_records')::BIGINT, 0) AS num_records,
                    metadata->>'fetch_end' AS fetch_end,
                    metadata->>'format' AS format,
                    metadata->>'content_length' AS content_length,
                    batch_id,
                    is_active,
                    pipeline_name,
                    job_name
                FROM {self.s3_catalog_table}
                WHERE pipeline_name IN ('{source_pipelines_str}')
                    AND job_name IN ('{source_job_name_str}')
                    {source_file_filter_where_clause}
                    {s3_catalog_updated_where_clause}
                    {label_where_clause}
            ),

            qualifying_files_for_this_batch AS (
                SELECT
                    all_files.id,
                    all_files.bucket,
                    all_files.file_path,
                    SUM(all_files.num_records) OVER (ORDER BY all_files.updated) AS cumulative_sum,
                    all_files.batch_id,
                    npf.updated,
                    all_files.fetch_end,
                    all_files.format,
                    all_files.content_length
                FROM not_processed_files npf
                JOIN all_pipeline_and_dependent_jobs_files all_files
                    ON all_files.id = npf.destination_id
                    AND all_files.is_active = True
                ORDER BY all_files.updated ASC
                LIMIT {max_files_per_batch}
            )
            SELECT id,
                bucket,
                file_path,
                cumulative_sum::BIGINT AS cumulative_sum,
                batch_id,
                updated,
                fetch_end,
                format,
                content_length
            FROM qualifying_files_for_this_batch
            {cumulative_record_limit}
            ORDER BY updated ASC;
        """
        query_variables = {
            "pipeline_name": self.pipeline_name,
            "job_name": self.job_name,
        }

        return self.run_query(query=query, query_variables=query_variables)

    def get_unconfirmed_redshift_copies(self) -> tuple:
        """
        Check for Redshift copy jobs that were not confirmed

        There can be multiple batch_ids per redshift_copy_catalog.id in this query
        """
        query = f"""
            SELECT
                rs.id,
                rs.pipeline_id,
                rs.pipeline_name,
                rs.copy_status,
                rs.manifest_url,
                s3.batch_id,
                COALESCE((s3.metadata->>'num_records')::BIGINT, 0::BIGINT) AS "num_records"
            FROM {self.redshift_copy_table} rs
            JOIN {self.catalog_mapping_table} mp
                ON rs.id = mp.destination_id
                AND mp.destination_type = 'Redshift_Copy'
            JOIN {self.s3_catalog_table} s3
                ON mp.source_id =  s3.id
                AND mp.source_type = 'S3'
            WHERE rs.copy_status = 'UNCONFIRMED'
                AND rs.pipeline_name = %s
                AND rs.job_name = %s ;
        """
        query_variables = (self.pipeline_name, self.job_name)
        return self.run_query(query, query_variables)

    def get_unconfirmed_postgresql_copy_entries(self):
        """
        Check for Postgresql copy jobs that were not confirmed
        """
        query = f"""
            SELECT
                pgc.id,
                pgc.pipeline_id,
                pgc.pipeline_name,
                pgc.copy_status,
                s3.batch_id,
                COALESCE((s3.metadata->>'num_records')::BIGINT, 0::BIGINT) AS "num_records"
            FROM {self.postgresql_copy_catalog_table} pgc
            JOIN {self.catalog_mapping_table} mp
                ON pgc.id = mp.destination_id
                AND mp.destination_type = 'Postgresql_Copy'
            JOIN {self.s3_catalog_table} s3
                ON mp.source_id =  s3.id
                AND mp.source_type = 'S3'
            WHERE pgc.copy_status = 'UNCONFIRMED'
                AND pgc.pipeline_name = %s
                AND pgc.job_name = %s ;
        """
        query_variables = (self.pipeline_name, self.job_name)
        return self.run_query(query, query_variables)

    def delete_unconfirmed_postgresql_copy_entries(self, postgresql_catalog_ids: tuple, check_pipeline_lock: bool):
        """Delete the unconfirmed catalog entry from relevant places using the id of Postgres Copy Catalog table."""
        if check_pipeline_lock:
            self._check_pipeline_lock()
        query = f"""
            DELETE FROM {self.catalog_mapping_table}
            WHERE pipeline_name = %(pipeline_name)s
                AND job_name = %(job_name)s
                AND destination_id in %(ids)s
                AND destination_type = 'Postgresql_Copy';

            DELETE FROM {self.postgresql_copy_catalog_table}
            WHERE pipeline_name = %(pipeline_name)s
                AND job_name = %(job_name)s
                AND copy_status = 'UNCONFIRMED'
                AND id in %(ids)s
            RETURNING id;
        """
        query_variables = {
            "pipeline_name": self.pipeline_name,
            "job_name": self.job_name,
            "ids": postgresql_catalog_ids,
        }
        return self.run_query(query, query_variables=query_variables, autocommit=True)

    def set_postgresql_copy_catalog_job_to_confirmed(self, num_records_copied: int, check_pipeline_lock: bool):
        """Confirm status of Postgres copies after copy has run."""
        if check_pipeline_lock:
            self._check_pipeline_lock()
        query = f"""
            UPDATE {self.postgresql_copy_catalog_table}
            SET
                copy_status = 'CONFIRMED',
                num_records_copied = %s,
                confirmed_at = current_timestamp
            WHERE copy_status = 'UNCONFIRMED'
                AND pipeline_name = %s
                AND job_name = %s
                AND pipeline_id = %s
                AND job_id = %s
            RETURNING id;
        """
        query_variables = (
            num_records_copied,
            self.pipeline_name,
            self.job_name,
            self.pipeline_id,
            self.job_id,
        )
        return self.run_query(query, query_variables)

    def set_redshift_catalog_job_to_confirmed(self, copy_id: str, num_records_copied: int, check_pipeline_lock: bool):
        """Confirm status of Redshift copies after copy has run."""
        if check_pipeline_lock:
            self._check_pipeline_lock()
        query = f"""
            UPDATE {self.redshift_copy_table}
            SET
                copy_status = 'CONFIRMED',
                copy_id = %s,
                num_records_copied = %s,
                confirmed_at = current_timestamp
            WHERE copy_status = 'UNCONFIRMED'
                AND pipeline_name = %s
                AND job_name = %s
                AND pipeline_id = %s
                AND job_id = %s
            RETURNING id, manifest_url;
        """
        query_variables = (
            copy_id,
            num_records_copied,
            self.pipeline_name,
            self.job_name,
            self.pipeline_id,
            self.job_id,
        )
        return self.run_query(query, query_variables)

    def delete_unconfirmed_redshift_copy_entries(self, redshift_catalog_ids: tuple, check_pipeline_lock: bool):
        """Delete the unconfirmed catalog entry from relevant places using the id of Redshift Catalog table."""
        if check_pipeline_lock:
            self._check_pipeline_lock()
        query = f"""
            DELETE FROM {self.catalog_mapping_table}
            WHERE pipeline_name = %(pipeline_name)s
                AND job_name = %(job_name)s
                AND destination_id in %(ids)s
                AND destination_type = 'Redshift_Copy';

            DELETE FROM {self.redshift_copy_table}
            WHERE pipeline_name = %(pipeline_name)s
                AND job_name = %(job_name)s
                AND copy_status = 'UNCONFIRMED'
                AND id in %(ids)s
            RETURNING id;
        """
        query_variables = {"pipeline_name": self.pipeline_name, "job_name": self.job_name, "ids": redshift_catalog_ids}
        return self.run_query(query, query_variables=query_variables, autocommit=True)

    def read_last_fetch_end_value(self, schema_name: str, table_name: str, fetch_type: str, default_value: str):
        """Get last fetch end."""
        # all of this casting is so strings get properly converted to timestamps or integers and then coalesced with a default value
        # TODO: consider ordering by id
        # TODO: join to the mapping table
        query = f"""
            SELECT
                COALESCE(MAX(fetch_end::{fetch_type}), {default_value}::{fetch_type})::{fetch_type}
            FROM {self.rdbms_catalog_table}
            WHERE pipeline_name = %s
                AND job_name = %s
                AND schema_name = %s
                AND table_name = %s;
        """
        query_variables = (self.pipeline_name, self.job_name, schema_name, table_name)
        return self.run_query(query, query_variables, first_result_only=True)

    def read_last_fetch_end_value_rdbms_audit_log(
        self, schema_name: str, table_name: str, fetch_end_column: str = "fetch_end"
    ) -> tuple[datetime | int, int | None]:
        """
        Get the last fetch_end
        Requires the casts to `fetch_type` because fetch_values are stored as strings
        Args:
            schema_name: schema of extracted table. E.g. `auditing`
            table_name:  name of extracted table. E.g. `audit_log_dml`
            fetch_type:  type of the `fetch_column` E.g. timestamptz
            default_value: default start value E.g. "2015-01-01 00:00:00+00"
        Returns: A tuple containing (fetch_value, last_catalog_entry_id)
        """

        fetch_type_filter = " "
        if fetch_end_column == "fetch_end":
            fetch_type_filter = "AND fetch_type = 'partition_date, event_id'"

        query = f"""
            WITH catalog_data_raw AS (
                SELECT  rdbms.{fetch_end_column} AS fetch_end
                FROM {self.rdbms_catalog_table} rdbms
                WHERE rdbms.pipeline_name = %(pipeline_name)s
                    AND rdbms.job_name = %(job_name)s
                    AND rdbms.schema_name = %(schema_name)s
                    AND rdbms.table_name = %(table_name)s
                    {fetch_type_filter}
                ORDER BY rdbms.id DESC
                LIMIT 1
            ), fetch_end_as_jsonb AS (
                SELECT fetch_end::JSONB
                FROM catalog_data_raw
            ), state_data as (
                SELECT fetch_end::JSONB AS fetch_end
                FROM {self.rdbms_state_table}
                WHERE pipeline_name = %(pipeline_name)s
                    AND job_name = %(job_name)s
                LIMIT 1
            ), catalog_unnested AS (
                SELECT unp
                FROM fetch_end_as_jsonb, jsonb_array_elements(fetch_end) as t(unp)
                ORDER BY (unp->>'partition')::DATE
            ), state_unnested AS (
                SELECT unp
                FROM state_data, jsonb_array_elements(fetch_end) as t(unp)
                ORDER BY (unp->>'partition')::DATE
            )
                SELECT
                    (unp->>'partition')::DATE AS partition_date,
                    (unp->>'event_id')::BIGINT as event_id
                FROM catalog_unnested
                UNION ALL
                SELECT
                    (unp->>'partition')::DATE AS partition_date,
                    (unp->>'event_id')::BIGINT as event_id
                FROM state_unnested
                ORDER BY 1 DESC, 2 DESC
                LIMIT 1;
        """
        query_variables = {
            "pipeline_name": self.pipeline_name,
            "job_name": self.job_name,
            "schema_name": schema_name,
            "table_name": table_name,
        }
        return self.run_query(query, query_variables, first_result_only=True)

    def read_last_rdbms_catalog_entry_job_type(self):
        """migration logic for ExtractPostgreSQLTableJob -> ExtractPostgreSQLAuditLogJob"""
        query = f"""
            SELECT
                job_type
            FROM {self.job_event_table}
            WHERE job_id = (
                SELECT job_id
                FROM {self.rdbms_catalog_table} c
                WHERE c.pipeline_name = %(pipeline_name)s
                    AND c.job_name = %(job_name)s
                ORDER by id desc
                LIMIT 1
            )
                AND job_state = 200
            LIMIT 1
        """
        query_variables = {
            "pipeline_name": self.pipeline_name,
            "job_name": self.job_name,
        }
        return self.run_query(query, query_variables, first_result_only=True)

    def update_rdbms_state(self, fetch_end: str):
        """Insert or update the rdbms catalog fetch end search. Only called when no new data is found
        Args:
            fetch_end: the value to persist
        Returns:
        """
        self._check_pipeline_lock()
        query = f"""
            INSERT INTO {self.rdbms_state_table} (
                pipeline_name,
                job_name,
                fetch_end
            )
            VALUES (
                %(pipeline_name)s,
                %(job_name)s,
                %(fetch_end)s
            )
            ON CONFLICT (pipeline_name, job_name) DO UPDATE
            SET fetch_end = EXCLUDED.fetch_end
        """
        query_variables = {
            "pipeline_name": self.pipeline_name,
            "job_name": self.job_name,
            "fetch_end": fetch_end,
        }
        return self.run_query(query, query_variables)

    def get_all_extracted_files(self, label: str | None = None) -> list[StorageFileObject]:
        """Get files and their last hashes/mtime already fetched by file extract job."""

        label_where_clause = f"AND label = '{label}'" if label is not None else ""

        query = f"""
        WITH cte AS (
            SELECT
                file_uri,
                file_hash,
                file_mtime,
                ROW_NUMBER() OVER (PARTITION BY file_uri ORDER BY updated DESC) AS rn
            FROM {self.file_catalog_table}
            WHERE pipeline_name = '{self.pipeline_name}'
                AND job_name = '{self.job_name}'
                {label_where_clause}
        )

        SELECT
            file_uri,
            file_hash,
            file_mtime
        FROM cte
        WHERE rn = 1;
        """

        return [StorageFileObject(*record) for record in self.run_query(query)]

    def update_file_catalog_mtime(self, file_obj: StorageFileObject, label: str | None = None):
        query = f"""
        UPDATE {self.file_catalog_table}
            SET file_mtime = %s
        WHERE id = (
            SELECT MAX(id) AS latest_file_id
            FROM {self.file_catalog_table}
            WHERE pipeline_name = %s
                AND job_name = %s
                AND file_uri = %s
                AND file_hash = %s
                %s
        )
        RETURNING id;
        """

        query_variables = (
            file_obj.file_mtime,
            self.pipeline_name,
            self.job_name,
            file_obj.file_path,
            file_obj.file_hash,
            f"AND label = '{label}'" if label is not None else "",
        )

        return self.run_query(query, query_variables)

    def get_redshift_copy_catalog_insert_query(self, metadata: dict):
        """Verbose."""
        if metadata["catalog_type"] != "Redshift_Copy":
            raise exceptions.InvalidArgumentError(
                f"RedshiftCopy catalog insert method called with wrong type: {metadata['catalog_type']}"
            )
        query = f"""
            INSERT INTO {self.redshift_copy_table} (
                pipeline_name,
                pipeline_id,
                job_name,
                job_id,
                destination_table,
                manifest_url
            ) VALUES (%s, %s, %s, %s, %s, %s) RETURNING id;
        """
        query_variables = (
            self.pipeline_name,
            str(self.pipeline_id),
            self.job_name,
            str(self.job_id),
            metadata["destination_table"],
            metadata["manifest_url"],
        )
        return query, query_variables

    def get_iceberg_copy_catalog_insert_query(self, metadata: dict):
        """Verbose."""
        if metadata["catalog_type"] != "Iceberg_Copy":
            raise exceptions.InvalidArgumentError(
                f"Iceberg_Copy catalog insert method called with wrong type: {metadata['catalog_type']}"
            )
        query = f"""
            INSERT INTO {self.iceberg_copy_table} (
                pipeline_name,
                pipeline_id,
                job_name,
                job_id,
                destination_database,
                destination_table,
                num_records_copied
            ) VALUES (%s, %s, %s, %s, %s, %s, %s) RETURNING id;
        """
        query_variables = (
            self.pipeline_name,
            str(self.pipeline_id),
            self.job_name,
            str(self.job_id),
            metadata["destination_database"],
            metadata["destination_table"],
            metadata["num_records_copied"],
        )
        return query, query_variables

    def get_redshift_varchar_lengths_catalog_insert_query(self, metadata: dict) -> tuple[str, tuple]:
        """Verbose."""
        if metadata["catalog_type"] != "Redshift_Varchar_Lengths":
            raise exceptions.InvalidArgumentError(
                f"Redshift_Varchar_Lengths catalog insert method called with wrong type: {metadata['catalog_type']}"
            )
        query = f"""
            INSERT INTO {self.redshift_varchar_lengths_catalog_table} (
                pipeline_name,
                pipeline_id,
                job_name,
                job_id,
                table_schema,
                table_name,
                column_name,
                original_character_maximum_length,
                applied_character_maximum_length,
                actual_character_maximum_length
            ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s) RETURNING id;
        """
        query_variables = (
            self.pipeline_name,
            str(self.pipeline_id),
            self.job_name,
            str(self.job_id),
            metadata["table_schema"],
            metadata["table_name"],
            metadata["column_name"],
            metadata["original_character_maximum_length"],
            metadata["applied_character_maximum_length"],
            metadata["actual_character_maximum_length"],
        )
        return query, query_variables

    def get_postgresql_copy_catalog_insert_query(self, metadata: dict):
        """Verbose."""
        if metadata["catalog_type"] != "Postgresql_Copy":
            raise exceptions.InvalidArgumentError(
                f"CopyFileToPostgresqlJob catalog insert method called with wrong type: {metadata['catalog_type']}"
            )
        query = f"""
            INSERT INTO {self.postgresql_copy_catalog_table} (
                pipeline_name,
                pipeline_id,
                job_name,
                job_id,
                db_config_name,
                destination_db_name,
                destination_table
            ) VALUES (%s, %s, %s, %s, %s, %s, %s) RETURNING id;
        """
        query_variables = (
            self.pipeline_name,
            str(self.pipeline_id),
            self.job_name,
            str(self.job_id),
            metadata["db_config_name"],
            metadata["destination_db_name"],
            metadata["destination_table"],
        )
        return query, query_variables

    def get_dynamodb_catalog_insert_query(self, metadata: dict):
        if metadata["catalog_type"] != "DynamoDB":
            raise exceptions.InvalidArgumentError(f"Invalid catalog_type '{metadata['catalog_type']}'.")
        query = f"""
            INSERT INTO {self.dynamodb_catalog_table} (
                pipeline_name,
                pipeline_id,
                job_name,
                job_id,
                table_name,
                latest_evaluated_key,
                metadata
            ) VALUES (%s, %s, %s, %s, %s, %s, %s) RETURNING id;
        """
        query_variables = (
            self.pipeline_name,
            str(self.pipeline_id),
            self.job_name,
            str(self.job_id),
            metadata["table_name"],
            metadata["latest_evaluated_key"],
            metadata["metadata"],
        )
        return query, query_variables

    def get_kinesis_catalog_insert_query(self, metadata: dict):
        """Return the prepared query and tuple of variables for the query."""
        if metadata["catalog_type"] != "Kinesis":
            raise exceptions.InvalidArgumentError(
                f"Kinesis catalog insert method called with wrong type: {metadata['catalog_type']}"
            )
        query = f"""
            INSERT INTO {self.kinesis_catalog_table} (
                pipeline_name,
                pipeline_id,
                job_name,
                job_id,
                stream_name,
                shard_id,
                min_sequence_num,
                max_sequence_num,
                num_records
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s) RETURNING id;
        """
        query_variables = (
            self.pipeline_name,
            str(self.pipeline_id),
            self.job_name,
            str(self.job_id),
            metadata["stream_name"],
            metadata["shard_id"],
            metadata["min_sequence_num"],
            metadata["max_sequence_num"],
            metadata["num_records"],
        )
        return query, query_variables

    def get_kafka_catalog_insert_query(self, metadata: dict) -> tuple[str, tuple]:
        """Return the prepared query and tuple of variables for the query."""
        # TODO add test
        if metadata["catalog_type"] != "Kafka":
            raise exceptions.InvalidArgumentError(
                f"Kafka catalog insert method called with wrong type: {metadata['catalog_type']}"
            )

        query = f"""
        INSERT INTO {self.kafka_catalog_table} (
            pipeline_name,
            pipeline_id,
            job_name,
            job_id,
            entity_type,
            entity_id,
            topic,
            partition_offset,
            num_records
        )
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s) RETURNING id;
        """
        query_variables = (
            self.pipeline_name,
            str(self.pipeline_id),
            self.job_name,
            str(self.job_id),
            metadata["entity_type"],
            metadata["entity_id"],
            metadata["topic"],
            json.dumps(metadata["partition_offset"]),
            metadata["num_records"],
        )
        return query, query_variables

    def get_s3_catalog_insert_query(self, metadata: dict, source_type: str, label: str):
        """Verbose."""
        if metadata["catalog_type"] != "S3":
            raise exceptions.InvalidArgumentError(
                f"S3 catalog insert method called with wrong type: {metadata['catalog_type']}"
            )
        query = f"""
            INSERT INTO {self.s3_catalog_table} (
                pipeline_name,
                pipeline_id,
                job_name,
                job_id,
                bucket,
                file_path,
                data_level,
                batch_id,
                metadata,
                source_type,
                label
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s) RETURNING id;
        """
        query_variables = (
            self.pipeline_name,
            str(self.pipeline_id),
            self.job_name,
            str(self.job_id),
            metadata["bucket"],
            metadata["file_path"],
            metadata["data_level"],
            str(metadata["batch_id"]),
            json.dumps(metadata["metadata"]),
            source_type,
            label,
        )
        return query, query_variables

    def get_file_catalog_insert_query(self, metadata: dict, source_type: str, label: str):
        """Verbose."""
        query = f"""
            INSERT INTO {self.file_catalog_table} (
                pipeline_name,
                pipeline_id,
                job_name,
                job_id,
                bucket,
                file_uri,
                file_hash,
                file_mtime,
                batch_id,
                metadata,
                source_type,
                label
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s) RETURNING id;
        """
        query_variables = (
            self.pipeline_name,
            str(self.pipeline_id),
            self.job_name,
            str(self.job_id),
            metadata["bucket"],
            metadata["file_uri"],
            metadata["file_hash"],
            metadata["file_mtime"],
            str(metadata["batch_id"]),
            json.dumps(metadata["metadata"]),
            source_type,
            label,
        )
        return query, query_variables

    def get_rdbms_catalog_insert_query(self, metadata: dict):
        """This method is compatible with
        * ExtractPostgreSQLTableJob
        * ExtractPostgreSQLAuditLogJob
        * ExtractMySQLTableJob
        Args:
            metadata: json serializable dict to insert to jsonb metadata column
        Returns:
        """
        if metadata["catalog_type"] != "RDBMS":
            raise exceptions.InvalidArgumentError(
                f"RDBMS catalog insert method called with wrong type: {metadata['catalog_type']}"
            )
        query = f"""
            INSERT INTO {self.rdbms_catalog_table} (
                pipeline_name,
                pipeline_id,
                job_name,
                job_id,
                schema_name,
                table_name,
                num_records,
                fetch_start,
                fetch_end,
                fetch_type,
                metadata,
                source_latency,
                fetch_end_audit_log_migration)
            VALUES (
                %(pipeline_name)s,
                %(pipeline_id)s,
                %(job_name)s,
                %(job_id)s,
                %(schema_name)s,
                %(table_name)s,
                %(num_records)s,
                %(fetch_start)s,
                %(fetch_end)s,
                %(fetch_type)s,
                %(metadata)s,
                %(source_latency)s,
                %(fetch_end_audit_log_migration)s
            ) RETURNING id;
        """

        query_variables = {
            "pipeline_name": self.pipeline_name,
            "pipeline_id": str(self.pipeline_id),
            "job_name": self.job_name,
            "job_id": str(self.job_id),
            "schema_name": metadata["schema_name"],
            "table_name": metadata["table_name"],
            "num_records": metadata["num_records"],
            "fetch_start": metadata["fetch_start"],
            "fetch_end": metadata["fetch_end"],
            "fetch_type": str(metadata["fetch_type"]),
            "metadata": json.dumps(metadata["metadata"]),
            "source_latency": metadata["source_latency"],
            # only present in ExtractPostgreSQLAuditLogJob
            "fetch_end_audit_log_migration": metadata.get("fetch_end_audit_log_migration", None),
        }
        return query, query_variables

    def get_api_catalog_insert_query(self, metadata: dict):
        """Verbose."""
        if metadata["catalog_type"] != "API":
            raise exceptions.InvalidArgumentError(
                f"API catalog insert method called with wrong type: {metadata['catalog_type']}"
            )
        query = f"""
            INSERT INTO {self.api_catalog_table} (
                pipeline_name,
                pipeline_id,
                job_name,
                job_id,
                url,
                query,
                request_body,
                response_body,
                request_headers,
                response_headers,
                metadata
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s) RETURNING id;
        """
        query_variables = (
            self.pipeline_name,
            str(self.pipeline_id),
            self.job_name,
            str(self.job_id),
            metadata["url"],
            json.dumps(metadata["query"]),
            json.dumps(metadata["request_body"]),
            json.dumps(metadata["response_body"]),
            json.dumps(metadata["request_headers"]),
            json.dumps(metadata["response_headers"]),
            json.dumps(metadata["metadata"]),
        )
        return query, query_variables

    def get_catalog_mapping_insert_query(self, source_type, source_id, destination_type, destination_id):
        """Verbose."""
        query = f"""
        INSERT INTO {self.catalog_mapping_table} (
            pipeline_name,
            pipeline_id,
            job_name,
            job_id,
            source_type,
            source_id,
            destination_type,
            destination_id
        )
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s);
        """
        query_variables = (
            self.pipeline_name,
            self.pipeline_id,
            self.job_name,
            self.job_id,
            source_type,
            source_id,
            destination_type,
            destination_id,
        )
        return query, query_variables

    def get_data_quality_checks_log_insert_query(self, metadata: dict) -> tuple[str, tuple]:
        """
        This method generates an insert query to the DataQuality catalog table in the baku_catalog schema
        """
        if metadata["catalog_type"] != "DataQuality":
            raise exceptions.InvalidArgumentError(f"Invalid catalog_type '{metadata['catalog_type']}'.")

        query = f"""
            INSERT INTO {self.data_quality_checks_log_table} (
                pipeline_name,
                pipeline_id,
                job_name,
                job_id,
                table_schema,
                table_name,
                dq_check_name,
                is_passed,
                metadata
            ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s) RETURNING id;
        """
        query_variables = (
            self.pipeline_name,
            str(self.pipeline_id),
            self.job_name,
            str(self.job_id),
            metadata["table_schema"],
            metadata["table_name"],
            metadata["dq_check_name"],
            metadata["is_passed"],
            metadata["metadata"],
        )
        return query, query_variables

    def get_latest_api_entry(self, source_pipeline_name: str, source_job_name: str, select: str = "*"):
        """Return the latest cataloged entry in api_catalog with a succesfull entry in s3_catalog."""
        query = f"""
            SELECT
                {select}
            FROM {self.api_catalog_table} api_catalog
            JOIN {self.catalog_mapping_table} mapping
                ON api_catalog.id = mapping.source_id
            WHERE mapping.pipeline_name = '{source_pipeline_name}'
                AND mapping.job_name = '{source_job_name}'
            ORDER BY mapping.updated DESC
            LIMIT 1;
        """
        query_variables = (self.pipeline_name, self.job_name, self.pipeline_name, self.job_name)
        return self.run_query(query=query, query_variables=query_variables, first_result_only=True)

    # RunSQLJob hash methods
    def fetch_run_sql_job_query_hash(self) -> list[str] | None:
        query = f"""
            SELECT
                query_hash
            FROM {self.run_sql_job_hash_table}
            WHERE pipeline_name = %(pipeline_name)s
            AND job_name = %(job_name)s
        """
        query_variables = {"pipeline_name": self.pipeline_name, "job_name": self.job_name}
        return self.run_query(query, query_variables, first_result_only=True)

    def write_run_sql_job_query_hash(self, db_name: str, query_hash: str):
        catalog_write_query = f"""
            INSERT INTO {self.run_sql_job_hash_table} (
                pipeline_name,
                pipeline_id,
                job_name,
                job_id,
                db_name,
                query_hash
            )
            VALUES (
                %(pipeline_name)s,
                %(pipeline_id)s,
                %(job_name)s,
                %(job_id)s,
                %(db_name)s,
                %(query_hash)s
            )
             ON CONFLICT (pipeline_name, job_name)
             DO UPDATE SET
                pipeline_id = EXCLUDED.pipeline_id,
                job_id = EXCLUDED.job_id,
                db_name = EXCLUDED.db_name,
                query_hash = EXCLUDED.query_hash;
        """
        query_variables = {
            "pipeline_name": self.pipeline_name,
            "pipeline_id": self.pipeline_id,
            "job_name": self.job_name,
            "job_id": self.job_id,
            "db_name": db_name,
            "query_hash": query_hash,
        }
        return self.run_query(catalog_write_query, query_variables)

    def deactivate_s3_files(self, source_file_name: str, autocommit: bool = True):
        s3_ids_to_deactivate_query = f"""
        UPDATE {self.s3_catalog_table} as s3_catalog
            SET is_active = False
        FROM (
            WITH RECURSIVE mapping_cte as (
                SELECT  -- non-recursive part
                    cm.id,
                    cm.source_type,
                    cm.source_id,
                    cm.destination_id,
                    cm.destination_type,
                    cm.pipeline_name
                FROM {self.catalog_mapping_table} cm
                INNER JOIN {self.file_catalog_table} fc
                    ON cm.source_id = fc.id
                    AND cm.source_type = fc.source_type::catalog_type
                    AND cm.pipeline_name = fc.pipeline_name
                    AND cm.job_name = fc.job_name
                    AND fc.file_uri = %(source_file_name)s

                UNION ALL

                SELECT  -- recursive part
                    cm_r.id,
                    cm_r.source_type,
                    cm_r.source_id,
                    cm_r.destination_id,
                    cm_r.destination_type,
                    cm_r.pipeline_name
                FROM {self.catalog_mapping_table} cm_r
                INNER JOIN mapping_cte mc
                    ON mc.destination_id = cm_r.source_id
                    AND mc.destination_type = cm_r.source_type
                    AND mc.pipeline_name = cm_r.pipeline_name
            )

            SELECT source_id as s3_catalog_id
            FROM mapping_cte
            WHERE source_type = 'S3'

            UNION

            SELECT destination_id as s3_catalog_id
            FROM mapping_cte
            WHERE destination_type = 'S3'
        ) as deactivated_ids
        WHERE deactivated_ids.s3_catalog_id = s3_catalog.id
        RETURNING id;
        """

        return self.run_query(
            s3_ids_to_deactivate_query,
            {"source_file_name": source_file_name},
            autocommit=autocommit,
        )

    def get_processed_redshift_varchar_columns(self, schemas: list) -> list[tuple[str, str, str, int]]:
        """
        Returns already processed columns from redshift varchar lengths catalog
        """
        processed_columns_from_catalog_query = f"""
            WITH last_applied_change AS (
                SELECT
                    table_schema,
                    table_name,
                    column_name,
                    applied_character_maximum_length,
                    row_number() OVER (PARTITION BY table_schema, table_name, column_name ORDER BY id DESC) AS rn
                FROM {self.redshift_varchar_lengths_catalog_table}
                WHERE table_schema IN %(schemas)s
            )

            SELECT
                table_schema,
                table_name,
                column_name,
                applied_character_maximum_length
            FROM last_applied_change
            WHERE rn = 1;
        """
        return self.run_query(processed_columns_from_catalog_query, {"schemas": tuple(schemas)})

    def get_column_last_corrected_time(self, schema: list, table_name: str, column_name: str) -> datetime | None:
        """
        Returns the last timestamp when the column was last corrected
        """
        corrected_time_catalog_query = f"""
            SELECT
                MAX(created) AS created
            FROM {self.redshift_varchar_lengths_catalog_table}
            WHERE table_schema = %(schema)s
                AND table_name = %(table_name)s
                AND column_name = %(column_name)s
            GROUP BY table_schema, table_name, column_name;
        """
        record = self.run_query(
            corrected_time_catalog_query,
            query_variables={"schema": schema, "table_name": table_name, "column_name": column_name},
        )

        if record:
            return record[0][0]
        return None

    def get_latest_evaluated_key(self):
        query = f"""
            SELECT latest_evaluated_key
            FROM {self.dynamodb_catalog_table}
            WHERE pipeline_name = %(pipeline_name)s
                AND job_name = %(job_name)s
            ORDER BY updated DESC
            LIMIT 1;
        """
        query_variables = {
            "pipeline_name": self.pipeline_name,
            "job_name": self.job_name,
        }
        result = self.run_query(query, query_variables, first_result_only=True)
        if result:
            return json.loads(result[0])
        else:
            return None

    def get_extracted_rows_count(self, uploaded_files_ids: list[int]) -> int:
        """
        This method calculates a total amount of rows in original files that correspond to provided ids in S3 catalog
        Parameters:
            :param uploaded_files_ids - list of file ids from s3 catalog
        """
        if uploaded_files_ids:
            query = f"""
            SELECT SUM(COALESCE((s3c.metadata ->> 'num_records')::BIGINT, 0)) AS num_records
            FROM {self.catalog_mapping_table} AS cm
            INNER JOIN {self.s3_catalog_table} AS s3c
                ON cm.source_id = s3c.id
            WHERE TRUE
                AND cm.destination_type = 'S3'
                AND cm.destination_id IN %(uploaded_files_ids)s;
            """
            return int(self.run_query(query, {"uploaded_files_ids": tuple(uploaded_files_ids)})[0][0])
        return 0
