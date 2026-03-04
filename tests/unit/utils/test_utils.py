# Python Standard Library
import time
from os import path
from unittest.mock import ANY

# Third Party Dependencies
import pytest

# Baku Dependencies
from baku import exceptions
from baku.utils import filter_dict, flatten_dict, get_base_directory, int_or_none, peek_iter, read_template_file, retry


@pytest.mark.parametrize("x,expected", [(None, None), (0, 0), (1, 1), ("0", 0), ("1", 1)])
def test_int_or_none(x, expected):
    actual = int_or_none(x)

    assert actual == expected


def test_read_template_file():
    folder_path = path.join(path.dirname(__file__), "../../..", "./pipelines/mambu")

    template = read_template_file(folder_path, "activity/activity.sql.jinja2")
    assert "activity_changes_integer_idx        INTEGER ENCODE LZO," in template

    with pytest.raises(exceptions.InvalidArgumentError):
        read_template_file("", "activity.sql.jinja2")


def test_get_base_directory():
    base_directory = get_base_directory("test/unit/utils/test_agrparser.py")

    assert base_directory == "test/unit/utils"


def test_filter_dict():
    dict_object = {
        "c1": "foo",
        "c2": {"c2_1": 111, "c2_2": 222},
        "c2.c2_4": 444,
    }

    # It should filter nested dictionaries
    assert filter_dict(dict_object, ["c1", "c2.c2_2"]) == ({"c1": "foo", "c2": {"c2_2": 222}}, ANY)

    # It should return None as default value for non existing keys
    assert filter_dict(dict_object, ["c1", "c2.c2_2", "c3"]) == ({"c1": "foo", "c2": {"c2_2": 222}, "c3": None}, ANY)

    # It should skip escaped nested level separators
    assert filter_dict(dict_object, ["c1", "c2\\.c2_4"]) == ({"c1": "foo", "c2.c2_4": 444}, ANY)

    # It should permit custom default values
    assert filter_dict(dict_object, ["c1", "c2.c2_2", "c3"], default=0) == (
        {"c1": "foo", "c2": {"c2_2": 222}, "c3": 0},
        ANY,
    )

    # It should raise an error when trying to filter nested levels of fields that are not nested.
    with pytest.raises(
        exceptions.InvalidArgumentError, match="Can't filter c1.c1_2 because c1 is not a nested object."
    ):
        filter_dict(dict_object, ["c1", "c1.c1_2"])

    # It should raise an error argument 'strict' is given and key is not found
    with pytest.raises(exceptions.InvalidArgumentError, match="Invalid param c3"):
        filter_dict(dict_object, ["c1", "c2.c2_2", "c3"], strict=True)


def test_flatten_dict():
    dict_object = {"c1": "foo", "c2": {"c2_1": 111, "c2_2": 222}}

    # It should return a dictionary without nested attributes
    assert flatten_dict(dict_object) == {"c1": "foo", "c2.c2_1": 111, "c2.c2_2": 222}

    # It should permit custom separators
    assert flatten_dict(dict_object, sep="_") == {"c1": "foo", "c2_c2_1": 111, "c2_c2_2": 222}


@pytest.mark.parametrize(
    "expected_result, codes_from_response, decorator_params, exception_to_raise",
    [
        (  # Fails because .method() spends all attempts
            200,
            [200, 502, 502, 502],  # imitates HTTP response status codes
            {"retries": 2, "delay": 0.5, "exponential_backoff": False, "exceptions_to_handle": TimeoutError},
            TimeoutError,
        ),
        (  # Fails because decorator doesn't handle the ValueError
            200,
            [200, 502],
            {"retries": 1, "delay": 0.5, "exponential_backoff": False, "exceptions_to_handle": TimeoutError},
            ValueError,
        ),
    ],
)
def test_method_retry_fail(expected_result, codes_from_response, decorator_params, exception_to_raise):
    class RetryMethodTestClass:
        @retry(**decorator_params)
        def method(self):
            response = codes_from_response.pop()
            if response != expected_result:
                raise exception_to_raise

    obj_test_instance = RetryMethodTestClass()

    # It should raise an error
    with pytest.raises(exception_to_raise):
        obj_test_instance.method()


@pytest.mark.parametrize(
    "expected_result, codes_from_response, decorator_params, exception_to_raise",
    [
        (  # Pass because last attempt returns expected result and TimeoutError is listed in the 'exceptions_to_handle'
            200,
            [200, 502, 502],
            {
                "retries": 2,
                "delay": 0.5,
                "exponential_backoff": False,
                "exceptions_to_handle": (TimeoutError, ValueError),
            },
            TimeoutError,
        ),
        (  # Pass because last attempt returns expected result and ValueError is listed in the 'exceptions_to_handle'
            200,
            [200, 502],
            {
                "retries": 1,
                "delay": 0.5,
                "exponential_backoff": False,
                "exceptions_to_handle": (TimeoutError, ValueError),
            },
            ValueError,
        ),
        (  # Pass because last attempt returns expected result and ValueError is listed in the 'exceptions_to_handle'
            200,
            [200, 403, 502],
            {
                "retries": 2,
                "delay": 1,
                "exponential_backoff": True,
                "exceptions_to_handle": (TimeoutError, ValueError),
            },
            ValueError,
        ),
    ],
)
def test_method_retry_pass(expected_result, codes_from_response, decorator_params, exception_to_raise):
    class RetryMethodTestClass:
        def __init__(self):
            self.codes_from_response = codes_from_response[:]

        @retry(**decorator_params)
        def method(self):
            response = self.codes_from_response.pop()
            if response != expected_result:
                raise exception_to_raise
            return response

    obj_test_instance = RetryMethodTestClass()

    # It should return an expected result
    time_begin = time.time()
    assert obj_test_instance.method() == expected_result
    time_end = time.time()

    actual_run_time = time_end - time_begin

    if decorator_params["exponential_backoff"]:
        expected_run_time = (
            # ref: https://en.wikipedia.org/wiki/Geometric_progression with q=2
            decorator_params["delay"]
            * (2 ** codes_from_response[::-1].index(expected_result) - 1)
        )
    else:
        expected_run_time = decorator_params["delay"] * codes_from_response[::-1].index(expected_result)

    # actual run time should be greater than expected
    assert actual_run_time >= expected_run_time


@pytest.mark.parametrize("iterable, expected_result", [([1, 2, 3], 1), ([1], 1), ([], None)])
def test_peek_iter(iterable, expected_result):
    first_element, it = peek_iter(iter(iterable))

    assert first_element == expected_result
    assert list(it) == iterable
