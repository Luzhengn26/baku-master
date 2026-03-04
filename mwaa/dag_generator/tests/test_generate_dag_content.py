"""Unit tests for the DAGFileBuilder class and DAG generation."""

# Python Standard Library
import sys
from pathlib import Path

# Add parent directory to path to import the module
sys.path.insert(0, str(Path(__file__).parent.parent))

# Third Party Dependencies
# Local imports
from generator.models import DAGFileBuilder, DAGTemplateFile, PipelineYamlFile


class TestDAGFile:
    """Test the DAGFileBuilder class."""

    def test_render_dag_basic(self, test_pipeline_path, dag_template_path, expected_test_pipeline_output):
        """Test rendering DAG content with basic configuration."""
        repo_root = test_pipeline_path.parent.parent.parent  # fixtures dir
        relative_path = str(test_pipeline_path.relative_to(repo_root))

        # Create DAGTemplateFile instance
        dag_template = DAGTemplateFile(file_path=dag_template_path)

        # Create PipelineYamlFile and DAGFileBuilder instances
        pipeline_yaml = PipelineYamlFile(file_path=test_pipeline_path)
        dag_file = DAGFileBuilder(
            pipeline_path=relative_path,
            region="fra",
            environment="live",
        )

        # Render the DAG
        result = dag_file.render_dag(pipeline_yaml, template_file=dag_template, image_tag="latest")

        # Assert the full rendered template matches expected output
        assert result == expected_test_pipeline_output

    def test_render_dag_no_schedule(self, test_pipeline_no_schedule_path, dag_template_path):
        """Test rendering DAG content without a schedule."""
        repo_root = test_pipeline_no_schedule_path.parent.parent.parent  # fixtures dir
        relative_path = str(test_pipeline_no_schedule_path.relative_to(repo_root))

        # Create DAGTemplateFile instance
        dag_template = DAGTemplateFile(file_path=dag_template_path)

        pipeline_yaml = PipelineYamlFile(file_path=test_pipeline_no_schedule_path)
        dag_file = DAGFileBuilder(
            pipeline_path=relative_path,
            region="fra",
            environment="live",
        )

        result = dag_file.render_dag(pipeline_yaml, template_file=dag_template, image_tag="latest")

        assert "schedule=None" in result

    def test_build_dag_context_from_pipeline_yaml(self, test_pipeline_path, dag_template_path):
        """Test building DAGTemplateParams from PipelineYamlFile."""
        pipeline_yaml = PipelineYamlFile(file_path=test_pipeline_path)
        dag_file = DAGFileBuilder(
            pipeline_path="fixtures/test_pipeline/test_pipeline.yaml",
            region="fra",
            environment="live",
        )

        dag_context = dag_file.build_dag_context(pipeline_yaml, image_tag="latest")

        assert dag_context.dag_id == "Test_Pipeline"
        assert dag_context.owner == "test_team"
        assert dag_context.region == "fra"
        assert dag_context.environment == "live"
        assert dag_context.cpu_request == "100m"
        assert dag_context.memory_request == "128Mi"
        assert dag_context.image_tag == "latest"
        assert "fra" in dag_context.tags
        assert "live" in dag_context.tags

    def test_get_dag_filename(self, test_pipeline_path, dag_template_path):
        """Test getting DAG filename from pipeline."""
        pipeline_yaml = PipelineYamlFile(file_path=test_pipeline_path)
        dag_file = DAGFileBuilder(
            pipeline_path="fixtures/test_pipeline/test_pipeline.yaml",
            region="fra",
            environment="live",
        )

        filename = dag_file.get_dag_filename(pipeline_yaml)

        assert filename == "Test_Pipeline.py"

    def test_save_dag_file(self, test_pipeline_path, dag_template_path, tmp_path):
        """Test saving DAG content to file."""
        # Create DAGTemplateFile instance
        dag_template = DAGTemplateFile(file_path=dag_template_path)

        pipeline_yaml = PipelineYamlFile(file_path=test_pipeline_path)
        dag_file = DAGFileBuilder(
            pipeline_path="fixtures/test_pipeline/test_pipeline.yaml",
            region="fra",
            environment="live",
        )

        # Render DAG content
        dag_content = dag_file.render_dag(pipeline_yaml, template_file=dag_template, image_tag="latest")

        # Get filename
        filename = dag_file.get_dag_filename(pipeline_yaml)

        # Save to temporary directory
        output_file = dag_file.save(dag_content=dag_content, output_dir=tmp_path, dag_filename=filename)

        # Verify file was created
        assert output_file.exists()
        assert output_file.name == "Test_Pipeline.py"
        assert output_file.parent == tmp_path / "fra" / "live" / "baku"

        # Verify content matches
        saved_content = output_file.read_text()
        assert saved_content == dag_content
        assert "Test_Pipeline" in saved_content

    def test_generate_and_save(self, test_pipeline_path, dag_template_path, tmp_path):
        """Test the convenience method that combines render, get_filename, and save."""
        # Create DAGTemplateFile instance
        dag_template = DAGTemplateFile(file_path=dag_template_path)

        pipeline_yaml = PipelineYamlFile(file_path=test_pipeline_path)
        dag_file = DAGFileBuilder(
            pipeline_path="fixtures/test_pipeline/test_pipeline.yaml",
            region="fra",
            environment="live",
        )

        # Use the convenience method
        output_file = dag_file.generate_and_save(
            pipeline_yaml_file=pipeline_yaml,
            template_file=dag_template,
            output_dir=tmp_path,
            image_tag="latest",
        )

        # Verify file was created
        assert output_file.exists()
        assert output_file.name == "Test_Pipeline.py"
        assert output_file.parent == tmp_path / "fra" / "live" / "baku"

        # Verify content is correct
        saved_content = output_file.read_text()
        assert "Test_Pipeline" in saved_content
        assert "artifactory.cd-tech26.de/docker-n26/n26/baku-v2:latest" in saved_content

    def test_get_dag_filename_with_special_characters(self, test_pipeline_path, dag_template_path):
        """Test filename generation sanitizes special characters."""
        # Create a pipeline YAML with a name that needs sanitization
        pipeline_yaml = PipelineYamlFile(file_path=test_pipeline_path)
        dag_file = DAGFileBuilder(
            pipeline_path="fixtures/test_pipeline/test_pipeline.yaml",
            region="fra",
            environment="live",
        )

        filename = dag_file.get_dag_filename(pipeline_yaml)

        # The filename should be sanitized (spaces replaced with underscores)
        assert filename == "Test_Pipeline.py"
        assert " " not in filename
        assert "-" not in filename or "_" in filename
