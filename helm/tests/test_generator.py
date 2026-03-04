# Python Standard Library
import sys
from unittest.mock import mock_open, patch

# Third Party Dependencies
from generator import BAKU_ROOT_PATH
from generator.__main__ import main
from generator.helm_factory import HelmFactory
from generator.utils import list_pipelines, read_yaml


def test_generator_usage(get_test_no_schedule_path, get_test_pipeline_location, capsys):
    sys.argv = ["generator.py", "--path", None, "--changelog", None, "--pipeline_dir", get_test_pipeline_location]
    actual_result = main()
    assert actual_result is None

    captured_result = capsys.readouterr()
    assert captured_result.out == ""
    assert captured_result.err == ""

    # parse path with multiple pipelines, while skipping ones without schedule defined
    sys.argv = [
        "generator.py",
        "--path",
        get_test_pipeline_location,
        "--changelog",
        None,
        "--pipeline_dir",
        get_test_pipeline_location,
    ]
    # actual_result = main()
    # assert actual_result is None

    # captured_result = capsys.readouterr()
    # assert "debugging-demo-no-schedule.yaml don't have a schedule, hence skipping" in captured_result.out
    # assert captured_result.err == ""


def test_generate_files_from_provided_path(get_test_pipeline_location):
    # if specific path is provided changelog should not be taken into account
    changelog = "random_path/pipelines/debugging-demo/debugging-demo.yaml"
    for path in list_pipelines(get_test_pipeline_location, changelog):
        pipeline_config = read_yaml(BAKU_ROOT_PATH / path)
        envs = pipeline_config.get("environments", ["live"])
        regions = pipeline_config.get("regions", ["fra"])
        schedule = pipeline_config.get("schedule")

        helm_file = HelmFactory.build(path, envs[0], regions[0], schedule)
        if "no-schedule" in str(path):
            # yaml files with empty schedule should be skipped
            assert helm_file is None
        else:
            assert isinstance(helm_file.image_name, str)
            assert isinstance(helm_file.cpu_request, str)
            assert isinstance(helm_file.memory_request, str)
            assert isinstance(helm_file.environment, str)
            assert isinstance(helm_file.region, str)
            assert isinstance(helm_file.restrict_scale_down, str)


def test_generate_files_from_changelog(get_test_pipeline_location):
    # if changelog is provided without specific path, only yaml files should be read and processed
    file_path = "tests/src/changes.txt"
    mock_changelog_content = f"{get_test_pipeline_location}/debugging-demo/\n,123.txt,text.txt,script.sql.jinja2"

    found_yaml_paths = []
    with patch("builtins.open", mock_open(read_data=mock_changelog_content)):
        found_yaml_paths = list_pipelines(
            path=None, changelog=file_path, pipeline_folder_name=get_test_pipeline_location
        )

    assert len(found_yaml_paths) == 3

    for path in found_yaml_paths:
        pipeline_config = read_yaml(BAKU_ROOT_PATH / path)
        envs = pipeline_config.get("environments", ["live"])
        regions = pipeline_config.get("regions", ["fra"])
        schedule = pipeline_config.get("schedule")

        helm_file = HelmFactory.build(path, envs[0], regions[0], schedule)
        if "no-schedule" in str(path):
            # yaml files with empty schedule should be skipped
            assert helm_file is None
        else:
            assert isinstance(helm_file.image_name, str)
            assert isinstance(helm_file.cpu_request, str)
            assert isinstance(helm_file.memory_request, str)
            assert isinstance(helm_file.environment, str)
            assert isinstance(helm_file.region, str)
            assert isinstance(helm_file.restrict_scale_down, str)
