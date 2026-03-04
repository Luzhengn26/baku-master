# Python Standard Library
import argparse
from pathlib import Path

from . import BAKU_ROOT_PATH
from .helm_factory import HelmFactory, HelmFactoryError
from .utils import list_pipelines, read_yaml


def main():
    parser = argparse.ArgumentParser(description="")
    parser.add_argument("--path", required=False, help="")
    parser.add_argument("--changelog", required=False, help="")
    parser.add_argument(
        "--pipeline_dir", required=False, help="Directory where all pipelines are located", default="pipelines"
    )
    args = parser.parse_args()
    input_path = args.path
    changelog = args.changelog
    pipeline_dir = args.pipeline_dir

    # Loop through the pipeline paths and generate Helm files based on the type
    # of each pipeline.
    for path in list_pipelines(input_path, changelog, pipeline_dir):
        pipeline_config = read_yaml(BAKU_ROOT_PATH / path)
        envs = pipeline_config.get("environments", ["live"])
        regions = pipeline_config.get("regions", ["fra"])
        schedule = pipeline_config.get("schedule")

        # Migration to Airflow consideration
        tags = pipeline_config.get("tags", [])
        if "Airflow" in tags:
            # TODO: Remove this once Airflow migration is complete
            print(f"Warning! Pipeline {path} will be deployed to Airflow, hence skipping ...!")
            continue

        for reg in regions:
            for env in envs:
                destination = BAKU_ROOT_PATH / Path(f"helm/{reg}/{env}")
                try:
                    helm_file = HelmFactory.build(path, env, reg, schedule)
                    if helm_file:
                        with open(destination / path.name, "w") as f:
                            f.write(helm_file.render_yaml(pipeline_config))
                except HelmFactoryError as err:
                    print(err, path)


if __name__ == "__main__":
    main()
