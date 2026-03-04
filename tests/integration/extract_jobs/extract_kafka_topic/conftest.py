# Python Standard Library
import inspect
import pathlib
from contextlib import contextmanager

# Third Party Dependencies
import pytest


@pytest.fixture
def baku_kafka(config):
    return config.secrets_handler.get_service("local_kafka", config.env_config)


@pytest.fixture
def setup_and_reset_kafka_topic(logger):
    @contextmanager
    def _func(handler, topic_name: str, fixtures_path: pathlib.Path | None = None):
        """Run actions before and after each test case.

        It aims to set up fixtures and dependencies and also clean
        the state of the kafka test environment after each test finishes running.
        By default, the fixtures_path will be a folder called "fixtures" in the directory of the caller file.
        """
        try:
            # 1 - Drop and create a topic
            handler.delete_topic(topic_name, if_exist=True)
            handler.create_topic(topic_name)

            if not fixtures_path:
                caller_file = pathlib.Path((inspect.stack()[2])[1])
                fixtures_path = caller_file.parent / "fixtures"

            # 2 - List all objects under fixtures path and populate topic
            kafka_fixtures = fixtures_path / "kafka"

            for filename in sorted(pathlib.Path(kafka_fixtures).rglob("*.csv")):
                with open(filename) as f:
                    for line in f:
                        handler.produce(
                            topic=topic_name,
                            value=line,
                            key=filename.stem,
                        )

            # 3 - Run tests
            yield handler
        except Exception as err:
            logger.info(err)
            raise err
        finally:
            # 4 - Drop the topic
            handler.delete_topic(topic_name, if_exist=True)

    return _func
