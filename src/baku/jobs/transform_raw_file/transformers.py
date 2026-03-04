# Python Standard Library
import json
import logging
import operator
import re
from collections.abc import Iterable

# Baku Dependencies
from baku.utils import append_run_time, filter_dict


def transform(
    logger: logging.LoggerAdapter,
    data_reader: Iterable[tuple[dict, float]],
    fields: list[str] | None,
    filters: list[dict],
    nullchar: str,
    ignore_null_byte: bool = False,
) -> Iterable[tuple[dict, float, float, float]]:
    """This function lazily filters and transforms data_reader generator
    Returns:
        Iterator of Dict values ready to be written to a storage
        along with processing metrics that are later added to Baku catalog.
    """
    malformed_entries = []
    for row, _reading_time in data_reader:
        nested_parsed, _parsing_time = parse_nested(row, fields)
        try:
            if not match_filters(nested_parsed, filters):
                continue
        except AttributeError:
            malformed_entries.append(nested_parsed)
            continue
        filtered, _filtering_time = filter_dict(nested_parsed, fields, default=None, flatten=True)
        encoded_row = encode_to_csv(filtered, nullchar=nullchar, ignore_null_byte=ignore_null_byte)
        yield encoded_row, _reading_time, _filtering_time, _parsing_time

    if malformed_entries:
        # log entries that failed to match filters (missing keys)
        logger.info(
            f"Error while matching filters for : {len(nested_parsed)} entries.\nExamples: {malformed_entries[0:10]}"
        )


@append_run_time
def parse_nested(row: dict, fields: list[str] | None = None) -> dict:
    """Use the fields list to identify nested objects and parse them if necessary."""
    if fields is None:
        fields = []

    for field in fields:
        if "." in field:
            first_level_column = field.split(".")[0]
            try:
                # Avoid parsing twice if there is more than one field filtering the same nested object.
                if isinstance(row[first_level_column], dict):
                    continue

                serialized = str(row[first_level_column])
                row[first_level_column] = json.loads(serialized) if serialized else {}
            except Exception:
                # TODO: Add logs.
                pass
    return row


def match_filters(row: dict, filters: list[dict]) -> bool:
    """Uses python's "operator" module to dynamically compare the attribute of a row
    with a given value.

    Usage example:

    >>> row = {"name": "John", "age": 30, "address": {"city": "New York", "country": "USA"}}
    >>> filters = [{"field": "name", "operator": "eq", "value": "John"}, {"field": "address.city", "operator": "eq", "value": "New York"}] # noqa: B950
    >>> match_filters(row, filters)
    True

    :param row: The row to compare against
    :param filters: List of dictionaries containing 'field', 'operator' and 'value'.
    :return: True if all filters match, otherwise returns False.
    :raises AttributeError: If a nested field does not exist in the row.

    """
    for filter_rule in filters:
        op = getattr(operator, filter_rule["operator"])
        # split field by dots that are not escaped (nested field)
        nested_fields = re.split(r"(?<!\\)\.", filter_rule["field"])
        # recursively process parts of nested field (if any)
        matched_value = row
        for field in nested_fields:
            matched_value = matched_value.get(field.replace("\\", ""))
        if not op(matched_value, filter_rule["value"]):
            return False

    return True


def encode_to_csv(row, nullchar: str, ignore_null_byte: bool = False):
    """Serialize all values as strings and return a list instead of dictionary.

    A row is expected to be a dictionary returned by a reader.
    @see: https://github.com/n26/baku/tree/master/src/baku/jobs/transform_raw_file/readers
    """
    for key, value in row.items():
        if value is None:
            row[key] = nullchar
        elif isinstance(value, str):
            if ignore_null_byte:
                row[key] = value.replace("\x00", " ")
            else:
                continue
        else:
            try:
                row[key] = json.dumps(value)
            except Exception:
                row[key] = str(value)

    return list(row.values())
