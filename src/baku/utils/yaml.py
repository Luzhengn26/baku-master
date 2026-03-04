# Python Standard Library
from pathlib import Path

# Third Party Dependencies
import yaml
from yaml import CSafeLoader as Loader

# Baku Dependencies
from baku.exceptions import ParsingError


def parse_yaml(yaml_file_path: str | Path) -> dict:
    """Parses a file formatted as JSON or YAML, and returns a corresponding dict."""
    try:
        with open(yaml_file_path, "r") as stream:
            return yaml.load(stream, Loader=Loader)
    except yaml.YAMLError as err:
        raise ParsingError(f"Could not parse file {yaml_file_path}: {err}") from err


def parse_yaml_string(yaml_string: str) -> dict:
    """Parses a file formatted as JSON or YAML, and returns a corresponding dict."""
    try:
        return yaml.load(yaml_string, Loader=Loader)
    except yaml.YAMLError as err:
        raise ParsingError(f"Could not parse YAML string: {err}") from err
