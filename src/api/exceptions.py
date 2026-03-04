class ApiError(Exception):
    """Base class for all exceptions"""

    status = 500


class ConnectionError(ApiError):
    """Raised when a connection with a resource can't be established"""


class GeneralInternalError(ApiError):
    """Raised when an unexpected error happens"""

    message = "Something unexpected happened. Don't worry, it's not you, it's us."
