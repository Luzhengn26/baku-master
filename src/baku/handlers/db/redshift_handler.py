# Python Standard Library
from collections.abc import Callable, Generator
from time import sleep

# Baku Dependencies
from baku import exceptions
from baku.handlers.db import PostgreSQLHandler


class RedshiftHandler(PostgreSQLHandler):
    driver = "Redshift"

    # jinja2 template for Redshift COPY FROM STDIN queries
    # for Parquet format see list of supported commands:
    # https://docs.aws.amazon.com/redshift/latest/dg/copy-usage_notes-copy-from-columnar.html
    copy_from_template = (
        "COPY {{ dest_table }} "
        "{% if columns != None %}({{ columns | join(',') }}){% endif %} "
        "FROM '{{ file_path }}' "
        "{{ credentials_clause }} "
        "{%- if format is none or format.upper() == 'CSV' %}"
        "FORMAT CSV "
        "{%    if sep != None %} DELIMITER '{{ sep }}' {% endif %}"
        "{%-   if quote != None -%} QUOTE '{{ quote }}' {% endif %}"
        "{%-   if null != None -%} NULL AS '{{ null }}' {% endif %}"
        "{%-   if encoding != None -%} ENCODING {{ encoding | upper }} {% endif %}"
        "{%-   if header -%} IGNOREHEADER 1 {% endif %}"
        "{%-   if compression -%} {{ compression | upper }} {%- endif %}"
        "{% elif format.upper() == 'PARQUET' %}"
        "FORMAT PARQUET SERIALIZETOJSON "
        # add other parquet specific arguments
        "{% endif -%}"
        ""  # common arguments for all formats
        "{% if copy_args != None %} {{ copy_args | join(' ') }}{% endif %}"
        ";"
    )

    def __init__(self, dsn=None, **kwargs):
        # check if s3 credentials params have been supplied via kwargs
        # TODO: separate handler kwargs from underlying resource kwargs
        iam_role = kwargs.pop("iam_role", None)
        self.credentials_clause = f"IAM_ROLE '{iam_role}'" if iam_role else None

        super().__init__(dsn=dsn, **kwargs)

    def execute(self, *args, **kwargs) -> Generator[tuple]:
        """Execute query with specific default values for Redshift"""
        kwargs["statement_timeout"] = kwargs.get("statement_timeout", None)
        if kwargs.get("execution_throttling"):
            sleep(kwargs.pop("execution_throttling"))

        return super().execute(*args, **kwargs)

    def copy_from(
        self,
        file_path: str,
        dest_table: str,
        sep: str = "\t",
        format: str | None = None,
        quote: str = '"',
        null: str | None = None,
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
        """Perform a COPY operation from a S3 file to a Redshift database table.

        Args:
            file_path (str): path to S3 source file
            dest_table (str): reference to destination table
            sep (str, optional): Field separator character. Defaults to "\\t".
            quote (str, optional): Field quote character. Defaults to "".
            null (str, optional): Null character. Redshift defaults to \\N by itself.
            header (str, optional): Determine if a header is present. Defaults to True.
            encoding (str, optional): Encoding to pass to Redshift's COPY command. Default "UTF8".
            compression (str, optional): optional compression format of file stored in S3.
                One of [GZIP|LZOP|BZIP2].
            size (int, optional): size of the buffer used to read from the file. Defaults to 8192.
            truncate (bool, optional): Truncate table before copying. Defaults to False.
            columns (Tuple[str], optional): iterable with name of the columns to import. The
                length and types should match the content of the file to read. If not specified,
                it is assumed that the entire table matches the file structure. Defaults to None.
            autocommit (bool, optional): Commit after successful operation. Defaults to True.
            copy_args (List[str], optional): Additional arguments to be passed to the COPY command.
        """

        if truncate:
            raise exceptions.NotImplementedError("Truncate on copy_from is not implemented")

        # ensure s3 credentials have been supplied
        if not self.credentials_clause:
            raise exceptions.InvalidArgumentError("No S3 credentials supplied for Redshift COPY")

        # generate COPY statement
        # for Redshift, simply pass the s3 file path to the COPY command
        copy_stmt = self._render_stmt(
            import_statement=self.copy_from_template,
            file_path=file_path,
            credentials_clause=self.credentials_clause,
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

        self.execute(copy_stmt, autocommit=autocommit, statement_timeout=None)

    def duplicate_table(self, table_name, new_table_name, autocommit=True):
        stmt = f"CREATE TABLE {new_table_name} (LIKE {table_name} INCLUDING ALL);"

        self.execute(stmt, autocommit=autocommit, statement_timeout=None)
