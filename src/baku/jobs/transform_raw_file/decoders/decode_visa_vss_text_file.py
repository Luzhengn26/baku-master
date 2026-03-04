"""
Background: https://number26-jira.atlassian.net/browse/DWH-1825

This decoder will specifically extract the VSS-115 reports from Visa/Marqeta
"""

# Python Standard Library
import re
from collections import OrderedDict
from collections.abc import Generator
from datetime import datetime

# TODO: add the actual run_time from append_run_time somehow


def decode(in_file: str, nullchar: str, fields: list[str] | None = None) -> list:
    """
    Note: the nullchar produced by this parser is an empty string: ""
    """
    decoded_all = []
    for report in extract_vs115_reports_from_raw_file(raw_file=in_file):
        for record in extract_report(report=report, nullchar=nullchar, fields=fields):
            decoded_all.append(record)
    return decoded_all


def extract_vs115_reports_from_raw_file(raw_file: str) -> Generator[str]:
    """Step 1: extract the individual reports from the raw file"""
    report_pattern = r"(.+?REPORT ID:  VSS-115[\s\S]*?\*\*\* END OF VSS-115 REPORT \*\*\*.*)"
    for report in re.findall(report_pattern, raw_file):
        # filter out empty reports
        if "*** NO DATA FOR THIS REPORT ***" not in report:
            yield report


def extract_report(report: str, nullchar: str, fields: list[str]) -> Generator[dict[dict, dict]]:
    header, items = split_report_to_header_and_items(report)
    header_data = parse_header_fields(header=header)
    extracted_items = parse_report_items(raw_items=items, nullchar=nullchar)
    for rec in extracted_items:
        combined = dict(**header_data, **rec)
        # enforce the input fields
        decoded = OrderedDict()
        for field in fields:
            decoded[field] = combined[field]

        yield decoded


def split_report_to_header_and_items(report: str) -> tuple[str, str]:
    header_items_separator = (
        "--------------CREDITS------------- ------------------DEBITS---------- ------------------TOTAL---------------"
    )
    header_items_sep_pos = report.find(header_items_separator)
    header_str, items_str = report[:header_items_sep_pos], report[header_items_sep_pos:]
    items_str = items_str[items_str.find("\n") + 1 :]
    return header_str, items_str


def parse_header_fields(header: str) -> dict:
    # TODO: consider changing to group / matching regex as in the items parser
    report_id = re.findall(r"[\s\w]*REPORT\sID:\s+([\w-]*).*\n", header)[0].strip()
    reporting_for = re.findall(r"[\s\w]*REPORTING FOR:\s*([a-zA-Z0-9\s]*)?INTERNATIONAL.*\n", header)[0].strip()
    proc_date = re.findall(r".*PROC DATE:\s+([\d+]+[A-Z]{3}[\d+]+).*\n", header)[0].strip()
    report_date = re.findall(r".*REPORT DATE:\s+([\d+]+[A-Z]{3}[\d+]+).*\n", header)[0].strip()

    proc_date = datetime.strptime(proc_date, "%d%b%y").date()
    report_date = datetime.strptime(report_date, "%d%b%y").date()

    header_attributes = {
        "report_id": report_id,
        "reporting_for": reporting_for,
        "proc_date": proc_date,
        "report_date": report_date,
    }
    return header_attributes


