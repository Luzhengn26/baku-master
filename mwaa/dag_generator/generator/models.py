# Python Standard Library
import logging
import os
import re
from pathlib import Path
from typing import ClassVar, Literal

# Third Party Dependencies
from jinja2 import Template
from pydantic import BaseModel, Field, PrivateAttr, field_validator

from . import (
    BAKU_GITHUB_REPO,
    BAKU_ROOT_PATH,
    DEFAULT_CPU_LIMIT,
    DEFAULT_CPU_REQUEST,
    DEFAULT_MEMORY_LIMIT,
    DEFAULT_MEMORY_REQUEST,
)
from .utils import read_yaml, sanitize_identifier

logger = logging.getLogger(__name__)


class File(BaseModel):
    """
    Base Pydantic model for file-based resources.

    This abstract base class provides common functionality for models that represent files,
    including path validation and existence checking.
    """

    file_path: Path = Field(..., description="Path to the file")

    def exists(self) -> bool:
        """
        Check if the file exists.

        Returns
        -------
        bool
            True if the file exists, False otherwise
        """
        return self.file_path.exists()

    def validate_exists(self) -> None:
        """
        Validate that the file exists.

        Raises
        ------
        FileNotFoundError
            If the file doesn't exist
        """
        if not self.exists():
            raise FileNotFoundError(f"File not found: {self.file_path}")


class YamlFile(File):
    """
    Base Pydantic model for YAML file-based resources.

    This class provides common functionality for models that represent YAML files,
    including loading and caching YAML content.
    """

    # Private cached config
    _config: dict | None = PrivateAttr(default=None)

    @property
    def config(self) -> dict:
        """
        Get the YAML file configuration (cached).

        Returns
        -------
        dict
            The parsed YAML configuration dictionary

        Raises
        ------
        FileNotFoundError
            If the YAML file doesn't exist
        ValueError
            If the YAML file is empty or invalid
        """
        # Return cached config if available
        if self._config is not None:
            return self._config

        # Validate file exists
        self.validate_exists()

        # Load and cache the config
        self._config = read_yaml(self.file_path)

        if not self._config:
            raise ValueError(f"Empty or invalid YAML file: {self.file_path}")

        return self._config


class DAGTemplateParams(BaseModel):
    """
    Pydantic model representing all parameters needed to render a DAG template.

    It provides type safety, validation, and documentation for the
    context passed to the Jinja2 template.
    """

    # DAG Identity
    dag_id: str = Field(..., description="Sanitized DAG identifier")
    pod_name: str = Field(..., description="Pod name derived from dag_id (lowercase with hyphens)")
    pipeline_path: str = Field(..., description="Relative path to the pipeline YAML file")

    # Ownership and Metadata
    owner: str | None = Field(default=None, description="Owner of the DAG")
    description: str = Field(default="", description="DAG description")
    tags: list[str] = Field(default_factory=list, description="List of tags for the DAG")

    # Scheduling
    schedule: str | None = Field(default=None, description="Cron schedule expression or None")

    # Environment Configuration
    region: Literal["fra"] = Field(..., description="Deployment region")
    environment: Literal["live", "staging", "dev"] = Field(..., description="Deployment environment")

    # Resource Configuration
    cpu_request: str = Field(default=DEFAULT_CPU_REQUEST, description="CPU request for the pod")
    cpu_limit: str = Field(default=DEFAULT_CPU_LIMIT, description="CPU limit for the pod")
    memory_request: str = Field(default=DEFAULT_MEMORY_REQUEST, description="Memory request for the pod")
    memory_limit: str = Field(default=DEFAULT_MEMORY_LIMIT, description="Memory limit for the pod")

    # k8s Job Configuration
    active_deadline_seconds: int = Field(
        default=7200, description="Maximum duration in seconds that the pod may be active (default: 7200 = 2 hours)"
    )

    # Container Image
    image_tag: str = Field(..., description="Docker image for the pod")
    pod_template_file: str | None = Field(default=None, description="Path to pod template file (optional)")

    # Environment Variables
    env_vars: dict[str, str] = Field(default_factory=dict, description="Environment variables for the pod")

    def dict_for_template(self) -> dict:
        """
        Return a dictionary suitable for passing to the Jinja2 template.
        """
        return self.model_dump(exclude_none=False)

    @field_validator("owner", mode="before")
    @classmethod
    def validate_owner(cls, v, info):
        """Validate and warn if owner is empty."""
        if not v or (isinstance(v, str) and v.strip() == ""):
            pipeline_path = info.data.get("pipeline_path", "unknown")
            logger.warning(f"Pipeline at {pipeline_path} has an empty owner.")
        return v


