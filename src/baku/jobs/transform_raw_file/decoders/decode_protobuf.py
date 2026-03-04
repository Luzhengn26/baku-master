# Python Standard Library
import datetime
import json
from importlib import import_module

# Third Party Dependencies
from google._upb._message import RepeatedCompositeContainer
from google.protobuf.json_format import MessageToDict

# Baku Dependencies
from baku.exceptions import InvalidArgumentError
from baku.utils import append_run_time


@append_run_time
def decode(msg: bytes, proto_message: str, nullchar: str, fields: list[str] | None = None):
    """Decode a bytes sequence as Protobuf.

    @params:
        msg - Bytes sequence containing the serialized protobuf object.
        proto - A class path for a Protobuf message. It will be dynamic loaded.
            @see: _get_protobuf_class()
        fields - List of attributes of the protobuf object.
            Nested fields are especified as a single column with names joined by "."
    """
    if fields is None:
        fields = []

    proto = _get_protobuf_class(proto_message)()
    proto.ParseFromString(msg)
    decoded = protobuf_to_dict(proto, fields)

    return decoded


# Copied/adapted from src/baku/utils/importer.py
def _get_protobuf_class(protobuf_path: str):
    """Dynamically instantiate a python protobuf object from a string representing the full path and class name.
    example protobuf_path: n26.proto.app.hassium.v1.customer_http_request_pb2.CustomerHttpRequest
    """
    try:
        pb_class_name = protobuf_path.split(".")[-1]
        pb_module_path = ".".join(protobuf_path.split(".")[:-1])
        module = import_module(pb_module_path)
        return getattr(module, pb_class_name)
    except AttributeError as err:
        raise InvalidArgumentError(f"Invalid Protobuf specification: {protobuf_path}") from err


def protobuf_to_dict(proto, fields=None, results=None, parent_keys=None):
    if fields is None:
        return MessageToDict(proto)

    if results is None:
        results = {}

    if parent_keys is None:
        parent_keys = []

    for field in fields:
        if "." in field:
            nested_fields = field.split(".")

            # Walk through nested levels to build the deepest nested object and update results.
            new_dict = results
            for nested in nested_fields[:-1]:
                new_dict = new_dict.setdefault(nested, {})

            new_dict[nested_fields[-1]] = _extract_field_from_proto(proto, field)
        else:
            results[field] = _extract_field_from_proto(proto, field)

    return results


def _extract_field_from_proto(proto, field):
    """field can be nested
    i.e., for google Timestamp time.seconds and time.nanos
    """
    if "." in field:
        split_fields = field.split(".")
        next_proto = getattr(proto, split_fields[0])

        return _extract_field_from_proto(next_proto, ".".join(split_fields[1:]))
    else:
        if field.endswith("::DateTime"):
            original_field_name = field.split("::DateTime")[0]
            return str(getattr(proto, original_field_name).ToDatetime(tzinfo=datetime.UTC))

        value = getattr(proto, field)

        if isinstance(value, RepeatedCompositeContainer):
            # This specific type in Protobuf defines a list like object.
            # This type was checked through `type(value)`.
            # We could either check for a specific type or check if it's not all other types.
            # Couldn't find a better way to parse this.
            parsed = MessageToDict(proto, preserving_proto_field_name=True, including_default_value_fields=True)
            return json.dumps(parsed[field])
        else:
            return str(value)
