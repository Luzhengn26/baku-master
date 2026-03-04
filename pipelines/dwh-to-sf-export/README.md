## Dwh-to-sf-export ##
The `dwh-to-sf-export` folder contains the following pipelines and templates

```bash
└── redshift-account
    ├── account-export-queue.yaml
    │   # Name: DWH_To_Salesforce_Account_Export_Queue
    │   # Description: Collect updates from multiple tables and use a queue to mark rows to be exported to SF.
    ├── dwh-to-sf-account-export-eu-redshift.yaml
    │   # Name: DWH_To_Salesforce_Account_Export_EU_Redshift
    │   # Description: Collect user data from Redshift DWH and export to the Salesforce "Account" object.
    └── templates
        ├── archive_exported_rows.sql.jinja2
        ├── archive_updates_queue.sql.jinja2
        ├── collect_and_enqueue_updates.sql.jinja2
        ├── create_export_log_view.sql.jinja2
        ├── create_queue.sql.jinja2
        ├── eu
        │   ├── collect_account_type_data.sql.jinja2
        │   ├── collect_activity_data.sql.jinja2
        │   ├── collect_and_enqueue_carbonium_account.sql.jinja2
        │   ├── collect_and_enqueue_cmd_users.sql.jinja2
        │   ├── collect_and_enqueue_ddb_overdraft_settings_aud.sql.jinja2
        │   ├── collect_and_enqueue_ferrum_charges.sql.jinja2
        │   ├── collect_and_enqueue_lr_card.sql.jinja2
        │   ├── collect_and_enqueue_manual_updates.sql.jinja2
        │   ├── collect_and_enqueue_user_activities.sql.jinja2
        │   ├── collect_and_enqueue_zirconium_transactions.sql.jinja2
        │   ├── collect_cerium_data.sql.jinja2
        │   ├── collect_cmd_and_monolith_data.sql.jinja2
        │   ├── collect_kyc_data.sql.jinja2
        │   ├── collect_misc_data.sql.jinja2
        │   ├── combine_user_data.sql.jinja2
        │   ├── create_export_table.sql.jinja2
        │   ├── get_export_data.sql.jinja2
        │   └── upsert_to_export_table.sql.jinja2
        ├── get_user_batch.sql.jinja2
        └── switch_queues.sql.jinja2
```

### Pipeline execution queries ###
```SQL
INSERT INTO baku_metadata.pipeline_execution_queue (pipeline_config) VALUES ('./pipelines/dwh-to-sf-export/redshift-account/account-export-queue.yaml');
INSERT INTO baku_metadata.pipeline_execution_queue (pipeline_config) VALUES ('./pipelines/dwh-to-sf-export/redshift-account/dwh-to-sf-account-export-eu-redshift.yaml');
```
