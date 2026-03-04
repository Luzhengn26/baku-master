"""Scheduler main class."""

# Python Standard Library
import datetime
from time import sleep

# Baku Dependencies
from baku import exceptions
from baku.scheduler import Scheduler
from baku.scheduler.argparser import parse_args
from config import load_configurations


def main():
    try:
        # Parse input arguments.
        args = parse_args()

        # load environment's configurations
        config = load_configurations(environment=args["environment"], region=args["region"])
        config.setup_logging(environment=args["environment"])
        config.logger.extra.update({"context": "baku.scheduler"})

        scheduler = Scheduler(
            config.metadata_handler,
            env=config.env_config["environment"],
            region=config.env_config["region"],
            elk_addr=config.env_config["elk_addr"],
            logger=config.logger,
        )

        scheduler.clone_github_repo()
        scheduler.update_pipelines()
        config.logger.info("Scheduler started")
        while True:
            if datetime.datetime.now().minute % 5 == 0:  # every 5 min
                scheduler.update_pipelines()
            scheduler.run()
            sleep(20)

    except Exception as err:
        config.logger.error(
            "Exiting due to uncaught exception.",
            exc_info=err,
        )
        raise exceptions.BakuError(f"Uncaught exception when starting scheduler: {err}") from err


if __name__ == "__main__":
    main()
