"""Conftest for static tests."""

# Python Standard Library
from pathlib import Path
from typing import Any

# Third Party Dependencies
import pytest

# Baku Dependencies
from baku.pipeline import Pipeline
from baku.utils import get_all_pipelines, get_pipelines_root, resolve_template_path


@pytest.fixture(scope="session")
def base_pipeline_schema():
    """
    For this POC we just refer to Pipeline.schema. ideally unit tests would craft their own stub schema.

    ideally we would supply a command-line entrypoint (something like `baku generate_schema`) that
    generates this central schema as a JSON file, and keep this file in version control
    (remember that the source of truth for the job schema themselves will be the `schema`
    attribute that is defined in each JobInterface implementation).
    """
    return Pipeline.schema


@pytest.fixture(scope="session")
def all_sql_templates() -> set[str]:
    """Find all SQL Jinja template files in the pipelines directory tree."""
    pipelines_root = get_pipelines_root()
    templates = set()
    # Search for all *.sql and *.sql.jinja2 files in the pipelines directory tree
    for pattern in ["*.sql.jinja2", "*.sql"]:
        for sql_file in pipelines_root.rglob(pattern):
            # Store relative path from pipelines root
            relative_path = sql_file.relative_to(pipelines_root)
            templates.add(str(relative_path))

    return templates


@pytest.fixture(scope="session")
def all_sql_template_references_from_pipelines() -> set[str]:
    """Extract all SQL template file references from pipeline configurations.

    This fixture analyzes all pipeline YAML files and extracts references to SQL template files used by various job
    types. It resolves template paths (including wildcards and relative paths) and returns a set of relative paths
    from the pipelines root directory.

    The function handles three types of jobs that reference SQL templates:
    - RunSqlJob: Uses 'sql_template_paths' parameter (list of templates)
    - RedshiftToFileExportJob: Uses 'query.template' parameter (single template)
    - ExportToSalesforceJob: Uses 'upload_query.template_file' and optional
      'on_failure.*.template_file' parameters

    Returns:
        set[str]: A set of relative path strings (relative to pipelines root) for all
            SQL template files referenced in the pipeline configurations. Paths are
            normalized to use forward slashes and are relative to the pipelines directory.

    Behavior:
        - Resolves wildcard patterns (e.g., "templates/*.sql.jinja2") to actual files
        - Handles relative paths (e.g., "../shared/template.sql") correctly
        - Skips templates that are outside the pipelines root directory
        - Prints warnings for templates outside the pipelines root
        - Returns an empty set if no templates are found

    Example:
        Given pipeline files that reference:
        - "template.sql.jinja2" (direct reference)
        - "../shared/common.sql.jinja2" (relative path)
        - "queries/*.sql.jinja2" (wildcard pattern)

        Returns:
        {"template.sql.jinja2", "shared/common.sql.jinja2", "queries/query1.sql.jinja2", ...}

    Note:
        This fixture is session-scoped for performance, as template resolution can be expensive when dealing with many
        pipeline files and wildcard patterns.
    """
    pipelines = get_all_pipelines()
    pipelines_root = get_pipelines_root()
    template_refs = set()
    for pipeline_file_path, pipeline_content in pipelines.items():
        pipeline_file_dir = pipeline_file_path.parent
        template_paths = []
        # Navigate through the YAML structure to find sql_template_paths
        for job_config in pipeline_content["jobs"].values():
            match job_config["job_type"]:
                case "RunSqlJob":
                    template_paths += job_config["params"]["sql_template_paths"]
                case "RedshiftToFileExportJob":
                    template_paths.append(job_config["params"]["query"]["template"])
                case "ExportToSalesforceJob":
                    template_paths.append(job_config["params"]["upload_query"]["template_file"])
                    # Check for on_failure templates
                    if on_failure_config := job_config["params"].get("on_failure"):
                        for config in on_failure_config.values():
                            template_paths.append(config["template_file"])
        # Resolve found template paths (handling wildcards and relative paths)
        for template_path in template_paths:
            resolved_templates = resolve_template_path(template_path, pipeline_file_dir)
            for resolved_template in resolved_templates:
                try:
                    relative_path = resolved_template.relative_to(pipelines_root)
                    template_refs.add(str(relative_path))
                except ValueError:
                    print(f"Template {resolved_template} is outside pipelines root, skipping.")

    return template_refs


@pytest.fixture(scope="session", params=get_all_pipelines().items())
def pipeline_path_and_content(request) -> tuple[Path, dict[str, Any]]:
    """
    Get full path and yaml contents as fixture.

    This fixture is parametrized to run tests against all pipeline files.
    Each test execution receives a tuple of (Path, dict) where:
    - Path: Full path to the pipeline YAML file
    - dict: Parsed YAML content of the pipeline file

    Returns:
        tuple[Path, dict[str, Any]]: Pipeline file path and its parsed content
    """
    return request.param


@pytest.fixture(scope="session", params=get_all_pipelines().keys())
def pipeline_path(request):
    """Get full paths to the files as fixture."""
    return request.param


@pytest.fixture(
    scope="session",
    params=[
        (r, [v["name"] for v in get_all_pipelines().values() if r in v.get("regions", [])]) for r in ["fra", "ore"]
    ],
)
def pipeline_names_per_region(request):
    """Get pipelines names per region as fixture."""
    return request.param


@pytest.fixture(
    scope="session",
    params=[(r, [k for k, v in get_all_pipelines().items() if r in v.get("regions", [])]) for r in ["fra", "ore"]],
)
def pipeline_paths_per_region(request):
    """Get yaml files paths per region as fixture."""
    return request.param
