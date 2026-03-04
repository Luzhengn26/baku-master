# Python Standard Library
import re
from pathlib import Path
from typing import Any

# Baku Dependencies
from baku.utils.yaml import parse_yaml


class DocsValidationError(Exception):
    """Raised when a docs.yaml file fails validation."""

    pass


def validate_docs(docs_path: str | Path) -> bool:
    """
    Validate a docs.yaml file against the standard schema.

    The docs.yaml file must contain:
    - name: string (snake_case)
    - description: string (min 10 characters)
    - columns: list of dicts with name, description

    Args:
        docs_path: Path to the docs.yaml file

    Returns:
        True if validation passes

    Raises:
        DocsValidationError: If validation fails with detailed error message
    """
    docs_path = Path(docs_path)

    if not docs_path.exists():
        raise DocsValidationError(f"File not found: {docs_path}")

    # Parse YAML
    try:
        docs = parse_yaml(str(docs_path))
    except Exception as e:
        raise DocsValidationError(f"Failed to parse YAML: {e}") from e

    # Validate top-level structure
    _validate_top_level(docs, docs_path)

    # Validate name field
    _validate_name(docs.get("name"), docs_path)

    # Validate description field
    _validate_description(docs.get("description"), docs_path)

    # Validate columns field
    _validate_columns(docs.get("columns"), docs_path)

    return True


def _validate_top_level(docs: dict[str, Any], docs_path: Path) -> None:
    """Validate that all required top-level fields are present."""
    required_fields = {"name", "description", "columns"}
    actual_fields = set(docs.keys())

    missing_fields = required_fields - actual_fields
    if missing_fields:
        raise DocsValidationError(f"Missing required fields in {docs_path}: {', '.join(sorted(missing_fields))}")

    # Check for unexpected fields
    extra_fields = actual_fields - required_fields
    if extra_fields:
        raise DocsValidationError(
            f"Unexpected fields in {docs_path}: {', '.join(sorted(extra_fields))}. "
            f"Only 'name', 'description', and 'columns' are allowed."
        )


def _validate_name(name: Any, docs_path: Path) -> None:
    """Validate the name field."""
    if not isinstance(name, str):
        raise DocsValidationError(f"'name' must be a string in {docs_path}, got {type(name).__name__}")

    if not name:
        raise DocsValidationError(f"'name' cannot be empty in {docs_path}")

    # Check snake_case pattern
    if not re.match(r"^[a-z][a-z0-9_]*$", name):
        raise DocsValidationError(
            f"'name' must be in snake_case (lowercase letters, numbers, underscores) in {docs_path}. " f"Got: '{name}'"
        )


def _validate_description(description: Any, docs_path: Path) -> None:
    """Validate the description field."""
    if not isinstance(description, str):
        raise DocsValidationError(f"'description' must be a string in {docs_path}, got {type(description).__name__}")

    if len(description) < 10:
        raise DocsValidationError(
            f"'description' must be at least 10 characters in {docs_path}. "
            f"Got: '{description}' ({len(description)} characters). Please provide a more detailed description."
        )


def _validate_columns(columns: Any, docs_path: Path) -> None:
    """Validate the columns field."""
    if not isinstance(columns, list):
        raise DocsValidationError(f"'columns' must be a list in {docs_path}, got {type(columns).__name__}")

    if not columns:
        raise DocsValidationError(f"'columns' cannot be empty in {docs_path}. At least one column must be documented.")

    for i, column in enumerate(columns):
        if not isinstance(column, dict):
            raise DocsValidationError(
                f"Each column must be a dict in {docs_path}. " f"Column at index {i} is {type(column).__name__}"
            )

        _validate_column(column, i, docs_path)


def _validate_column(column: dict[str, Any], index: int, docs_path: Path) -> None:
    """Validate a single column entry."""
    required_fields = {"name", "description"}
    actual_fields = set(column.keys())

    missing_fields = required_fields - actual_fields
    if missing_fields:
        raise DocsValidationError(
            f"Column at index {index} in {docs_path} is missing required fields: "
            f"{', '.join(sorted(missing_fields))}"
        )

    # Check for unexpected fields
    extra_fields = actual_fields - required_fields
    if extra_fields:
        raise DocsValidationError(
            f"Column at index {index} in {docs_path} has unexpected fields: "
            f"{', '.join(sorted(extra_fields))}. Only 'name' and 'description' are allowed."
        )

    # Validate column name
    column_name = column.get("name")
    if not isinstance(column_name, str):
        raise DocsValidationError(
            f"Column name at index {index} in {docs_path} must be a string, " f"got {type(column_name).__name__}"
        )

    if not column_name:
        raise DocsValidationError(f"Column name at index {index} in {docs_path} cannot be empty")

    # Validate column description
    column_desc = column.get("description")
    if not isinstance(column_desc, str):
        raise DocsValidationError(
            f"Column '{column_name}' description at index {index} in {docs_path} must be a string, "
            f"got {type(column_desc).__name__}"
        )

    if len(column_desc) < 5:
        raise DocsValidationError(
            f"Column '{column_name}' description at index {index} in {docs_path} must be at least 5 characters. "
            f"Got: '{column_desc}' ({len(column_desc)} characters). Please provide a more detailed description."
        )
