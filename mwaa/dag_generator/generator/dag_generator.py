"""
DAG Generation Logic

This module contains the core logic for generating Airflow DAGs from Baku pipeline YAML files.
"""

# Python Standard Library
import logging
from pathlib import Path

# Local imports
from .models import DAGFileBuilder, DAGTemplateFile, PipelineYamlFile

logger = logging.getLogger(__name__)


def list_pipeline_files(pipeline_dir: Path) -> list[Path]:
    """List all YAML files in the pipelines directory, excluding docs.yaml."""
    if not pipeline_dir.exists():
        raise Exception(f"Pipeline directory does not exist: {pipeline_dir}")

    yaml_files = [f for f in pipeline_dir.rglob("*.yaml") if f.name != "docs.yaml"]
    return yaml_files


def generate_dags(
    pipeline_dir: Path,
    output_dir: Path,
    template_path: Path,
    image_tag: str,
    pod_template_file: str = None,
    ignore_airflow_tag: bool = False,
    env_filter: set[str] = None,
    region_filter: set[str] = None,
) -> None:
    """
    Generate DAG files for all pipelines.

    Parameters
    ----------
    pipeline_dir : Path
        Directory containing pipeline YAML files
    output_dir : Path
        Output directory for generated DAG files
    template_path : Path
        Path to the Jinja2 template file
    image_tag : str
        Docker image tag for the pod
    pod_template_file : str, optional
        Path to pod template file
    ignore_airflow_tag : bool, optional
        If True, process pipelines without 'airflow' tag
    env_filter : set[str]
        Set of environments to generate DAGs for (e.g., {'live', 'staging'}).
        Required parameter that filters which environments to generate DAGs for.
    region_filter : set[str]
        Set of regions to generate DAGs for (e.g., {'fra', 'iad'}).
        Required parameter that filters which regions to generate DAGs for.
    """

    # Validate template path
    if not template_path.exists():
        raise Exception(f"Template file not found: {template_path}")

    # Create DAGTemplateFile instance (caches template content and compilation)
    dag_template = DAGTemplateFile(file_path=template_path)
    logger.info(f"Loaded template from: {template_path}")

    # Create output directory if it doesn't exist
    output_dir.mkdir(parents=True, exist_ok=True)

    # Get all pipeline YAML files
    pipeline_files = list_pipeline_files(pipeline_dir)

    logger.info(f"Found {len(pipeline_files)} pipeline files")

    generated_count = 0
    skipped_pipelines = []
    failed_to_parce_yaml_pipelines = []
    failed_to_generate_pipelines = []

    # Determine repo root (parent of pipeline_dir)
    repo_root = pipeline_dir.parent if pipeline_dir.name == "pipelines" else pipeline_dir

    for pipeline_path in pipeline_files:
        logger.debug(f"Processing: {pipeline_path}")

        pipeline_yaml = PipelineYamlFile(file_path=pipeline_path)
        # # TODO DWH-6300: Remove this filter once all pipelines are migrated to airflow
        if not ignore_airflow_tag:
            if not pipeline_yaml.has_airflow_tag():
                logger.debug(f"Skipped: Pipeline '{pipeline_yaml.config.get('name')}' does not have 'airflow' tag")
                skipped_pipelines.append(str(pipeline_path))
                continue

        try:
            pipeline_regions = pipeline_yaml.get_regions()
            pipeline_environments = pipeline_yaml.get_environments()
        except Exception as e:
            logger.error(f"Skipped: Could not read YAML - {e}")
            failed_to_parce_yaml_pipelines.append(pipeline_path)
            continue

        # Filter regions based on region_filter
        filtered_regions = set(pipeline_regions) & region_filter
        if not filtered_regions:
            logger.info(
                f"Skipped: Pipeline '{pipeline_yaml.config.get('name')}' has no matching regions "
                f"(filter: {sorted(region_filter)})"
            )
            skipped_pipelines.append(str(pipeline_path))
            continue

        # Filter environments based on env_filter
        filtered_envs = set(pipeline_environments) & env_filter
        if not filtered_envs:
            logger.info(
                f"Skipped: Pipeline '{pipeline_yaml.config.get('name')}' has no matching environments "
                f"(filter: {sorted(env_filter)})"
            )
            skipped_pipelines.append(str(pipeline_path))
            continue

        relative_pipeline_path = str(pipeline_path.relative_to(repo_root))

        for reg in filtered_regions:
            for env in filtered_envs:
                # Create DAGFileBuilder instance
                dag_file = DAGFileBuilder(
                    pipeline_path=relative_pipeline_path,
                    region=reg,
                    environment=env,
                )
                try:
                    output_file = dag_file.generate_and_save(
                        pipeline_yaml_file=pipeline_yaml,
                        template_file=dag_template,
                        output_dir=output_dir,
                        image_tag=image_tag,
                        pod_template_file=pod_template_file,
                    )
                    logger.info(f"Generated: {output_file}")
                    generated_count += 1
                except Exception as e:
                    logger.error(f"Error generating DAG for {reg}/{env}: {e}")
                    failed_to_generate_pipelines.append(pipeline_path)
                    continue

    logger.info("=" * 60)
    logger.info("Generation complete!")
    logger.info(f"Total pipelines processed: {len(pipeline_files)}")
    logger.info(f"DAGs generated: {generated_count}, skipped: {len(skipped_pipelines)}")
    if failed_to_parce_yaml_pipelines:
        logger.error(
            f"Invalid YAML for {len(failed_to_parce_yaml_pipelines)} pipelines, {failed_to_parce_yaml_pipelines}"
        )
        exit(1)
    if failed_to_generate_pipelines:
        logger.error(
            f"Generation failed for {len(failed_to_generate_pipelines)} pipelines, {failed_to_generate_pipelines}"
        )
        exit(1)
    logger.info("=" * 60)
