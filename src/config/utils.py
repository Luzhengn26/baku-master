# Baku Dependencies
import config


def load_configurations(environment: str, region: str):
    """Define the Baku's configuration based on the given configuration files.

    @example:
        from baku.config import load_configurations

        load_configurations("./configs/config_dev.yaml", "./configs/logging_dev.yaml")
    """
    config.config = config.Config(environment=environment, region=region)
    return config.config
