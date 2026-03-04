"""Universal secret handler class."""

# Python Standard Library
import base64
import json
import urllib
from abc import ABC, abstractmethod
from copy import deepcopy
from typing import Any

# Baku Dependencies
from baku import exceptions
from baku.handlers.api import SimpleHTTPHandler, ZiphqHandler
from baku.handlers.db import DBHandlerFactory, DBHandlerInterface
from baku.handlers.google import GoogleSheetsHandler
from baku.handlers.iceberg import IcebergCatalogHandler
from baku.handlers.jira import JiraHandler
from baku.handlers.khoros import KhorosCareHandler
from baku.handlers.live_person import LivePersonHandler
from baku.handlers.qualtrics import QualtricsHandler
from baku.handlers.salesforce import SalesforceHandler
from baku.handlers.salesforce_v2 import SalesforceHandlerV2
from baku.handlers.storage import StorageHandlerInterface
from baku.handlers.storage import get_handler as get_storage_handler
from baku.handlers.stream import KafkaHandler
from baku.handlers.stripe import StripeHandler

TypeHandler = (
    DBHandlerInterface
    | StorageHandlerInterface
    | GoogleSheetsHandler
    | JiraHandler
    | KhorosCareHandler
    | SalesforceHandler
    | SalesforceHandlerV2
    | SimpleHTTPHandler
    | StripeHandler
    | QualtricsHandler
    | KafkaHandler
    | LivePersonHandler
    | ZiphqHandler
)


def _get_postgres_dsn(service_object: dict, secrets: dict) -> str:
    """Build a libpq connection URI, to be used with psycopg2.

    URI is built based on a pre-contextualized service object & secrets. Secrets parsing
    is handled in _parse_service_secrets().

    The returned string will be a fully qualified URI that includes credentials and can be used
    by itself to connect to the service.

    https://www.postgresql.org/docs/current/libpq-connect.html#LIBPQ-CONNSTRING
    """

    host = service_object["host"]
    port = service_object.get("port") or 5432
    user = secrets[service_object["secret"]["keys_mapping"]["user_key"]]
    passwd = secrets[service_object["secret"]["keys_mapping"]["password_key"]]
    dbname = service_object["dbname"]
    if service_object.get("params"):
        params = "?" + "&".join([f"{k}={v}" for k, v in service_object["params"].items()])
    else:
        params = ""

    return f"postgresql://{user}:{urllib.parse.quote_plus(passwd)}@{host}:{port}/{dbname}{params}"


def _get_mssql_dsn(service_object: dict[str, Any], secrets: dict[str, Any]) -> str:
    host = service_object.get("host", "localhost")
    port = service_object.get("port", 1443)
    driver = "{ODBC Driver 17 for SQL Server}"
    user = secrets[service_object["secret"]["keys_mapping"]["user_key"]]
    passwd = secrets[service_object["secret"]["keys_mapping"]["password_key"]]
    dbname = service_object["dbname"]
    if service_object.get("params"):
        params = ";".join([f"{k}={v}" for k, v in service_object["params"].items()])
        params += ";"
    else:
        params = ""
    dsn = f"DRIVER={driver};SERVER={host};PORT={port};DATABASE={dbname};UID={user};PWD={passwd};{params}"
    return dsn


def _get_mysql_dsn(service_object: dict, secrets: dict) -> dict:
    # TODO: make sure SSL cert possible to add
    # DSN not supported: https://dev.mysql.com/doc/connector-python/en/connector-python-connectargs.html

    host = service_object["host"]
    port = service_object.get("port") or 3306
    user = secrets[service_object["secret"]["keys_mapping"]["user_key"]]
    passwd = secrets[service_object["secret"]["keys_mapping"]["password_key"]]
    dbname = service_object["dbname"]
    params = service_object.get("params", {})

    connection_details = {
        "host": host,
        "port": port,
        "user": user,
        "passwd": passwd,
        "db": dbname,
    }

    return {**connection_details, **params}


