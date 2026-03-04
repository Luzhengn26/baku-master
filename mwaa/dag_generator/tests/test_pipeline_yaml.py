"""Unit tests for the PipelineYaml Pydantic model."""

# Python Standard Library
import sys
from pathlib import Path

# Third Party Dependencies
import pytest

# Add parent directory to path to import the module
sys.path.insert(0, str(Path(__file__).parent.parent))

# Third Party Dependencies
# Local imports
from generator.models import PipelineYamlFile
from generator.utils import sanitize_identifier


class TestPipelineYamlFile:
    """Test the PipelineYamlFile Pydantic model."""

    def test_create_pipeline_yaml(self, test_pipeline_path):
        """Test creating PipelineYamlFile with a path."""
        pipeline = PipelineYamlFile(file_path=test_pipeline_path)

        assert pipeline.file_path == test_pipeline_path
        assert pipeline.file_path.exists()

    def test_load_config(self, test_pipeline_path):
        """Test loading configuration from pipeline YAML via property."""
        pipeline = PipelineYamlFile(file_path=test_pipeline_path)

        config = pipeline.config

        assert config is not None
        assert config["name"] == "Test_Pipeline"
        assert config["owner"] == "test_team"
        assert config["schedule"] == "0 12 * * *"
        assert "resources" in config

    def test_load_config_file_not_found(self):
        """Test error handling when pipeline file doesn't exist."""
        pipeline = PipelineYamlFile(file_path=Path("/nonexistent/file.yaml"))

        with pytest.raises(FileNotFoundError, match="File not found"):
            _ = pipeline.config

    def test_sanitize_dag_id(self):
        """Test sanitize_identifier utility function."""
        assert sanitize_identifier("My Pipeline") == "My_Pipeline"
        assert sanitize_identifier("my-pipeline") == "my_pipeline"
        assert sanitize_identifier("Test-Pipeline Name") == "Test_Pipeline_Name"

    def test_config_caching(self, test_pipeline_path):
        """Test that config is cached after first access."""
        pipeline = PipelineYamlFile(file_path=test_pipeline_path)

        # Initially, _config should be None
        assert pipeline._config is None

        # First access via property
        config1 = pipeline.config
        assert config1 is not None
        assert pipeline._config is not None

        # Second access should return the same cached object
        config2 = pipeline.config
        assert config2 is config1  # Same object reference
        assert config2 == config1  # Same content

        # Verify config contains expected data
        assert config1["name"] == "Test_Pipeline"
        assert config1["owner"] == "test_team"

    def test_get_regions(self, test_pipeline_path):
        """Test getting regions from pipeline config."""
        pipeline = PipelineYamlFile(file_path=test_pipeline_path)

        regions = pipeline.get_regions()

        # Test pipeline has multiple regions
        assert isinstance(regions, list)
        assert "fra" in regions
        assert "iad" in regions

    def test_get_environments(self, test_pipeline_path):
        """Test getting environments from pipeline config."""
        pipeline = PipelineYamlFile(file_path=test_pipeline_path)

        environments = pipeline.get_environments()

        # Test pipeline has multiple environments
        assert isinstance(environments, list)
        assert "live" in environments
        assert "test" in environments

    def test_get_regions_default(self, test_pipeline_no_schedule_path):
        """Test get_regions returns default when not specified."""
        pipeline = PipelineYamlFile(file_path=test_pipeline_no_schedule_path)

        regions = pipeline.get_regions()

        # Should return default
        assert regions == ["fra"]

    def test_get_environments_default(self, test_pipeline_no_schedule_path):
        """Test get_environments returns default when not specified."""
        pipeline = PipelineYamlFile(file_path=test_pipeline_no_schedule_path)

        environments = pipeline.get_environments()

        # Should return default
        assert environments == ["live"]

    def test_has_airflow_tag(self, test_pipeline_path):
        """Test checking for airflow tag in pipeline config."""
        pipeline = PipelineYamlFile(file_path=test_pipeline_path)

        # Test pipeline has airflow tag
        assert pipeline.has_airflow_tag() is True

    def test_has_airflow_tag_false(self, test_pipeline_minimal_path, tmp_path):
        """Test checking for airflow tag when it's not present."""
        # Create a test pipeline without airflow tag
        test_yaml = tmp_path / "no_airflow.yaml"
        test_yaml.write_text(
            """
name: No_Airflow_Pipeline
tags:
- Test
- Other
regions:
- fra
jobs:
  test-job:
    job_type: TestJob
"""
        )
        pipeline = PipelineYamlFile(file_path=test_yaml)

        # Pipeline should not have airflow tag
        assert pipeline.has_airflow_tag() is False
