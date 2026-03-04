# Python Standard Library
import uuid

# Baku Dependencies
from baku.logger import wrap_logger
from baku.pipeline import Pipeline
from baku.utils import get_base_directory
from baku.utils.yaml import parse_yaml


def load_pipeline(pipeline_path, config, logger, pipeline_parameters=None):
    if pipeline_parameters is None:
        pipeline_parameters = {}

    pipeline_id = str(uuid.uuid4())
    base_directory = get_base_directory(pipeline_path)
    pipeline_config = parse_yaml(pipeline_path)
    logger.debug(f"Parsed pipeline config: {pipeline_config}")

    # build logger
    logger = wrap_logger(
        logger,
        environment=config.env_config["environment"],
        pipeline_name=pipeline_config["name"],
        pipeline_id=pipeline_id,
    )

    # setup secret and metadata handler
    secrets_handler = config.secrets_handler
    metadata_handler = config.metadata_handler
    alert_handler = config.alert_handler

    return Pipeline(
        config.env_config,
        pipeline_config,
        secrets_handler,
        metadata_handler,
        alert_handler,
        logger,
        base_directory,
        pipeline_parameters,
        id=pipeline_id,
    )
