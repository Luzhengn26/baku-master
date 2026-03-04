class RedshiftBaseException(Exception):
    """Base class for every exception related to Redshift"""

    status = 500


class IdentityNotDefinedInRedshift(RedshiftBaseException):
    """Raised when the identity (user or group) is not defined in Redshift."""

    pass
