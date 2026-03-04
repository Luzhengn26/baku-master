"""
Main entrypoint for baku.

Here we parse arguments, configure the root logger, adding necessary handlers, and then execute
the specified pipeline.

usage: baku [-h] [--pipeline-parameters PIPELINE_PARAMETERS] --pipeline-config
            PIPELINE_CONFIG --environment ENVIRONMENT --region REGION

Process one data pipeline.

optional arguments:
  -h, --help            show this help message and exit
  --pipeline-parameters PIPELINE_PARAMETERS
                        Custom parameters to be used in the Job execution. The
                        params must be formatted as JSON where each key will
                        refer to the job name and the value must contain
                        another JSON mapping the values for each dynamic
                        param. Example: {"alter-table-layout":
                        {"table_schema": "etl_reporting", "table_name":
                        "..."}}

required named arguments:
  --pipeline-config PIPELINE_CONFIG, -p PIPELINE_CONFIG
                        Path to YAML configuration file for the pipeline.
  --environment ENVIRONMENT
                        Application's environment. Optionally provided via the
                        N26_ENV environment variable.
  --region REGION       AWS Region where the application is running.
                        Optionally provided via the N26_REGION environment
                        variable.

"""

# Python Standard Library
import sys

# Baku Dependencies
from baku import exceptions
from baku.logger import wrap_logger
from baku.pipeline import load_pipeline
from baku.utils.argparser import parse_args
from config import load_configurations

# run pipeline
# catch all unhandled exceptions here
try:
    # parse input arguments
    args = vars(parse_args())

    # load environment's configurations
    config = load_configurations(environment=args["environment"], region=args["region"])
    config.setup_logging(environment=args["environment"])

    logger = wrap_logger(config.logger, pipeline_filename=args["pipeline_config"])
    logger.debug(f"Got input arguments: {args}")
    logger.debug(f"Parsed environment config: {config.env_config}")

    pipeline = load_pipeline(
        pipeline_path=args["pipeline_config"],
        pipeline_parameters=args["pipeline_parameters"],
        config=config,
        logger=logger,
    )

    logger = wrap_logger(logger, pipeline_id=pipeline.id, pipeline_name=pipeline.name)
    logger.info(f"Starting pipeline: {pipeline.name}")

    pipeline_result = pipeline.run()
except exceptions.ParsingError as err:
    logger.critical(f"Error parsing config file: {err}", exc_info=err)
    raise err
except exceptions.PipelineLockNotAvailableError:
    logger.error("Unable to acquire lock for pipeline -- exiting")
    sys.exit(0)
except Exception as err:
    pipeline.set_pipeline_failed()
    logger.error(
        f"Exiting due to uncaught exception during execution of pipeline " f"{args['pipeline_config']}",
        exc_info=err,
    )
    raise exceptions.BakuError(f"Uncaught exception during pipeline execution: {err}") from err
else:
    if pipeline_result["state"].group in ("SUCCESS", "SKIPPED"):
        logger.debug(f"Pipeline result: {pipeline_result}")
        logger.info(f"Pipeline {pipeline.name} finished successfully with state {pipeline_result['state']}")
        sys.exit()
    else:
        logger.debug(f"Pipeline result: {pipeline_result}")
        logger.critical(f"Pipeline failed: {pipeline.name}", exc_info=pipeline_result["exception"])
        raise pipeline_result["exception"]
