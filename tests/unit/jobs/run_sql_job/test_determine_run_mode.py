# Third Party Dependencies
import pytest

# Baku Dependencies
from baku.exceptions import BakuError
from baku.jobs.run_sql_job import RunMode


@pytest.mark.parametrize(
    "test_set",
    [
        {
            "run_mode": None,
            "expected_run_mode": RunMode.ALWAYS,
        },
        {
            "run_mode": "once",
            "expected_run_mode": RunMode.ONCE,
        },
        {
            "run_mode": "on-change",
            "expected_run_mode": RunMode.ONCHANGE,
        },
        {
            "run_mode": "always",
            "expected_run_mode": RunMode.ALWAYS,
        },
    ],
)
def test_determine_run_mode(test_set, run_sql_job):
    run_mode = run_sql_job._determine_run_mode(run_mode=test_set["run_mode"])
    assert run_mode == test_set["expected_run_mode"]


@pytest.mark.parametrize(
    "test_set",
    [
        {
            "run_mode": "alwayssssss-a-typo-is-present",
            "expected": BakuError,
        },
    ],
)
def test_determine_run_mode_exception(test_set, run_sql_job):
    with pytest.raises(BakuError):
        run_sql_job._determine_run_mode(run_mode=test_set["run_mode"])
