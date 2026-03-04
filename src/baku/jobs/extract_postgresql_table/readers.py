def read(query: str, src_cursor, batch_id, nested_limit=1):
    src_cursor.execute(query)

    for record in src_cursor.fetchall():
        record["batch_id"] = batch_id

        yield record
