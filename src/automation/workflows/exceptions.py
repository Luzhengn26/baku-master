class WorkflowBaseException(Exception):
    """Base class for every exception related to Workflows."""

    status = 500


class NonDefinedIdentityHasAlreadyPermissions(WorkflowBaseException):
    """
    Raised when the identity (user or group) is not defined in the permissions pipeline,
        but already has non-trivial permissions in Redshift.
    """

    status = 400
