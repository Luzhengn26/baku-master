# Python Standard Library
from typing import Any

# Baku Dependencies
from baku.exceptions import DataQualityError, InvalidArgumentError
from baku.handlers.catalog import CatalogHandler
from baku.logger import BakuLoggerAdapter

# DQ check names
DQ_SOURCE_COUNT_CHECK_NAME = "source_count_check"


def perform_data_quality_checks(
    data_quality_config: dict[str, dict[str, str]],
    table_schema: str,
    table_name: str,
    catalog_handler: CatalogHandler,
    logger: BakuLoggerAdapter,
    **kwargs: Any,
) -> None:
    """
    This function performs DQ checks depends on provided configuration in pipeline definition. If an unknown name of
    the data quality check is specified, an exception is thrown.
    Parameters:
        :param data_quality_config: dict - a data quality config that defined in a pipeline definition
        :param table_schema: str - schema name of a table in the DWH
        :param table_name: str - table name of in the DWH
        :param catalog_handler: CatalogHandler - baku catalog handler instance
        :param logger: BakuLoggerAdapter - baku logger instance
    """
    for dq_name, dq_params in data_quality_config.items():
        match dq_name:
            case "source_count_check":
                # DQ check: compare an amount of rows on a source with the amount of written records to the RedShift
                source_count_check(
                    table_schema=table_schema,
                    table_name=table_name,
                    num_records_copied=kwargs["num_records_copied"],
                    uploaded_files_ids=kwargs["source_ids"],
                    on_failure=dq_params.get("on_failure", "warning"),
                    catalog_handler=catalog_handler,
                    logger=logger,
                )
            case _:
                raise InvalidArgumentError(f"Unknown DQ check: {dq_name}")


def source_count_check(
    table_schema: str,
    table_name: str,
    num_records_copied: int,
    uploaded_files_ids: list[int],
    catalog_handler: CatalogHandler,
    logger: BakuLoggerAdapter,
    on_failure: str = "warning",
) -> None:
    """
    This function checks if the number of records in the source files matches the uploaded number of records.
    Parameters:
        :param table_schema: str - schema name of a table in the DWH
        :param table_name: str - table name of in the DWH
        :param num_records_copied: int - number of records copied to RedShift
        :param uploaded_files_ids: list[int] - list of files ID in S3 catalog
        :param catalog_handler: CatalogHandler - baku catalog handler instance
        :param logger: BakuLoggerAdapter - baku logger instance
        :param on_failure: Literal['warning', 'fail'] - define a check behaviour when it failed
    """
    num_records_extracted = catalog_handler.get_extracted_rows_count(uploaded_files_ids)
    dq_check_passed = num_records_copied == num_records_extracted
    catalog_metadata = {
        "catalog_type": "DataQuality",
        "table_schema": table_schema,
        "table_name": table_name,
        "dq_check_name": DQ_SOURCE_COUNT_CHECK_NAME,
        "is_passed": dq_check_passed,
        "metadata": {"num_records_extracted": num_records_extracted, "num_records_copied": num_records_copied},
    }
    catalog_handler.write_catalog_entry_without_mapping(
        destination_metadata=catalog_metadata,
        check_pipeline_lock=False,
    )
    if dq_check_passed:
        logger.info("DQ count check successfully passed")
    else:
        err_msg = (
            "DQ count check FAILED: number of rows uploaded to Redshift isn't equal to "
            f"amount of extracted records: {num_records_copied}!={num_records_extracted}"
        )
        logger.error(err_msg)
        if on_failure == "fail":
            raise DataQualityError(err_msg)
