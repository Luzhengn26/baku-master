# Python Standard Library
from functools import wraps


def log_what_method_returns(func):
    """
    Logs the result of the method
    """

    @wraps(func)
    def wrapper(self, *args, **kwargs):
        # Call the original method
        result = func(self, *args, **kwargs)

        self.logger.info(result)

        # Return the original result
        return result

    return wrapper
