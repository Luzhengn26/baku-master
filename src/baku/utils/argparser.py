"""argparser.py

Module responsible for anything related to parsing input arguments.

The `argparse` instance itself, along with custom implementations should all go here.

Usage:

    from baku.utils.argparser import baku_parser
    args = baku_parser.parse_args()

"""

# Python Standard Library
import argparse
import json
import os
import sys

# Baku Dependencies
from baku import exceptions


def file_path(path) -> str:
    """Method used as a type checker for argparse filepath input args.

    Checks if the path exists, and if it is a file.
    """

    abspath = os.path.abspath(path)
    if not os.path.exists(abspath):
        raise argparse.ArgumentTypeError(f"file {abspath} does not exist")
    if os.path.isfile(abspath):
        return abspath
    else:
        raise argparse.ArgumentTypeError(f"{abspath} is not a file path")


def dir_path(path) -> str:
    """Method used as a type checker for argparse dirpath input args.

    Checks if the path exists, and if it is a directory.
    """

    abspath = os.path.abspath(path)
    if not os.path.exists(abspath):
        raise argparse.ArgumentTypeError(f"directory {abspath} does not exist")
    if os.path.isdir(abspath):
        return abspath
    else:
        raise argparse.ArgumentTypeError(f"{abspath} is not a directory")


class EnvDefault(argparse.Action):
    """argparse Action to set default values from environment variables."""

    def __init__(self, envvar, required=True, default=None, **kwargs):
        if not default and envvar:
            if envvar in os.environ:
                default = os.environ[envvar]
        if required and default:
            required = False
        super().__init__(default=default, required=required, **kwargs)

    def __call__(self, parser, namespace, values, option_string=None):
        setattr(namespace, self.dest, values)


class BakuParser(argparse.ArgumentParser):
    def error(self, message) -> None:
        """Display help when there is an error parsing arguments."""
        sys.stderr.write(f"error: {message}\n")
        self.print_help()
        sys.exit(2)


class ParseJSON(argparse.Action):
    """argparse Action to read serialized JSON and parse into dict objects"""

    def __init__(self, *args, **kwargs):
        self.default = kwargs.get("default", {})
        super().__init__(*args, **kwargs)

    def __call__(self, parser, namespace, values, option_string=None):
        try:
            parsed = json.loads(values) if values else self.default
            setattr(namespace, self.dest, parsed)
        except json.decoder.JSONDecodeError as exc:
            raise exceptions.ParsingError(f"Invalid JSON for argument '{self.dest}'") from exc


def parse_args(args=None):
    # create a parser at module level so that it can be imported
    baku_parser = BakuParser(prog="baku", description="Process one data pipeline.")

    baku_parser.add_argument(
        "--pipeline-parameters",
        type=str,
        action=ParseJSON,
        help=(
            "Custom parameters to be used in the Job execution. The params must be formatted as JSON where each "
            "key will refer to the job name and the value must contain another JSON mapping the values for each "
            "dynamic param. "
            ""
            'Example: {"alter-table-layout": {"table_schema": "etl_reporting", "table_name": "..."}}'
        ),
        default={},
    )

    required_named = baku_parser.add_argument_group("required named arguments")

    required_named.add_argument(
        "--pipeline-config",
        "-p",
        type=file_path,
        help="Path to YAML configuration file for the pipeline.",
        required=True,
    )

    required_named.add_argument(
        "--environment",
        type=str,
        help=("Application's environment. Optionally provided via the N26_ENV environment " "variable."),
        required=True,
        default=os.getenv("N26_ENV", None),
    )

    required_named.add_argument(
        "--region",
        type=str,
        help=(
            "AWS Region where the application is running. Optionally provided via the N26_REGION environment "
            "variable."
        ),
        required=True,
        default=os.getenv("N26_REGION", None),
    )

    return baku_parser.parse_args(args)
