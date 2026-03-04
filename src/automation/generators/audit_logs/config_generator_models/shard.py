# Python Standard Library
from dataclasses import dataclass


@dataclass(frozen=True)
class Shard:
    """
    Represents a database shard with its instance and identification info.

    This is an immutable data class representing a single shard within a
    sharded database configuration.

    Attributes:
        shard_id: The numeric identifier for the shard (e.g., 0 for sunstone00, 8 for sunstone08)
        instance_name: The RDS instance name hosting this shard (e.g., "sunstone0007")
        shard_name: The full shard name (e.g., "sunstone00", "sunstone08")

    Example:
        shard = Shard(shard_id=8, instance_name="sunstone0815", shard_name="sunstone08")
        print(f"Shard {shard.shard_id} on {shard.instance_name}")
    """

    shard_id: int
    instance_name: str
    shard_name: str
