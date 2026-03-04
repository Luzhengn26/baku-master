# Python Standard Library
# Third Party Dependencies
import pytest

# Baku Dependencies
from automation.generators.audit_logs.config_generator_models import Shard, ShardedDatabase


@pytest.mark.parametrize(
    "microservice, instance_key, expected_shard_range",
    [
        ("sunstone", "sunstone0007_provisioned_rds_instance", "0007"),
        ("sunstone", "sunstone0815_provisioned_rds_instance", "0815"),
        ("sunstone", "sunstone1623_provisioned_rds_instance", "1623"),
        ("testdb", "testdb0003_provisioned_rds_instance", "0003"),
        ("testdb", "testdb0000_provisioned_rds_instance", "0000"),
        ("myservice", "myservice0911_provisioned_rds_instance", "0911"),
    ],
)
def test_shard_range(microservice, instance_key, expected_shard_range):
    """
    Test that shard_range correctly extracts the 4-digit range from instance key.
    """
    db = ShardedDatabase(microservice=microservice, instance_key=instance_key)

    assert db._shard_range == expected_shard_range


@pytest.mark.parametrize(
    "microservice, instance_key, expected_instance_name",
    [
        ("sunstone", "sunstone0007_provisioned_rds_instance", "sunstone0007"),
        ("sunstone", "sunstone0815_provisioned_rds_instance", "sunstone0815"),
        ("testdb", "testdb0003_provisioned_rds_instance", "testdb0003"),
    ],
)
def test_instance_name(microservice, instance_key, expected_instance_name):
    """
    Test that instance_name is correctly extracted from instance key.
    """
    db = ShardedDatabase(microservice=microservice, instance_key=instance_key)

    assert db.instance_name == expected_instance_name


@pytest.mark.parametrize(
    "microservice, instance_key, expected_shard_ids",
    [
        ("sunstone", "sunstone0007_provisioned_rds_instance", [0, 1, 2, 3, 4, 5, 6, 7]),
        ("sunstone", "sunstone0815_provisioned_rds_instance", [8, 9, 10, 11, 12, 13, 14, 15]),
        ("sunstone", "sunstone1623_provisioned_rds_instance", [16, 17, 18, 19, 20, 21, 22, 23]),
        ("testdb", "testdb0003_provisioned_rds_instance", [0, 1, 2, 3]),
        ("testdb", "testdb0000_provisioned_rds_instance", [0]),
        ("myservice", "myservice0911_provisioned_rds_instance", [9, 10, 11]),
        ("myservice", "myservice1515_provisioned_rds_instance", [15]),
    ],
)
def test_shard_ids(microservice, instance_key, expected_shard_ids):
    """
    Test that shard_ids correctly parses the 4-digit range into individual shard IDs.
    """
    db = ShardedDatabase(microservice=microservice, instance_key=instance_key)

    assert db._shard_ids == expected_shard_ids


@pytest.mark.parametrize(
    "microservice, instance_key, expected_shards",
    [
        (
            "sunstone",
            "sunstone0007_provisioned_rds_instance",
            [
                Shard(shard_id=0, instance_name="sunstone0007", shard_name="sunstone00"),
                Shard(shard_id=1, instance_name="sunstone0007", shard_name="sunstone01"),
                Shard(shard_id=2, instance_name="sunstone0007", shard_name="sunstone02"),
                Shard(shard_id=3, instance_name="sunstone0007", shard_name="sunstone03"),
                Shard(shard_id=4, instance_name="sunstone0007", shard_name="sunstone04"),
                Shard(shard_id=5, instance_name="sunstone0007", shard_name="sunstone05"),
                Shard(shard_id=6, instance_name="sunstone0007", shard_name="sunstone06"),
                Shard(shard_id=7, instance_name="sunstone0007", shard_name="sunstone07"),
            ],
        ),
        (
            "testdb",
            "testdb0000_provisioned_rds_instance",
            [
                Shard(shard_id=0, instance_name="testdb0000", shard_name="testdb00"),
            ],
        ),
        (
            "myservice",
            "myservice0911_provisioned_rds_instance",
            [
                Shard(shard_id=9, instance_name="myservice0911", shard_name="myservice09"),
                Shard(shard_id=10, instance_name="myservice0911", shard_name="myservice10"),
                Shard(shard_id=11, instance_name="myservice0911", shard_name="myservice11"),
            ],
        ),
    ],
)
def test_shards(microservice, instance_key, expected_shards):
    """
    Test that shards correctly generates Shard objects for all shard IDs.
    """
    db = ShardedDatabase(microservice=microservice, instance_key=instance_key)

    assert db.shards == expected_shards


def test_shard_id_consistency():
    """
    Test that shard_id always matches the shard number from the shard name.
    This ensures sunstone08 always has shard_id=8, regardless of ordering.
    """
    db = ShardedDatabase(
        microservice="sunstone",
        instance_key="sunstone0815_provisioned_rds_instance",
    )

    for shard in db.shards:
        # Extract shard number from name (e.g., "sunstone08" -> 8)
        shard_number = int(shard.shard_name.replace("sunstone", ""))
        assert shard.shard_id == shard_number


def test_gap_in_shard_ranges():
    """
    Test that gaps in shard ranges are preserved correctly.
    For example, if shards 0-7 and 16-23 exist, shard_ids should be
    [0,1,2,3,4,5,6,7,16,17,18,19,20,21,22,23] NOT [0,1,2,3,4,5,6,7,8,9,10,11,12,13,14,15]
    """
    db1 = ShardedDatabase(microservice="testdb", instance_key="testdb0007_provisioned_rds_instance")
    db2 = ShardedDatabase(microservice="testdb", instance_key="testdb1623_provisioned_rds_instance")

    # Get all shard IDs across both instances
    all_shard_ids = db1._shard_ids + db2._shard_ids

    # Should be [0-7] and [16-23], with a gap from 8-15
    expected_shard_ids = list(range(0, 8)) + list(range(16, 24))
    assert all_shard_ids == expected_shard_ids

    # Verify the gap exists
    for gap_id in range(8, 16):
        assert gap_id not in all_shard_ids


def test_cached_property_efficiency():
    """
    Test that cached properties are only computed once.
    """
    db = ShardedDatabase(microservice="sunstone", instance_key="sunstone0007_provisioned_rds_instance")

    # First access computes the value
    shards1 = db.shards
    # Second access should return cached value (same object)
    shards2 = db.shards

    assert shards1 is shards2  # Same object in memory