def _get_cloud_storage_dsn(service_object: dict, secrets: dict) -> dict:
    """Build a contextualized object used for connecting with a cloud storage service.

    For cloud storage buckets, the object will contain the bucket name, and optionally
    additional credentials used by the specific CloudStorageHandler to connect. Cloud
    credentials are purposefully not provided via qualified URIs to avoid leaking them
    through logs, since the file URIs would contain credentials in this case. Authentication
    to these services is instead handled via their respective StorageHandler implementations.
    """

    parsed_secrets = {}

    if not service_object.get("bucket"):
        raise exceptions.InvalidArgumentError(
            "Bucket name must be specified for storage service when driver is AWS or GCS"
        )

    parsed_secrets["bucket"] = service_object["bucket"]
    parsed_secrets["credentials"] = {}
    if service_object.get("prefix"):
        parsed_secrets["prefix"] = service_object["prefix"]
    if service_object.get("host"):
        parsed_secrets["endpoint_url"] = service_object["host"]

    if not service_object.get("secret"):
        # if there's no secret keys mapping, credentials will be inferred from
        # the environment.
        return parsed_secrets

    # for AWS buckets, HMAC credentials may be defined within secrets
    # contextualize key names to be used with the AWS SDK
    parsed_secrets["credentials"]["aws_access_key_id"] = secrets.get(
        service_object["secret"]["keys_mapping"].get("cs.access_key_id")
    )
    parsed_secrets["credentials"]["aws_secret_access_key"] = secrets.get(
        service_object["secret"]["keys_mapping"].get("cs.secret_access_key")
    )
    parsed_secrets["credentials"]["aws_session_token"] = secrets.get(
        service_object["secret"]["keys_mapping"].get("cs.session_token")
    )

    # for GCS buckets, additional credentials are stored as a base64 encoded JSON string,
    # decode & deserialize it
    if service_object["driver"] == "GCS":
        service_account_credentials = secrets[service_object["secret"]["keys_mapping"]["cs.base64_credentials"]]
        service_account_credentials = base64.b64decode(service_account_credentials)
        service_account_credentials = json.loads(service_account_credentials)
        parsed_secrets["credentials"].update(service_account_credentials)

    return parsed_secrets


def _get_sftp_dsn(service_object: dict, secrets: dict) -> dict:
    """Build an object containing necessary credentials for connecting to an SFTP server."""

    try:
        host = service_object["host"]
        username = secrets[service_object["secret"]["keys_mapping"]["sftp.username"]]
    except KeyError as exc:
        raise exceptions.InvalidArgumentError(
            f"host and keys_mapping should be correctly specified on services of type " f"'sftp'. KeyError: {exc}"
        ) from exc

    # allow to optinally specify port, ssh private_key and prefix
    password = secrets.get(service_object["secret"]["keys_mapping"].get("sftp.password"))
    port = secrets.get(service_object["secret"]["keys_mapping"].get("sftp.port"), 22)
    private_key = secrets.get(service_object["secret"]["keys_mapping"].get("sftp.private_key"))
    private_key_passphrase = secrets.get(service_object["secret"]["keys_mapping"].get("sftp.private_key_passphrase"))
    prefix = service_object.get("prefix")

    creds = {
        "host": host,
        "username": username,
        "password": password,
    }

    if port:
        creds.update({"port": port})
    if private_key:
        creds.update({"private_key": private_key})
        if private_key_passphrase:
            creds.update({"private_key_passphrase": private_key_passphrase})
    if prefix:
        creds.update({"prefix": prefix})

    return creds


def _get_redis_dsn_kwargs(service_object: dict, secrets: dict | None = None) -> dict:
    # secrets aren't being used with Redis for now, raise an exception if secrets are passed
    if secrets:
        raise exceptions.NotImplementedError("Redis secrets handling is not yet implemented")
    return {
        "host": service_object.get("host"),
        "port": service_object.get("port") or 6379,
        "db": service_object.get("dbname") or 0,
    }


