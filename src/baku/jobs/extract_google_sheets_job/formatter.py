# Python Standard Library
from copy import deepcopy

# Third Party Dependencies
import gspread

# default formatting
format_types = {
    "highlight": {
        "repeatCell": {
            "range": None,
            "cell": {
                "userEnteredFormat": {
                    "textFormat": {"foregroundColor": {"red": 1, "green": 0, "blue": 0}, "bold": True}
                }
            },
            "fields": None,
        }
    },
    "show_nulls": {
        "updateBorders": {
            "range": "None",
            "top": {"style": "SOLID", "width": 3, "color": {"red": 1, "green": 0, "blue": 0}},
            "left": {"style": "SOLID", "width": 3, "color": {"red": 1, "green": 0, "blue": 0}},
            "right": {"style": "SOLID", "width": 3, "color": {"red": 1, "green": 0, "blue": 0}},
            "bottom": {"style": "SOLID", "width": 3, "color": {"red": 1, "green": 0, "blue": 0}},
        }
    },
    "clear": {
        "repeatCell": {
            "range": "None",
            "fields": "userEnteredFormat",
        }
    },
    "mark_entire_row": {
        "repeatCell": {
            "range": None,
            "cell": {"userEnteredFormat": {"backgroundColor": {"red": 0.77, "green": 0.77, "blue": 0.77}}},
            "fields": None,
        }
    },
    "mark_entire_col": {
        "repeatCell": {
            "range": None,
            "cell": {"userEnteredFormat": {"backgroundColor": {"red": 1, "green": 0.77, "blue": 0.8}}},
            "fields": None,
        }
    },
    "comment": {
        "updateCells": {
            "range": {
                "sheetId": None,
                "startRowIndex": None,
                "endRowIndex": None,
                "startColumnIndex": None,
                "endColumnIndex": None,
            },
            "rows": [{"values": [{"note": None}]}],
            "fields": "note",
        }
    },
    "change_tab_color": {
        "updateSheetProperties": {
            "properties": {"sheetId": None, "tabColor": {"red": None, "green": None, "blue": 0.0}},
            "fields": "tabColor",
        }
    },
}


def get_clear_requests(tab_records, num_header_rows):
    """Generate clear formatting requests."""
    record_types = list(tab_records[0].values())
    # get date columns
    # bug with gspread api: https://number26-jira.atlassian.net/browse/DWH-2569)
    # don't clean date columns
    date_cols = [i for i, x in enumerate(record_types) if x == "date"]
    num_rows = len(tab_records) + 1
    num_cols = len(tab_records[0])
    clear_requests = []

    for row in range(num_header_rows, num_rows):
        for col in range(num_cols):
            if col not in date_cols:
                clear_requests.append({"request_type": "clear", "row": row + 1, "col": col + 1})

    return clear_requests


