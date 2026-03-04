# Python Standard Library
import tempfile
from pathlib import Path
from unittest.mock import patch

# Third Party Dependencies
import pytest

# Baku Dependencies
from api.logger import get_logger
from automation.generators.audit_logs.config_generator_models import Microservice

automation_logger = get_logger("test")


@pytest.mark.parametrize(
    "database, mocked_instance_keys, expected_shard_ids_and_names",
    [
        (
            "sunstone",
            # Out of order - 0815 comes before 0007
            ["sunstone0815_provisioned_rds_instance", "sunstone0007_provisioned_rds_instance"],
            [
                (0, "sunstone00"),
                (1, "sunstone01"),
                (2, "sunstone02"),
                (3, "sunstone03"),
                (4, "sunstone04"),
                (5, "sunstone05"),
                (6, "sunstone06"),
                (7, "sunstone07"),
                (8, "sunstone08"),
                (9, "sunstone09"),
                (10, "sunstone10"),
                (11, "sunstone11"),
                (12, "sunstone12"),
                (13, "sunstone13"),
                (14, "sunstone14"),
                (15, "sunstone15"),
            ],
        ),
        (
            "sunstone",
            # Out of order - reverse order
            [
                "sunstone1623_provisioned_rds_instance",
                "sunstone0815_provisioned_rds_instance",
                "sunstone0007_provisioned_rds_instance",
            ],
            [
                (0, "sunstone00"),
                (1, "sunstone01"),
                (2, "sunstone02"),
                (3, "sunstone03"),
                (4, "sunstone04"),
                (5, "sunstone05"),
                (6, "sunstone06"),
                (7, "sunstone07"),
                (8, "sunstone08"),
                (9, "sunstone09"),
                (10, "sunstone10"),
                (11, "sunstone11"),
                (12, "sunstone12"),
                (13, "sunstone13"),
                (14, "sunstone14"),
                (15, "sunstone15"),
                (16, "sunstone16"),
                (17, "sunstone17"),
                (18, "sunstone18"),
                (19, "sunstone19"),
                (20, "sunstone20"),
                (21, "sunstone21"),
                (22, "sunstone22"),
                (23, "sunstone23"),
            ],
        ),
        (
            "testdb",
            # Gap in shard ranges - 0007 and 1623 but no 0815
            ["testdb1623_provisioned_rds_instance", "testdb0007_provisioned_rds_instance"],
            [
                (0, "testdb00"),
                (1, "testdb01"),
                (2, "testdb02"),
                (3, "testdb03"),
                (4, "testdb04"),
                (5, "testdb05"),
                (6, "testdb06"),
                (7, "testdb07"),
                (16, "testdb16"),
                (17, "testdb17"),
                (18, "testdb18"),
                (19, "testdb19"),
                (20, "testdb20"),
                (21, "testdb21"),
                (22, "testdb22"),
                (23, "testdb23"),
            ],
        ),
        (
            "myservice",
            # Non-contiguous shard ranges
            ["myservice0911_provisioned_rds_instance", "myservice0003_provisioned_rds_instance"],
            [
                (0, "myservice00"),
                (1, "myservice01"),
                (2, "myservice02"),
                (3, "myservice03"),
                (9, "myservice09"),
                (10, "myservice10"),
                (11, "myservice11"),
            ],
        ),
        (
            "testdb",
            # Single shard in the middle range
            ["testdb1515_provisioned_rds_instance"],
            [
                (15, "testdb15"),
            ],
        ),
    ],
)
def test_shard_id_matches_shard_number_regardless_of_order(
    database, mocked_instance_keys, expected_shard_ids_and_names
):
    """
    Test that shard_id always matches the shard number from the shard name,
    regardless of the order of instances in the Terraform config or gaps in ranges.

    This ensures that:
    - sunstone00 always has shard_id: 0
    - sunstone08 always has shard_id: 8
    - Even if instances are processed out of order (0815 before 0007)
    - Even if there are gaps in the shard ranges (0007, 1623 but no 0815)
    """
    with tempfile.TemporaryDirectory() as repo_dir:
        microservice = Microservice(
            name=database,
            terraform_root_path=Path(repo_dir),
            logger=automation_logger,
        )

        with patch.object(
            type(microservice),
            "instance_keys",
            new_callable=lambda: property(lambda self: sorted(mocked_instance_keys)),
        ):
            result_shards = microservice.shards

            # Verify we got the expected number of shards
            assert len(result_shards) == len(expected_shard_ids_and_names)

            # Verify each shard has the correct shard_id matching its shard number
            for shard, (expected_shard_id, expected_shard_name) in zip(result_shards, expected_shard_ids_and_names):
                assert shard.shard_id == expected_shard_id, (
                    f"Expected shard_id {expected_shard_id} for {expected_shard_name}, " f"got {shard.shard_id}"
                )
                assert shard.shard_name == expected_shard_name

                # Extract the shard number from the shard_name and verify it matches shard_id
                # E.g., "sunstone08" -> 8, "testdb15" -> 15
                shard_number_str = shard.shard_name.replace(database, "")
                shard_number = int(shard_number_str)
                assert shard.shard_id == shard_number, (
                    f"shard_id ({shard.shard_id}) must match the shard number "
                    f"({shard_number}) from shard_name ({shard.shard_name})"
                )