def _get_api_secrets(service_object: dict, secrets: dict) -> dict:
    """
    Get API secrets for all pipelines running against API endpoints.

    Below is an example for Salesforce:
    It expects a service object with mappings of env variable names to Salesforce handler parameter names.

    Example:
    -------
    {
        "secret": {
            "keys_mapping": {
                "username": "SF_USER",
                "password": "SF_PASSWORD",
                ...
            }
        }
    }

    Secrets is a dictionary of resolved local variables.

    Example:
    -------
    {
        "SF_USER": "xoxo",
        "SF_PASSWORD": "yolo",
    }

    creds is a dictionary with appropriately named keys and retrieved variables.

    Example:
    -------
    {
        "username": "xoxo",
        "password": "yolo",
    }

    """
    creds = {}
    try:
        key_mapping = service_object["secret"]["keys_mapping"]
        for key, value in key_mapping.items():
            creds[key] = secrets[value]
    except KeyError as e:
        raise exceptions.EnvironmentConfigurationError(
            f"Couldn't reference enviroment variable or its mapping {e.args}."
        ) from e

    return creds


def _get_kafka_secrets(service_object: dict, secrets: dict | None = None) -> dict:
    # Authentication in Kafka is implemented in the Helm chart
    # security keys are handled in config
    configs = {
        "bootstrap_servers": service_object["bootstrap_servers"],
    }
    if service_object.get("security_protocol"):
        security_protocol = service_object.get("security_protocol")
        certfile_location = service_object.get("certfile_location")
        keyfile_location = service_object.get("keyfile_location")
        configs.update(
            {
                "security_protocol": security_protocol,
                "certfile_location": certfile_location,
                "keyfile_location": keyfile_location,
            }
        )
    return configs


def _get_iceberg_secrets(service_object: dict, secrets: dict) -> dict:

    # create a connection URI for Iceberg SQL Catalog
    uri = None
    sql_catalog = service_object.get("sql_catalog")
    if sql_catalog:
        host = sql_catalog.get("catalog_host")
        port = sql_catalog.get("port", 5432)
        dbname = sql_catalog.get("dbname")
        if secrets:
            user = secrets[service_object["secret"]["keys_mapping"]["user_key"]]
            passwd = secrets[service_object["secret"]["keys_mapping"]["password_key"]]
            uri = f"postgresql://{user}:{urllib.parse.quote_plus(passwd)}@{host}:{port}/{dbname}"

    configs = {
        "catalog_uri": uri,
        "catalog_name": service_object["catalog_name"],
        "catalog_type": service_object["catalog_type"],
        "aws_region": service_object.get("region"),
    }
    return configs


