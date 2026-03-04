# Python Standard Library
from pathlib import Path

# Third Party Dependencies
import pytest

# Baku Dependencies
from baku.utils.docs_validator import DocsValidationError, validate_docs


@pytest.fixture
def valid_docs_yaml(tmp_path: Path) -> Path:
    """Create a valid docs.yaml file for testing."""
    docs_file = tmp_path / "docs.yaml"
    docs_file.write_text(
        """name: test_asset
description: This is a test asset with a proper description
columns:
  - name: id
    description: Primary key identifier
  - name: user_id
    description: Foreign key to user
"""
    )
    return docs_file


def test_valid_docs_yaml(valid_docs_yaml: Path):
    """Test that a valid docs.yaml passes validation."""
    assert validate_docs(valid_docs_yaml) is True


def test_file_not_found():
    """Test validation fails when file doesn't exist."""
    with pytest.raises(DocsValidationError, match="File not found"):
        validate_docs("/nonexistent/path/docs.yaml")


def test_invalid_yaml(tmp_path: Path):
    """Test validation fails with invalid YAML syntax."""
    docs_file = tmp_path / "docs.yaml"
    docs_file.write_text("invalid: yaml: content: [")

    with pytest.raises(DocsValidationError, match="Failed to parse YAML"):
        validate_docs(docs_file)


def test_missing_name_field(tmp_path: Path):
    """Test validation fails when 'name' field is missing."""
    docs_file = tmp_path / "docs.yaml"
    docs_file.write_text(
        """description: Test description
columns:
  - name: id
    description: Test column
"""
    )

    with pytest.raises(DocsValidationError, match="Missing required fields.*name"):
        validate_docs(docs_file)


def test_missing_description_field(tmp_path: Path):
    """Test validation fails when 'description' field is missing."""
    docs_file = tmp_path / "docs.yaml"
    docs_file.write_text(
        """name: test_asset
columns:
  - name: id
    description: Test column
"""
    )

    with pytest.raises(DocsValidationError, match="Missing required fields.*description"):
        validate_docs(docs_file)


def test_missing_columns_field(tmp_path: Path):
    """Test validation fails when 'columns' field is missing."""
    docs_file = tmp_path / "docs.yaml"
    docs_file.write_text(
        """name: test_asset
description: Test description
"""
    )

    with pytest.raises(DocsValidationError, match="Missing required fields.*columns"):
        validate_docs(docs_file)


def test_extra_fields_not_allowed(tmp_path: Path):
    """Test validation fails when extra fields are present."""
    docs_file = tmp_path / "docs.yaml"
    docs_file.write_text(
        """name: test_asset
description: Test description
columns:
  - name: id
    description: Test column
extra_field: not_allowed
"""
    )

    with pytest.raises(DocsValidationError, match="Unexpected fields.*extra_field"):
        validate_docs(docs_file)


def test_name_not_string(tmp_path: Path):
    """Test validation fails when name is not a string."""
    docs_file = tmp_path / "docs.yaml"
    docs_file.write_text(
        """name: 123
description: Test description
columns:
  - name: id
    description: Test column
"""
    )

    with pytest.raises(DocsValidationError, match="'name' must be a string"):
        validate_docs(docs_file)


def test_name_empty(tmp_path: Path):
    """Test validation fails when name is empty."""
    docs_file = tmp_path / "docs.yaml"
    docs_file.write_text(
        """name: ""
description: Test description
columns:
  - name: id
    description: Test column
"""
    )

    with pytest.raises(DocsValidationError, match="'name' cannot be empty"):
        validate_docs(docs_file)


def test_name_not_snake_case(tmp_path: Path):
    """Test validation fails when name is not snake_case."""
    docs_file = tmp_path / "docs.yaml"
    docs_file.write_text(
        """name: CamelCase
description: Test description
columns:
  - name: id
    description: Test column
"""
    )

    with pytest.raises(DocsValidationError, match="'name' must be in snake_case"):
        validate_docs(docs_file)


