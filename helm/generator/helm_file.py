# Python Standard Library
import re
from dataclasses import asdict, dataclass
from typing import Optional

from . import (
    BAKU_ROOT_PATH,
    DEFAULT_CPU_LIMIT,
    DEFAULT_CPU_REQUEST,
    DEFAULT_RAM_LIMIT,
    DEFAULT_RAM_REQUEST,
    DEV_SCHEDULE,
    ENV_CONFIGS,
    ENV_VARIABLES,
    METADATA_SERVICE,
    STG_SCHEDULE,
)
from .utils import find_all_job_types, read_yaml


@dataclass
class HelmFile:
    pipeline_path: str
    environment: str = "live"
    region: str = "fra"
    schedule: Optional[str] = None
    shared_service_account_name: str = "baku-shared-serviceaccount"
    image_name: str = "baku-v2"
    restrict_scale_down: str = "true"
    memory_request: str = DEFAULT_RAM_REQUEST
    memory_limit: str = DEFAULT_RAM_LIMIT
    cpu_request: str = DEFAULT_CPU_REQUEST
    cpu_limit: str = DEFAULT_CPU_LIMIT

    @property
    def _template_path(self) -> str:
        raise NotImplementedError(f"{self.__class__.__name__} did not implement '_template_path' yet.")

    def render_yaml(self, pipeline_config) -> str:
        """
        Generates a Helm file for a pipeline.
        It renders a template file based on the type of HelmFile, subclasses must have their own _template_path.
        The template variables will be formatted with the folling values and in the corresponding order:
            1: attributes of this class or any subclass
            2: attributes of the pipeline config
            3: custom values defined by this class.

        Returns
        -------
            str: YAML representation of a Helm file for a pipeline.
        """

        pipeline_filename = self.pipeline_path.split("/")[-1]
        pod_resources = (
            self._configure_resources(pipeline_config.get("resources")) if self.environment == "live" else {}
        )
        schedule = self.schedule if self.environment == "live" else self._configure_schedule()
        env_vars = self._get_config_for_pipeline()
        kafka_enabled = "ExtractKafkaTopicJob" in find_all_job_types(pipeline_config)

        with open(self._template_path) as f:
            template = f.read()

        try:
            return template.format(
                **{
                    **asdict(self),
                    **pipeline_config,
                    **pod_resources,
                    **{
                        "name": pipeline_filename.replace(".yaml", ""),
                        "schedule": schedule,
                        "pipeline_path": self.pipeline_path,
                        "environment": self.environment,
                        "region": self.region,
                        "envs": "\n  ".join([f"{k}: {v}" for k, v in env_vars.items()]),
                        "kafka_enabled": str(kafka_enabled).lower(),
                        "shared_service_account_name": self.shared_service_account_name,
                    },
                }
            )
        except KeyError as err:
            raise Exception(f"Missing argument {str(err)}. Please check pipeline {self.pipeline_path}")

    def _get_config_for_pipeline(self):
        """
        Parse the pipeline configurations and list the required ENVs for it.

        Args:
        ----
            pipeline_path (str): path to pipeline_path

        Returns
        -------
            str: relevant ENVs with vault paths for the pipeline

        """
        # initialize service configs
        service_names = set()
        service_vars = set()
        # add default metadata handler creds
        service_names.update(METADATA_SERVICE)
        pipeline = read_yaml(BAKU_ROOT_PATH / self.pipeline_path)
        env_configs = read_yaml(ENV_CONFIGS[self.region][self.environment])
        env_variables = read_yaml(ENV_VARIABLES[self.region][self.environment])

        # Iterate over jobs and get all values for 'service_name'.
        for _, job_content in pipeline["jobs"].items():
            for _, value in job_content.items():
                if isinstance(value, dict) and value.get("service_name"):
                    service_names.add(value.get("service_name"))

        # Iterate over service's configs to get ENVs used in in the jobs.
        for service, service_content in env_configs["services"].items():
            if service in service_names:
                for key, _ in service_content.items():
                    if key == "secret":
                        service_vars |= {*list(service_content["secret"]["keys_mapping"].values())}

        return {env: vault for env, vault in env_variables.items() if env in service_vars}

    def _configure_resources(self, resources=None):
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
        cpu_request_ = str(resources.get("cpu", self.cpu_request))
        cpu_request = re.sub(r"[^\d+]", "", cpu_request_)
        cpu_suffix = "".join(re.findall(r"[a-z|A-Z]+", cpu_request_))
        cpu_limit = str(int(cpu_request) * 4)

        memory_request_ = str(resources.get("memory", self.memory_request))
        memory_request = re.sub(r"[^\d+]", "", memory_request_)
        memory_suffix = "".join(re.findall(r"[a-z|A-Z]+", memory_request_.lower()))
        memory_limit = str(int(memory_request) * 8)
        request_suffix = units_map.get(str(memory_suffix).lower(), "Mi")
        limit_suffix = units_map.get(str(memory_suffix).lower(), "Gi")

        resources["memory_request"] = memory_request + request_suffix
        resources["memory_limit"] = memory_limit + limit_suffix
        resources["cpu_request"] = cpu_request + cpu_suffix
        resources["cpu_limit"] = cpu_limit + cpu_suffix

        return resources

    def _configure_schedule(self):
        """
        Configure K8S schedule.
        e.g.
        schedule: "*/15 * * * *"
        """
        if self.environment == "dev":
            return DEV_SCHEDULE
        elif self.environment == "staging":
            return STG_SCHEDULE
        else:
            return self.schedule
