class PermissionsPipelineException(Exception):
    """
    Base exception for every exception related to permissions
    """

    status = 500


class IdentityNotDefinedInPermissionsPipeline(PermissionsPipelineException):
    """
    Raised when users try to perform actions related to identities not defined in the pipeline
    """


class PermissionsPipelineNotFound(PermissionsPipelineException):
    """
    Raised when the permissions pipeline file is not found
    """


class PermissionsPipelineReadError(PermissionsPipelineException):
    """Failed to read a permissions pipeline definition file"""

    pass


class PermissionsPipelineWriteError(PermissionsPipelineException):
    """Failed to write a permissions pipeline definition file"""

    pass


class PermissionsPipelinUnexpectedStructure(PermissionsPipelineException):
    """ "Unexpected structure in a permissions pipeline definition file"""

    pass
