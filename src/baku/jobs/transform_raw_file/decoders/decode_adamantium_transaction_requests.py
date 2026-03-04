# Python Standard Library
import csv
import io
import json

# Baku Dependencies
from baku.exceptions import BakuError
from baku.utils import append_run_time


@append_run_time
def decode(
    msg: bytes,
    delimiter: str,
    nullchar: str,
    quotechar: str,
    quoting: int,
    fields: list[str] | None = None,
    output_fields: list[str] | None = None,
    strict_schema: bool = False,
) -> dict:
    """
    This decoder (only) handles the Adamantium_Transaction_Requests audit log import.

    Specifically the original_message column contains invalid JSON that requires special handling to extract data from

    This cannot be done in the DWH because the raw data contains card transaction data
      that are forbidden to be loaded to the DWH (PCI DSS).

    This decoder is the same as the CSV decoder but with an additional step

    Within Adamantium's auditing.audit_log_dml the messages within the row_data field look like the following:
     {"original_message": "{\"mptsMessageType\":\"auth\"}"}

    @params:
        msg - Bytes sequence to be decoded as UTF-8
        delimiter - The CSV delimiter
    """
    if fields is None:
        fields = []

    if output_fields is None:
        output_fields = []

    csv_reader = csv.reader(io.StringIO(msg.decode("utf-8")), delimiter=delimiter, quoting=quoting, quotechar=quotechar)
    row = next(csv_reader)
    decoded = [item.strip() for item in row]

    for i, value in enumerate(decoded):
        # Converts "null" notation to None.
        if value == nullchar:
            decoded[i] = None
    try:
        decoded = dict(zip(fields, decoded, strict=strict_schema))
    except ValueError as exc:
        raise BakuError(
            "Failed to decode a message into adamantium format. Check if the number of fields matches the number of values."
        ) from exc

    # Preprocess row data and then original message within row_data.
    if "row_data" in fields and any(["row_data" in f for f in output_fields]):
        serialized = str(decoded["row_data"])
        # The first time we deserialize `row_data`, original message will be converted to a string that is valid JSON
        # This string can then be deserialized again in order to extract the data we need
        decoded["row_data"] = json.loads(serialized) if serialized else {}

        if (
            any(["row_data.original_message" in f for f in output_fields])
            and "original_message" in decoded["row_data"].keys()
        ):
            original_message_serialized = str(decoded["row_data"]["original_message"])
            decoded["row_data"]["original_message"] = (
                json.loads(original_message_serialized) if original_message_serialized else {}
            )

    return decoded
