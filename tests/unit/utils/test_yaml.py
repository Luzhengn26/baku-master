# Third Party Dependencies
import pytest

# Baku Dependencies
from baku.exceptions import ParsingError
from baku.utils import yaml


@pytest.mark.parametrize(
    "input_string,expected",
    [
        # YAML string
        (
            "name: test\ntype: yaml\nitems:\n- 1\n- 2\n- 3",
            {"name": "test", "type": "yaml", "items": [1, 2, 3]},
        ),
        # JSON string
        (
            '{"name": "test", "type": "json", "items": [1, 2, 3]}',
            {"name": "test", "type": "json", "items": [1, 2, 3]},
        ),
    ],
)
def test_parse_valid_input(mocker, input_string, expected):
    # patch the open method to return our input string
    mocker.patch("builtins.open", mocker.mock_open(read_data=input_string))

    parsed = yaml.parse_yaml("foo")
    assert parsed == expected


@pytest.mark.parametrize(
    "input_string",
    [
        # invalid YAML string
        "name: test\n  type: yaml\nitems:\n- 1\n- 2\n- 3",
        # invalid JSON string
        '{"name: "test", "type": "json", "items": [1, 2, 3]}',
    ],
)
def test_parse_invalid_input(mocker, input_string):
    mocker.patch("builtins.open", mocker.mock_open(read_data=input_string))

    with pytest.raises(ParsingError):
        _ = yaml.parse_yaml("foo")