def parse_report_items(raw_items: str, nullchar: str) -> list[dict]:
    """
    Each VSS-115 report contained in a Visa text file looks similar to the following

    1234                 CREDIT            DEBIT              TOTAL         123
    1234             COUNT   TOTAL    COUNT   TOTAL     COUNT     TOTAL     123
    1234 CATEGORY1      10      11       12      13        22       1DB     123
    1234 CATEGORY2      10      10       10      10        10      10DB     123
    1234 CATEGORY2      10      10       10      10        10      10DB     123
    ...

    This parsing function will first find the vertical alignment with the column regex (columns are right aligned)
    This will give us the string index position of the following vertical lines
    |----------------------|--------|---------|--------|----------|-----------|---------|
    |1234                 CREDIT    |       DEBIT      |         TOTAL              123 |
    |1234             COUNT|   TOTAL|    COUNT|   TOTAL|     COUNT|     TOTAL |     123 |
    |----------------------|--------|---------|--------|----------|-----------|---------|
    |1234 CATEGORY1      10|      11|       12|      13|        22|        1DB|     123 |
    |1234 CATEGORY2      10|      10|       10|      10|        10|       10DB|     123 |
    |1234 CATEGORY2      10|      10|       10|      10|        10|       10DB|     123 |
    |...                   |        |         |        |          |           |         |
    |                     L1       L2        L3       L4         L5          L6         |  <- L1 to L6 are the right aligned column positions # noqa: B950
    |                                END OF REPORT                                      |
    ------------------------------------------------------------------------------------|

    We will then process the report line by line. Using the this report line as an example:
    |1234 CATEGORY1      10|      11|       12|      13|        22|        1DB|     123 |

    Steps to extract the values from this line are:
    1. category is extracted with regex (row_regex) = "CATEGORY1"
    2. we know the string position of where CATEGORY1 ends on the line. Let's call this position `L0`
    3. extract the count/total values:
        * credit_count = string between L0 -> L1 = "10"
        * credit_total = string between L1 -> L2 = "11"
        * debit_count  = string between L2 -> L3 = "12"
        * debit_total  = string between L3 -> L3 = "13"
        * total_count  = string between L4 -> L5 = "22"
        * total_total  = string between L5 -> L6 = "1DB"
    4. parse the strings found in step 3 to appropriate int/float values and save to records list
    5. proceed to the next line of the report.
    """

    # First step: get the alignment of the columns
    column_regex = "(?P<count>(COUNT?))|(?P<amount>(AMOUNT?))"
    column_character_positions = []
    for idx, m in enumerate(re.finditer(column_regex, raw_items)):
        if idx in (0, 1):
            column_character_positions.append(
                {"name": f"credit_{m.group().lower()}", "start": m.span()[0], "end": m.span()[1]}
            )
        if idx in (2, 3):
            column_character_positions.append(
                {"name": f"debit_{m.group().lower()}", "start": m.span()[0], "end": m.span()[1]}
            )
        if idx in (4, 5):
            extra_char = 2 if m.group().lower() == "amount" else 0
            column_character_positions.append(
                {"name": f"total_{m.group().lower()}", "start": m.span()[0], "end": m.span()[1] + extra_char}
            )

    # Second step, using the column alignments extract each row and parse the values
    records = []
    # list of category name options
    # most lines have start similarly to REP0047  00469436000000 MERCHANDISE CREDIT
    # but some categories such as 'FUNDS DISBURSE RC=5310' from REP0047  004694360000000FUNDS DISBURSE RC=5310
    # need to be specified to prevent the number part being parsed as the credit count
    categories = [
        # the first category regex captures categories such as 'FEE COLLECT RC=5160' or 'FUNDS DISBURSE RC=5310'
        r"[- A-Z]+RC=[0-9]{4} +",
        r"[- A-Z]+",
    ]
    row_regex = r"REP0047\s+00469436000000[0  -]{1}(?P<category>(" + "|".join(categories) + r")).*\n"
    for _idx, m in enumerate(re.finditer(row_regex, raw_items)):
        line_with_category = raw_items[m.span()[0] : m.span()[1]]
        # filter out first and last line of items
        if (not len(re.findall(r"(COUNT?)|(AMOUNT?)", line_with_category)) == 6) & (
            len(re.findall(r"\*\*\* END OF VSS-115 REPORT \*\*\*", line_with_category)) == 0
        ):
            # cat["end"] is the count offset from the beginning of the line
            # first number must be between: m.span("category") -> m.span()[0] + cat["end"]
            # second number must be between: m.span()[0] + cat["end"] (previous end offset) -> m.span()[0] + cat["end"] (current)
            record = {"category_name": m.group("category").strip()}
            last_offset = m.span("category")[1]
            # loop through the columns for this row and save to the category record
            for _cat_idx, cat in enumerate(column_character_positions):
                selected_text = raw_items[last_offset : (m.span()[0] + cat["end"])].strip()
                if cat["name"] == "total_amount":
                    # special case, split CR/DB
                    if "CR" in selected_text or "DB" in selected_text:
                        # there can be 0.00 or "" versions. The 0.00 does not have the CR or DB mark
                        selected_text, amount_mark = selected_text[:-2], selected_text[-2:]
                    else:
                        amount_mark = None
                    record["total_amount_mark"] = amount_mark
                field_type = "float" if "amount" in cat["name"] else "integer"
                record[cat["name"]] = parse_field(raw_field=selected_text, field_type=field_type, nullchar=nullchar)
                last_offset = m.span()[0] + cat["end"]
            records.append(record)
    return records


def parse_field(raw_field: str, field_type: str, nullchar: str) -> float | int | None:
    if raw_field == nullchar:
        return None
    if field_type == "float":
        parsed_field_value = float(str(raw_field.replace(",", "")))
    elif field_type == "integer":
        parsed_field_value = int(str(raw_field.replace(",", "")))
    else:
        raise Exception("Unrecognised field to parse")
    return parsed_field_value
