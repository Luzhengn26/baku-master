# Python Standard Library
import os

# Baku Dependencies
from baku.utils.argparser import BakuParser


def parse_args(args=None):
    """List of available arguments to run 'baku.scheduler' with command line

    It relies on environment variables to get default values for arguments and
    returns a 'dict' of arguments that are not 'None'.
    """
    baku_parser = BakuParser(prog="baku.scheduler", description="Consume execution queue and start pipelines.")

    required_named = baku_parser.add_argument_group("required named arguments")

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

    arguments = vars(baku_parser.parse_args(args))

    return dict(filter(lambda arg: arg[1] is not None, arguments.items()))
