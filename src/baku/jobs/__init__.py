# isort: off

from .job_interface import JobInterface

# isort: on

# Baku Dependencies
from baku.jobs.extract_dynamodb_table import ExtractDynamoDBTableJob
from baku.jobs.extract_google_sheets_job import ExtractGoogleSheetsJob
from baku.jobs.extract_kafka_topic_job import ExtractKafkaTopicJob
from baku.jobs.extract_postgresql_table import ExtractPostgreSQLAuditLogJob, ExtractPostgreSQLTableJob
from baku.jobs.extract_qualtrics_response import ExtractQualtricsResponseJob
from baku.jobs.redshift_manage_groups_job import RedshiftManageGroupsJob
from baku.jobs.redshift_manage_tables_access_job import RedshiftManageTablesAccessJob
from baku.jobs.redshift_varchar_length_monitoring import (
    RedshiftVarcharLengthExtensionJob,
    RedshiftVarcharLengthReductionJob,
)
from baku.jobs.transform_raw_file import TransformRawFileJob

from .alter_redshift_table_job import AlterRedshiftTableJob
from .copy_file_to_iceberg import CopyFileToIcebergJob
from .copy_file_to_postgresql_job import CopyFileToPostgresqlJob
from .copy_file_to_redshift_job import CopyFileToRedshiftJob
from .export_to_salesforce_job import ExportToSalesforceJob
from .extract_file_job import ExtractFileJob
from .extract_jira_reports_job import ExtractJiraReportsJob
from .extract_khoros_care_reports_job import ExtractKhorosCareReportJob
from .extract_kinesis_stream_job import ExtractKinesisStreamJob
from .extract_live_person_reports_job import ExtractLivePersonReportJob
from .extract_mssql_table_job import ExtractMSSQLTableJob
from .extract_mysql_table_job import ExtractMySQLTableJob
from .extract_salesforce_table_job import ExtractSalesforceTableJob
from .extract_stripe_reports_job import ExtractStripeReportsJob
from .extract_workday_report_job import ExtractWorkdayReportJob
from .extract_ziphq_job import ExtractZiphqJob
from .rdb_to_kvs_export_job import RdbToKvsExportJob
from .redshift_to_file_export_job import RedshiftToFileExportJob
from .redshift_vacuum_job import RedshiftVacuumJob
from .run_sql_job import RunSqlJob

# list of all jobs made public by the module.
# also used for generating the list of public schemas.
all_jobs = [
    RedshiftVacuumJob,
    RunSqlJob,
    RdbToKvsExportJob,
    ExtractKinesisStreamJob,
    ExportToSalesforceJob,
    CopyFileToRedshiftJob,
    ExtractMySQLTableJob,
    ExtractMSSQLTableJob,
    RedshiftToFileExportJob,
    AlterRedshiftTableJob,
    ExtractStripeReportsJob,
    ExtractJiraReportsJob,
    ExtractGoogleSheetsJob,
    ExtractPostgreSQLTableJob,
    ExtractPostgreSQLAuditLogJob,
    TransformRawFileJob,
    ExtractFileJob,
    RedshiftManageGroupsJob,
    ExtractSalesforceTableJob,
    CopyFileToPostgresqlJob,
    CopyFileToIcebergJob,
    ExtractQualtricsResponseJob,
    RedshiftManageTablesAccessJob,
    ExtractKafkaTopicJob,
    RedshiftVarcharLengthExtensionJob,
    RedshiftVarcharLengthReductionJob,
    ExtractDynamoDBTableJob,
    ExtractKhorosCareReportJob,
    ExtractWorkdayReportJob,
    ExtractLivePersonReportJob,
    ExtractZiphqJob,
]

# only add this as a public schema for now, for the POC
all_job_schemas = {job.type: job.schema for job in all_jobs}

__all__ = ["JobInterface", *[job.__name__ for job in all_jobs]]