class DAGTemplateFile(File):
    """
    Pydantic model representing a DAG template file.

    This class provides a cached way to load and access Jinja2 template content,
    following the same pattern as PipelineYamlFile.
    """

    # Private cached template content
    _template: Template | None = PrivateAttr(default=None)

    @property
    def template(self) -> Template:
        """
        Get the template content (cached).

        Returns
        -------
        Template
            The compiled Jinja2 template

        Raises
        ------
        FileNotFoundError
            If the template file doesn't exist
        ValueError
            If the template file is empty
        """
        # Return cached content if available
        if self._template is not None:
            return self._template

        # Validate file exists
        self.validate_exists()

        # Load and cache the content
        with open(self.file_path, "r") as f:
            self._template = Template(f.read())

        if not self._template:
            raise ValueError(f"Empty template file: {self.file_path}")

        return self._template


class PipelineYamlFile(YamlFile):
    """
    Pydantic model representing a simple wrapper that stores the path to a pipeline YAML file.
    """

    def get_regions(self) -> list[str]:
        """
        Get the list of regions from the pipeline configuration.

        Returns
        -------
        list[str]
            List of region codes (defaults to ["fra"] if not specified)
        """
        return self.config.get("regions", ["fra"])

    def get_environments(self) -> list[str]:
        """
        Get the list of environments from the pipeline configuration.

        Returns
        -------
        list[str]
            List of environments (defaults to ["live"] if not specified)
        """
        return self.config.get("environments", ["live"])

    def has_airflow_tag(self) -> bool:
        """
        Check if the pipeline has the 'airflow' tag.

        Returns
        -------
        bool
            True if 'airflow' tag is present in the pipeline configuration, False otherwise
        """
        # TODO DWH-6300: Remove this method once all pipelines are migrated to airflow
        tags = self.config.get("tags", [])
        return "airflow" in [tag.lower() for tag in tags]


