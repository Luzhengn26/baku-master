from __future__ import annotations

# Python Standard Library
import os
import re

# Third Party Dependencies
import psycopg2

# Baku Dependencies
from scripts.iam_automation.config import HUMAN_CONNECTION_LIMIT, REDSHIFT_DATABASE

_USERNAME_RE = re.compile(r"^[a-z][a-z0-9_]*$")


class RedshiftClient:
    """Lightweight Redshift client for IAM user provisioning."""

    def __init__(self) -> None:
        self._host = os.environ["REDSHIFT_HOST"]
        self._port = int(os.environ["REDSHIFT_PORT"])
        self._user = os.environ["REDSHIFT_USER"]
        self._password = os.environ["REDSHIFT_PASSWORD"]
        self._conn: psycopg2.extensions.connection | None = None

    def connect(self) -> None:
        self._conn = psycopg2.connect(
            host=self._host,
            port=self._port,
            user=self._user,
            password=self._password,
            dbname=REDSHIFT_DATABASE,
        )
        self._conn.autocommit = True

    def close(self) -> None:
        if self._conn is not None:
            self._conn.close()
            self._conn = None

    def __enter__(self) -> RedshiftClient:
        self.connect()
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()

    @staticmethod
    def build_create_user_statements(username: str, password_md5: str) -> list[str]:
        """Return the SQL statements needed to provision a Redshift user."""
        if not _USERNAME_RE.match(username):
            raise ValueError(f"Invalid Redshift username: {username!r}")
        return [
            f"CREATE USER \"{username}\" WITH PASSWORD '{password_md5}'"
            f" NOCREATEDB NOCREATEUSER"
            f" CONNECTION LIMIT {HUMAN_CONNECTION_LIMIT}"
            f" SESSION TIMEOUT 1800",
            f'ALTER USER "{username}" SET enable_case_sensitive_super_attribute TO TRUE',
        ]

    def create_user(self, username: str, password_md5: str) -> None:
        if self._conn is None:
            raise RuntimeError("Not connected — call connect() or use as context manager")
        statements = self.build_create_user_statements(username, password_md5)
        cur = self._conn.cursor()
        try:
            for stmt in statements:
                cur.execute(stmt)
        finally:
            cur.close()