def test_name_starts_with_number(tmp_path: Path):
    """Test validation fails when name starts with a number."""
    docs_file = tmp_path / "docs.yaml"
    docs_file.write_text(
        """name: 123_test
description: Test description
columns:
  - name: id
    description: Test column
"""
    )

    with pytest.raises(DocsValidationError, match="'name' must be in snake_case"):
        validate_docs(docs_file)


def test_description_not_string(tmp_path: Path):
    """Test validation fails when description is not a string."""
    docs_file = tmp_path / "docs.yaml"
    docs_file.write_text(
        """name: test_asset
description: 123
columns:
  - name: id
    description: Test column
"""
    )

    with pytest.raises(DocsValidationError, match="'description' must be a string"):
        validate_docs(docs_file)


def test_description_too_short(tmp_path: Path):
    """Test validation fails when description is too short."""
    docs_file = tmp_path / "docs.yaml"
    docs_file.write_text(
        """name: test_asset
description: short
columns:
  - name: id
    description: Test column
"""
    )

    with pytest.raises(DocsValidationError, match="'description' must be at least 10 characters"):
        validate_docs(docs_file)


def test_columns_not_list(tmp_path: Path):
    """Test validation fails when columns is not a list."""
    docs_file = tmp_path / "docs.yaml"
    docs_file.write_text(
        """name: test_asset
description: Test description
columns: "not a list"
"""
    )

    with pytest.raises(DocsValidationError, match="'columns' must be a list"):
        validate_docs(docs_file)


def test_columns_empty(tmp_path: Path):
    """Test validation fails when columns is empty."""
    docs_file = tmp_path / "docs.yaml"
    docs_file.write_text(
        """name: test_asset
description: Test description
columns: []
"""
    )

    with pytest.raises(DocsValidationError, match="'columns' cannot be empty"):
        validate_docs(docs_file)


def test_column_not_dict(tmp_path: Path):
    """Test validation fails when a column is not a dict."""
    docs_file = tmp_path / "docs.yaml"
    docs_file.write_text(
        """name: test_asset
description: Test description
columns:
  - "not a dict"
"""
    )

    with pytest.raises(DocsValidationError, match="Each column must be a dict"):
        validate_docs(docs_file)


def test_column_missing_name(tmp_path: Path):
    """Test validation fails when a column is missing 'name'."""
    docs_file = tmp_path / "docs.yaml"
    docs_file.write_text(
        """name: test_asset
description: Test description
columns:
  - description: Test column
"""
    )

    with pytest.raises(DocsValidationError, match="Column at index 0.*missing required fields.*name"):
        validate_docs(docs_file)


def test_column_missing_description(tmp_path: Path):
    """Test validation fails when a column is missing 'description'."""
    docs_file = tmp_path / "docs.yaml"
    docs_file.write_text(
        """name: test_asset
description: Test description
columns:
  - name: id
"""
    )

    with pytest.raises(DocsValidationError, match="Column at index 0.*missing required fields.*description"):
        validate_docs(docs_file)


def test_column_extra_fields(tmp_path: Path):
    """Test validation fails when a column has unexpected fields."""
    docs_file = tmp_path / "docs.yaml"
    docs_file.write_text(
        """name: test_asset
description: Test description
columns:
  - name: id
    description: Test column
    extra_field: not_allowed
"""
    )

    with pytest.raises(DocsValidationError, match="Column at index 0.*unexpected fields.*extra_field"):
        validate_docs(docs_file)


def test_column_description_too_short(tmp_path: Path):
    """Test validation fails when column description is too short."""
    docs_file = tmp_path / "docs.yaml"
    docs_file.write_text(
        """name: test_asset
description: Test description
columns:
  - name: id
    description: id
"""
    )

    with pytest.raises(DocsValidationError, match="Column 'id' description.*must be at least 5 characters"):
        validate_docs(docs_file)


def test_real_example_passes_validation():
    """Test that the real example file passes validation."""
    real_docs_path = Path("pipelines/n26-audit-logs/acetate/price-alert-notification/docs.yaml")

    if real_docs_path.exists():
        assert validate_docs(real_docs_path) is True
