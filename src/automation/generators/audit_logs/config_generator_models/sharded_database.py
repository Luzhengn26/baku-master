# Python Standard Library
import re
from functools import cached_property

# Baku Dependencies
from automation.generators.audit_logs.config_generator_models.shard import Shard
from automation.generators.audit_logs.exceptions import InvalidShardRangeError


class ShardedDatabase:
    """
    Represents a sharded database with its associated RDS instance.

    Each ShardedDatabase corresponds to one RDS instance that hosts multiple shards.
    For example, an instance named "sunstone0007" hosts shards 00 through 07.

    Attributes:
        microservice: Name of the microservice owning this database
        instance_key: The full Terraform module name (e.g., "sunstone0007_provisioned_rds_instance")

    Example:
        db = ShardedDatabase("sunstone", "sunstone0007_provisioned_rds_instance")
        print(db._shard_ids)  # [0, 1, 2, 3, 4, 5, 6, 7]

        for shard in db.shards:
            print(shard.shard_name)  # sunstone00, sunstone01, ...
    """

    def __init__(self, microservice: str, instance_key: str):
        self.microservice = microservice
        self.instance_key = instance_key

    @cached_property
    def _shard_range(self) -> str:
        """
        Extract the 4-digit shard range from the instance key.

        Returns:
            4-digit string representing the shard range (e.g., "0007", "0815")
            Empty string if pattern doesn't match.

        Example:
            "sunstone0007_provisioned_rds_instance" -> "0007"
            "sunstone0815_provisioned_rds_instance" -> "0815"
        """
        # Pattern to extract 4-digit range before "_provisioned_rds_instance"
        pattern = rf"^{re.escape(self.microservice)}(\d{{4}})_provisioned_rds_instance$"
        match = re.match(pattern, self.instance_key)

        if match:
            return match.group(1)
        raise InvalidShardRangeError(
            f"Instance key '{self.instance_key}' does not match expected pattern for microservice '{self.microservice}'.\n Expected format: '{self.microservice}XXXX_provisioned_rds_instance' where XXXX is a 4-digit shard range."
        )

    @cached_property
    def instance_name(self) -> str:
        """
        Extract the RDS instance name from the instance key.

        Returns:
            Instance name without the "_provisioned_rds_instance" suffix.

        Example:
            "sunstone0007_provisioned_rds_instance" -> "sunstone0007"
        """
        if self._shard_range:
            return f"{self.microservice}{self._shard_range}"
        return self.microservice

    @cached_property
    def _shard_ids(self) -> list[int]:
        """
        Extract shard IDs from the instance key.

        The shard range is encoded as a 4-digit number where the first two digits
        represent the start shard and the last two digits represent the end shard.

        Returns:
            List of shard IDs as integers.

        Example:
            "sunstone0007" -> [0, 1, 2, 3, 4, 5, 6, 7]
            "sunstone0815" -> [8, 9, 10, 11, 12, 13, 14, 15]
            "sunstone1623" -> [16, 17, 18, 19, 20, 21, 22, 23]
        """
        if not self._shard_range:
            return []

        # Extract start and end shard numbers from 4-digit range
        # "0007" means shards 00 to 07
        start_shard = int(self._shard_range[:2])  # First two digits
        end_shard = int(self._shard_range[2:])  # Last two digits

        return list(range(start_shard, end_shard + 1))

    @cached_property
    def shards(self) -> list["Shard"]:
        """
        Generate all Shard objects for this database instance.

        Returns:
            List of Shard objects, one for each shard ID in this instance.

        Example:
            [
                Shard(shard_id=0, instance_name="sunstone0007", shard_name="sunstone00"),
                Shard(shard_id=1, instance_name="sunstone0007", shard_name="sunstone01"),
                ...
            ]
        """
        shards = []
        for shard_id in self._shard_ids:
            shard_name = f"{self.microservice}{shard_id:02d}"
            shards.append(
                Shard(
                    shard_id=shard_id,
                    instance_name=self.instance_name,
                    shard_name=shard_name,
                )
            )
        return shards
