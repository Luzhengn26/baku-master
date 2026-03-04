# Third Party Dependencies
import pytest


@pytest.mark.parametrize(
    "test_set",
    [
        {
            "url": "https://standard_url",
            "expected_result": "s3://n26-local/prefix/extract_file_job_test/pipeline_12345/extract_file_job_test/"
            + "job_12345/f939f03112fe1e980f484e1313a516e9b653f137/standard_url",
        },
        {
            "url": "https://unsafe?path?made?safe.csv",
            "expected_result": "s3://n26-local/prefix/extract_file_job_test/pipeline_12345/extract_file_job_test/"
            + "job_12345/f939f03112fe1e980f484e1313a516e9b653f137/unsafe_path_made_safe.csv",
        },
        {
            "url": "https://??a@@.csv",
            "expected_result": "s3://n26-local/prefix/extract_file_job_test/pipeline_12345/extract_file_job_test/"
            + "job_12345/f939f03112fe1e980f484e1313a516e9b653f137/__a__.csv",
        },
    ],
)
def test_gen_destination_path(mocker, extract_file_job, test_set):
    extract_file_job.destination_driver = "AWSS3"
    extract_file_job.destination = "S3"
    extract_file_job.destination_handler.bucket_name = "n26-local"
    extract_file_job.destination_handler.default_prefix = "prefix"

    result = extract_file_job._gen_destination_path(url=test_set["url"])

    assert result == test_set["expected_result"]
