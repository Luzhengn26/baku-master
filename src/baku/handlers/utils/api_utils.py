# Python Standard Library
import re

# Third Party Dependencies
from requests.structures import CaseInsensitiveDict


def sanitize_headers(headers: CaseInsensitiveDict) -> dict:
    """
    Hide all sensitive values from header values

    Parameters:
        :param headers: CaseInsensitiveDict - headers value from requests.models.Response.header
    """
    sensitive_keywords_matcher = re.compile("(authorization|token|password|pass|secret)", re.IGNORECASE)
    sanitized_serializable_headers = {}

    for key, value in headers.items():
        if sensitive_keywords_matcher.match(key):
            sanitized_serializable_headers[key] = "<******>"
        else:
            sanitized_serializable_headers[key] = value.decode() if isinstance(value, bytes) else value

    return sanitized_serializable_headers
