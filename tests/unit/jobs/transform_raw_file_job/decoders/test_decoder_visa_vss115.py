# Python Standard Library
from datetime import date

# Baku Dependencies
from baku.jobs.transform_raw_file.decoders import decode_visa_vss_text_file

"""
These tests are in order of how the parser breaks down a file to separate reports and extracts data from one
"""


def test_extract_reports_from_file():
    # note sensitive data has been removed
    test_data = """
REP0047  00469436000000 REPORTING FOR:      1000646266 446019DEBITPLSX           INTERNATIONAL SETTLEMENT SERVICE                     PROC DATE:   27JUL21                    02021072710213620
REP0047  00469436000000 ROLLUP TO:          1000650391 N26 BASIC DEBIT              SETTLEMENT SUMMARY REPORT                         REPORT DATE: 27JUL21                    02021072710213620
REP0047  00469436000000 FUNDS XFER ENTITY:  1000650391 N26 BASIC DEBIT                                                                                                        02021072710213620
REP0047  004694360000000SETTLEMENT CURRENCY:  USD                                                                                                                             02021072710213620
REP0047  00469436000000-                                                                      CREDIT                     DEBIT                     TOTAL                      02021072710213620
REP0047  00469436000000                                              COUNT                    AMOUNT                    AMOUNT                    AMOUNT                      02021072710213620
REP0047  00469436000000-                                                  *** NO DATA FOR THIS REPORT ***                                                                     02021072710213620
REP0047  00469436000000-                                                  *** END OF VSS-110 REPORT ***                                                                       02021072710213620
REP0047  004694360000001REPORT ID:  VSS-110                                         VISANET SETTLEMENT SERVICE                        PAGE:              1                    02021072710213620
REP0047  00469436000000 REPORTING FOR:      1000650391 N26 BASIC DEBIT           INTERNATIONAL SETTLEMENT SERVICE                     PROC DATE:   27JUL21                    02021072710213620
REP0047  00469436000000 ROLLUP TO:          1000582411 MARQETA                      SETTLEMENT SUMMARY REPORT                         REPORT DATE: 27JUL21                    02021072710213620
REP0047  00469436000000 FUNDS XFER ENTITY:  1000650391 N26 BASIC DEBIT                                                                                                        02021072710213620
REP0047  00469436000000-                                                                      CREDIT                     DEBIT                     TOTAL                      02021072710213620
REP0047  00469436000000                                              COUNT                    AMOUNT                    AMOUNT                    AMOUNT                      02021072710213620
                                            #### IGNORE ME ####
REP0047  00469436000000-                                                  *** END OF VSS-110 REPORT ***                                                                       02021072710213620
REP0047  004694360000001REPORT ID:  VSS-110                                         VISANET SETTLEMENT SERVICE                        PAGE:              1                    02021072710213620
REP0047  00469436000000 REPORTING FOR:      1000683141 446019DEBITB1             INTERNATIONAL SETTLEMENT SERVICE                     PROC DATE:   27JUL21                    02021072710213620
REP0047  00469436000000 ROLLUP TO:          1000650391 N26 BASIC DEBIT              SETTLEMENT SUMMARY REPORT                         REPORT DATE: 27JUL21                    02021072710213620
REP0047  00469436000000 FUNDS XFER ENTITY:  1000650391 N26 BASIC DEBIT                                                                                                        02021072710213620
REP0047  004694360000000SETTLEMENT CURRENCY:  USD                                                                                                                             02021072710213620
REP0047  00469436000000-                                                                      CREDIT                     DEBIT                     TOTAL                      02021072710213620
REP0047  00469436000000                                              COUNT                    AMOUNT                    AMOUNT                    AMOUNT                      02021072710213620
                                            #### IGNORE ME ####
REP0047  00469436000000-                                                  *** END OF VSS-110 REPORT ***                                                                       02021072710213620
REP0047  004694360000001REPORT ID:  VSS-110                                         VISANET SETTLEMENT SERVICE                        PAGE:              1                    02021072710213620
REP0047  00469436000000 REPORTING FOR:      1000683143 446019DEBITV              INTERNATIONAL SETTLEMENT SERVICE                     PROC DATE:   27JUL21                    02021072710213620
REP0047  00469436000000 ROLLUP TO:          1000650391 N26 BASIC DEBIT              SETTLEMENT SUMMARY REPORT                         REPORT DATE: 27JUL21                    02021072710213620
REP0047  00469436000000 FUNDS XFER ENTITY:  1000650391 N26 BASIC DEBIT                                                                                                        02021072710213620
REP0047  004694360000000SETTLEMENT CURRENCY:  USD                                                                                                                             02021072710213620
REP0047  00469436000000-                                                                      CREDIT                     DEBIT                     TOTAL                      02021072710213620
REP0047  00469436000000                                              COUNT                    AMOUNT                    AMOUNT                    AMOUNT                      02021072710213620
                                            #### IGNORE ME ####
REP0047  00469436000000-                                                  *** END OF VSS-110 REPORT ***                                                                       02021072710213620
REP0047  004694360000001REPORT ID:  VSS-110                                         VISANET SETTLEMENT SERVICE                        PAGE:              1                    02021072710213620
REP0047  00469436000000 REPORTING FOR:      1000683144 446019DEBITVX             INTERNATIONAL SETTLEMENT SERVICE                     PROC DATE:   27JUL21                    02021072710213620
REP0047  00469436000000 ROLLUP TO:          1000650391 N26 BASIC DEBIT              SETTLEMENT SUMMARY REPORT                         REPORT DATE: 27JUL21                    02021072710213620
REP0047  00469436000000 FUNDS XFER ENTITY:  1000650391 N26 BASIC DEBIT                                                                                                        02021072710213620
REP0047  004694360000000SETTLEMENT CURRENCY:  USD                                                                                                                             02021072710213620
REP0047  00469436000000-                                                                      CREDIT                     DEBIT                     TOTAL                      02021072710213620
REP0047  00469436000000                                              COUNT                    AMOUNT                    AMOUNT                    AMOUNT                      02021072710213620
REP0047  00469436000000-                                                  *** NO DATA FOR THIS REPORT ***                                                                     02021072710213620
REP0047  00469436000000-                                                  *** END OF VSS-110 REPORT ***                                                                       02021072710213620
dsss
REP0047  004694360000001REPORT ID:  VSS-115                                         VISANET SETTLEMENT SERVICE                        PAGE:              1                    02021072710213620
REP0047  00469436000000 REPORTING FOR:      1000683141 446019DEBITB1             INTERNATIONAL SETTLEMENT SERVICE                     PROC DATE:   27JUL21                    02021072710213620
REP0047  00469436000000 ROLLUP TO:          1000650391 N26 BASIC DEBIT              SRE SETTLEMENT RECAP REPORT                       REPORT DATE: 27JUL21                    02021072710213620
REP0047  00469436000000 FUNDS XFER ENTITY:  1000650391 N26 BASIC DEBIT                                                                                                        02021072710213620
REP0047  004694360000000SETTLEMENT CURRENCY:  USD                                                                                                                             02021072710213620
REP0047  004694360000000                      --------------CREDITS------------- ------------------DEBITS---------- ------------------TOTAL---------------                    02021072710213620
REP0047  00469436000000                                 COUNT             AMOUNT           COUNT             AMOUNT           COUNT               AMOUNT                      02021072710213620
                                                 ##### FIND ME #####
REP0047  00469436000000-                                                  *** END OF VSS-115 REPORT ***                                                                       02021072710213620
REP0047  004694360000001REPORT ID:  VSS-115                                         VISANET SETTLEMENT SERVICE                        PAGE:              1                    02021072710213620
REP0047  00469436000000 REPORTING FOR:      1000683143 446019DEBITV              INTERNATIONAL SETTLEMENT SERVICE                     PROC DATE:   27JUL21                    02021072710213620
REP0047  00469436000000 ROLLUP TO:          1000650391 N26 BASIC DEBIT              SRE SETTLEMENT RECAP REPORT                       REPORT DATE: 27JUL21                    02021072710213620
REP0047  00469436000000 FUNDS XFER ENTITY:  1000650391 N26 BASIC DEBIT                                                                                                        02021072710213620
REP0047  004694360000000SETTLEMENT CURRENCY:  USD                                                                                                                             02021072710213620
REP0047  004694360000000                      --------------CREDITS------------- ------------------DEBITS---------- ------------------TOTAL---------------                    02021072710213620
REP0047  00469436000000                                 COUNT             AMOUNT           COUNT             AMOUNT           COUNT               AMOUNT                      02021072710213620
                                                 ##### FIND ME #####
REP0047  00469436000000-                                                  *** END OF VSS-115 REPORT ***                                                                       02021072710213620
REP0047  004694360000001REPORT ID:  VSS-115                                         VISANET SETTLEMENT SERVICE                        PAGE:              1                    02021072710213620
REP0047  00469436000000 REPORTING FOR:      1000683144 446019DEBITVX             INTERNATIONAL SETTLEMENT SERVICE                     PROC DATE:   27JUL21                    02021072710213620
REP0047  00469436000000 ROLLUP TO:          1000650391 N26 BASIC DEBIT              SRE SETTLEMENT RECAP REPORT                       REPORT DATE: 27JUL21                    02021072710213620
REP0047  00469436000000 FUNDS XFER ENTITY:  1000650391 N26 BASIC DEBIT                                                                                                        02021072710213620
REP0047  004694360000000SETTLEMENT CURRENCY:  USD                                                                                                                             02021072710213620
REP0047  004694360000000                      --------------CREDITS------------- ------------------DEBITS---------- ------------------TOTAL---------------                    02021072710213620
REP0047  00469436000000                                 COUNT             AMOUNT           COUNT             AMOUNT           COUNT               AMOUNT                      02021072710213620
REP0047  00469436000000-                                                  *** NO DATA FOR THIS REPORT ***                                                                     02021072710213620
REP0047  00469436000000-                                                  *** END OF VSS-115 REPORT ***                                                                       02021072710213620

    """

    relevant_reports = [
        report for report in decode_visa_vss_text_file.extract_vs115_reports_from_raw_file(raw_file=test_data)
    ]
    assert len(relevant_reports) == 2
    for report in relevant_reports:
        assert "FIND ME" in report
        assert "#### IGNORE ME ####" not in report
        assert "*** NO DATA FOR THIS REPORT ***" not in report


