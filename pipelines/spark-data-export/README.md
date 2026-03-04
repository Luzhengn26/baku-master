Spark Data export
===

The pipeline can logically be considered to consist of four different steps:
`data extraction`, `model updates`, `export preparation` and `data export`.

<p align="center">
  <img src="spark_data_export.png"/>
</p>


01 Data Extraction
---

This step will do the following:
  - extract relevant new transactions from Zirconium.
  - extract word lists from the new transactions for the `reference_text`,
    `merchant_name` and `partner_name` columns.
  - extract new users from the new transactions.


02 Model Updates
---

This step will do the following:
  - update allowed_words models for days with new transactions.
  - update frequent_iban models for days with new transactions.
  - create cohort assignments for users if possible.


03 Export Preparation
---

This step will do the following:
  - filter new transactions from users which do not have a cohort assignment yet.
  - apply updated allowed_words and frequent_iban models to new transactions.
  - generate a unique batch identifer for transactions which haven't been added
    to the export queue yet.
  - append transformed transactions together with the batch identifier to the
    export queue.
  - add authorization (AA) date to Presentment (PT) card transactions


04 Data Export
---

This step will export new batches of data to S3.
