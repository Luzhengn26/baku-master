# Third Party Dependencies
import redis

# Baku Dependencies
from baku import exceptions
from baku.handlers.db import KVSHandlerInterface


class RedisHandler(KVSHandlerInterface):
    driver = "Redis"

    def connect(self):
        if not hasattr(self, "connection"):
            try:
                self.connection = redis.StrictRedis(**self.dsn, **self.kwargs)
            except redis.ConnectionError as err:
                raise exceptions.ConnectionError(f"Can't connect to database: {err}") from err
        return self.connection

    def close(self):
        if hasattr(self, "connection"):
            # FYI no need to take care of closing connection
            # since we are using redis.Redis connection pool
            del self.connection

    # a subset of redis-commands would be used as KVS standard
    # https://redis.io/commands
    def _execute(self, command, *args):
        redis = self.connect()
        try:
            return getattr(redis, command)(*args)
        except Exception as err:
            raise exceptions.QueryError(f"error when running redis command: {command} {args} \n {err}") from err

    def get(self, *args):
        return self._execute("get", *args)

    def mget(self, *args):
        return self._execute("mget", *args)

    def set(self, *args):
        return self._execute("set", *args)

    def mset(self, *args):
        return self._execute("mset", *args)
