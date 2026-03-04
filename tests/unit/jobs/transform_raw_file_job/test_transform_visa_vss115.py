# Python Standard Library
import uuid
from datetime import datetime, timedelta
from unittest.mock import call, patch

# Third Party Dependencies
from freezegun import freeze_time

# Baku Dependencies
from baku.jobs import TransformRawFileJob
from baku.state import SUCCESS

# freezegun must stay at 1.0.0 for this test to not freeze


@freeze_time("2021-01-28 15:00:15")
def test_transform_vss115(
    root_path,
    metadata_handler,
    secrets_handler,
    catalog_handler,
    env_config,
    logger,
    job_params,
    storage_handler,
    mocker,
):  # noqa: B950
    job_params["params"]["input"]["source_type"] = "text"
    job_params["params"]["input"]["format"] = "visa-vss-115"
    job_params["params"]["input"]["nullchar"] = ""
    job_params["params"]["output"]["header"] = True
    job_params["params"]["input"]["fields"] = [
        "report_id",
        "reporting_for",
        "proc_date",
        "report_date",
        "category_name",
        "credit_count",
        "credit_amount",
        "debit_count",
        "debit_amount",
        "total_count",
        "total_amount",
        "total_amount_mark",
    ]
    job_params["params"]["output"]["fields"] = [
        "report_id",
        "reporting_for",
        "proc_date",
        "report_date",
        "category_name",
        "credit_count",
        "credit_amount",
        "debit_count",
        "debit_amount",
        "total_count",
        "total_amount",
        "total_amount_mark",
        "batch_id",
    ]
    job_params["params"]["destination_path"] = "/csv/v1"
    job = TransformRawFileJob(
        name="test_transform_file_job",
        pipeline_id=str(uuid.uuid4()),
        pipeline_name="test_transform_vss115",
        pipeline_lock_key="test_transform_vss115_test_test",
        params=job_params,
        env_config=env_config,
        secrets_handler=secrets_handler,
        metadata_handler=metadata_handler,
        logger=logger,
        pipeline_base_directory=root_path,
        id=None,
    )

    # Mock handlers to avoid external calls
    job._get_source_handler = lambda *args: storage_handler
    job._get_destination_handler = lambda *args: storage_handler
    job._get_catalog_handler = lambda *args: catalog_handler

    # Simulates one file in the catalog to be processed by the transformer.
    catalog_handler.get_s3_files_to_process = lambda **kwargs: [
        (str(uuid.uuid4()), "n26-test", "raw/v1/objects.txt", "1", None, str(datetime.now() - timedelta(hours=1)), None)
    ]

    # All of the values in the `credit / debit / total` sections have been modified and are not meaningful
    storage_handler.read_data = """REP0047  004694360000001REPORT ID:  VSS-110                                         VISANET SETTLEMENT SERVICE                        PAGE:              1                    02021072710213620
REP0047  00469436000000 REPORTING FOR:      1000683146 446019DEBITPLSX           INTERNATIONAL SETTLEMENT SERVICE                     PROC DATE:   27JUL21                    02021072710213620
REP0047  00469436000000 ROLLUP TO:          1000650391 N26 BASIC DEBIT              SETTLEMENT SUMMARY REPORT                         REPORT DATE: 27JUL21                    02021072710213620
REP0047  00469436000000 FUNDS XFER ENTITY:  1000650391 N26 BASIC DEBIT                                                                                                        02021072710213620
REP0047  004694360000000SETTLEMENT CURRENCY:  USD                                                                                                                             02021072710213620
REP0047  00469436000000-                                                                      CREDIT                     DEBIT                     TOTAL                      02021072710213620
REP0047  00469436000000                                              COUNT                    AMOUNT                    AMOUNT                    AMOUNT                      02021072710213620
REP0047  004694360000000REIMBURSEMENT FEES                                                                                                                                    02021072710213620
REP0047  004694360000000   TOTAL ACQUIRER                                                       0.00                      0.00                      0.00                      02021072710213620
REP0047  00469436000000    TOTAL ISSUER                                                         0.00                      0.45                      0.45DB                    02021072710213620
REP0047  00469436000000    TOTAL OTHER                                                          0.00                      0.00                      0.00                      02021072710213620
REP0047  004694360000000   TOTAL REIMBURSEMENT FEES                                             0.00                      0.45                      0.45DB                    02021072710213620
REP0047  004694360000000VISA CHARGES                                                                                                                                          02021072710213620
REP0047  004694360000000   TOTAL ACQUIRER                                                       0.00                      0.00                      0.00                      02021072710213620
REP0047  00469436000000    TOTAL ISSUER                                                         0.00                      0.00                      0.00                      02021072710213620
REP0047  00469436000000    TOTAL OTHER                                                          0.00                      0.00                      0.00                      02021072710213620
REP0047  004694360000000   TOTAL VISA CHARGES                                                   0.00                      0.00                      0.00                      02021072710213620
REP0047  004694360000000TOTAL                                                                                                                                                 02021072710213620
REP0047  004694360000000   TOTAL ACQUIRER                                                       0.00                      0.00                      0.00                      02021072710213620
REP0047  00469436000000-                                                  *** END OF VSS-110 REPORT ***                                                                       02021072710213620
REP0047  004694360000001REPORT ID:  VSS-115                                         VISANET SETTLEMENT SERVICE                        PAGE:              1                    02021072710213620
REP0047  00469436000000 REPORTING FOR:      1000646262 446019DEBITB1             INTERNATIONAL SETTLEMENT SERVICE                     PROC DATE:   27JUL21                    02021072710213620
REP0047  00469436000000 ROLLUP TO:          1000650391 N26 BASIC DEBIT              SRE SETTLEMENT RECAP REPORT                       REPORT DATE: 27JUL21                    02021072710213620
REP0047  00469436000000 FUNDS XFER ENTITY:  1000650391 N26 BASIC DEBIT                                                                                                        02021072710213620
REP0047  004694360000000SETTLEMENT CURRENCY:  USD                                                                                                                             02021072710213620
REP0047  004694360000000                      --------------CREDITS------------- ------------------DEBITS---------- ------------------TOTAL---------------                    02021072710213620
REP0047  00469436000000                                 COUNT             AMOUNT           COUNT             AMOUNT           COUNT               AMOUNT                      02021072710213620
REP0047  00469436000000-                                                  *** NO DATA FOR THIS REPORT ***                                                                     02021072710213620
REP0047  00469436000000-                                                  *** END OF VSS-115 REPORT ***                                                                       02021072710213620
REP0047  004694360000001REPORT ID:  VSS-115                                         VISANET SETTLEMENT SERVICE                        PAGE:              1                    02021072710213620
REP0047  00469436000000 REPORTING FOR:      1000646263 446019DEBITV              INTERNATIONAL SETTLEMENT SERVICE                     PROC DATE:   27JUL21                    02021072710213620
REP0047  00469436000000 ROLLUP TO:          1000650391 N26 BASIC DEBIT              SRE SETTLEMENT RECAP REPORT                       REPORT DATE: 27JUL21                    02021072710213620
REP0047  00469436000000 FUNDS XFER ENTITY:  1000650391 N26 BASIC DEBIT                                                                                                        02021072710213620
REP0047  004694360000000SETTLEMENT CURRENCY:  USD                                                                                                                             02021072710213620
REP0047  004694360000000                      --------------CREDITS------------- ------------------DEBITS---------- ------------------TOTAL---------------                    02021072710213620
REP0047  00469436000000                                 COUNT             AMOUNT           COUNT             AMOUNT           COUNT               AMOUNT                      02021072710213620
REP0047  00469436000000-                                                  *** NO DATA FOR THIS REPORT ***                                                                     02021072710213620
REP0047  00469436000000-                                                  *** END OF VSS-115 REPORT ***                                                                       02021072710213620
REP0047  004694360000001REPORT ID:  VSS-115                                         VISANET SETTLEMENT SERVICE                        PAGE:              1                    02021072710213620
REP0047  00469436000000 REPORTING FOR:      1000646264 446019DEBITVX             INTERNATIONAL SETTLEMENT SERVICE                     PROC DATE:   27JUL21                    02021072710213620
REP0047  00469436000000 ROLLUP TO:          1000650391 N26 BASIC DEBIT              SRE SETTLEMENT RECAP REPORT                       REPORT DATE: 27JUL21                    02021072710213620
REP0047  00469436000000 FUNDS XFER ENTITY:  1000650391 N26 BASIC DEBIT                                                                                                        02021072710213620
REP0047  004694360000000SETTLEMENT CURRENCY:  USD                                                                                                                             02021072710213620
REP0047  004694360000000                      --------------CREDITS------------- ------------------DEBITS---------- ------------------TOTAL---------------                    02021072710213620
REP0047  00469436000000                                 COUNT             AMOUNT           COUNT             AMOUNT           COUNT               AMOUNT                      02021072710213620
REP0047  00469436000000-                                                  *** NO DATA FOR THIS REPORT ***                                                                     02021072710213620
REP0047  00469436000000-                                                  *** END OF VSS-115 REPORT ***                                                                       02021072710213620
REP0047  004694360000001REPORT ID:  VSS-115                                         VISANET SETTLEMENT SERVICE                        PAGE:              1                    02021072710213620
REP0047  00469436000000 REPORTING FOR:      1000646266 444444DEBITPLSX           INTERNATIONAL SETTLEMENT SERVICE                     PROC DATE:   27JUL21                    02021072710213620
REP0047  00469436000000 ROLLUP TO:          1000650391 N26 BASIC DEBIT              SRE SETTLEMENT RECAP REPORT                       REPORT DATE: 27JUL21                    02021072710213620
REP0047  00469436000000 FUNDS XFER ENTITY:  1000650391 N26 BASIC DEBIT                                                                                                        02021072710213620
REP0047  004694360000000SETTLEMENT CURRENCY:  USD                                                                                                                             02021072710213620
REP0047  004694360000000                      --------------CREDITS------------- ------------------DEBITS---------- ------------------TOTAL---------------                    02021072710213620
REP0047  00469436000000                                 COUNT             AMOUNT           COUNT             AMOUNT           COUNT               AMOUNT                      02021072710213620
REP0047  00469436000000-                                                  *** NO DATA FOR THIS REPORT ***                                                                     02021072710213620
REP0047  00469436000000-                                                  *** END OF VSS-115 REPORT ***                                                                       02021072710213620
REP0047  004694360000001REPORT ID:  VSS-115                                         VISANET SETTLEMENT SERVICE                        PAGE:              1                    02021072710213620
REP0047  00469436000000 REPORTING FOR:      1000650391 N26 BASIC DEBIT           INTERNATIONAL SETTLEMENT SERVICE                     PROC DATE:   27JUL21                    02021072710213620
REP0047  00469436000000 ROLLUP TO:          1000582411 MARQETA                      SRE SETTLEMENT RECAP REPORT                       REPORT DATE: 27JUL21                    02021072710213620
REP0047  00469436000000 FUNDS XFER ENTITY:  1000650391 N26 BASIC DEBIT                                                                                                        02021072710213620
REP0047  004694360000000SETTLEMENT CURRENCY:  USD                                                                                                                             02021072710213620
REP0047  004694360000000                      --------------CREDITS------------- ------------------DEBITS---------- ------------------TOTAL---------------                    02021072710213620
REP0047  00469436000000                                 COUNT             AMOUNT           COUNT             AMOUNT           COUNT               AMOUNT                      02021072710213620
REP0047  004694360000000ACQUIRER TRANSACTIONS                                                                                                                                 02021072710213620
REP0047  004694360000000TOTAL INTERCHANGE                                   0.00                               0.00                                 0.00                      02021072710213620
REP0047  00469436000000 REIMBURSEMENT FEES                                  0.00                               0.00                                 0.00                      02021072710213620
REP0047  00469436000000 VISA CHARGES                                        0.00                               0.00                                 0.00                      02021072710213620
REP0047  004694360000000TOTAL ACQUIRER                                      0.00                               0.00                                 0.00                      02021072710213620
REP0047  004694360000000ISSUER TRANSACTIONS                                                                                                                                   02021072710213620
REP0047  004694360000000PURCHASE                                            0.00           2,000         100,000.00           2,000           100,000.00DB                    02021072710213620
REP0047  00469436000000 QUASI-CASH                                          0.00              50           5,000.55              50             5,000.55DB                    02021072710213620
REP0047  00469436000000 MERCHANDISE CREDIT                100           7,000.00                               0.00             100             7,000.00CR                    02021072710213620
REP0047  00469436000000 ATM CASH                                            0.00             706         110,000.99             500           110,000.00DB                    02021072710213620
REP0047  00469436000000 ORIGINAL CREDIT                 1,000         144,444.26                               0.00           1,000           144,444.26CR                    02021072710213620
REP0047  00469436000000 REVERSALS                          10             200.14               2              50.00               9               250.13CR                    02021072710213620
REP0047  00469436000000 DISPUTE FIN                         5             200.11                               0.00               5               200.55CR                    02021072710213620
REP0047  00469436000000 REIMBURSEMENT FEES                              2,000.98                             111.11                             1,529.90CR                    02021072710213620
REP0047  00469436000000 VISA CHARGES                                        0.00                             100.00                               100.00DB                    02021072710213620
REP0047  004694360000000TOTAL ISSUER                    1,000         999,999.99           9,999         999,991.99          99,999           999,999.99DB                    02021072710213620
REP0047  004694360000000TOTAL                           1,000         999,999.99           9,999         999,999.99          99,999           999,999.99DB                    02021072710213620
REP0047  004694360000000FINAL SETTLEMENT NET AMOUNT                                                                                           999,999.99DB                    02021072710213620
REP0047  00469436000000-                                                  *** END OF VSS-115 REPORT ***                                                                       02021072710213620

    """

    batch_id = str(uuid.uuid4())
    with patch("csv.writer", return_value=storage_handler.writer):
        with patch("uuid.uuid4", return_value=batch_id):
            result_object = job.run()
            assert result_object["state"] == SUCCESS
            assert storage_handler.written_files == [
                f"s3://n26-test/csv/v1/{batch_id}_1611846015000.csv.gz",
            ]
            writer_mock_calls = storage_handler.writer.writerow.mock_calls
            expected_calls = [
                [
                    "report_id",
                    "reporting_for",
                    "proc_date",
                    "report_date",
                    "category_name",
                    "credit_count",
                    "credit_amount",
                    "debit_count",
                    "debit_amount",
                    "total_count",
                    "total_amount",
                    "total_amount_mark",
                    "batch_id",
                ],
                [
                    "VSS-115",
                    "1000650391 N26 BASIC DEBIT",
                    "2021-07-27",
                    "2021-07-27",
                    "DISPUTE FIN",
                    "5",
                    "200.11",
                    "\\N",
                    "0.0",
                    "5",
                    "200.55",
                    "CR",
                    batch_id,
                ],
            ]
            missing_expected_calls = []
            for expected_call in expected_calls:
                call_found = False
                for mock_call in writer_mock_calls:
                    if call(expected_call) == mock_call:
                        call_found = True
                if not call_found:
                    missing_expected_calls.append(expected_call)
            assert len(missing_expected_calls) == 0, f"Missing expected call: {missing_expected_calls}"
