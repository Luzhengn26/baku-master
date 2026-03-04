# Python Standard Library
from abc import ABC, abstractmethod
from logging import Logger

# Baku Dependencies
from api.logger import get_logger
from automation.workflows.interfaces.utils import log_needs_to_run

automation_logger = get_logger("api")


class AbstractWorkflow(ABC):
    """
    Interface for what every Workflow should look like
    """

    def __init__(self, logger: Logger = automation_logger):
        self.logger = logger
        self.logger.info(f"Starting to initiate {type(self).__name__}!")

    @log_needs_to_run
    @abstractmethod
    def needs_to_run(self) -> bool:
        """Check if the given workflow is already complete"""
        pass

    @abstractmethod
    def run(self) -> str:
        """Set of high level actions (tasks) that, together, represent the workflow"""
        pass
