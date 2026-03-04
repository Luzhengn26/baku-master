"""Automate google sheet import pipeline creation."""

# Python Standard Library
import re
from pathlib import Path

# Baku Dependencies
from api.logger import get_logger
from automation.fetch_info import get_google_sheet_creds, get_google_sheet_headers
from automation.n26_google_sheets import app_root_path, entity_type, frequency, pop_cols
from automation.n26_google_sheets.tasks.generate_docs import generate_docs
from automation.n26_google_sheets.tasks.generate_public_view import generate_public_view
from automation.utils import TYPE_MAPPING_DICT, generate_crontab_entry, generate_pipeline_config, get_path_variables

logger = get_logger("api")


def generate_table_definition(table_name, records):
    """Generate table structure."""

    # preparing column definitions
    raw_columns = []
    headers = list(records[0:1][0].keys())
    headers.extend(["snapshot_time", "batch_id", "etl_updated"])
    max_length = len(max(headers, key=len))

    column_defs = []
    for key, val in records[0:1][0].items():
        col_name = '"' + key + '"' if key in pop_cols else key
        offset = max_length + 1 - len(col_name)
        raw_columns.append(col_name.lower())
        column_defs.append(col_name.lower() + " " * offset + TYPE_MAPPING_DICT[val])

    # preparing column constraints and sort keys
    primary_keys = []
    index = 0
    for key, val in records[0:2][1].items():
        add_ = ""
        if val != "":
            if val == "PRIMARY KEY":
                primary_keys.append(key)
            elif val == "NOT NULL":
                add_ = val
        if add_ != "":
            column_defs[index] = column_defs[index] + " " + add_
        index += 1

    # fixed set of columns
    column_defs.insert(0, "snapshot_time" + (max_length + 1 - len("snapshot_time")) * " " + "TIMESTAMP NOT NULL")
    column_defs.append("batch_id" + (max_length + 1 - len("batch_id")) * " " + "VARCHAR(256) NOT NULL")
    column_defs.append(
        "etl_updated"
        + (max_length + 1 - len("etl_updated")) * " "
        + "TIMESTAMP WITH TIME ZONE DEFAULT SYSDATE NOT NULL"
    )

    sortkeys = ["snapshot_time"]
    if primary_keys:
        sort_key_column = str(primary_keys)[1:-1].replace("'", "")
        sortkeys.append(sort_key_column)

    primary_keys = str(primary_keys)[1:-1].replace("'", "")
    if len(primary_keys) > 0:
        column_defs.append(f"CONSTRAINT gs_{table_name}_sheet_pkey PRIMARY KEY ({primary_keys})")

    # preparing table copy columns
    copy_columns = ["snapshot_time"]
    copy_columns.extend(raw_columns)
    copy_columns.append("batch_id")

    # documentation columns
    doc_columns = {
        "snapshot_time": "The timestamp when the snapshot was taken from the Google Sheet.",
        **{col: "" for col in raw_columns},
        "batch_id": "A unique identifier for the batch of data imported from the Google Sheet.",
    }

    return {
        "column_defs": column_defs,
        "raw_columns": raw_columns,
        "sortkeys": sortkeys,
        "copy_columns": copy_columns,
        "doc_columns": doc_columns,
    }


def generate_pipeline(sheet_url, tab_name, region, owner, creds=None, root_path=None):
    # config root path
    root_path = app_root_path if root_path is None else root_path

    # get creds
    creds = get_google_sheet_creds() if creds is None else creds
    if not creds:
        logger.error("[ERROR] Could not fetch credentials.")
        return

    # get records
    header_content, sheet_id = get_google_sheet_headers(creds, sheet_url, tab_name)

    # table_name
    table_name = tab_name.lower().replace("-", "_")

    # tabs should not have names like SheetX
    if re.compile("sheet([0-9]*)?").match(table_name):
        logger.info("[Error] The tab name should have a proper name, should not be something like Sheet1/sheet1.")
        exit(0)

    # get table definition
    table_def = generate_table_definition(table_name, header_content)

    logger.info(f"Generating the pipeline for {sheet_id}/{table_name}...")

    # derived variables
    sub_directory, yaml_file, jinja_file = get_path_variables(database=None, table_name=table_name)

    # make pipeline name (consider kebab case)
    pipeline_name = tab_name.capitalize().replace("-", "_")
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

    # now render the pipeline configs
    # template specific params
    template_params = {
        "entry_type": entity_type,
        "region": region,
        "table_name": table_name,
        "tab_name": tab_name,
        "pipeline_name": pipeline_name,
        "pipeline_owner": owner,
        "sheet_id": sheet_id,
        "tab_columns": table_def["raw_columns"],
        "copy_columns": table_def["copy_columns"],
        "column_defs": table_def["column_defs"],
        "sortkeys": table_def["sortkeys"],
        "cron_entry": cron_entry,
    }

    # generate pipeline config
    assets = generate_pipeline_config(path_params, template_params, root_path=root_path)
    pipeline_directory = Path(assets["pipeline_directory"])
    public_view = generate_public_view(table_name, template_params, pipeline_directory)
    generate_docs(pipeline_name.lower(), table_def["doc_columns"], pipeline_directory)

    output = {**template_params, **{"public_view": public_view}}

    return output
