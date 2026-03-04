# Baku Dependencies
from baku.jobs.transform_raw_file.decoders import decode_csv


def test_parse_record():
    """Test is mostly to understand and document the behaviour of the CSV decoder"""
    delimiter = "\t"
    nullchar = "\\N"
    quotechar = '"'
    quoting = 0

    row = (
        "5658414670\t2022-06-28 13:58:05.508215+00:00\tpartitions\tpublic__transaction_requests__2022_06_28"
        '\t"{""status"": ""PROCESSED"",""original_message"": ""{\\""mptsMessageType\\"":\\""auth\\""}""}"'
    )
    fields = ["event_id", "rev_timestamp", "schema", "table", "row_data"]
    row_b = row.encode("utf-8")
    result, runtime = decode_csv.decode(
        msg=row_b, delimiter=delimiter, nullchar=nullchar, quotechar=quotechar, quoting=quoting, fields=fields
    )
    assert result["event_id"] == "5658414670"
    assert result["rev_timestamp"] == "2022-06-28 13:58:05.508215+00:00"
    assert result["schema"] == "partitions"
    assert result["table"] == "public__transaction_requests__2022_06_28"
    assert result["row_data"] == '{"status": "PROCESSED","original_message": "{\\"mptsMessageType\\":\\"auth\\"}"}'
