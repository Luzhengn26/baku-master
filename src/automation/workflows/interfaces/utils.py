# Python Standard Library
from functools import wraps


def log_needs_to_run(func):
    """
    Decorator to log messages before and after a method is executed
    """

    @wraps(func)
    def wrapper(self, *args, **kwargs):

        self.logger.info(f"Checking wether {type(self).__name__} needs to run")

        # Call the original method
        workflow_needs_to_run = func(self, *args, **kwargs)

        self.logger.info(f"{'We' if workflow_needs_to_run else 'No'} need to run {type(self).__name__}")

        # Return the original result
        return workflow_needs_to_run

    return wrapper
