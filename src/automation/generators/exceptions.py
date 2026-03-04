class DataSourceException(Exception):
    """
    Base exception for every exception related to data sources
    """

    status = 500


class DataSourceCredentialsError(DataSourceException):
    """
    Raise this exception when the credentials do not behave as expected
    """


class DataSourceConnectionError(DataSourceException):
    """
    Raised when the connection to the data source does not behave
        as expected
    """


class DataSourceMissingTable(DataSourceException):
    """
    Raised when the specified table does not exist in the data source
    """


class DataSourceTableWithNoColumns(DataSourceException):
    """
    Raised when the specified table does not have any columns defined
    """


class DataSourceMissingFetchColumnException(DataSourceException):
    """
    Raised when the specified table does not have any recognized fetch columns defined
    """


class DataSourceMissingPrimaryKeyException(DataSourceException):
    """
    Raised when the specified table does not have any primary key
    """


class DataSourceMissingColumnDataTypeException(DataSourceException):
    """
    Raised when the specified table does not have any column data type
    """