class DAGFileBuilder(BaseModel):
    """
    Pydantic model representing an Airflow DAG file builder.

    This class follows the same pattern as HelmFile, providing a structured way to generate
    DAG Python files from pipeline YAML configurations.

    Note: Resource defaults (cpu, memory) are defined in DAGTemplateParams, not here.
    """

    # Class-level caches (shared across all instances)
    # Key: (environment, region), Value: dict of env vars
    # Using ClassVar to indicate this is not a model field
    _envs_cache: ClassVar[dict[tuple[str, str], dict]] = {}
    _config_cache: ClassVar[dict[tuple[str, str], dict]] = {}

    # Pipeline configuration
    pipeline_path: str = Field(..., description="Relative path to the pipeline YAML file")
    environment: str = Field(default="live", description="Target environment")
    region: str = Field(default="fra", description="Target region")

    # Private cached template
    _template: Template | None = PrivateAttr(default=None)

    def _extract_service_names(self, pipeline_config: dict) -> set[str]:
        """
        Extract all unique service names referenced in the pipeline configuration.

        This recursively traverses the pipeline config to find all 'service_name' keys.

        Parameters
        ----------
        pipeline_config : dict
            The pipeline configuration dictionary

        Returns
        -------
        set[str]
            Set of unique service names used in the pipeline
        """
        service_names = set()

        def traverse(obj):
            if isinstance(obj, dict):
                for key, value in obj.items():
                    if key == "service_name" and isinstance(value, str):
                        service_names.add(value)
                    else:
                        traverse(value)
            elif isinstance(obj, list):
                for item in obj:
                    traverse(item)

        traverse(pipeline_config)
        return service_names

    def _load_config_file(self) -> dict:
        """
        Load configuration from config_<env>_<region>.yaml file.

        Uses a class-level cache to avoid re-reading the same file multiple times.

        Returns
        -------
        dict
            Configuration dictionary from the config file

        Raises
        ------
        FileNotFoundError
            If the config file doesn't exist
        """
        cache_key = (self.environment, self.region)

        # Check if already cached
        if cache_key in DAGFileBuilder._config_cache:
            return DAGFileBuilder._config_cache[cache_key]

        # Load from file if not cached
        config_filename = f"config_{self.environment}_{self.region}.yaml"
        config_path = BAKU_ROOT_PATH / "configs" / config_filename

        # Use YamlFile to load and cache the config
        config_yaml_file = YamlFile(file_path=config_path)
        config_data = config_yaml_file.config

        # Cache for future use
        DAGFileBuilder._config_cache[cache_key] = config_data

        return config_data

    def _load_envs_file(self) -> dict:
        """
        Load environment variables from envs_<env>_<region>.yaml file.

        Uses a class-level cache to avoid re-reading the same file multiple times.

        Returns
        -------
        dict
            Dictionary of environment variables from the envs file

        Raises
        ------
        FileNotFoundError
            If the envs file doesn't exist
        """
        cache_key = (self.environment, self.region)

        # Check if already cached
        if cache_key in DAGFileBuilder._envs_cache:
            return DAGFileBuilder._envs_cache[cache_key]

        # Load from file if not cached
        envs_filename = f"envs_{self.environment}_{self.region}.yaml"
        envs_path = BAKU_ROOT_PATH / "configs" / envs_filename

        # Use YamlFile to load and cache the envs
        envs_yaml_file = YamlFile(file_path=envs_path)
        envs_data = envs_yaml_file.config

        # Cache for future use
        DAGFileBuilder._envs_cache[cache_key] = envs_data

        return envs_data

    def _build_env_vars_for_services(self, service_names: set[str]) -> dict[str, str]:
        """
        Build environment variables dictionary for the given services.

        Uses the config file to determine which environment variables are needed
        for each service (via secret.keys_mapping), then retrieves those specific
        values from the envs file.

        Parameters
        ----------
        service_names : set[str]
            Set of service names to build env vars for (e.g., {'adamantium_db', 'baku_db'})

        Returns
        -------
        dict[str, str]
            Dictionary of environment variable name to value mapping
            (e.g., {'BAKU_DB_USER': 'vault:...', 'BAKU_DB_PASSWORD': 'vault:...'})
        """
        # Load config and envs files
        config = self._load_config_file()
        all_env_vars = self._load_envs_file()

        services_config = config.get("services", {})
        filtered_env_vars = {}

        for service_name in service_names:
            # Look up service definition in config
            service_def = services_config.get(service_name)
            if not service_def:
                # Service not found in config, skip it
                continue

            # Get the secret keys mapping for this service
            secret = service_def.get("secret", {})
            keys_mapping = secret.get("keys_mapping", {})

            # For each key in the mapping, get the env var name and retrieve its value
            for secret_key, env_var_name in keys_mapping.items():
                # Look up the actual value from the envs file
                if env_var_name in all_env_vars:
                    filtered_env_vars[env_var_name] = all_env_vars[env_var_name]

        return filtered_env_vars

    def _configure_resources(self, resources: dict | None = None) -> dict:
        """
        Configure K8S resources.
        e.g.
        resources:
            cpu: 1 (or 2, or 4)
            memory: 2gb (or 4gb, or 256mb)
        """
        if not resources:
            return {}

        units_map = {"gb": "Gi", "mb": "Mi", "kb": "Ki", "g": "Gi", "gi": "Gi", "m": "m", "mi": "Mi", "k": "Ki"}
        cpu_request_ = str(resources.get("cpu", DEFAULT_CPU_REQUEST))
        cpu_request = re.sub(r"[^\d+]", "", cpu_request_)
        cpu_suffix = "".join(re.findall(r"[a-z|A-Z]+", cpu_request_))
        cpu_limit = str(int(cpu_request) * 4)

        memory_request_ = str(resources.get("memory", DEFAULT_MEMORY_REQUEST))
        memory_request = re.sub(r"[^\d+]", "", memory_request_)
        memory_suffix = "".join(re.findall(r"[a-z|A-Z]+", memory_request_.lower()))
        memory_limit = str(int(memory_request) * 8)
        request_suffix = units_map.get(str(memory_suffix).lower(), "Mi")
        limit_suffix = units_map.get(str(memory_suffix).lower(), "Gi")

        # Return only the processed fields that match DAGTemplateParams
        return {
            "memory_request": memory_request + request_suffix,
            "memory_limit": memory_limit + limit_suffix,
            "cpu_request": cpu_request + cpu_suffix,
            "cpu_limit": cpu_limit + cpu_suffix,
        }

    def build_dag_context(
        self, pipeline_yaml_file: PipelineYamlFile, image_tag: str, pod_template_file: str | None = None
    ) -> DAGTemplateParams:
        """
        Build DAGTemplateParams from PipelineYaml.

        Reads the pipeline YAML file and extracts all configuration to create
        a validated DAGTemplateParams ready for template rendering.

        Parameters
        ----------
        pipeline_yaml_file : PipelineYamlFile
            The pipeline YAML reference (contains path to YAML file)

        Returns
        -------
        DAGTemplateParams
            Validated DAG context ready for template rendering

        Raises
        ------
        FileNotFoundError
            If pipeline file doesn't exist
        ValueError
            If pipeline configuration is invalid
        """
        # Load configuration from pipeline YAML
        config = pipeline_yaml_file.config

        # Extract metadata
        name = config.get("name", pipeline_yaml_file.file_path.stem)
        description = config.get("description", "")
        owner = config.get("owner")
        schedule = config.get("schedule", None)
        tags = config.get("tags", [])

        # Append pipeline path to description
        source_github_link = f"[Source pipeline: {os.path.join(BAKU_GITHUB_REPO, self.pipeline_path)}]"
        if description:
            description = f"{description}\n{source_github_link}\n"
        else:
            description = source_github_link

        dag_id = sanitize_identifier(name)
        # Generate pod_name from dag_id: replace underscores with hyphens and lowercase
        pod_name = dag_id.replace("_", "-").lower()

        all_tags = ["baku"] + tags + [self.region, self.environment]
        all_tags = [t.lower() for t in all_tags]

        # Extract resource configuration from pipeline YAML
        resources_dict = config.get("resources", {})

        # Configure resources using the helper method
        configured_resources = self._configure_resources(resources_dict)

        # Extract active_deadline_seconds if present, default to 7200 (2 hours)
        active_deadline_seconds = resources_dict.get("active_deadline_seconds", 7200)

        # Extract service names used in the pipelines (will be used for secrets extractions from Vault)
        service_names = self._extract_service_names(config)

        # Always include 'baku_db' service for metadata DB access
        service_names.add("baku_db")

        # Build env_vars for the services used in this pipeline from envs file
        env_vars = self._build_env_vars_for_services(service_names)

        # Build kwargs with only the values present in the YAML
        context_kwargs = {
            "dag_id": dag_id,
            "pod_name": pod_name,
            "pipeline_path": self.pipeline_path,
            "owner": owner,
            "description": description,
            "tags": all_tags,
            "schedule": schedule,
            "region": self.region,
            "environment": self.environment,
            "image_tag": image_tag,
            "pod_template_file": pod_template_file,
            "env_vars": env_vars,
            "active_deadline_seconds": active_deadline_seconds,
        }

        # Merge configured resources into context_kwargs
        context_kwargs.update(configured_resources)

        return DAGTemplateParams(**context_kwargs)

    def render_dag(
        self,
        pipeline_yaml_file: PipelineYamlFile,
        template_file: DAGTemplateFile,
        image_tag: str,
        pod_template_file: str | None = None,
    ) -> str:
        """
        Generates a DAG Python file for a pipeline.

        Parameters
        ----------
        pipeline_yaml_file : PipelineYamlFile
            The pipeline YAML reference
        template_file : DAGTemplateFile
            DAGTemplate object with cached template content
        image_tag : str
            Docker image tag for the pod
        pod_template_file : str | None
            Optional path to pod template file

        Returns
        -------
        str
            Rendered DAG Python file content

        This method:
        1. Loads the pipeline configuration
        2. Builds a validated DAGTemplateParams
        3. Renders the Jinja2 template with the context (uses cached content from DAGTemplate)
        """
        dag_context = self.build_dag_context(pipeline_yaml_file, image_tag, pod_template_file)

        # Compile template from content (cache it in this instance)
        if self._template is None:
            self._template = template_file.template

        try:
            # Convert to dict for template rendering
            context_dict = dag_context.dict_for_template()
            return self._template.render(**context_dict) + "\n"
        except Exception as err:
            raise Exception(f"Failed to render DAG template for pipeline {self.pipeline_path}: {str(err)}")

    def get_dag_filename(self, pipeline_yaml_file: PipelineYamlFile) -> str:
        """
        Generate the DAG filename based on the pipeline name.

        Parameters
        ----------
        pipeline_yaml_file : PipelineYamlFile
            The pipeline YAML reference

        Returns
        -------
        str
            The DAG filename (e.g., "My_Pipeline.py")
        """
        pipeline_config = pipeline_yaml_file.config
        pipeline_name = pipeline_config.get("name", pipeline_yaml_file.file_path.stem)
        return f"{sanitize_identifier(pipeline_name)}.py"

    def generate_and_save(
        self,
        pipeline_yaml_file: PipelineYamlFile,
        template_file: DAGTemplateFile,
        output_dir: Path,
        image_tag: str,
        pod_template_file: str | None = None,
    ) -> Path:
        """
        Generate DAG content and save it to a file.

        This is a convenience method that combines render_dag, get_dag_filename, and save.

        Parameters
        ----------
        pipeline_yaml_file : PipelineYamlFile
            The pipeline YAML reference
        template_file : DAGTemplateFile
            DAGTemplate object with cached template content
        output_dir : Path
            Base output directory for generated DAGs
        image_tag : str
            Docker image tag for the pod
        pod_template_file : str | None
            Optional path to pod template file

        Returns
        -------
        Path
            Path to the generated DAG file
        """
        # Render DAG content
        dag_content = self.render_dag(
            pipeline_yaml_file=pipeline_yaml_file,
            template_file=template_file,
            image_tag=image_tag,
            pod_template_file=pod_template_file,
        )

        # Get filename
        dag_filename = self.get_dag_filename(pipeline_yaml_file)

        # Save to file
        output_file = self.save(
            dag_content=dag_content,
            output_dir=output_dir,
            dag_filename=dag_filename,
        )

        return output_file

    def save(
        self,
        dag_content: str,
        output_dir: Path,
        dag_filename: str,
    ) -> Path:
        """
        Write DAG content to file in the output directory.
        """

        # Create output directory structure
        region_env_dir = output_dir / self.region / self.environment / "baku"
        region_env_dir.mkdir(parents=True, exist_ok=True)

        # Create full output path
        output_file = region_env_dir / dag_filename

        # Write DAG file
        with open(output_file, "w") as f:
            f.write(dag_content)

        return output_file
