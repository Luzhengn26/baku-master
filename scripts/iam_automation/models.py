# Python Standard Library
from dataclasses import dataclass


@dataclass(frozen=True)
class TicketInfo:
    ticket_key: str
    email: str
    role: str
    application: str


@dataclass(frozen=True)
class RoleAssignment:
    role: str
    ticket_key: str


@dataclass(frozen=True)
class UserProvisionRequest:
    email: str
    redshift_username: str
    roles: list[RoleAssignment]

    @property
    def ticket_keys(self) -> list[str]:
        return [r.ticket_key for r in self.roles]

    @property
    def role_names(self) -> list[str]:
        return [r.role for r in self.roles]

    @property
    def first_ticket_key(self) -> str:
        return self.roles[0].ticket_key
