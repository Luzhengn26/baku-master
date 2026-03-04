# Python Standard Library
import functools
import hashlib
import itertools
import os
import pathlib
import re
import time
from collections.abc import Callable, Iterator
from pathlib import Path
from random import uniform
from typing import Any

# Baku Dependencies
from automation.constants import DOC_FILE_NAME
from baku import exceptions
from baku.utils.yaml import parse_yaml


def read_template_file(base_directory: str, filename: str) -> str:
    template_filepath = os.path.join(base_directory, filename)

    try:
        with open(template_filepath, "r") as f:
            return f.read()
    except FileNotFoundError as exc:
        raise exceptions.InvalidArgumentError(
            f"The specified template file '{template_filepath}' does not exist."
        ) from exc


def int_from_bytes(_in: bytes, byteorder: str = "big") -> int:
    """return int converted from bytes"""
    return int.from_bytes(_in, byteorder)


def int_or_none(x: str):
    """Cast a value to int, returning None if value is None.

    Will still raise an exception if x is not castable to int.

    Args:
        x (str): value to be cast to int

    Returns:
        int: value cast as int
    """
    return None if x is None else int(x)


def get_base_directory(file_path: str) -> str:
    """
    Return the parent directory of the file.
    """
    config_file = pathlib.Path(file_path)

    return config_file.parent.as_posix()


def flatten_dict(dict_object, sep="."):
    """Walk through a dictionary, get all values and returns a new dictionary with no nested levels.

    @example:
        >>> flatten_dict({"a": {"b": 123, "c": 999}})
        {"a.b": 123, "a.c": 999}
    """
    result = {}

    def get_values(t, acc, parent_key=""):
        if isinstance(t, dict):
            for k, v in t.items():
                get_values(v, acc, parent_key + sep + k if parent_key else k)
        else:
            acc[parent_key] = t

    get_values(dict_object, result)

    return result


def append_run_time(func):
    """Decorator to calculate the run time and append to the result of a function"""

    @functools.wraps(func)
    def wrapper(*args, **kwargs):
        start_time = time.perf_counter()
        value = func(*args, **kwargs)
        end_time = time.perf_counter()
        run_time = end_time - start_time
        return value, run_time

    return wrapper


@append_run_time
def filter_dict(
    dict_object=None, keys_list=None, strict=False, default=None, flatten=False, _parent_keys=None, _results=None
):
    """Returns a subset of a dictionary based on a list of fields to be filtered.
    @parameters:
        dict_object (dict): The dictionary object to be filtered.
        keys_list (list): The list of fields to be returned. Nested fields should use "." to specify nested levels, see example.
        strict (bool): When enabled, the function will raise an error if a key in `keys_list` doesn't exists in the `dict_object`.
        default (str): Default value when a key in `keys_list` doesn't exists in the `dict_object`. `strict` must be disabled.
        flatten (bool): When enabled, nested objects being filtered will be un-nested keeping the key name as the name passed
        to the `keys_list`.
        _parent_keys (list): Private argument for recursion. List of parent keys when iterating over nested levels.
        _results (dict): Private argument for recursion. Resulting dictionaty with values accumulated in recursive calls.

    @example:
        >>> filter_dict({"a": {"b": 123, "c": 999}}, ["a.b", "zzz"])
        {'a': {'b': 123}, 'zzz': None}
    """
    if dict_object is None:
        dict_object = {}

    if keys_list is None:
        keys_list = []

    if _parent_keys is None:
        _parent_keys = []

    if _results is None:
        _results = {}

    if not isinstance(dict_object, dict):
        raise exceptions.InvalidArgumentError(
            f"Can't filter {'.'.join(_parent_keys + keys_list)} because {'.'.join(_parent_keys)} is not a nested object."
        )

    for key in keys_list:
        if re.search(r"\w\.\w", key):
            keys = re.split(r"(?<!\\)\.", key)
            filter_dict(
                dict_object.get(
                    keys[0].replace("\\", "")
                ),  # if escape character is present, try to find a key in original dict
                keys_list=[".".join(keys[1:])],
                _results=_results,
                _parent_keys=_parent_keys + [keys[0]],
                strict=strict,
                default=default,
                flatten=flatten,
            )
        else:
            try:
                key = key.replace("\\", "")
                value = dict_object[key] if strict else dict_object.get(key, default)

                if flatten:
                    _results[".".join(_parent_keys + [key])] = value
                else:
                    # Walk through nested levels to buld the deepest nested object and update _results.
                    new_dict = _results
                    for parent_key in _parent_keys:
                        new_dict = new_dict.setdefault(parent_key, {})
                    new_dict[key] = value
            except KeyError as exc:
                raise exceptions.InvalidArgumentError(f"Invalid param {'.'.join(_parent_keys + [key])}") from exc

    return _results


