# Python Standard Library
import os
from functools import cached_property
from pathlib import Path

# Baku Dependencies
from baku.handlers.alerts import DatadogHandler
from baku.handlers.secrets import EnvVarHandler
from baku.logger import config_logger, get_logger
from baku.utils.yaml import parse_yaml

# In Docker, src contents (including src/config) are copied to /app and ./configs folder is copied to /app/configs
# So config/ and configs/ are siblings. For local dev, we go up from src/config to find configs
CONFIGS_DIR = Path("/app") / "configs" if Path("/app").exists() else Path(__file__).parent.parent.parent / "configs"


class Config:
    """Holds the reference for configurations in Baku 2.0

    It will find the correct configuration file to load according
    to the environment and region.

    It will setup the logger and common objects used to access
    metadata for example.
    """

    def __init__(self, environment: str = "local", region: str | None = None):
        self.env_config = self._parse_env_config(environment, region)
        self.environment = environment
        self.region = environment

    @cached_property
    def secrets_handler(self):
        return EnvVarHandler()

    @property
    def metadata_handler(self):
        return self.secrets_handler.get_service(self.env_config["metadata_service"], self.env_config)

    @property
    def alert_handler(self):
        host = os.getenv("DD_AGENT_HOST")
        if host is None:
            host = self.env_config["alerts"]["datadog"]["host"]
        port = self.env_config["alerts"]["datadog"]["port"]
        return DatadogHandler(host, port)

    @property
    def logger(self):
        return get_logger("baku")

    def setup_logging(self, environment: str):
        log_config_file_name = "logging_local" if environment == "local" else "logging"
        log_config_path = CONFIGS_DIR / f"{log_config_file_name}.yaml"

        # Ensure log dir exists
        os.makedirs(self.env_config["log_dir"], exist_ok=True)

        # TODO: Keep only ENVs once Live deployment is in Kubernetes
        log_dir = os.getenv("LOG_DIR", self.env_config["log_dir"])
        elk_addr = os.getenv("ELK_ADDR", self.env_config["elk_addr"])

        config_logger(
            str(log_config_path),
            log_dir=log_dir,
            elk_addr=elk_addr,
            name="baku",
        )

    @staticmethod
    def _parse_env_config(environment: str, region: str | None = None):
        if environment == "local":
            config_file_name = "config_local"
        else:
            config_file_name = "_".join([s for s in ["config", environment, region] if s])

        config_file = CONFIGS_DIR / f"{config_file_name}.yaml"

        return parse_yaml(str(config_file))
