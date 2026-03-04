# Python Standard Library
from dataclasses import dataclass, fields


@dataclass
class CheckResult:
    passed: bool
    name: str
    description: str | None = None

    def __iter__(self):
        return (getattr(self, field.name) for field in fields(self))
