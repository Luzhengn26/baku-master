# Python Standard Library
import csv
import io
import json
from unittest.mock import MagicMock, patch


def test_extract_ziphq_job_parse_input_sets_attributes(extract_ziphq_job, job_params):
    extract_ziphq_job._parse_input()
    assert extract_ziphq_job.destination == "baku_s3"
    assert extract_ziphq_job.source == "ziphq"
    assert extract_ziphq_job.input_params == job_params["params"]["input"]
    assert extract_ziphq_job.endpoint == "approvals"
    assert extract_ziphq_job.output_config == job_params["params"]["output"]
    assert extract_ziphq_job.delimiter == ","
    assert extract_ziphq_job.quotechar == '"'
    assert extract_ziphq_job.header is True
    assert extract_ziphq_job.encoding == "utf8"
    assert extract_ziphq_job.compression == "gzip"
    assert extract_ziphq_job.data_level == "level_3"
    assert hasattr(extract_ziphq_job, "batch_id")


def test_extract_ziphq_job_get_s3_path_gzip(extract_ziphq_job):
    extract_ziphq_job.pipeline_name = "pipeline"
    extract_ziphq_job.name = "job"
    extract_ziphq_job.data_level = "level_3"
    batch_id = "batch123"
    bucket = "bucket"
    with patch("baku.jobs.extract_ziphq_job.date") as mock_date:
        mock_date.today.return_value.strftime.return_value = "20240101"
        path = extract_ziphq_job._get_s3_path(bucket, batch_id, "gzip")
        assert path.endswith(".csv.gz")
        assert "s3://bucket/baku/api/pipeline/job/level_3/20240101/ziphq_20240101_batch123.csv.gz" in path


def test_extract_ziphq_job_get_s3_path_no_compression(extract_ziphq_job):
    extract_ziphq_job.pipeline_name = "pipeline"
    extract_ziphq_job.name = "job"
    extract_ziphq_job.data_level = "level_3"
    batch_id = "batch123"
    bucket = "bucket"
    with patch("baku.jobs.extract_ziphq_job.date") as mock_date:
        mock_date.today.return_value.strftime.return_value = "20240101"
        path = extract_ziphq_job._get_s3_path(bucket, batch_id, "none")
        assert path.endswith(".csv")
        assert not path.endswith(".csv.gz")


def test_extract_ziphq_job_write_to_s3_writes_csv(extract_ziphq_job):
    # Prepare a fake storage handler with an in-memory file
    fake_file = io.StringIO()
    storage_handler = MagicMock()
    storage_handler.open.return_value.__enter__.return_value = fake_file

    # Generator yields two chunks, each with two records
    records = [
        [{"a": 1}, {"a": 2}],
        [{"a": 3}, {"a": 4}],
    ]

    # Patch logger to avoid debug output
    extract_ziphq_job.logger = MagicMock()

    num_records = extract_ziphq_job._write_to_s3(
        storage_handler=storage_handler,
        records=records,
        output_file_name="fake.csv",
        header=True,
        csv_delimiter=",",
        quotechar='"',
        encoding="utf8",
    )
    fake_file.seek(0)
    reader = csv.DictReader(fake_file)
    rows = list(reader)
    assert num_records == 4
    assert json.loads(rows[0]["row_data"]) == {"a": 1}