class SecretsHandlerInterface(ABC):
    """Secrets handler interface."""

    @abstractmethod
    def _read_secrets(self, oid: dict) -> dict:
        pass

    @abstractmethod
    def get_service(self, service_name, env_config, mode="readonly") -> TypeHandler:
        pass

    @staticmethod
    def _parse_service_secrets(service_object, secrets) -> dict:
        """Parse secrets values & return a contextualized object used for connecting.
        This object is then used by SecretsHandler.get_service to acquire a connection.
        """

        dsn_mapping = {
            "PostgreSQL": _get_postgres_dsn,
            "MSSQL": _get_mssql_dsn,
            "Redshift": _get_postgres_dsn,
            "AWSS3": _get_cloud_storage_dsn,
            "GCS": _get_cloud_storage_dsn,
            "SFTP": _get_sftp_dsn,
            "Redis": _get_redis_dsn_kwargs,
            "Salesforce": _get_api_secrets,
            "MySQL": _get_mysql_dsn,
            "SalesforceV2": _get_api_secrets,
            "Khoros": _get_api_secrets,
            "Workday": _get_api_secrets,
            "Stripe": _get_api_secrets,
            "Jira": _get_api_secrets,
            "GoogleSheets": _get_api_secrets,
            "Qualtrics": _get_api_secrets,
            "DynamoDB": lambda *args: {},
            "Athena": lambda *args: {},
            "Kafka": _get_kafka_secrets,
            "LivePerson": _get_api_secrets,
            "Iceberg": _get_iceberg_secrets,
            "Ziphq": _get_api_secrets,
        }

        # TODO: move check to config parser
        if service_object.get("secret") and not service_object["secret"].get("keys_mapping"):
            raise exceptions.InvalidArgumentError(
                "service's secret keys_mapping should be defined when secret is also defined"
            )

        try:
            return {"dsn": dsn_mapping[service_object["driver"]](service_object, secrets)}
        except KeyError as exc:
            raise exceptions.InvalidArgumentError(
                f"Can't generate DSN: unknown driver: {service_object['driver']}/ malformed secrets"
            ) from exc

    @staticmethod
    def _get_service_handler(service_name, service_object, secrets, env_config, handler_kwargs) -> TypeHandler:
        # TODO: move service type checks to config validator
        # generate handler for service
        match service_object.get("type"):
            case "db":
                dsn = secrets["dsn"]
                return DBHandlerFactory.get_handler(service_object["driver"], dsn, **handler_kwargs)
            case "iceberg":
                return IcebergCatalogHandler(**secrets["dsn"])
            case "storage":
                if service_object["driver"] == "AWSS3" and env_config.get("aws_region"):
                    secrets.update({"endpoint_region": env_config.get("aws_region")})
                return get_storage_handler(service_object["driver"], **secrets["dsn"], **handler_kwargs)
            case "salesforce":
                return SalesforceHandler(**secrets["dsn"])
            case "salesforce_v2":
                return SalesforceHandlerV2(**secrets["dsn"])
            case "khoros_care":
                return KhorosCareHandler(**secrets["dsn"])
            case "workday":
                host = f"https://{service_object['host']}"
                return SimpleHTTPHandler(host=host, **secrets["dsn"], **handler_kwargs)
            case "stripe":
                return StripeHandler(
                    platform_account=secrets["dsn"]["platform_account"],
                    connected_account=secrets["dsn"]["connected_account"],
                    secret_key=secrets["dsn"]["secret_key"],
                )
            case "jira":
                return JiraHandler(platform_user=secrets["dsn"]["platform_user"], api_token=secrets["dsn"]["api_token"])
            case "google_sheets":
                return GoogleSheetsHandler(secrets["dsn"]["keyfile_dict"])
            case "qualtrics":
                return QualtricsHandler(secrets["dsn"]["api_token"])
            case "stream":
                if service_object["driver"] == "Kafka":
                    return KafkaHandler(**secrets["dsn"])
            case "live_person":
                return LivePersonHandler(**secrets["dsn"])
            case "ziphq":
                return ZiphqHandler(secrets["dsn"]["api_token"], service_object.get("host"))
            case None:
                raise exceptions.InvalidArgumentError(f"Undefined service type for service {service_name}")
            case _:
                raise exceptions.InvalidArgumentError(
                    f"Unknown service type ({service_object['type']}) for service {service_name}"
                )

    @staticmethod
    def _init_service_object(service_name, env_config, mode):
        """
        Initiate service object.
        Based on service name and environment config, this automatically authenticates with
        the specified service based on it's defined secrets path.
        """
        # don't modify original env_config
        env_config = deepcopy(env_config)

        try:
            service_object = env_config["services"][service_name]
        except KeyError as exc:
            raise exceptions.InvalidArgumentError(
                f"Service {service_name} undefined within environment config"
            ) from exc

        # get params from service object
        handler_kwargs = service_object.get("handler_kwargs", {})

        # contextualize service hostname: "service-{environment}-{region}-rds.{domain}"
        if service_object.get("host"):
            service_object["host"] = service_object["host"].format(
                environment=env_config["environment"],
                region=env_config["region"],
                domain=env_config["domain"],
            )

        return env_config, service_object, handler_kwargs
