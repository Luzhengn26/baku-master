# Python Standard Library
from pathlib import Path

# Third Party Dependencies
import yaml
from yaml import CSafeLoader as Loader


def read_yaml(path: Path) -> dict | None:
    """
    Read and parse a YAML file.

    Parameters
    ----------
    path : Path
        Path to the YAML file

    Returns
    -------
    dict or None
        Parsed YAML content, or None if an error occurred
    """
    try:
        with open(path, "r") as stream:
            return yaml.load(stream, Loader=Loader)
    except yaml.YAMLError as exc:
        print(f"Error reading YAML file {path}: {exc}")
        return None
    except FileNotFoundError:
        print(f"File not found: {path}")
        return None


def sanitize_identifier(name: str) -> str:
    """
    Sanitize a string to be a valid Python identifier.

    Replaces spaces and hyphens with underscores to create valid identifiers
    suitable for use as Python variable names, Airflow DAG IDs, etc.

    Parameters
    ----------
    name : str
        The string to sanitize

    Returns
    -------
    str
        Sanitized identifier with spaces and hyphens replaced by underscores

    Examples
    --------
    >>> sanitize_identifier("My Pipeline")
    'My_Pipeline'
    >>> sanitize_identifier("test-pipeline-name")
    'test_pipeline_name'
    >>> sanitize_identifier("Test Pipeline-Name")
    'Test_Pipeline_Name'
    """
    return name.replace(" ", "_").replace("-", "_")
