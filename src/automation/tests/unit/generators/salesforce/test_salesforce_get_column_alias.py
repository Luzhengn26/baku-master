# Python Standard Library

# Third Party Dependencies
import pytest

# Baku Dependencies
from automation.generators.salesforce.salesforce_data_source import SalesforceDataSource


@pytest.mark.parametrize(
    "column_name, expected_alias",
    [
        ("ETL_updated__pc", "salesforce_etl_updated_pc"),
        ("CamelCaseColumn", "camel_case_column"),
        ("snake_case_column", "snake_case_column"),
        ("PascalCaseColumn", "pascal_case_column"),
        ("MixedCASEColumn", "mixed_case_column"),
        ("__DoubleUnderscore", "_double_underscore"),
        ("Column__With__DoubleUnderscores", "column_with_double_underscores"),
        ("ColumnWithNumbers123", "column_with_numbers123"),
        ("Column__With__Special__Chars__", "column_with_special_chars_"),
        ("BusinessHoursId", "business_hours_id"),
        ("sf4twitter__Author_External_Id__c", "sf4twitter_author_external_id_c"),
        ("NVMContactWorld__EmailSentTo__c", "nvm_contact_world_email_sent_to_c"),
        ("AUUID__c", "auuid_c"),
        ("NVMContactWorld__RoutePlanIdentifier__c", "nvm_contact_world_route_plan_identifier_c"),
        ("Processed_Indemnity_Letter_1__c", "processed_indemnity_letter_1_c"),
    ],
)
def test_salesforce_get_column_alias(column_name, expected_alias):
    data_source = SalesforceDataSource(table_name="test_table")
    assert data_source._get_column_alias(column_name) == expected_alias