def infer_json_schema(msg: dict, schema: dict | None = None, nested_limit: int | None = None, level=0):
    """Walk through a dictionary and return a json_schema representation
    containing the name of the keys and its types.

    By default it walks through all nested objects.
    """
    if schema is None:
        schema = {}

    if msg and not schema:
        schema = {"type": "object", "properties": {}}

    for key, value in msg.items():
        if isinstance(value, dict):
            if level is not None and level == nested_limit:
                schema["properties"].update({key: {"type": ["object", "null"]}})
            else:
                schema["properties"].update({key: infer_json_schema(value, nested_limit=nested_limit, level=level + 1)})
        else:
            schema["properties"].update({key: {"type": [_get_json_schema_type(value), "null"]}})

    return schema


def _get_json_schema_type(value) -> str:
    types = {
        str: "string",
        int: "number",
        float: "number",
        complex: "string",
        list: "array",
        tuple: "string",
        range: "string",
        dict: "object",
        set: "string",
        frozenset: "string",
        bool: "boolean",
        bytes: "string",
        bytearray: "string",
        memoryview: "string",
    }

    return types.get(type(value), "string")


def compute_sha256(data: str) -> str:
    return hashlib.sha256(data.encode("utf-8")).hexdigest()


def retry(
    retries: int = 0,
    delay: int | float = 5,
    exponential_backoff: bool = False,
    jitter: int | float | tuple[int, int] = 0,
    exceptions_to_handle: type[Exception] | tuple[type[Exception]] = Exception,
) -> Callable:
    """This decorator provides a retry mechanism for functions and class methods

    :param retries: int                 - number of retries. Can be overwritten in the Job-like class by using params
    :param delay: int | float           - delay step in seconds
    :param exponential_backoff: bool    - apply an exponential backoff algorithm to delay calculation
    :param jitter: int| float | Tuple   - additional seconds added to delay in order to
                                        avoid the thundering herd problem
    :param exceptions_to_handle: Exception | Tuple[Exception] - exception or tuple of exceptions to trigger on.
                                        This param allows to apply retry only in case of certain exception
                                        and raise exception without retry
    """

    def decorator(f):
        """
        :param f: Callable - function or method to decorate
        """

        @functools.wraps(f)
        def inner_func(ref_obj=None, *args, **kwargs):
            """
            :param ref_obj: Object - pointer to a class instance in case of applying decorator on a class method
            """
            if hasattr(ref_obj, "params") and isinstance(ref_obj.params, dict):
                params = ref_obj.params.get("params", {}).get("retries_params", {})
                inner_retries = params.get("retries", 0)
                inner_delay = params.get("delay", delay)
                inner_exponential_backoff = params.get("exponential_backoff", exponential_backoff)
                inner_jitter = params.get("jitter", jitter)
            else:
                inner_retries = retries
                inner_delay = delay
                inner_exponential_backoff = exponential_backoff
                inner_jitter = jitter

            remain_attempts, current_delay = inner_retries + 1, inner_delay
            while remain_attempts > 0:
                try:
                    if ref_obj is None:
                        return f(*args, **kwargs)
                    return f(ref_obj, *args, **kwargs)
                except exceptions_to_handle as err:
                    remain_attempts -= 1
                    if not remain_attempts:
                        raise err
                    if hasattr(ref_obj, "logger"):
                        ref_obj.logger.info(
                            "Attempt #%s failed! Retrying in %s seconds...",
                            inner_retries - remain_attempts,
                            current_delay,
                        )
                    _jitter_delay = uniform(*inner_jitter) if isinstance(inner_jitter, tuple | list) else inner_jitter
                    time.sleep(current_delay + _jitter_delay)
                    if inner_exponential_backoff:
                        current_delay *= 2

        return inner_func

    return decorator


