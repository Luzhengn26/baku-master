# Python Standard Library
import pathlib
from pathlib import Path

# Third Party Dependencies
import pytest


@pytest.fixture
def fixtures_dir():
    """Return the path to the test fixtures directory."""
    return Path(__file__).parent / "fixtures"


@pytest.fixture
def test_pipeline_path(fixtures_dir: pathlib.Path) -> pathlib.Path:
    """Return path to test pipeline YAML file."""
    return fixtures_dir / "test_pipeline" / "test_pipeline.yaml"


@pytest.fixture
def test_pipeline_no_schedule_path(fixtures_dir: pathlib.Path) -> pathlib.Path:
    """Return path to test pipeline without schedule."""
    return fixtures_dir / "test_pipeline_no_schedule" / "test_pipeline_no_schedule.yaml"


@pytest.fixture
def test_pipeline_minimal_path(fixtures_dir: pathlib.Path) -> pathlib.Path:
    """Return path to minimal test pipeline."""
    return fixtures_dir / "test_pipeline_minimal" / "test_pipeline_minimal.yaml"


@pytest.fixture
def temp_output_dir(tmp_path: pathlib.Path) -> pathlib.Path:
    """Create a temporary output directory for DAG files."""
    output_dir = tmp_path / "generated_dags"
    output_dir.mkdir()
    return output_dir


@pytest.fixture
def dag_template_path() -> pathlib.Path:
    """Return path to the actual DAG template file."""
    return Path(__file__).parent.parent / "dag_template.py.jinja2"


@pytest.fixture
def expected_test_pipeline_output(fixtures_dir: pathlib.Path) -> str:
    """Return the expected rendered output for test_pipeline.yaml."""
    expected_file = fixtures_dir / "test_pipeline" / "expected_test_pipeline_fra_live.py"
    return expected_file.read_text()
