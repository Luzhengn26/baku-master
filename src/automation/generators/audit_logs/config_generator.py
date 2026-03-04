# Python Standard Library
from logging import Logger
from pathlib import Path

# Third Party Dependencies
import yaml
from jinja2 import Template

# Baku Dependencies
from api.logger import get_logger
from automation.generators.audit_logs.config_generator_models import Microservice, Shard
from automation.generators.audit_logs.exceptions import HelmChartNotConformingToStandard

automation_logger = get_logger("api")


class ConfigGenerator:
    """
    Class that generates the configuration for Audit Logs services
    """

    def __init__(
        self,
        baku_root_path: Path,
        deployments_root_path: Path,
        terraform_root_path: Path,
        microservice: str,
        environment: str = "live",
        region: str = "fra",
        logger: Logger = automation_logger,
    ) -> None:
        self.baku_root_path = baku_root_path
        self.deployments_root_path = deployments_root_path
        self.terraform_root_path = terraform_root_path

        self.environment = environment
        self.region = region

        self.logger = logger

        # Shard configuration extractor
        self.microservice = Microservice(
            name=microservice,
            terraform_root_path=terraform_root_path,
            logger=logger,
        )

        # k8s configs
        self.api_k8s_credentials_file = Path(
            self.deployments_root_path, "baku-api", "app", "helm", "values-live-fra.yaml"
        )
        self.scheduler_k8s_credentials_file = Path(
            self.deployments_root_path, "baku-scheduler", "app", "helm", "values-live-fra.yaml"
        )

        self.baku_k8s_credentials_file = Path(
            self.baku_root_path, "configs", f"envs_{self.environment}_{self.region}.yaml"
        )

        # Database credentials config
        self.db_user = f"{self.microservice.name.upper()}_DB_USER"
        self.db_user_vault_path = f"vault:databases/data/psql/{self.microservice.name.lower()}/baku/reader#db.username"
        self.db_password = f"{self.microservice.name.upper()}_DB_PASSWORD"
        self.db_password_vault_path = (
            f"vault:databases/data/psql/{self.microservice.name.lower()}/baku/reader#db.password"
        )

        # Baku config files
        self.service_config_file = Path(self.baku_root_path, "configs", f"config_{self.environment}_{self.region}.yaml")

    @property
    def service_db_config_template(self) -> Path:
        """
        Path to the service db config template
        """
        return (
            Path(Path(__file__).parent / "templates" / "service_sharded_db_config.yaml.jinja2")
            if self.microservice.is_sharded
            else Path(Path(__file__).parent / "templates" / "service_db_config.yaml.jinja2")
        )

    def _add_credentials_to_helm_chart(self, filepath: Path):
        """
        Assuming the Helm Chart structure of the deployment repo,
            we add the DATABASE_DB_USER and the DATABASE_DB_PASSWORD, with the associated vault paths
            if they are not already present
        """
        with open(filepath, "r", encoding="utf-8") as f:
            config_file = yaml.safe_load(f)
            try:
                if self.db_user not in config_file["microservice"]["env"]:
                    config_file["microservice"]["env"][self.db_user] = self.db_user_vault_path
                    self.logger.info(f"[deployments] Added {self.db_user} credentials to {filepath}")
                if self.db_password not in config_file["microservice"]["env"]:
                    config_file["microservice"]["env"][self.db_password] = self.db_password_vault_path
                    self.logger.info(f"[deployments] Added {self.db_password} credentials to {filepath}")
            except KeyError:
                raise HelmChartNotConformingToStandard(
                    f"The structure of {filepath} is not conforming to our standards"
                )

        with open(filepath, "w", encoding="utf-8") as yaml_file:
            yaml.dump(config_file, yaml_file, sort_keys=False)

    def _is_service_defined_in_config_file(self) -> bool:
        """
        Return True if the database configuration is present in baku's service config file,
            False otherwise.
        For sharded databases, checks if any shard is defined.
        """
        with open(self.service_config_file, "r", encoding="utf-8") as f:
            config_file = yaml.safe_load(f) or {}

        services = config_file.get("services", {}).keys()

        # For non-sharded databases, check for the standard service name
        # For sharded databases, check if any shard is defined
        if self.microservice.is_sharded:
            # Check if any shard exists (e.g., "microservice_db_shard_0")
            service_is_already_defined = any(
                service_name.startswith(f"{self.microservice.name}_db_shard_") for service_name in services
            )
        else:
            # Check for standard service name (e.g., "microservice_db")
            service_is_already_defined = f"{self.microservice.name}_db" in services

        self.logger.info(
            f"Service DB configs is {'' if service_is_already_defined else 'not '}already present in {self.service_config_file}"
        )
        return service_is_already_defined

    def add_credentials_to_baku_k8s_files(self) -> None:
        """
        Assuming the Helm Chart structure of the baku repo,
            we add the DATABASE_DB_USER and the DATABASE_DB_PASSWORD, with the associated vault paths
            if they are not already present
        """
        with open(self.baku_k8s_credentials_file, "r", encoding="utf-8") as f:
            config_file = yaml.safe_load(f)

            if self.db_user not in config_file:
                config_file[self.db_user] = self.db_user_vault_path
                self.logger.info(f"[baku] Added {self.db_user} credentials to {self.baku_k8s_credentials_file}")
            if self.db_password not in config_file:
                config_file[self.db_password] = self.db_password_vault_path
                self.logger.info(f"[baku] Added {self.db_password} credentials to {self.baku_k8s_credentials_file}")

        with open(self.baku_k8s_credentials_file, "w", encoding="utf-8") as yaml_file:
            yaml.dump(config_file, yaml_file, sort_keys=False)

    def add_service_db_config(self) -> None:
        """
        Following the standard template for service db configuration in baku,
            we render it and append it to the service config file
        """

        if self._is_service_defined_in_config_file():
            return

        template_context = {"microservice": self.microservice.name}

        if self.microservice.is_sharded:
            self.logger.info(f"The database {self.microservice.name} is sharded. Extracting shard information.")
            shards_info: list[Shard] = self.microservice.shards
            self.logger.info(f"Extracted shard information: {shards_info}")
            template_context["shards_info"]: list[Shard] = shards_info

        with open(self.service_db_config_template, encoding="utf-8") as template_file:
            template = Template(template_file.read())

        output = template.render(**template_context)

        with open(self.service_config_file, "a", encoding="utf-8") as config_file:
            config_file.write(output)
            config_file.write("\n")
            self.logger.info(f"Service DB configs added to {self.service_config_file}")

    def add_credentials_to_deployments_k8s_files(self) -> None:
        """
        In the deployments repo, we need to add the credentials to both the API and the scheduler
        """

        self._add_credentials_to_helm_chart(self.api_k8s_credentials_file)
        self._add_credentials_to_helm_chart(self.scheduler_k8s_credentials_file)

    def service_config_complete(self) -> bool:
        """
        Check that in every file there are the necessary configurations
            This will be tough as we have the configurations in both Baku and Terraform, but sucks to suck
        """
        # Check if k8 files contain the relevant config
        k8s_files = [self.api_k8s_credentials_file, self.scheduler_k8s_credentials_file, self.baku_k8s_credentials_file]

        is_defined_in_k8s = True
        for file in k8s_files:
            with open(file, "r", encoding="utf-8") as f:
                content = f.read().strip()
                if self.db_password not in content or self.db_user not in content:
                    is_defined_in_k8s = False

        self.logger.info(f"Service DB configs is {'' if is_defined_in_k8s else 'not '}already present in {k8s_files}")

        # The service is defined if all the relevant configs are in place
        return is_defined_in_k8s and self._is_service_defined_in_config_file()
