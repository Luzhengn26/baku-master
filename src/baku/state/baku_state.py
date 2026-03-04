# Python Standard Library
from dataclasses import dataclass
from typing import ClassVar

# Baku Dependencies
from baku import exceptions


@dataclass
class BakuState:
    """Data struct to represent a state with optional grouping

    It keeps track of all instances to validate the uniqueness of statuses.
    """

    all: ClassVar[list] = []
    code: int
    name: str
    group: str = None

    def __post_init__(self):
        self.group = self.group if self.group else self.name
        self._validate_uniqueness()
        BakuState.all.append(self)

    def __str__(self):
        return f"[{self.group}] {self.code}: {self.name}"

    def _validate_uniqueness(self):
        if self.code in [state.code for state in BakuState.all]:
            raise exceptions.DuplicatedBakuStateError(f"BakuState {self.code} has already been defined.")