def test_header_items_split():
    # data is same as in transform job unit test and all the values have been changed
    test_data = """
REP0047  004694360000001REPORT ID:  VSS-115                                         VISANET SETTLEMENT SERVICE                        PAGE:              1                    02021072710213620
                                                           ### HEADER SECTION ###
REP0047  004694360000000SETTLEMENT CURRENCY:  USD                                                                                                                             02021072710213620
REP0047  004694360000000                      --------------CREDITS------------- ------------------DEBITS---------- ------------------TOTAL---------------                    02021072710213620
REP0047  00469436000000                                 COUNT             AMOUNT           COUNT             AMOUNT           COUNT               AMOUNT                      02021072710213620
                                                           ### ITEM SECTION ###
REP0047  004694360000000FINAL SETTLEMENT NET AMOUNT                                                                                           999,999.99DB                    02021072710213620
REP0047  00469436000000-                                                  *** END OF VSS-115 REPORT ***                                                                       02021072710213620

    """
    header, item_section = decode_visa_vss_text_file.split_report_to_header_and_items(report=test_data)
    assert "HEADER SECTION" in header
    assert "HEADER SECTION" not in item_section
    assert "ITEM SECTION" in item_section
    assert "ITEM SECTION" not in header


def test_parse_header_fields():
    # testing decode_visa_vss_text_file.parse_header_fields
    test_data = """
REP0047  004694360000001REPORT ID:  VSS-115                                         VISANET SETTLEMENT SERVICE                        PAGE:              1                    02021072710213620
REP0047  00469436000000 REPORTING FOR:      1000650391 N26 BASIC DEBIT           INTERNATIONAL SETTLEMENT SERVICE                     PROC DATE:   27JUL21                    02021072710213620
REP0047  00469436000000 ROLLUP TO:          1000582411 MARQETA                      SRE SETTLEMENT RECAP REPORT                       REPORT DATE: 27JUL21                    02021072710213620
REP0047  00469436000000 FUNDS XFER ENTITY:  1000650391 N26 BASIC DEBIT                                                                                                        02021072710213620
REP0047  004694360000000SETTLEMENT CURRENCY:  USD                                                                                                                             02021072710213620
    """
    parsed_header = decode_visa_vss_text_file.parse_header_fields(header=test_data)
    assert parsed_header["report_id"] == "VSS-115"
    assert parsed_header["reporting_for"] == "1000650391 N26 BASIC DEBIT"
    assert parsed_header["proc_date"] == date(year=2021, month=7, day=27)
    assert parsed_header["report_date"] == date(year=2021, month=7, day=27)


