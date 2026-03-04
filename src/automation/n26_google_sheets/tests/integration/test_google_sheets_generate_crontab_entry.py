# Python Standard Library
import re
from unittest.mock import patch

# Third Party Dependencies
import pytest

# Baku Dependencies
from automation.utils import generate_crontab_entry


@pytest.mark.parametrize("expected_result", ["""0-59/15 * * * *"""])
@pytest.mark.parametrize("cron_params", [{"frequency": {"minute": "15"}}])
def test_google_sheets_generate_crontab_entry_by_value(expected_result, cron_params):
    with patch("random.randint", return_value=0):
        result_content = generate_crontab_entry(cron_params)
        assert result_content == expected_result


@pytest.mark.parametrize("min_regex", ["""^([0-5]?[0-9])-59/15[ *]+"""])
@pytest.mark.parametrize("cron_params", [{"frequency": {"minute": "15"}}])
def test_google_sheets_generate_crontab_entry_by_regex(min_regex, cron_params):
    result_content = generate_crontab_entry(cron_params)
    assert bool(re.compile(min_regex).fullmatch(result_content)) is True
