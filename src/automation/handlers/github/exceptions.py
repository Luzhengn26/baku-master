class GithubBaseException(Exception):
    """Base class for every exception related to Github"""

    status = 500


class GithubPullRequestException(GithubBaseException):
    """Raised when there are problems opening a Pull Request"""


class GithubCredentialsException(GithubBaseException):
    """Raised when there are problems with the Github credentials"""
