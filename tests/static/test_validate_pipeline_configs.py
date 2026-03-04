"""Static tests to check pipeline config."""

# Python Standard Library
import collections
import os
from pathlib import Path
from typing import Any

# Third Party Dependencies
import pytest

# Baku Dependencies
from baku import validator
from baku.jobs import all_job_schemas

NEW_LINE = "\n"  # newline cannot be used in the fstring {}


def test_pipeline_json_schema(base_pipeline_schema: dict[str, Any]):
    """
    This test checks that the schema for the base pipeline is valid.

    Note: jobs schemas defined included in "$defs" section of the pipeline schema are not covered by this test.
    """
    # Validate the base pipeline schema
    validation_errors = validator.validate_json_schema(base_pipeline_schema)
    assert validation_errors == [], f"Schema validation for base pipeline failed: {NEW_LINE.join(validation_errors)}"


@pytest.mark.parametrize("job_type, job_schema", all_job_schemas.items())
def test_job_json_schema(job_type: str, job_schema: dict[str, Any]):
    """
    This test checks that the schema for every Baku job is valid.
    """
    # Validate the base pipeline schema
    validation_errors = validator.validate_json_schema(job_schema)
    assert validation_errors == [], f"Schema validation for job {job_type} failed: {NEW_LINE.join(validation_errors)}"


def test_missing_sql_template_references(
    all_sql_template_references_from_pipelines: set[str], all_sql_templates: set[str]
):
    """
    This test checks that all SQL Jinja template references in the pipelines actually exist.

    Note: this test does not check if the templates are valid SQL or valid Jinja templates.
    """
    missing_templates = all_sql_template_references_from_pipelines - all_sql_templates

    assert (
        len(missing_templates) == 0
    ), f"Missing SQL Jinja templates referenced in pipelines: {NEW_LINE.join(sorted(missing_templates))}"


def test_unused_sql_templates(all_sql_template_references_from_pipelines: set[str], all_sql_templates: set[str]):
    """
    This test checks that there are no unused SQL Jinja templates in the pipelines.

    Note: this test does not check if the templates are valid SQL or valid Jinja templates.
    """
    unused_templates = all_sql_templates - all_sql_template_references_from_pipelines

    assert (
        len(unused_templates) == 0
    ), f"Unused SQL Jinja templates not referenced in any pipeline: {NEW_LINE.join(sorted(unused_templates))}"


def test_validate_pipeline_definition(
    pipeline_path_and_content: tuple[Path, dict[str, Any]], base_pipeline_schema: dict[str, Any]
):
    """Crawls the pipelines and checks if there are any critical error already existing in there."""
    pipeline_path, pipeline_content = pipeline_path_and_content
    pipeline_errors = validator.validate_yaml_file(pipeline_content, base_pipeline_schema)
    if len(pipeline_errors) > 0:
        print(f"{pipeline_path} has errors:{NEW_LINE} {NEW_LINE.join(pipeline_errors)}")

    assert pipeline_errors == []


def test_validate_uniqueness_of_pipeline_names(pipeline_names_per_region: tuple[str, list[str]]):
    """Crawls the pipelines files and collect pipeline names in order to check if all the pipelines in Baku are unique."""

    region, pipeline_names = pipeline_names_per_region
    duplicate_names = [item for item, count in collections.Counter(pipeline_names).items() if count > 1]

    assert (
        len(duplicate_names) == 0
    ), f"Found duplicate pipelines names in region {region}: {', '.join(duplicate_names)}"


def test_validate_uniqueness_of_pipeline_file_names(pipeline_paths_per_region: tuple[str, list[str]]):
    """
    Crawls the pipelines files and collect file names in order to check.

    - if all the pipeline file names in Baku are unique by region
    - important for k8s cronjob deployment
    """
    region, pipeline_paths = pipeline_paths_per_region
    file_names = [os.path.splitext(os.path.basename(f))[0] for f in pipeline_paths]

    # need to check file name without suffix
    duplicate_names = [item for item, count in collections.Counter(file_names).items() if count > 1]
    assert (
        len(duplicate_names) == 0
    ), f"Found duplicate pipelines names (without suffix) in region {region}: {', '.join(duplicate_names)}"


def test_validate_pipeline_file_name(pipeline_path: Path):
    """
    Checks if the pipeline name in Baku are less than or equal to 47 chars without suffix
    It is important for k8s cronjob deployment
    """

    # need to check file name without suffix (file extension)
    file_name = pipeline_path.name
    assert (
        "_" not in file_name
    ), f"Invalid file name. Active (scheduled) pipelines must not use underscores. ({pipeline_path})"

    assert (
        len(pipeline_path.stem) <= 47
    ), f"Found lengthy pipeline filenames (more than 47 chars without suffix): {pipeline_path.stem}"


def test_validate_pipeline_job_dependency(pipeline_path_and_content: tuple[str, dict[str, Any]]):
    """
    Tests to validate if there are no jobs which depends on non-existing jobs
    """
    """
    invalid_jobs_dict = {
        "<invalid_job_name>": [<non-existing-job-name_1>, ...],
        ...
    },
    """
    pipeline_path, loaded_yaml = pipeline_path_and_content
    invalid_jobs_dict = {}
    jobs_names_set = set(loaded_yaml["jobs"].keys())
    for job_name, job_desc in loaded_yaml["jobs"].items():
        non_existsing_jobs = set(job_desc.get("depends_on", [])) - jobs_names_set
        if non_existsing_jobs:
            invalid_jobs_dict[job_name] = non_existsing_jobs

    assert len(invalid_jobs_dict) == 0, NEW_LINE.join(
        [
            f"{pipeline_path} job '{job_name}' have non-existing dependencies: {list(non_ex_jobs)}"
            for job_name, non_ex_jobs in invalid_jobs_dict.items()
        ]
    )


def test_validate_pipelines_region(pipeline_path_and_content: tuple[str, dict[str, Any]]):
    """
    Test to validate the deployment region/env of pipeline configuration.
    """
    _, loaded_yaml = pipeline_path_and_content
    valid_regions = ["fra", "ore"]
    regions = loaded_yaml.get("regions", ["fra"])

    invalid_regions = [reg for reg in regions if reg not in valid_regions]

    assert len(invalid_regions) == 0, f"Invalid regions: {str(invalid_regions)} found in pipeline definition"


def test_validate_pipelines_env(pipeline_path_and_content: tuple[str, dict[str, Any]]):
    """
    Test to validate the deployment region/env of pipeline configuration.
    """
    _, loaded_yaml = pipeline_path_and_content
    valid_envs = ["live", "dev", "staging"]
    envs = loaded_yaml.get("environments", ["live"])

    invalid_envs = [env for env in envs if env not in valid_envs]

    assert len(invalid_envs) == 0, f"Invalid regions: {str(invalid_envs)} found in pipeline definition"
