# Baku Dependencies
from baku import exceptions
from baku.handlers.db import (
    AthenaHandler,
    DBHandlerInterface,
    DynamoDBHandler,
    MSSQLHandler,
    MySQLHandler,
    PostgreSQLHandler,
    RedisHandler,
    RedshiftHandler,
)


class DBHandlerFactory:
    """DBHandler Factory"""

    _handlers = {}

    @classmethod
    def register_driver(cls, driver, handler):
        cls._handlers[driver] = handler

    @classmethod
    def get_handler(cls, driver, dsn=None, **kwargs) -> DBHandlerInterface:
        handler = cls._handlers.get(driver)
        if not handler:
            raise exceptions.IllegalArgumentError(f"Unknown database driver: {driver}")
        return handler(dsn=dsn, **kwargs)


# register known drivers
DBHandlerFactory.register_driver("PostgreSQL", PostgreSQLHandler)
DBHandlerFactory.register_driver("MSSQL", MSSQLHandler)
DBHandlerFactory.register_driver("Redshift", RedshiftHandler)
DBHandlerFactory.register_driver("Redis", RedisHandler)
DBHandlerFactory.register_driver("MySQL", MySQLHandler)
DBHandlerFactory.register_driver("DynamoDB", DynamoDBHandler)
DBHandlerFactory.register_driver("Athena", AthenaHandler)
