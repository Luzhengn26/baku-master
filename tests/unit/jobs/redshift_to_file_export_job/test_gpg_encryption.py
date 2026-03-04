# Python Standard Library
import uuid
from unittest.mock import patch

# Third Party Dependencies
from freezegun import freeze_time

# Baku Dependencies
from baku.jobs import RedshiftToFileExportJob


@freeze_time("2020-10-01 02:00:00")
def test_gpg_encryption(
    root_path,
    metadata_handler,
    secrets_handler,
    db_handler,
    sftp_handler,
    catalog_handler,
    env_config,
    logger,
    job_params,
    gpg_handler,
    storage_handler,
    mocker,
):
    job_params["archive"] = {
        "type": "service",
        "service_name": "baku_s3",
    }
    job_params["params"].update(
        {
            "gpg_encrypt": {
                "key_source": "text",
                "text": "-----BEGIN PGP PUBLIC KEY BLOCK-----\nVersion: GnuPG v1.2.2 (MingW32)\nmQGiBD8dU28RBACmwvutWyscOQw7KJhz+xWx2m0DJsdRzfMiXR+DvzOCG3JPC2uL\ncDX4Jigaatd8QE+Tj4kpK3+Nd4HTICQ6V8fcVHSoEFFCgppBRpT0IN805cSoqyU5\n1cDxG0/Jub0fqxD+y3VHFsPez4ols4p7OwGCbxKOxYQwuLGhhGE4gi9/LwCgiXlr\nzKkYO19KZ0z1XGDx23AArS0D/j4Qog0CbrmDzvkf54yQIHzT/W9e7MnwAURbl0oU\n0WRntVgE8oQxsSVtUxvLv1u3w1DDPFM2lroemKu8U4JBGy+arGsPbBBtWIBmXZqG\nNB3AvugIoctLVNrMfJ7DzYLkMv9leHoPivAEaGh5pwRT3vO5hhRMqQd79g2OfTmz\nZoOWA/9LcJ3ercBUxC57VQ2V0mfhJe5o4ca4hw+wbjzMZ7QlXZW16RE1xNSRag4H\n27ThnDSDMuUHg1CvS70vF3cObdPEVrX7yB+O+LYJGw8YFE5JvkGcovQr4uyT/kUm\nYJl/aBZcPsgqVnuVEorDCw3fsbvDjhzn3uXCHNa7E7XBl9Hx1LQ2RXhhY3RUYXJn\nZXQsIExMQy4gKFdlIG1haWwgaXQuKSA8aW5mb0BleGFjdHRhcmdldC5jb20+iFsE\nExECABsFAj8dU28GCwkIBwMCAxUCAwMWAgECHgECF4AACgkQZMTVNiqIzxnG1ACf\nYdu/SHlLPNUx5+hJTVAclTNrZngAn1v8aRZHmZERSD5UxhnqbypWcIXVuQINBD8d\nU3oQCADicjwWdY0LcElXWFka7tMCLfeseZu8rFtayUQa29NA2/6VQ07J4g/6ZD3c\njLVISsfcIjfGcl19eEjtsN6MA6dsKwf2WL4pmG6XwfNSkOtIC7X7UrdiFe41I/wY\nTHCRt7NnJKufUUxct3BCKJZixpMKHpdGcS/GeWWcsjvzeS4aJqfz8lgZhE3V+t+/\ntFYeviIg2otpwW/VLMQyrwOLVWXhzBhP+TVFg/EbTJ1SzG9LlqQXgH1Sfl3uoDoC\n66LMOM8/nAxKqvIt9qt88E5g1VZb2rh7BoeGcWe4gsEPvnoyyHLzapIF5U71yxaa\nb8yWZC0/Gs4pzHUPMbIN6YQNHgQXAAMFB/9rPcbC1KgL3x51ZWo/ZgJzaORFwroE\nYUeIBnytW8ez82j06IZpw00Oo7JGnkpjul2XJc6TmYug/OdkC+czHJHtMXhsIVKG\n0m+x+gB6DZphyDV0QuXkiqF3oRQRE0Cir87o7HidwXn1c3YL0DV9vMM3OMGaLjNL\n9iWcOoKEb4+CNckpCpYbzwOxppBTYYy/B5/9Y1KYibLpKW0Hlbxuz6Zr90n2dJ0w\nKmsWwH7uRU+cJ3C1F2tfU59movIs5K8/Af7SQAXC9OJeQL0DRGE+BzqYwFDc6I6O\ngRhBW0uLkWl2Hfqx6LA8mYQVgVtPWR8g68W1CRUOh4vlB1gvFEVraHC1iEYEGBEC\nAAYFAj8dU3oACgkQZMTVNiqIzxnkqQCdGnJFBMlS8kYrlAvtq0yBUxq1eu4An2AD\nAuhTYh0sq2x0Sw4Pizj7/lpG\n=32Pb\n-----END PGP PUBLIC KEY BLOCK-----\n",  # noqa:B950
            }
        }
    )
    job_params["upload_path"] = ("data/dwh_exports/dwh_data_%Y_%m_%d.csv",)
    job_params["format"] = {"type": "CSV", "delimiter": ",", "quotechar": '"'}

    job = RedshiftToFileExportJob(
        name="sftp_export_test",
        pipeline_id=str(uuid.uuid4()),
        pipeline_name="sftp_export_pipeline_test",
        pipeline_lock_key="sftp_export_pipeline_test",
        params=job_params,
        env_config=env_config,
        secrets_handler=secrets_handler,
        metadata_handler=metadata_handler,
        logger=logger,
        pipeline_base_directory=root_path,
        id=None,
    )

    job._get_source_handler = lambda *args: db_handler
    job._get_destination_handler = lambda *args: sftp_handler
    job._get_archive_storage = lambda *args: storage_handler
    job._get_gpg_handler = lambda *args: gpg_handler
    job._get_catalog_handler = lambda *args: catalog_handler
    job._write_csv = mocker.Mock()

    # Get mocked reference for the file input.
    # @see `storage_handler` in conftest.py
    file_input = storage_handler.open()

    # Mock GPG key import
    gpg_handler.import_key.return_value = "fake-fingerprint"

    # Mock query results just to test the call with correct parameters.
    results_chunk = iter([[{"column": "fake-results-value"}]])
    db_handler.execute.return_value = results_chunk

    with patch(
        "baku.jobs.redshift_to_file_export_job.peek_iter",
        return_value=([{"column": "fake-results-value"}], results_chunk),
    ) as patched_peek_iter:
        job.run()

        patched_peek_iter.assert_called_with(results_chunk)

        job._write_csv.assert_called_with(file_input, results_chunk, delimiter=",", quotechar='"')
        gpg_handler.encrypt_file.assert_called_with(file_input, "fake-fingerprint")
