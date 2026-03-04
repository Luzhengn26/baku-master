# Python Standard Library
from pathlib import Path
from typing import Optional, Set

# Third Party Dependencies
import yaml
from yaml import CSafeLoader as Loader


def read_yaml(path):
    try:
        with open(path, "r") as stream:
            return yaml.load(stream, Loader=Loader)
    except yaml.YAMLError as exc:
        print(exc)


def get_pipelines_paths(file, original_filename="", pipeline_folder_name="pipelines"):
    """
    Returns
    -------
        List: list of pipeline paths that depend on the given file (any kind of file).
    """
    path = Path(str(file).strip())
    original_filename = path.name if path.is_file() and original_filename == "" else original_filename
    pipelines = []

    if pipeline_folder_name in str(path):
        if any(path.glob("*.yaml")):
            for pipeline in path.glob("*.yaml"):
                if pipeline.name == "docs.yaml":
                    continue
                if pipeline.name == original_filename:
                    pipelines.append(Path(str(pipeline)))
                else:
                    with open(str(pipeline)) as f:
                        if original_filename in f.read():
                            pipelines.append(Path(str(pipeline)))
            return pipelines
        else:
            return get_pipelines_paths(path.parent, original_filename, pipeline_folder_name)

    return pipelines


def list_pipelines(path: Optional[str] = None, changelog: Optional[str] = None, pipeline_folder_name="pipelines"):
    """
    Returns
    -------
        List: list of pipelines paths for a given file, directory or changelog file.
    """
    paths = []

    if path:
        _paths = [Path(p.strip()) for p in path.split(",") if Path(p.strip()).exists()]

        # if wrong input directory provided as input
        if not _paths and not str(path).endswith("yaml"):
            raise Exception(f"Cannot find any pipelines in directory: {path}")

        for p in _paths:
            paths += p.rglob("*.yaml")  # Get pipelines under a directory
            paths += get_pipelines_paths(p, "", pipeline_folder_name)  # Find pipeline in parent directories
    elif changelog:
        with open(changelog, "r") as f:
            lines = f.readlines()
            files = [file.strip() for line in lines for file in line.split(",")]
            paths = [get_pipelines_paths(file, "", pipeline_folder_name) for file in files]
            paths = [item for sublist in paths for item in sublist]  # Flatten list

    return paths


def find_all_job_types(pipeline: dict) -> Set:
    """Get all job_types."""
    job_types = set()
    for _, attr_ in pipeline["jobs"].items():
        job_types.add(attr_["job_type"])
    return job_types
