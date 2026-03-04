"""Automate csv extract pipeline creation."""

# Python Standard Library
from copy import deepcopy
from pathlib import Path

# Baku Dependencies
from api.logger import get_logger
from automation.constants import DOC_ETL_COLUMNS
from automation.n26_csv_extracts import app_root_path, entity_type, frequency, pop_cols
from automation.n26_csv_extracts.tasks.generate_docs import generate_docs
from automation.n26_csv_extracts.tasks.generate_public_view import generate_public_view
from automation.n26_csv_extracts.utils.file_details import get_file_headers, get_upload_type
from automation.utils import generate_crontab_entry, generate_pipeline_config, get_path_variables

logger = get_logger("api")


def generate_table_definition(headers):
    """Generate table structure."""
    # getting max length of columns for formatting
    headers.extend(["batch_id", "etl_source_file"])
    max_length = len(max(headers, key=len))
    headers = headers[:-2]

    # preparing column definitions
    column_defs = []
    raw_columns = []
    for key in headers:
        col_name = '"' + key + '"' if key in pop_cols else key
        offset = max_length + 1 - len(col_name)
        col_name = col_name.lower()
        raw_columns.append(col_name)
        column_defs.append(col_name + " " * offset + "VARCHAR(4000)")
    # fixed set of columns
    column_defs.append("batch_id" + (max_length + 1 - len("batch_id")) * " " + "VARCHAR(36) NOT NULL")
    column_defs.append(
        "etl_updated"
        + (max_length + 1 - len("etl_updated")) * " "
        + "TIMESTAMP WITH TIME ZONE DEFAULT SYSDATE NOT NULL"
    )
    column_defs.append("etl_source_file" + (max_length + 1 - len("etl_source_file")) * " " + "VARCHAR(256)")

    # preparing table copy columns
    copy_columns = deepcopy(raw_columns)
    copy_columns.append("batch_id")
    copy_columns.append("etl_source_file")

    # documentation columns
    doc_columns = {
        **{col: "" for col in raw_columns},
        **DOC_ETL_COLUMNS,
        "etl_source_file": "The source file path from which the data was imported.",
    }

    return {
        "column_defs": column_defs,
        "raw_columns": raw_columns,
        # "sort_keys": sort_keys,
        "copy_columns": copy_columns,
        "doc_columns": doc_columns,
    }


def generate_pipeline(table_name, s3_file_url, delimiter, region, owner, root_path=None):
    # config root path
    root_path = app_root_path if root_path is None else root_path

    # get file details
    upload_type, url_regex, file_suffix = get_upload_type(s3_file_url)
    file_headers = get_file_headers(s3_file_url, delimiter)

    # get regex path
    s3_file_url = str(Path(s3_file_url).parent.joinpath(f"*{file_suffix}"))

    # set table name, report name and job_mid_name
    table_name = table_name.lower().replace("-", "_")

    # get table definition
    table_def = generate_table_definition(file_headers)

    logger.info(f"Generating the pipeline for {table_name}...")

    # derived variables
    sub_directory, yaml_file, jinja_file = get_path_variables(None, table_name)

    # make pipeline name (consider kebab case)
    pipeline_name = table_name.capitalize()
    if "_" in pipeline_name:
        parts = pipeline_name.split("_")
        temp = [part.capitalize() for part in parts]
        pipeline_name = "_".join(temp)
    pipeline_name = f"Import_{pipeline_name}_Data"

    # path specific params
    path_params = {
        "sub_directory": sub_directory,
        "yaml_file": yaml_file,
        "jinja_file": jinja_file,
        "entry_type": entity_type,
    }

    # generate unix cron entry
    cron_params = {"frequency": frequency}
    cron_entry = generate_crontab_entry(cron_params)

    # template specific params
    template_params = {
        "entry_type": entity_type,
        "cron_entry": cron_entry,
        "region": region,
        "table_name": table_name,
        "report_name": table_name,
        "s3_file_url": s3_file_url,
        "pipeline_name": pipeline_name,
        "pipeline_owner": owner,
        "url_regex": url_regex,
        "delimiter": delimiter,
        "service_name": upload_type,
        "raw_columns": table_def["raw_columns"],
        "copy_columns": table_def["copy_columns"],
        "column_defs": table_def["column_defs"],
        "jinja_file": jinja_file,
    }

    # generate pipeline config
    assets = generate_pipeline_config(path_params, template_params, old_audit_log=None, root_path=root_path)

    pipeline_directory = Path(assets["pipeline_directory"])

    # generate public view
    public_view = generate_public_view(table_name, template_params, pipeline_directory)
    generate_docs(pipeline_name.lower(), table_def["doc_columns"], pipeline_directory)

    output = {**template_params, **{"public_view": public_view}}

    return output
