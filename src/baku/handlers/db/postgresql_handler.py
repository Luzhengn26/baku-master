# Python Standard Library
import json
from collections.abc import Callable
from contextlib import nullcontext
from functools import lru_cache

# Third Party Dependencies
import psycopg2
from jinja2 import Template
from psycopg2._psycopg import connection as PGConnection
from psycopg2.extensions import register_adapter
from psycopg2.extras import Json

# Baku Dependencies
from baku import exceptions
from baku.handlers.db import DBHandlerInterface, RDBHandlerInterface

# register psycopg2.extras.Json as the default adapter for Python dict objects
register_adapter(dict, Json)


class PostgreSQLHandler(RDBHandlerInterface):
    driver = "PostgreSQL"

    # jinja2 template for PostgreSQL COPY FROM STDIN queries
    copy_from_template = (
        "COPY {{ dest_table }} "
        "{% if columns != None %}({{ columns | join(',') }}){% endif %} "
        "FROM STDIN WITH ("
        "{% if format != None -%} FORMAT {{ format }}, {% endif %}"
        "{% if sep != None -%} DELIMITER '{{ sep }}', {% endif %}"
        "{% if null != None -%} NULL '{{ null }}', {% endif %}"
        "{% if quote != None -%} QUOTE '{{ quote }}', {% endif %}"
        "ENCODING '{{ encoding | upper }}', "
        "HEADER {{ header | upper }} "
        "{% if copy_args != None %} {{ copy_args | join(', ') }} {% endif %} "
        ")"
    )

    def __init__(self, dsn=None, **kwargs):
        super().__init__(dsn=dsn, **kwargs)
        self.labels = {}

    def connect(self) -> PGConnection:
        # ensure we only start one connection for each handler
        if not hasattr(self, "connection"):
            try:
                # callback is used due to https://github.com/psycopg/psycopg2/issues/471
                psycopg2.extensions.set_wait_callback(psycopg2.extras.wait_select)
                self.connection = psycopg2.connect(dsn=self.dsn, **self.kwargs)
            except psycopg2.Error as err:
                raise exceptions.ConnectionError(f"Can't connect to database: {err}") from err

        return self.connection

    def close(self):
        if hasattr(self, "connection"):
            if not self.connection.closed:
                self.connection.close()
            del self.connection

    def commit(self):
        if hasattr(self, "connection"):
            self.connection.commit()
        else:
            raise exceptions.ConnectionError("No connection present to commit a transaction")

    def rollback(self):
        if hasattr(self, "connection"):
            self.connection.rollback()
        else:
            raise exceptions.ConnectionError("No connection present to rollback a transaction")

    def db_name(self):
        conn = self.connect()
        try:
            return conn.get_dsn_parameters()["dbname"]
        except KeyError as err:
            raise exceptions.BakuError("Can't fetch database name") from err

    def update_labels(self, **kwargs):
        for k, v in kwargs.items():
            self.labels[k] = v
        return self.labels

    def _execute(self, cursor, query, autocommit, vars=None):
        if any(self.labels):
            query = f"-- {json.dumps(self.labels)} \n" + query

        try:
            cursor.execute(query, vars=vars)
        # TODO: (psycopg2==2.8.*) psycopg2.errors and UndefinedTable is only available on 2.8+
        # except psycopg2.errors.UndefinedTable as err:
        except psycopg2.ProgrammingError as err:
            self.rollback()
            if err.pgcode == "42P01":  # undefined_table
                raise exceptions.UndefinedTableError(f"Undefined table in query {query}", sql_state=err.pgcode) from err
            else:
                raise exceptions.SQLQueryError(f"Error running query {query}: {err}", sql_state=err.pgcode) from err
        # except psycopg2.errors.UniqueViolation as err:
        except psycopg2.IntegrityError as err:
            self.rollback()
            raise exceptions.UniqueViolationError(
                f"Unique violation caused by query {query}", sql_state=err.pgcode
            ) from err
        except psycopg2.OperationalError as err:
            self.rollback()
            if err.pgcode == "55P03":  # LockNotAvailable
                raise exceptions.LockNotAvailableError(
                    f"LockNotAvailable error caused by query {query}: {err}", sql_state=err.pgcode
                ) from err
            else:
                raise exceptions.SQLQueryError(f"Error running query {query}: {err}", sql_state=err.pgcode) from err
        except psycopg2.Error as err:
            self.rollback()
            raise exceptions.SQLQueryError(f"Error running query {query}: {err}", sql_state=err.pgcode) from err
        except Exception as err:
            self.rollback()
            raise exceptions.SQLQueryError(f"Unexpected error when running query {query}: {err}") from err
        else:
            if autocommit:
                self.commit()

    def _copy_expert(self, cursor, copy_statement, file_object, size=None):
        try:
            thread = psycopg2.extensions.get_wait_callback()
            psycopg2.extensions.set_wait_callback(None)
            cursor.copy_expert(copy_statement, file_object, size=size)
        except psycopg2.Error as err:
            self.rollback()
            sanitized = str(err).split("DETAIL: ")[0]
            raise exceptions.SQLQueryError(f"Error running COPY command: {sanitized}", sql_state=err.pgcode) from None
        finally:
            psycopg2.extensions.set_wait_callback(thread)

    def _chunkify(self, cursor, chunksize=DBHandlerInterface.CHUNKSIZE):
        # TODO: switch cursor to named cursor, then there is no need for this
        try:
            while True:
                chunk = cursor.fetchmany(chunksize)
                if not chunk:
                    break
                yield chunk
        except psycopg2.ProgrammingError as exc:
            raise exceptions.ProgrammingError(
                "Attempting to fetch results for query with no expected results."
            ) from exc
        except psycopg2.Error as err:
            raise exceptions.SQLQueryError(
                f"Unexpected error when trying to fetch from cursor: {err}", sql_state=err.pg_code
            ) from err
        except Exception as err:
            raise exceptions.SQLQueryError(f"Unexpected error when trying to fetch from cursor: {err}") from err
        finally:
            cursor.close()
            return  # noqa B012

    def _render_stmt(self, import_statement: str, **fmt_kwargs):
        """Render SQL statement according to input template and arguments."""
        template = Template(import_statement)
        return template.render(**fmt_kwargs)

    def execute(
        self,
        query: str,
        vars=None,
        chunksize=DBHandlerInterface.CHUNKSIZE,
        autocommit=True,
        cursor_factory=psycopg2.extensions.cursor,
        statement_timeout=DBHandlerInterface.STATEMENT_TIMEOUT,
        transactional_mode=True,
    ):
        """Generator that executes a query and streams results in chunks.

        Automatically rolls back if there is an exception and re-raises it, otherwise commit.

        Args:
            query (str): query to be executed
            vars ([type], optional): [description]. Defaults to None.
            chunksize ([int], optional): [description]. Defaults to DBHandler.CHUNKSIZE.
            autocommit ([type], optional): [description]. Defaults to True.

        Raises:
            exceptions.SQLQueryError: raised if query execution fails.

        Yields:
            List[Tuple[Any,]]: Chunk of results
        """
        # TODO: improve RDBHandlerInterface's execute logic (fetchone vs fetchall vs iterator)
        conn = self.connect()

        original_autocommit_mode = conn.autocommit
        if not transactional_mode:
            conn.autocommit = True
            autocommit = False
        try:
            # TODO: use named (server-side) cursor
            curs = conn.cursor(cursor_factory=cursor_factory)
            if statement_timeout is not None:
                curs.execute(f"SET statement_timeout = {statement_timeout};")

            self._execute(curs, query, autocommit, vars=vars)
        finally:
            # Make sure tu reset transactional mode to original even in case of exceptions
            if not transactional_mode:
                conn.autocommit = original_autocommit_mode

        return self._chunkify(curs, chunksize)

    def copy_from(
        self,
        file_path: str,
        dest_table: str,
        sep: str = "\t",
        format: str | None = None,
        quote: str = '"',
        null: str = "\\N",
        header: bool = True,
        encoding: str = "UTF8",
        compression: str | None = None,
        size: int = 8192,
        truncate: bool = False,
        columns: tuple[str] | None = None,
        autocommit: bool = True,
        open_fn: Callable = open,
        copy_args: list[str] | None = None,
    ):
        """Perform a COPY operation from a file to a PostgreSQL database table.

        Args:
            file_path (str): path to source file
            dest_table (str): reference to destination table
            sep (str, optional): Field separator character. Defaults to "\\t".
            quote (str, optional): Field quote character. Defaults to "".
            null (str, optional): Null character. Defaults to "\\N".
            header (str, optional): Determine if a header is present. Defaults to True.
            encoding (str, optional): Encoding to pass to Postgres COPY command. Default "UTF8".
            compression (str, optional): optional compression format of input file.
                One of [GZIP|LZOP|BZIP2].
            size (int, optional): size of the buffer used to read from the file. Defaults to 8192.
            truncate (bool, optional): Truncate table before copying. Defaults to False.
            columns (Tuple[str], optional): iterable with name of the columns to import. The
                length and types should match the content of the file to read. If not specified,
                it is assumed that the entire table matches the file structure. Defaults to None.
            autocommit (bool, optional): Commit after successful operation. Defaults to True.
            open_fn (Callable, optional): Optionally override the function used to open the file.
                This is a means of dependency injection, and can be used to inject a qualified
                open function from a pre-authenticated CloudStorageHandler.
            copy_args (List[str], optional): Additional arguments to be passed to the COPY command.
        """

        if truncate:
            raise exceptions.NotImplementedError("Truncate on copy_from is not implemented")

        # generate COPY statement
        # for Postgres, we read file into memory and COPY as STDIN
        copy_stmt = self._render_stmt(
            import_statement=self.copy_from_template,
            dest_table=dest_table,
            columns=columns,
            format=format,
            sep=sep,
            null=null,
            quote=quote,
            encoding=encoding,
            header=header,
            compression=compression,
            copy_args=copy_args,
        )

        conn = self.connect()
        curs = conn.cursor()

        if not autocommit:
            conn = nullcontext(conn)
            curs = nullcontext(curs)

        # when autocommit=True, rollback is handled in psycopg2's connection context manager,
        # all we need to do is re-raise a contextualized exception in self._execute
        with conn as conn:
            with curs as curs:
                with open_fn(file_path, "rb") as file_object:
                    self._copy_expert(curs, copy_stmt, file_object, size=size)
                    return curs

    def duplicate_table(self, table_name, new_table_name, autocommit=True):
        stmt = f"CREATE TABLE {new_table_name} (LIKE {table_name} INCLUDING ALL);"

        self.execute(stmt, autocommit=autocommit)

    def append_from(
        self,
        source_table: str,
        dest_table: str,
        cols: list[str] | None = None,
        col_exprs: list[str] | None = None,
        autocommit: bool = True,
    ):
        """Append rows from table A into table B.

        This is not an UPSERT operation, as there are no uniqueness checks, and no UPDATEs are
        performed.

        For PostgreSQL, the implementation of this makes use of the INSERT INTO ... SELECT syntax.

        Args:
            source_table (str): source table to SELECT from.
            dest_table (str): destination table to INSERT into.
            col_exprs (List[str], optional): List of column expressions to SELECT from source
            table. Defaults to None.
            cols (List[str], optional): List of column names to use when INSERTing into
            destination table. Defaults to None.
            autocommit (bool, optional): Auto-commit operation if succeeded. Defaults to True.
        """

        stmt = (
            f"INSERT INTO {dest_table} "
            f"({', '.join(cols)}) "
            f"SELECT "
            f"{', '.join(col_exprs)} "
            f"FROM {source_table};"
        )

        self.execute(stmt, autocommit=autocommit)

    @lru_cache(maxsize=100)  # noqa: B019
    def table_exist(self, schema: str, table: str) -> bool:
        """
        This method determines if a table exists or not.

        Args:
            schema (str): table's schema name
            table (str):  table name
        """
        return bool(
            next(
                self.execute(
                    f"""
                    SELECT EXISTS(
                        SELECT 1
                        FROM pg_tables
                        WHERE schemaname = '{schema}'
                            AND tablename = '{table}'
                    );"""
                )
            )[0][0]
        )
