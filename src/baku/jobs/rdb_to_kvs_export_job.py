# Python Standard Library
from collections.abc import Iterator
from datetime import UTC, datetime

# Third Party Dependencies
from jinja2 import Template
from psycopg2.extras import DictCursor

# Baku Dependencies
from baku import exceptions
from baku.handlers.db import DBHandlerInterface
from baku.jobs import JobInterface
from baku.utils.utils import read_template_file


class RdbToKvsExportJob(JobInterface):

    type = "rdb-to-kvs"
    schema = {
        "$id": "rdb-to-kvs",
        "properties": {
            "job_type": {
                "const": "RdbToKvsExportJob",
                "description": "Job type identifier, must be 'RdbToKvsExportJob'",
            },
            "depends_on": {
                "type": "array",
                "items": {"type": "string"},
                "description": "List of job names that must complete successfully before this job runs",
            },
            "source": {
                "type": "object",
                "description": "Relational database source configuration for data export",
                "properties": {
                    "type": {
                        "type": "string",
                        "description": "Type of source connection",
                    },
                    "service_name": {
                        "type": "string",
                        "description": "Name of the configured RDB service",
                    },
                },
                "required": ["type", "service_name"],
            },
            "destination": {
                "type": "object",
                "description": "Key-value store destination configuration",
                "properties": {
                    "type": {
                        "type": "string",
                        "description": "Type of destination connection",
                    },
                    "service_name": {
                        "type": "string",
                        "description": "Name of the configured KVS service",
                    },
                },
                "required": ["type", "service_name"],
            },
            "params": {
                "type": "object",
                "properties": {
                    "export_data_query_filename": {
                        "type": "string",
                        "format": "jinja2-file",
                        "validators": ["template-path-validator"],
                        "description": "Jinja2 template file containing the SQL query to export data from RDB",
                    },
                    "account_key_prefix": {
                        "type": "string",
                        "description": "Prefix for account keys in the key-value store",
                    },
                    "max_updated_key": {
                        "type": "string",
                        "description": "Key in KVS to track the maximum updated timestamp for incremental exports",
                    },
                },
                "required": ["export_data_query_filename", "account_key_prefix", "max_updated_key"],
            },
        },
        "required": ["job_type", "depends_on", "source", "destination", "params"],
    }

    # ISO 8601, SQL standard: '2019-06-05 23:07:40.665803+00[:00]'
    _date_format = "%Y-%m-%d %H:%M:%S.%f%z"

    def _parse_input(self):
        self._rdb_name = self.params.get("source", {}).get("service_name")
        self._kvs_name = self.params.get("destination", {}).get("service_name")
        params = self.params.get("params", {})
        self._data_query_filename = params.get("export_data_query_filename")
        self._account_key_prefix = params.get("account_key_prefix")
        self._max_updated_key = params.get("max_updated_key")
        if not (
            self._rdb_name
            and self._kvs_name
            and self._data_query_filename
            and self._account_key_prefix
            and self._max_updated_key
        ):
            raise exceptions.InvalidArgumentError(
                "required arguments: {}, {}, {}, {} and {}".format(
                    "source.rdb_name",
                    "destination.kvs_name",
                    "params.export_data_query_filename",
                    "params.account_key_prefix",
                    "params.max_updated_key",
                )
            )

    def _run(self):
        self._parse_input()
        self._rdb = self.secrets_handler.get_service(self._rdb_name, self.env_config)
        self._kvs = self.secrets_handler.get_service(self._kvs_name, self.env_config)
        self._rdb.connect()
        self._kvs.connect()
        batch_iterator = self._fetch_batch_from_rdb()
        self._update_event_info(num_batch_records=batch_iterator.rowcount)
        self._write_batch_into_kvs(batch_iterator)
        self._rdb.close()
        self._kvs.close()

    def _fetch_batch_from_rdb(self) -> Iterator[dict]:
        export_data_query_template = read_template_file(self.pipeline_base_directory, self._data_query_filename)
        cursor_str = self._get_export_cursor_string()
        query = Template(export_data_query_template).render(
            export_from=(f"'{cursor_str}'"),
            batch_size=(5 * DBHandlerInterface.CHUNKSIZE),
        )
        self.logger.info("executing query to fetch next batch")
        batch_cursor = self._execute_rdb_query(query=query)
        return batch_cursor

    def _write_batch_into_kvs(self, batch_iterator: Iterator[dict]):
        if not (batch_iterator and batch_iterator.rowcount > 0):
            self.logger.info("no new data to import to KVS")
            return
        string_kwargs = {}
        max_updated = self._get_min_date()
        for row in batch_iterator:
            string_kwargs[self._account_key_prefix + row["key"]] = row["value"]
            max_updated = max(max_updated, row["updated"])
        self.logger.info(f"importing {batch_iterator.rowcount} entries to KVS with max(updated)={max_updated}")
        # NB: in order to preserve data integrity, set batch values before setting cursor
        # NB: max_updated is alway overwritten by parallel processes
        self._kvs.mset(string_kwargs)
        self._kvs.set(self._max_updated_key, self._parse_cursor_date_to_string(max_updated))

    def _execute_rdb_query(self, query) -> Iterator[dict]:
        connection = self._rdb.connect()
        cursor = connection.cursor(cursor_factory=DictCursor)
        cursor.execute(query)
        return cursor

    def _get_export_cursor_string(self) -> str:
        max_updated = self._kvs.get(self._max_updated_key)
        self.logger.info(f"extracted maximum [updated] value for previous batch: {max_updated}")
        return max_updated or self._parse_cursor_date_to_string(self._get_min_date())

    def _parse_cursor_string_to_date(self, cursor_str: str) -> datetime:
        try:
            if cursor_str:
                return datetime.strptime(self._cursor_date_to_strpformat(cursor_str), self._date_format)
            else:
                return self._get_min_date()
        except ValueError as err:
            raise exceptions.InvalidArgumentError(
                f"Date value '{cursor_str}' does not conform to format '{self._date_format}'"
            ) from err

    def _parse_cursor_date_to_string(self, cursor_date: datetime) -> str:
        if not cursor_date:
            cursor_date = self._get_min_date()
        return cursor_date.strftime(self._date_format)

    def _cursor_date_to_strpformat(self, cursor_str: str) -> str:
        parts = cursor_str.partition("+")
        prefix = parts[0]
        tzinfo = parts[2]
        tzinfo_padded = (tzinfo + "00")[:5] if ":" in tzinfo else (tzinfo + "0000")[:4]
        return prefix + "+" + tzinfo_padded

    def _get_min_date(self) -> datetime:
        return datetime.min.replace(tzinfo=UTC)