def test_shard_id_is_not_sequential_counter_with_gaps():
    """
    Test that shard_id is NOT a sequential counter, but derived from the shard number.
    If we have shards 00-07 and 16-23 (skipping 08-15), the shard_ids should be:
    0, 1, 2, 3, 4, 5, 6, 7, 16, 17, 18, 19, 20, 21, 22, 23
    NOT: 0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15
    """
    database = "testdb"
    mocked_instance_keys = [
        "testdb0007_provisioned_rds_instance",
        "testdb1623_provisioned_rds_instance",
    ]

    with tempfile.TemporaryDirectory() as repo_dir:
        microservice = Microservice(
            name=database,
            terraform_root_path=Path(repo_dir),
            logger=automation_logger,
        )

        with patch.object(
            type(microservice),
            "instance_keys",
            new_callable=lambda: property(lambda self: sorted(mocked_instance_keys)),
        ):
            result_shards = microservice.shards

            # Extract just the shard_ids
            shard_ids = [shard.shard_id for shard in result_shards]

            # The shard_ids should be [0, 1, 2, 3, 4, 5, 6, 7, 16, 17, 18, 19, 20, 21, 22, 23]
            # NOT [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15]
            expected_shard_ids = [0, 1, 2, 3, 4, 5, 6, 7, 16, 17, 18, 19, 20, 21, 22, 23]
            assert shard_ids == expected_shard_ids, (
                f"shard_ids should match shard numbers with gaps preserved, "
                f"expected {expected_shard_ids}, got {shard_ids}"
            )

            # Verify there's a gap (no shard_id 8-15)
            for gap_id in range(8, 16):
                assert gap_id not in shard_ids, f"shard_id {gap_id} should not exist (gap in ranges)"


def test_shard_id_consistency_across_multiple_calls():
    """
    Test that calling shards() multiple times returns the same shard_ids
    for the same shard names, ensuring consistency.
    """
    database = "sunstone"
    mocked_instance_keys = [
        "sunstone0007_provisioned_rds_instance",
        "sunstone0815_provisioned_rds_instance",
    ]

    with tempfile.TemporaryDirectory() as repo_dir:
        microservice = Microservice(
            name=database,
            terraform_root_path=Path(repo_dir),
            logger=automation_logger,
        )

        with patch.object(
            type(microservice),
            "instance_keys",
            new_callable=lambda: property(lambda self: sorted(mocked_instance_keys)),
        ):
            # Call shards multiple times (it's a cached property)
            result1 = microservice.shards
            result2 = microservice.shards
            result3 = microservice.shards

            # All results should be identical
            assert result1 == result2 == result3

            # Verify specific shard_ids are consistent
            for shard in result1:
                if shard.shard_name == "sunstone00":
                    assert shard.shard_id == 0
                elif shard.shard_name == "sunstone08":
                    assert shard.shard_id == 8
                elif shard.shard_name == "sunstone15":
                    assert shard.shard_id == 15


def test_shard_id_derived_from_shard_name_not_position():
    """
    Test that shard_id is derived from the shard name itself, not from its position
    in the results list.
    """
    database = "myservice"
    # Intentionally out of order
    mocked_instance_keys = [
        "myservice1215_provisioned_rds_instance",
        "myservice0003_provisioned_rds_instance",
    ]

    with tempfile.TemporaryDirectory() as repo_dir:
        microservice = Microservice(
            name=database,
            terraform_root_path=Path(repo_dir),
            logger=automation_logger,
        )

        with patch.object(
            type(microservice),
            "instance_keys",
            new_callable=lambda: property(lambda self: sorted(mocked_instance_keys)),
        ):
            result_shards = microservice.shards

            # The first shard in the list should be myservice00 with shard_id 0
            # NOT shard_id based on its position (which would be 0 by coincidence)
            assert result_shards[0].shard_name == "myservice00"
            assert result_shards[0].shard_id == 0

            # The 5th shard in the list should be myservice12 with shard_id 12
            # NOT shard_id 4 (which would be position-based)
            fifth_shard = result_shards[4]
            assert fifth_shard.shard_name == "myservice12"
            assert fifth_shard.shard_id == 12  # NOT 4

            # Verify all shards have shard_id matching their shard number
            for idx, shard in enumerate(result_shards):
                shard_number = int(shard.shard_name.replace(database, ""))
                assert (
                    shard.shard_id == shard_number
                ), f"Position {idx}: shard_id should be {shard_number} (from name), not {idx} (from position)"