def test_parse_items():
    # testing  decode_visa_vss_text_file.parse_report_items
    test_data = """
REP0047  00469436000000                                 COUNT             AMOUNT           COUNT             AMOUNT           COUNT               AMOUNT                      02021072710213620
REP0047  004694360000000ACQUIRER TRANSACTIONS                                                                                                                                 02021072710213620
REP0047  004694360000000TOTAL INTERCHANGE                                   0.00                               0.00                                 0.00                      02021072710213620
REP0047  004694360000000PURCHASE                                            0.00           2,000         100,000.00           2,000           100,000.00DB                    02021072710213620
REP0047  00469436000000 QUASI-CASH                                          0.00              50           5,000.55              50             5,000.55DB                    02021072710213620
REP0047  004694360000000FUNDS DISBURSE RC=5310              1               1.11                               0.00               1                 1.11CR                    02019101010164403
REP0047  00469436000000 MERCHANDISE CREDIT                100           7,000.00                               0.00             100             7,000.00CR                    02021072710213620
REP0047  00469436000000 ATM CASH                                            0.00             500         110,000.00             500           110,000.00DB                    02021072710213620
REP0047  00469436000000 ORIGINAL CREDIT                 1,000         144,444.26                               0.00           1,000           144,444.26CR                    02021072710213620
REP0047  00469436000000 DISPUTE FIN                         5             200.11                               0.00               5               200.55CR                    02021072710213620
REP0047  004694360000000FEE COLLECT RC=5160                                 0.00               1               3.00               1                 3.00DB                    02021072710213620
REP0047  004694360000000ABC-XYZ RC=5123                 1,000              10.00               1               3.00               1                 3.00DB                    02021072710213620
REP0047  004694360000000ABC-XYZ RC=0000                 1,000              10.00               1               3.00               1                 3.00DB                    02021072710213620
REP0047  00469436000000 REIMBURSEMENT FEES                              2,000.98                             111.11                             1,529.90CR                    02021072710213620
REP0047  004694360000000TOTAL                           1,000         999,999.99           9,999         999,999.99          99,999           999,999.99DB                    02021072710213620
REP0047  004694360000000FINAL SETTLEMENT NET AMOUNT                                                                                           999,999.99DB                    02021072710213620
REP0047  00469436000000-                                                  *** END OF VSS-115 REPORT ***                                                                       02021072710213620
    """
    parsed_records = decode_visa_vss_text_file.parse_report_items(raw_items=test_data, nullchar="")
    expected_records = [
        {
            "category_name": "ACQUIRER TRANSACTIONS",
            "credit_count": None,
            "credit_amount": None,
            "debit_count": None,
            "debit_amount": None,
            "total_count": None,
            "total_amount": None,
            "total_amount_mark": None,
        },
        {
            "category_name": "TOTAL INTERCHANGE",
            "credit_count": None,
            "credit_amount": 0.00,
            "debit_count": None,
            "debit_amount": 0.00,
            "total_count": None,
            "total_amount": 0.00,
            "total_amount_mark": None,
        },
        {
            "category_name": "PURCHASE",
            "credit_count": None,
            "credit_amount": 0.00,
            "debit_count": 2000,
            "debit_amount": 100000.00,
            "total_count": 2000,
            "total_amount": 100000.00,
            "total_amount_mark": "DB",
        },
        {
            "category_name": "QUASI-CASH",
            "credit_count": None,
            "credit_amount": 0.00,
            "debit_count": 50,
            "debit_amount": 5000.55,
            "total_count": 50,
            "total_amount": 5000.55,
            "total_amount_mark": "DB",
        },
        {
            "category_name": "FUNDS DISBURSE RC=5310",
            "credit_count": 1,
            "credit_amount": 1.11,
            "debit_count": None,
            "debit_amount": 0.00,
            "total_count": 1,
            "total_amount": 1.11,
            "total_amount_mark": "CR",
        },
        {
            "category_name": "MERCHANDISE CREDIT",
            "credit_count": 100,
            "credit_amount": 7000.00,
            "debit_count": None,
            "debit_amount": 0.00,
            "total_count": 100,
            "total_amount": 7000.00,
            "total_amount_mark": "CR",
        },
        {
            "category_name": "ATM CASH",
            "credit_count": None,
            "credit_amount": 0.00,
            "debit_count": 500,
            "debit_amount": 110000.00,
            "total_count": 500,
            "total_amount": 110000.00,
            "total_amount_mark": "DB",
        },
        {
            "category_name": "ORIGINAL CREDIT",
            "credit_count": 1000,
            "credit_amount": 144444.26,
            "debit_count": None,
            "debit_amount": 0.00,
            "total_count": 1000,
            "total_amount": 144444.26,
            "total_amount_mark": "CR",
        },
        {
            "category_name": "DISPUTE FIN",
            "credit_count": 5,
            "credit_amount": 200.11,
            "debit_count": None,
            "debit_amount": 0.00,
            "total_count": 5,
            "total_amount": 200.55,
            "total_amount_mark": "CR",
        },
        {
            "category_name": "FEE COLLECT RC=5160",
            "credit_count": None,
            "credit_amount": 0.00,
            "debit_count": 1,
            "debit_amount": 3.00,
            "total_count": 1,
            "total_amount": 3.00,
            "total_amount_mark": "DB",
        },
        {
            "category_name": "ABC-XYZ RC=5123",
            "credit_count": 1000,
            "credit_amount": 10.00,
            "debit_count": 1,
            "debit_amount": 3.00,
            "total_count": 1,
            "total_amount": 3.00,
            "total_amount_mark": "DB",
        },
        {
            "category_name": "ABC-XYZ RC=0000",
            "credit_count": 1000,
            "credit_amount": 10.00,
            "debit_count": 1,
            "debit_amount": 3.00,
            "total_count": 1,
            "total_amount": 3.00,
            "total_amount_mark": "DB",
        },
        {
            "category_name": "REIMBURSEMENT FEES",
            "credit_count": None,
            "credit_amount": 2000.98,
            "debit_count": None,
            "debit_amount": 111.11,
            "total_count": None,
            "total_amount": 1529.90,
            "total_amount_mark": "CR",
        },
        {
            "category_name": "TOTAL",
            "credit_count": 1000,
            "credit_amount": 999999.99,
            "debit_count": 9999,
            "debit_amount": 999999.99,
            "total_count": 99999,
            "total_amount": 999999.99,
            "total_amount_mark": "DB",
        },
        {
            "category_name": "FINAL SETTLEMENT NET AMOUNT",
            "credit_count": None,
            "credit_amount": None,
            "debit_count": None,
            "debit_amount": None,
            "total_count": None,
            "total_amount": 999999.99,
            "total_amount_mark": "DB",
        },
    ]
    for record in expected_records:
        for parsed_record in parsed_records:
            if record["category_name"] == parsed_record["category_name"]:
                for k, v in parsed_record.items():
                    if v:
                        assert (
                            record[k] == v
                        ), f"{record['category_name']}, key {k} failed. Got: {v}, expected: {record[k]}"
                    else:
                        assert not record[
                            k
                        ], f"{record['category_name']}, key {k} failed. Got: {v}, expected: {record[k]}"
    assert len(parsed_records) == len(expected_records)


def test_value_parser():
    assert decode_visa_vss_text_file.parse_field("0.00", "float", nullchar="") == 0.00
    assert decode_visa_vss_text_file.parse_field("999.99", "float", nullchar="") == 999.99
    assert decode_visa_vss_text_file.parse_field("10", "integer", nullchar="") == 10
    assert decode_visa_vss_text_file.parse_field("", "integer", nullchar="") is None
    assert decode_visa_vss_text_file.parse_field("", "float", nullchar="") is None
