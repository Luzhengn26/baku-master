# Python Standard Library
from unittest.mock import Mock, patch

# Third Party Dependencies
from freezegun import freeze_time

# Baku Dependencies
from automation.generators import AbstractPipelineGenerator


@freeze_time("2022-02-15 01:00:00")
@patch.multiple(
    "automation.generators.AbstractPipelineGenerator",
    __abstractmethods__=set(),
    __init__=Mock(return_value=None),
)
def test_generate_crontab_entry():
    abstract_pipeline_generator = AbstractPipelineGenerator()
    assert abstract_pipeline_generator.generate_new_pipeline_version_suffix() == "20220215010000"
