# Python Standard Library
from typing import Any

# Third Party Dependencies
from jsonschema import validators
from jsonschema.exceptions import SchemaError, ValidationError

# Baku Dependencies
from baku.utils import yaml
from baku.validator.types import BASE_FORMAT_CHECKER, extend_with_default

# goals: extend the Draft7Validator with some of our custom checks:
# - pre-filling default values
# - new 'pipeline_file' type that also checks if the file exists

# validator used as a base that we extend with custom types/validators
BASE_VALIDATOR = validators.Draft7Validator


def _gen_validator(schema: dict[str, Any]) -> BASE_VALIDATOR:
    """Generate our custom validator. We would extend it here with all of our custom types."""
    validator_class = BASE_VALIDATOR

    # custom validator to pre-fill default values when not supplied
    validator_class = extend_with_default(validator_class)
    validator = validator_class(schema)
    # also add our custom formatter
    validator.format_checker = BASE_FORMAT_CHECKER()
    return validator


def _format_error(error: ValidationError | SchemaError) -> str:
    # the format here is TBD, but following this convention for now:
    # $.[path to offending parameter]: [offending value] is not [error message]
    # example:
    # $.jobs: InVaLid_Job-name is not a valid kebab-case job name (regex pattern: '^([a-z][a-z0-9]*)(-[a-z0-9]+)*$'
    # TODO: maybe try to find a way to also return line numbers?
    return (
        "$."
        + ".".join([f"[{node}]" if str(node).isdigit() else node for node in error.path])
        + f": {error.cause or error.message}"
    )


# commented out because path of the file is part of how baku runs pipelines
def validate_yaml_string(yaml_instance: str, schema: dict[str, Any]) -> list[str]:
    instance = yaml.parse_yaml_string(yaml_instance)
    return validate(instance, schema)


def validate_yaml_file(file_content: dict[str, Any], schema: dict[str, Any]) -> list[str]:
    return validate(instance=file_content, schema=schema)


def validate(instance: dict[str, Any], schema: dict[str, Any]) -> list[str]:
    """
    Comprehensive validation function that returns a list of all errors encountered.

    This function will modify `instance`, appending default values when the schema specifies
    one, but the instance does not.
    """
    # generate our custom validator class
    baku_validator = _gen_validator(schema=schema)

    # perform validation
    errors = sorted(baku_validator.iter_errors(instance), key=lambda x: x.path)

    # generate actually meaningful error messages
    errors = [_format_error(error) for error in errors]

    return errors


def is_valid_yaml_string(yaml_instance: str, schema: dict[str, Any]) -> bool:
    instance = yaml.parse_yaml_string(yaml_instance)

    return is_valid(instance, schema)


def is_valid(instance: dict[str, Any], schema: dict[str, Any]) -> bool:
    """
    Boolean validation function.

    Returns True if a pipeline is valid, and False otherwise.
    """
    baku_validator = _gen_validator(schema)
    return baku_validator.is_valid(instance)


def validate_json_schema(schema: dict[str, Any]) -> list[str]:
    """
    Validate the JSON schema itself.

    Returns a list of errors if the schema is invalid, or an empty list if it is valid.
    """
    try:
        baku_validator = _gen_validator(schema)
        baku_validator.check_schema(schema)
        return []
    except SchemaError as e:
        return [_format_error(e)]