def peek_iter(it: Iterator) -> tuple[Any, Iterator]:
    """Peek the next item from an iterator without advancing it."""
    try:
        first = next(it)
    except StopIteration:
        return None, it

    return first, itertools.chain([first], it)


def resolve_template_path(template_path: str, pipeline_file_dir: Path) -> list[Path]:
    """Resolve template file paths, handling both direct references and wildcard patterns.

    This function takes a template path (which can be a direct file reference or contain
    wildcards) and resolves it to a list of actual file paths. It supports both absolute
    and relative path references, including parent directory navigation (e.g., ../template.sql).

    Args:
        template_path (str): The template path to resolve. Can be:
            - A direct file reference: "template.sql.jinja2"
            - A relative path: "../templates/template.sql.jinja2"
            - A wildcard pattern: "templates/eu/salesforce/*.sql.jinja2"
        pipeline_file_dir (Path): The directory containing the pipeline file,
            used as the base directory for resolving relative paths.

    Returns:
        list[Path]: A list of resolved absolute Path objects pointing to actual template files.
            Returns an empty list if no files are found or if path resolution fails.

    Examples:
        >>> pipeline_dir = Path("/project/pipelines/salesforce")
        >>>
        >>> # Direct template reference
        >>> resolve_template_path("template.sql.jinja2", pipeline_dir)
        [Path("/project/pipelines/salesforce/template.sql.jinja2")]
        >>>
        >>> # Relative path with parent directory navigation
        >>> resolve_template_path("../shared/template.sql.jinja2", pipeline_dir)
        [Path("/project/pipelines/shared/template.sql.jinja2")]
        >>>
        >>> # Wildcard pattern matching multiple files
        >>> resolve_template_path("templates/*.sql.jinja2", pipeline_dir)
        [Path("/project/pipelines/salesforce/templates/query1.sql.jinja2"),
         Path("/project/pipelines/salesforce/templates/query2.sql.jinja2")]
    """
    resolved_templates = []

    # Handle wildcard patterns like "templates/eu/salesforce/*.sql.jinja2"
    if "*" in template_path:
        # Convert to absolute path for globbing
        matched_files = pipeline_file_dir.glob(template_path)
        for matched_file in matched_files:
            resolved_templates.append(matched_file.resolve())
    else:
        # Handle direct template references (including relative paths like ../template.sql.jinja2)
        template_file = pipeline_file_dir / template_path
        # Resolve the path to handle relative references like ../
        resolved_template_file = template_file.resolve()
        resolved_templates.append(resolved_template_file)

    return resolved_templates


def get_pipelines_root() -> Path:
    """Get the pipelines root directory path."""
    base_path = Path("/app") if Path("/app").exists() else pathlib.Path(__file__).parent.parent.parent.parent
    pipelines_root = base_path / "pipelines"
    if not pipelines_root.exists() or not pipelines_root.is_dir():
        raise FileNotFoundError(f"Pipelines root directory not found: {pipelines_root}")
    return pipelines_root


@functools.cache
def get_all_pipelines() -> dict[Path, dict[str, Any]]:
    """Discover and parse all pipeline YAML files in the pipelines directory tree.

    This function recursively searches through the pipelines root directory to locate all .yaml files and parses their
    contents. The results are cached using functools.cache to improve performance on subsequent calls.

    Note: This function excludes 'docs.yaml' files as they have a different structure and are not pipeline configuration files.

    Returns:
        dict[Path, dict[str, Any]]: A dictionary mapping pipeline file paths to their parsed YAML content.
            The keys are Path objects pointing to the YAML files, and the values are dictionaries containing
            the parsed YAML data.

    Raises:
        FileNotFoundError: If the pipelines root directory does not exist or is not accessible
            (raised by get_pipelines_root()).
        yaml.YAMLError: If any of the YAML files contain invalid syntax (raised by parse_yaml()).

    Note:
        This function is decorated with @functools.cache, meaning the result is cached after the first call.
        If pipeline files are added, removed, or modified after the first call, you may need to clear the cache or
        restart the application to see the changes.
    """
    pipelines_root = get_pipelines_root()
    pipelines = {}
    for file in pipelines_root.rglob("*.yaml"):
        # Skip docs.yaml files as they have a different structure
        if file.name == DOC_FILE_NAME:
            continue
        pipelines[file] = parse_yaml(file)

    return pipelines
