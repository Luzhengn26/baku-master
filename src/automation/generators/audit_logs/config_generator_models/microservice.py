# Python Standard Library
import re
from functools import cached_property
from logging import Logger
from pathlib import Path

# Baku Dependencies
from api.logger import get_logger
from automation.generators.audit_logs.config_generator_models.shard import Shard
from automation.generators.audit_logs.config_generator_models.sharded_database import ShardedDatabase

automation_logger = get_logger("api")


class Microservice:
    """
    Represents a microservice with its sharded database configuration.

    This class manages the discovery and organization of sharded databases
    by parsing Terraform RDS instance definitions. The Terraform configuration
    file path is derived from the root path using the convention:
    ``{terraform_root_path}/aws/eu/live/fra/backend/services/{name}/rds.tf``

    Attributes:
        name: Name of the microservice (e.g., "sunstone", "astatium")
        terraform_root_path: Root path of the Terraform repository
        terraform_config_file: Derived path to the Terraform RDS configuration file
        logger: Logger instance for logging operations

    Example:
        ms = Microservice(
            name="sunstone",
            terraform_root_path=Path("/path/to/terraform"),
            logger=logger
        )

        for db in ms.sharded_databases:
            print(f"Database: {db.instance_key}")
            for shard in db.shards:
                print(f"  Shard: {shard.shard_name}")
    """

    def __init__(self, name: str, terraform_root_path: Path, logger: Logger = automation_logger):
        self.name = name
        self.terraform_root_path = terraform_root_path
        self.terraform_config_file = Path(
            self.terraform_root_path,
            "aws",
            "eu",
            "live",
            "fra",
            "backend",
            "services",
            self.name.lower(),
            "rds.tf",
        )
        self.logger: Logger = logger

    @property
    def is_sharded(self) -> bool:
        """
        Check if the database is sharded by looking for provisioned_rds_instance modules.

        Returns:
            True if at least one provisioned_rds_instance module is found, False otherwise.
        """
        self.logger.info(f"Checking if microservice '{self.name}' is sharded by looking for provisioned RDS instances.")
        if not self.instance_keys:
            return False
        return True

    @cached_property
    def instance_keys(self) -> list[str]:
        """
        Extract all provisioned RDS instance keys from the Terraform configuration file.

        This method parses the Terraform configuration file and extracts lines
        that match the pattern ``{name}XXXX_provisioned_rds_instance`` where XXXX
        is a 4-digit shard range.

        Returns:
            Sorted list of instance keys (e.g., 'sunstone0007_provisioned_rds_instance').
            Returns empty list if file doesn't exist or on error.

        Example:
            ['sunstone0007_provisioned_rds_instance', 'sunstone0815_provisioned_rds_instance']
        """
        if self.terraform_config_file is None or not self.terraform_config_file.exists():
            self.logger.info("Terraform config path is not set or does not exist.")
            return []

        self.logger.info(f"Reading Terraform config file at: {self.terraform_config_file}")

        keys = []

        pattern = r'module\s+"([^"]*\d{4}_provisioned_rds_instance)"'

        try:
            with open(self.terraform_config_file, "r", encoding="utf-8") as f:
                content = f.read()

            self.logger.info("Successfully read Terraform config file. Extracting provisioned RDS instance keys.")

            # Find all matches (findall returns captured group only)
            # matches = re.findall(pattern, content, re.MULTILINE)
            # keys.extend(f"{self.name}{match}_provisioned_rds_instance" for match in matches)

            # Find all matches
            matches = re.findall(pattern, content)
            keys.extend(matches)

        except Exception:
            self.logger.error("Error reading Terraform config file.", exc_info=True)

        if not keys:
            self.logger.info("No provisioned RDS instance keys found in Terraform config.")
            return []

        self.logger.info(f"Extracted provisioned RDS instance keys: {keys}")

        return sorted(keys)

    @cached_property
    def sharded_databases(self) -> list[ShardedDatabase]:
        """
        Lazily compute and cache the list of sharded databases.

        Creates a ShardedDatabase instance for each provisioned RDS instance
        found in the Terraform configuration.

        Returns:
            List of ShardedDatabase instances extracted from Terraform config.

        Example:
            [
                ShardedDatabase("sunstone", "sunstone0007_provisioned_rds_instance"),
                ShardedDatabase("sunstone", "sunstone0815_provisioned_rds_instance"),
            ]
        """
        sharded_databases = []
        for instance_key in self.instance_keys:
            sharded_databases.append(ShardedDatabase(microservice=self.name, instance_key=instance_key))
        return sharded_databases

    @cached_property
    def shards(self) -> list[Shard]:
        """
        Extract all shards across all database instances for this microservice.

        This method aggregates shards from all sharded database instances into
        a single flat list, sorted by shard_id.

        Returns:
            List of all Shard objects across all database instances, sorted by shard_id.

        Example:
            [
                Shard(shard_id=0, instance_name='sunstone0007', shard_name='sunstone00'),
                Shard(shard_id=1, instance_name='sunstone0007', shard_name='sunstone01'),
                ...
                Shard(shard_id=7, instance_name='sunstone0007', shard_name='sunstone07'),
                Shard(shard_id=8, instance_name='sunstone0815', shard_name='sunstone08'),
                ...
                Shard(shard_id=15, instance_name='sunstone0815', shard_name='sunstone15'),
                Shard(shard_id=16, instance_name='sunstone1623', shard_name='sunstone16'),
                ...
            ]
        """
        all_shards = []
        for database in self.sharded_databases:
            all_shards.extend(database.shards)
        return all_shards
