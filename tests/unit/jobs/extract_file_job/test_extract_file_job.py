# Python Standard Library
import datetime
from unittest import mock

# Third Party Dependencies
import pytest

# Baku Dependencies
from baku import state
from baku.handlers.storage import StorageFileObject


@pytest.mark.parametrize(
    "test_set",
    [
        # (1) S3 source files
        {
            "source_driver": "AWSS3",
            "source": {"type": "service", "service_name": "test_s3"},
            "file_template": (
                ".*TXE_N26_((\\d{4})(0[1-9]|1[012])(0[1-9]|[12][0-9]|3[01]))_(\\d{3})(_FIX_(\\d{2}))?_TX.tsv$"
            ),
            "templated_files_to_extract": [],
            "files_from_catalog": [
                StorageFileObject(
                    "s3://n26-live-fra-borium-reports/TXE_N26_20210603_003_TX.tsv", "hash_value", 1663951095
                ),
                StorageFileObject(
                    "s3://n26-live-fra-borium-reports/TXE_N26_20210604_001_TX.tsv", "hash_value_old", 1663951096
                ),
            ],
            "to_be_fetched": [
                StorageFileObject(
                    "s3://n26-live-fra-borium-reports/TXE_N26_20210604_001_TX.tsv", "hash_value", 1663951097
                )
            ],
            "target_file": "s3://Storage_test/extract_file_job_test/pipeline_12345/extract_file_job_test/job_12345/"
            "892ae84091dd50c4d0fd048ce3bd7371a167e6d5/TXE_N26_20210604_001_TX.tsv",
            "file_object": {
                "ETag": '"hash_value"',
                "LastModified": datetime.datetime(2022, 9, 23, 16, 38, 16, tzinfo=datetime.UTC),
            },
            "catalog_context": {
                "check_pipeline_lock": False,
                "destination_metadata": {
                    "batch_id": "838c27d5-ae8d-4165-8736-3fd9a218471f",
                    "bucket": "Storage_test",
                    "catalog_type": "S3",
                    "data_level": "level_3",
                    "file_path": "s3://Storage_test/extract_file_job_test/pipeline_12345/extract_file_job_test/"
                    "job_12345/892ae84091dd50c4d0fd048ce3bd7371a167e6d5/TXE_N26_20210604_001_TX.tsv",
                    "metadata": {"num_records": 1},
                    "source_type": "S3",
                },
                "label": None,
                "source_ids": None,
                "autocommit": False,
                "source_metadata": {
                    "batch_id": "838c27d5-ae8d-4165-8736-3fd9a218471f",
                    "bucket": "Storage_test",
                    "catalog_type": "File",
                    "file_hash": "hash_value",
                    "file_uri": "s3://n26-live-fra-borium-reports/TXE_N26_20210604_001_TX.tsv",
                    "file_mtime": 1663951097,
                    "label": None,
                    "metadata": {"num_records": 1},
                    "source_type": "S3",
                },
            },
        },
        # (2) SFTP source files
        {
            "source_driver": "SFTP",
            "source": {"type": "service", "service_name": "test_sftp"},
            "file_template": ".*/Export/lifecycle_ab_testing_campaigns/.*.csv$",
            "templated_files_to_extract": [],
            "files_from_catalog": [
                StorageFileObject(
                    "sftp://ftp.mktg.com:22/Export/lifecycle_ab_testing/20211112_20211029_crm_push_nws_wsd-2_all_n.csv",
                    "sftp_hash",
                    1663951095,
                ),
                StorageFileObject(
                    "sftp://ftp.mktg.com:22/Export/lifecycle_ab_testing/20211112_20211108_crm_infc_nws_nne_mau.csv",
                    "sftp_hash_old",
                    1663951096,
                ),
            ],
            "to_be_fetched": [
                StorageFileObject(
                    "sftp://ftp.mktg.com:22/Export/lifecycle_ab_testing/20211112_20211108_crm_infc_nws_nne_mau.csv",
                    "sftp_hash",
                    1663951097,
                )
            ],
            "target_file": "s3://Storage_test/extract_file_job_test/pipeline_12345/extract_file_job_test/job_12345/"
            "31ac3505bccfd702376d3ec72c881638f5c8c6e5/20211112_20211108_crm_infc_nws_nne_mau.csv",
            "file_object": "sftp://ftp.mktg.com:22/Export/lifecycle_ab_testing/"
            "20211112_20211108_crm_infc_nws_nneighbor_mau.csv",
            "catalog_context": {
                "check_pipeline_lock": False,
                "destination_metadata": {
                    "batch_id": "838c27d5-ae8d-4165-8736-3fd9a218471f",
                    "bucket": "Storage_test",
                    "catalog_type": "S3",
                    "data_level": "level_3",
                    "file_path": "s3://Storage_test/extract_file_job_test/pipeline_12345/extract_file_job_test/"
                    "job_12345/31ac3505bccfd702376d3ec72c881638f5c8c6e5/20211112_20211108_crm_infc_nws_nne_mau.csv",
                    "metadata": {"num_records": 1},
                    "source_type": "SFTP",
                },
                "label": None,
                "source_ids": None,
                "autocommit": False,
                "source_metadata": {
                    "batch_id": "838c27d5-ae8d-4165-8736-3fd9a218471f",
                    "bucket": "",
                    "catalog_type": "File",
                    "file_hash": "sftp_hash",
                    "file_mtime": 1663951097,
                    "file_uri": "sftp://ftp.mktg.com:22/Export/lifecycle_ab_testing/"
                    "20211112_20211108_crm_infc_nws_nne_mau.csv",
                    "label": None,
                    "metadata": {"num_records": 1},
                    "source_type": "SFTP",
                },
            },
        },
        # (3) HTTP source files
        {
            "source_driver": "HTTPS",
            "source": {"type": "HTTPS"},
            "file_template": "https://www.localhost.com/content/bic_lei_gleif_v1_monthly_full_{}.csv",
            "templated_files_to_extract": [
                StorageFileObject(
                    "https://www.localhost.com/content/bic_lei_gleif_v1_monthly_full_20201111.csv", "", -1
                ),
            ],
            "files_from_catalog": [],
            "to_be_fetched": [
                StorageFileObject(
                    "https://www.localhost.com/content/bic_lei_gleif_v1_monthly_full_20201211.csv", "", -1
                ),
            ],
            "target_file": "s3://Storage_test/extract_file_job_test/pipeline_12345/extract_file_job_test/job_12345/"
            "ad9d9fe495c7ce228846a6eb02653769c08c4d4d/bic_lei_gleif_v1_monthly_full_20201211.csv",
            "file_object": None,
            "catalog_context": {
                "check_pipeline_lock": False,
                "destination_metadata": {
                    "batch_id": "838c27d5-ae8d-4165-8736-3fd9a218471f",
                    "bucket": "Storage_test",
                    "catalog_type": "S3",
                    "data_level": "level_3",
                    "file_path": "s3://Storage_test/extract_file_job_test/pipeline_12345/extract_file_job_test/"
                    "job_12345/ad9d9fe495c7ce228846a6eb02653769c08c4d4d/bic_lei_gleif_v1_monthly_full_20201211.csv",
                    "metadata": {"num_records": 1},
                    "source_type": "HTTPS",
                },
                "label": None,
                "source_ids": None,
                "autocommit": False,
                "source_metadata": {
                    "batch_id": "838c27d5-ae8d-4165-8736-3fd9a218471f",
                    "bucket": "",
                    "catalog_type": "File",
                    "file_hash": "",  # default fallback for file_hash value for HTTPS source
                    "file_mtime": -1,  # default fallback for mtime value for HTTPS source
                    "file_uri": "https://www.localhost.com/content/bic_lei_gleif_v1_monthly_full_20201211.csv",
                    "label": None,
                    "metadata": {"num_records": 1},
                    "source_type": "HTTPS",
                },
            },
        },
    ],
)
def test_extract_file_job(
    mocker, test_set, extract_file_job, job_params, aws_storage_handler, sftp_storage_handler, catalog_handler
):
    job_params["source"] = test_set["source"]
    job_params["params"]["source_url"]["file_template"] = test_set["file_template"]
    extract_file_job.params = job_params

    # Mock handlers to avoid external calls
    if test_set["source_driver"] == "AWSS3":
        extract_file_job._get_source_handler = lambda *args: aws_storage_handler
    elif test_set["source_driver"] == "SFTP":
        extract_file_job._get_source_handler = lambda *args: sftp_storage_handler
    extract_file_job._get_destination_handler = lambda *args: aws_storage_handler
    extract_file_job._get_catalog_handler = lambda *args: catalog_handler

    # Patch external dependencies
    mocker.patch(
        "baku.jobs.extract_file_job.get_templated_files_to_extract",
        return_value=test_set["templated_files_to_extract"],
    )
    mocker.patch.object(
        catalog_handler,
        "get_all_extracted_files",
        return_value=test_set["files_from_catalog"],
    )
    mocker.patch("baku.jobs.extract_file_job.smart_open", mock.mock_open())
    mocker.patch("baku.jobs.extract_file_job.ExtractFileJob.is_binary_file", new=lambda *args: False)
    calc_time = 1000
    mocker.patch.object(
        extract_file_job,
        "_get_new_files_to_be_fetched",
        return_value=(test_set["to_be_fetched"], calc_time),
    )

    batch_id = "838c27d5-ae8d-4165-8736-3fd9a218471f"
    mocker.patch("uuid.uuid4", return_value=batch_id)

    mocker.patch.object(
        catalog_handler,
        "write_catalog_entry",
        return_value=(True, [1], 1),
    )

    result = extract_file_job.run()
    # Check job status
    assert result["state"] == state.SUCCESS

    # Check if target file was written with the correct name
    aws_storage_handler.open.assert_called_with(test_set["target_file"], "w", encoding="utf8")

    # Check catalog mapping was written
    catalog_handler.write_catalog_entry.assert_called_with(**test_set["catalog_context"])
