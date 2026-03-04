# Python Standard Library
from unittest.mock import patch

# Third Party Dependencies
import pytest
import requests
from freezegun import freeze_time

# Baku Dependencies
from baku.handlers.storage import StorageFileObject
from baku.utils.url import get_templated_files_to_extract, url_exists


@freeze_time("2023-05-31")
@pytest.mark.parametrize(
    "url_template,template_format,max_lookback,match_type,match_mode,url_type,files_list,url_exists,results",
    [
        (
            "https://www.baku.org/files/daily_file_{}.csv",
            "%Y%m%d",
            2,
            "datetime",
            "all",
            "HTTPS",
            [StorageFileObject("s3://n26-etl-local/test-file.csv", "39a45e8d-72e4-4019-9c91-8043ef2028ed")],
            True,
            [
                StorageFileObject(
                    file_path="https://www.baku.org/files/daily_file_20230531.csv", file_hash="", file_mtime=0
                ),
                StorageFileObject(
                    file_path="https://www.baku.org/files/daily_file_20230530.csv", file_hash="", file_mtime=0
                ),
                StorageFileObject(
                    file_path="https://www.baku.org/files/daily_file_20230529.csv", file_hash="", file_mtime=0
                ),
            ],
        ),
        (
            "https://www.baku.org/files/daily_file_{}.csv",
            "%Y%m%d",
            2,
            "datetime",
            "all",
            "HTTPS",
            [StorageFileObject("s3://n26-etl-local/test-file.csv", "39a45e8d-72e4-4019-9c91-8043ef2028ed")],
            False,
            [],
        ),
    ],
)
def test_get_templated_files_to_extract(
    url_template, template_format, max_lookback, match_type, match_mode, url_type, files_list, url_exists, results
):
    fake_response = requests.Response()
    fake_response.status_code = 200 if url_exists else 404

    with patch("requests.head", return_value=fake_response):
        file_urls_and_hashes = get_templated_files_to_extract(
            url_template=url_template,
            template_format=template_format,
            max_lookback=max_lookback,
            match_type=match_type,
            match_mode=match_mode,
            url_type=url_type,
            files_list=files_list,
        )

    assert file_urls_and_hashes == results


@pytest.mark.parametrize(
    "url,url_type,files_list,response,expected_result",
    [
        ("https://www.baku.org/files/daily_file_01.csv", "HTTPS", None, 200, True),
        ("https://www.baku.org/files/daily_file_01.csv", "HTTPS", None, 400, False),
        ("https://www.baku.org/files/daily_file_01.csv", "HTTPS", None, 404, False),
        ("https://www.baku.org/files/daily_file_01.csv", "HTTPS", None, 405, True),
        ("https://www.baku.org/files/daily_file_01.csv", "HTTPS", None, 500, False),
        ("https://www.baku.org/files/daily_file_01.csv", "HTTPS", None, 999, False),
    ],
)
def test_url_exists(url, url_type, files_list, response, expected_result):
    fake_response = requests.Response()
    fake_response.status_code = response

    with patch("requests.head", return_value=fake_response):
        result = url_exists(url=url, url_type=url_type, files_list=files_list)

    assert result == expected_result
