# Third Party Dependencies
import requests
from jira.exceptions import JIRAError
from pyiceberg.exceptions import NoSuchTableError


class BakuError(Exception):
    """Base class for all exceptions"""

    status = 500


class UnknownJobError(BakuError, ModuleNotFoundError):
    """Raised when a pipeline config file references an unexistant job class"""

    status = 404


class UnknownPipelineError(BakuError):
    """Raised when a pipeline doesn't exist in pipeline controls"""


class PipelineLockNotAvailableError(BakuError):
    """Raised when unable to acquire a lock for a pipeline"""


class IllegalArgumentError(BakuError, TypeError):
    """Raised when an argument is of incompatible type"""


class InvalidArgumentError(BakuError, ValueError):
    """Raised when an argument is of incompatible value (but correct type)"""


class CyclicDependencyError(BakuError):
    """Raised when a dependency graph has a cyclic dependency"""


class TimeoutError(BakuError):
    """Raised when a timeout is reached"""


class ConnectionError(BakuError):
    """Raised when a connection with a resource can't be established"""


class QueryError(BakuError):
    """Raised when a query to a resource fails"""


class SQLQueryError(QueryError):
    """Raised when a SQL query to a database fails"""

    def __init__(self, message, sql_state=None):
        self.message = message
        self.sql_state = sql_state

        super().__init__(f"{f'[SQLState {sql_state}] ' if sql_state else ''}{message}")

    def __reduce__(self):
        # this ensures SQLQueryError is still picklable
        return (SQLQueryError, (self.message, self.sql_state))


class UndefinedTableError(SQLQueryError):
    """Raised when trying to query a non-existant table in a database"""


class UniqueViolationError(SQLQueryError):
    """Raised when trying to insert or update data and a unique violation occurs"""


class LockNotAvailableError(SQLQueryError):
    """Raised when DML query is run against a locked object"""


class ResourceQueryError(BakuError):
    """Raised when a query to a resource fails"""


class NotImplementedError(BakuError):
    """Raised when a not-yet-implemented feature is used"""


class ForbiddenError(BakuError):
    """Raised when trying to perform an action without proper permissions"""


class ProgrammingError(BakuError):
    """Raised when the internal API is used incorrectly"""


class KinesisError(BakuError):
    """Raised when we have some errors from Kinesis"""


class PipelineLockError(BakuError):
    """Raised when a pipeline lock is lost or violated"""


class ParsingError(BakuError):
    """Raised when trying to parse an entity results in an error"""


class DuplicatedBakuStateError(BakuError):
    """Raised when trying to initialize a BakuState that has already been defined"""


class JiraApiError(BakuError, JIRAError):
    """Raised when there is a problem with JIRA API."""

    def __init__(self, exp, cust_txt):
        super().__init__(exp.status_code, exp.text, exp.url, exp.request, exp.response)
        try:
            self.response = self.response.json()
        except requests.exceptions.JSONDecodeError:
            self.response = {}
        self.text = ": ".join([cust_txt, str(self.text)])


class MissingEnvironmentVariable(BakuError):
    """Raised when trying to read an environment variable results in an error"""


class NoQualifyingRecordsFound(BakuError):
    """Raised when no qualifying records matches the batch criteria"""


class EnvironmentConfigurationError(BakuError):
    """Raised when environment is not configured properly. I.e. missing enviromental variables, bad mapping, etc."""


class ApiError(BakuError):
    """Raised when API respond with unexpected response"""


class KhorosError(BakuError):
    """Raised when Khoros Care respond with unexpected response"""


class DataQualityError(BakuError):
    """Raised when Data Quality check failed"""


class LivePersonError(BakuError):
    """Raised when a LivePerson respond with unexpected response"""


class LivePersonTimeFrameException(Exception):
    """Raised when time conditions for a LivePerson Job is not met"""

    pass


class NoSuchIcebergTableError(NoSuchTableError):
    """Raised when trying to query a non-existant table in Iceberg"""

    def __init__(self, table_name: str):
        self.table_name = table_name

        super().__init__(
            f"Table {table_name} does not exist in Iceberg catalog. Please create table using RunSQLJob and Athena"
        )
