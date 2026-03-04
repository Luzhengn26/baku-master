# Third Party Dependencies
import pyarrow as pa
import pyarrow.compute as pc


def modify_original_schema(original_schema: pa.Schema):
    """
    Modifies the schema to convert timestamp columns to timestamp with timezone.
    Required to being able to read transformed CSV files with timestamptz columns and
    append to the table defined using Athena for Iceberg (with no timestamptz support).

    This function iterates through the fields of the provided schema and converts
    any timestamp fields to timestamp with timezone (UTC). This is required to
    read transformed CSV files with timestamptz columns.

    Args:
        original_schema (pa.Schema): The original schema containing the fields to be modified.

    Returns:
        pa.Schema: A new schema with timestamp fields converted to timestamp with timezone.
    """
    fields = []
    for field in original_schema:
        # Skip the etl_updated field from current Glue table schema to use in
        if field.name == "etl_updated":
            continue
        elif pa.types.is_timestamp(field.type):
            fields.append(pa.field(field.name, pa.timestamp("us", tz="UTC")))
        else:
            fields.append(field)
    return pa.schema(fields)


def convert_table_to_schema(table: pa.Table, target_schema: pa.Schema):
    """
    Converts the columns of a table to match the target schema types.
    Required for casting timestamptz columns back to timestamp (acceptable by Athena Iceberg table definition)
    see Athena+Iceberg type limitations:
    https://docs.aws.amazon.com/athena/latest/ug/querying-iceberg-supported-data-types.html

    This function iterates through the columns of the provided table and converts
    them to match the types defined in the target schema.

    Args:
        table (pa.Table): The original table containing the columns to be converted.
        target_schema (pa.Schema): The target schema defining the desired column types.

    Returns:
        pa.Table: A new table with columns converted to match the target schema types.
    """
    new_columns = []
    for field in target_schema:
        col_name = field.name
        target_type = field.type
        original_col = table[col_name]

        # Check if type conversion is necessary
        if not original_col.type.equals(target_type):
            # Convert column to the target type if types differ
            if pa.types.is_integer(target_type):
                # Convert integer types
                new_col = pc.cast(original_col, target_type)
            elif pa.types.is_floating(target_type):
                # Convert floating-point types
                new_col = pc.cast(original_col, target_type)
            elif pa.types.is_string(target_type) and pa.types.is_timestamp(original_col.type):
                # Convert timestamp to string
                new_col = pc.cast(pc.strftime(original_col, format="%Y-%m-%d %H:%M:%S"), target_type)
            elif pa.types.is_timestamp(target_type) and target_type.tz is not None:
                # Convert to a timezone-less timestamp with the same precision
                new_col = pc.assume_timezone(original_col, None)  # Removes timezone while keeping the precision
            else:
                # Other type conversions can be added as needed
                new_col = pc.cast(original_col, target_type)
        else:
            # Keep column as-is if types already match
            new_col = original_col

        # Append converted (or unchanged) column
        new_columns.append(new_col)

    # Create new table with converted columns
    return pa.table(new_columns, schema=target_schema)
