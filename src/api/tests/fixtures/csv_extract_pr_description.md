### :dependabot: Baku API
Endpoint: _[https://tz2-baku-live.tech26.de/docs#/default/csv_extract_automation_csv_extract_post](https://tz2-baku-live.tech26.de/docs#/default/csv_extract_automation_csv_extract_post)_ :robot:

### :gem: Summary
Pipeline Name: Import_Tester_Data
:bust_in_silhouette: Requested by: requester@n26.com
:bust_in_silhouette: Owner: owner@n26.com

### :butterfly: Tasks To Complete
- [ ] If you expect large files then adjust the `max_records_per_batch` parameter in the `import-to-redshift` to match the maximum number of records in file. :floppy_disk: .
- [ ] Update `docs.yaml` with the description of the new data asset and its columns. :memo: .
- [ ] Review data types in the table definition. **Must conform to actual data** :eyeglasses: .
- [ ] Review columns in the public view definition. **Must exclude PII** :waxing_gibbous_moon: .

_**Important**: Make sure the commit message has a prefix with the related Jira ticket :bookmark: ._

### :chart_with_downwards_trend: Monitoring Dashboard
[Baku Pipeline Monitoring - CSV Imports](https://metabase-main.tech26.de/dashboard/247-baku-csv-imports?pipeline_name=Import_Tester_Data)
