#!/usr/bin/env python3
"""
DAG Generator CLI Script

This script provides a command-line interface for generating Airflow DAGs
from Baku pipeline YAML definitions.

Usage:
    python generate_dags.py --pipeline_dir pipelines --output_dir airflow/generated_dags
"""

# Python Standard Library
import argparse
import logging
from pathlib import Path

# Third Party Dependencies
# Local imports
from generator import BAKU_ROOT_PATH
from generator.dag_generator import generate_dags

DAGS_GENERATOR_PATH = Path(__file__).parent.resolve()

logger = logging.getLogger(__name__)


def main():
    parser = argparse.ArgumentParser(description="Generate Airflow DAGs from Baku pipeline YAML definitions")
    parser.add_argument(
        "--pipeline_dir",
        type=str,
        default=str(BAKU_ROOT_PATH / "pipelines"),
        help="Directory containing pipeline YAML files (default: pipelines)",
    )
    parser.add_argument(
        "--output_dir",
        type=str,
        default=str(DAGS_GENERATOR_PATH / "generated_dags"),
        help="Output directory for generated DAG files (default: mwaa/generated_dags)",
    )
    parser.add_argument(
        "--template",
        type=str,
        default=str(DAGS_GENERATOR_PATH / "dag_template.py.jinja2"),
        help="Path to the Jinja2 template file (default: mwaa/dag_template.py.jinja2)",
    )
    parser.add_argument(
        "--image-tag",
        type=str,
        default="latest",
        help="Docker image tag for the pod (default: latest)",
    )
    parser.add_argument(
        "--pod-template-file",
        type=str,
        default=None,
        help="Path to pod template file (optional)",
    )
    parser.add_argument(
        "--env",
        type=str,
        nargs="+",
        choices=["live", "staging", "dev"],
        required=True,
        help="Specify environment(s) to generate DAGs for (e.g., --env live staging). Required.",
    )
    parser.add_argument(
        "--region",
        type=str,
        nargs="+",
        choices=["fra"],
        required=True,
        help="Specify region(s) to generate DAGs for (e.g., --region fra). Required.",
    )
    parser.add_argument(
        "--ignore-airflow-tag",
        action="store_true",
        help="If defined, pipelines without the 'airflow' tag will be processed as well (default: False)",
    )

    args = parser.parse_args()

    pipeline_dir = Path(args.pipeline_dir)
    output_dir = Path(args.output_dir)
    template_path = Path(args.template)
    ignore_airflow_tag = args.ignore_airflow_tag

    # Convert env and region lists to sets (always required)
    env_filter = set(args.env)
    region_filter = set(args.region)

    logger.info(f"Pipeline directory: {pipeline_dir.absolute()}")
    logger.info(f"Output directory: {output_dir.absolute()}")
    logger.info(f"Template file: {template_path.absolute()}")
    logger.info(f"Docker image-tag: {args.image_tag}")
    logger.info(f"Pod template file: {args.pod_template_file}")
    logger.info(f"Ignore airflow tag: {ignore_airflow_tag}")
    logger.info(f"Environment filter: {sorted(env_filter)}")
    logger.info(f"Region filter: {sorted(region_filter)}")

    generate_dags(
        pipeline_dir,
        output_dir,
        template_path,
        args.image_tag,
        args.pod_template_file,
        ignore_airflow_tag,
        env_filter=env_filter,
        region_filter=region_filter,
    )


if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s - %(levelname)s - %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )
    main()
