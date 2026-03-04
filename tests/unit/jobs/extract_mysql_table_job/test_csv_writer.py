# Python Standard Library


# Third Party Dependencies


# Baku Dependencies
from baku.jobs.extract_mysql_table_job import csv_writer


# Putting the generator here as a fixture may only be called once
def data_generator(rows=5):
    row = {"colA": "colA", "colB": "colB", "updated": 611791200000}

    while rows > 0:
        yield row
        rows -= 1


def test_csv_writer_written_records(mocker, storage_handler):
    assert (3, 611791200000) == csv_writer(
        storage_handler=storage_handler,
        data_reader=data_generator(3),
        output_file_name="NA",
        fields=["colA", "colB", "updated"],
        csv_delimiter="|",
        quotechar='"',
        header=False,
        encoding="utf8",
        fetch_column="updated",
        fetch_column_type="bigint",
        batch_id="NA",
    )


def test_csv_writer_written_records_with_header(mocker, storage_handler):
    write_header_function = mocker.patch("csv.DictWriter.writeheader")
    assert (3, 611791200000) == csv_writer(
        storage_handler=storage_handler,
        data_reader=data_generator(3),
        output_file_name="NA",
        fields=["colA", "colB", "updated"],
        csv_delimiter="|",
        quotechar='"',
        header=True,
        encoding="utf8",
        fetch_column="updated",
        fetch_column_type="bigint",
        batch_id="NA",
    )
    write_header_function.assert_called_once()