# formatting specific helper ----------------------------------------------
def aggregate_batch_format_requests(tab_metadata, records, requests, success=False) -> None:
    """
    Aggregate format requests for batch update.

    a request may look like:
    -----------------------
    {
        "request_type": "highlight",  # type of custom formatting
        "row": 3,  # rows to be formatted
        "col": 4,  # columns to be formatted
        "highlight_type": "row",  # if highlights the entire row
        "comment": "not a valid constraint",  # if a note need to be inserted in the cell
    }

    Args:
    ----
        tab_metadata (dict): tab metadata of the google sheet tab
        records (dict): tab records of the google sheet tab
        requests (list): list of formatting requests
        success (boolean): if the request is for success/failure

    """
    num_cols = len(records[0])
    num_rows = len(records) + 1

    # initialize format requests
    all_formats = []

    for _request in requests:
        # set default values
        _request.setdefault("comment", None)
        _request.setdefault("highlight_type", None)
        input_row = _request["row"]
        input_col = _request["col"]

        range_name = gspread.utils.rowcol_to_a1(input_row, input_col)
        grid_range = gspread.utils.a1_range_to_grid_range(range_name, tab_metadata["tab_id"])

        if _request["request_type"] == "show_nulls":
            cell_format = deepcopy(format_types["show_nulls"])
            cell_format["updateBorders"]["range"] = grid_range
            fields = f"userEnteredFormat({','.join(cell_format.keys())})"
            all_formats.append(cell_format)

        if _request["request_type"] == "highlight":
            cell_format = deepcopy(format_types["highlight"])
            cell_format["repeatCell"]["range"] = grid_range
            fields = f"userEnteredFormat({','.join(cell_format['repeatCell']['cell']['userEnteredFormat'].keys())})"
            cell_format["repeatCell"]["fields"] = fields
            all_formats.append(cell_format)

        if _request["request_type"] == "clear":
            # clear cell formatting
            cell_format = deepcopy(format_types["clear"])
            cell_format["repeatCell"]["range"] = grid_range
            all_formats.append(cell_format)

            # clear notes
            cell_format = deepcopy(format_types["comment"])
            cell_format["updateCells"]["range"]["sheetId"] = tab_metadata["tab_id"]
            cell_format["updateCells"]["range"]["startRowIndex"] = input_row - 1
            cell_format["updateCells"]["range"]["endRowIndex"] = input_row
            cell_format["updateCells"]["range"]["startColumnIndex"] = input_col - 1
            cell_format["updateCells"]["range"]["endColumnIndex"] = input_col
            cell_format["updateCells"]["rows"][0]["values"][0]["note"] = ""
            all_formats.append(cell_format)

        if _request["comment"] is not None:
            cell_format = deepcopy(format_types["comment"])
            cell_format["updateCells"]["range"]["sheetId"] = tab_metadata["tab_id"]
            cell_format["updateCells"]["range"]["startRowIndex"] = input_row - 1
            cell_format["updateCells"]["range"]["endRowIndex"] = input_row
            cell_format["updateCells"]["range"]["startColumnIndex"] = input_col - 1
            cell_format["updateCells"]["range"]["endColumnIndex"] = input_col
            cell_format["updateCells"]["rows"][0]["values"][0]["note"] = _request["comment"]
            all_formats.append(cell_format)

        if _request["highlight_type"] == "col":
            # last in that row
            last_row_in_col = gspread.utils.rowcol_to_a1(num_rows, input_col)
            # first cell in that row
            first_row_in_col = gspread.utils.rowcol_to_a1(5, input_col)
            # range of row
            range_name = first_row_in_col + ":" + last_row_in_col

            grid_range = gspread.utils.a1_range_to_grid_range(range_name, tab_metadata["tab_id"])
            cell_format = deepcopy(format_types["mark_entire_col"])
            cell_format["repeatCell"]["range"] = grid_range
            fields = f"userEnteredFormat({','.join(cell_format['repeatCell']['cell']['userEnteredFormat'].keys())})"
            cell_format["repeatCell"]["fields"] = fields

            all_formats.append(cell_format)

        if _request["highlight_type"] == "row":
            # last in that row
            last_col_in_row = gspread.utils.rowcol_to_a1(input_row, num_cols)
            # first cell in that row
            first_col_in_row = gspread.utils.rowcol_to_a1(input_row, 1)
            # range of row
            range_name = first_col_in_row + ":" + last_col_in_row

            grid_range = gspread.utils.a1_range_to_grid_range(range_name, tab_metadata["tab_id"])
            cell_format = deepcopy(format_types["mark_entire_row"])
            cell_format["repeatCell"]["range"] = grid_range
            fields = f"userEnteredFormat({','.join(cell_format['repeatCell']['cell']['userEnteredFormat'].keys())})"
            cell_format["repeatCell"]["fields"] = fields

            all_formats.append(cell_format)

    # change tab color according to state
    tab_color = deepcopy(format_types["change_tab_color"])
    tab_color["updateSheetProperties"]["properties"]["sheetId"] = tab_metadata["tab_id"]

    if success:
        tab_color["updateSheetProperties"]["properties"]["tabColor"]["red"] = 0.0
        tab_color["updateSheetProperties"]["properties"]["tabColor"]["green"] = 1.0
    else:
        tab_color["updateSheetProperties"]["properties"]["tabColor"]["red"] = 1.0
        tab_color["updateSheetProperties"]["properties"]["tabColor"]["green"] = 0.0

    all_formats.append(tab_color)

    return all_formats


def get_format_requests(  # noqa: C901
    input_col_verify,
    col_name_verify,
    constraint_verify,
    header_type_verify,
    record_type_verify,
    record_constraint_verify,
    record_primary_key_verify,
):
    """Get format requests for final batch update in google sheet."""
    format_requests = []
    if not col_name_verify["verified"]:
        for val in col_name_verify["wrong_values"]:
            format_requests.append(
                {
                    "request_type": "show_nulls",
                    "row": 1,
                    "col": val,
                    "highlight_type": "row",
                }
            )
    if not header_type_verify["verified"]:
        for val in header_type_verify["wrong_values"]:
            format_requests.append(
                {
                    "request_type": "highlight",
                    "row": 2,
                    "col": val,
                    "highlight_type": "row",
                    "comment": "not a valid data type",
                }
            )
    if not input_col_verify["verified"]:
        if len(input_col_verify["wrong_values"]) > 0:
            for val in input_col_verify["wrong_values"]:
                format_requests.append(
                    {
                        "request_type": "show_nulls",
                        "row": 1,
                        "col": val,
                        "highlight_type": "col",
                        "comment": "not a valid column name",
                    }
                )
    if not constraint_verify["verified"]:
        for val in constraint_verify["wrong_values"]:
            format_requests.append(
                {
                    "request_type": "highlight",
                    "row": 3,
                    "col": val,
                    "highlight_type": "row",
                    "comment": "not a valid constraint",
                }
            )
    if not record_type_verify["verified"]:
        for val in record_type_verify["wrong_values"]:
            format_requests.append(
                {
                    "request_type": "highlight",
                    "row": val[0],
                    "col": val[1],
                    "highlight_type": "col",
                    "comment": "value doesn't justify the data type of the column",
                }
            )
    if not record_constraint_verify["verified"]:
        for val in record_constraint_verify["wrong_values"]:
            format_requests.append(
                {
                    "request_type": "show_nulls",
                    "row": val[0],
                    "col": val[1],
                    "highlight_type": "col",
                    "comment": "not null constraint violated",
                }
            )
    if not record_primary_key_verify["verified"]:
        for val in record_primary_key_verify["wrong_values"]:
            format_requests.append(
                {
                    "request_type": "show_nulls",
                    "row": val[0],
                    "col": val[1],
                    "highlight_type": "col",
                    "comment": "primary key constraint violated",
                }
            )
    return format_requests
