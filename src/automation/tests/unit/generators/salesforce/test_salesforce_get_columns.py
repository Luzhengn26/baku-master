# Python Standard Library
from unittest.mock import patch

# Baku Dependencies
from automation.generators.salesforce.salesforce_data_source import SalesforceDataSource


@patch("automation.generators.salesforce.salesforce_data_source.SalesforceDataSource.source_exists", return_value=True)
@patch("automation.generators.salesforce.salesforce_data_source.SalesforceDataSource._probe_salesforce_columns")
def test_get_columns_success(mocked_probe_salesforce_columns, mocked_source_exists):
    """
    E2E test of the function get_columns function.
    First and second column would result in identical alias, therefore their alias is set to alias#OriginalColumn__Name
    Third column is a happy day scenario
    Fourth column gets ignored as it's of urn type
    """

    salesforce_data_source = SalesforceDataSource(table_name="TestTable")

    mocked_probe_salesforce_columns.return_value = [
        {"name": "Column_Abc", "soapType": "xsd:string", "length": 255, "label": "Column Abc"},
        {"name": "Column__Abc", "soapType": "xsd:int", "length": 10, "label": "Column Abc"},
        {"name": "RegularColumn", "soapType": "xsd:int", "length": 10, "label": "Regular Column"},
        {"name": "Column999", "soapType": "urn:Composite", "length": 10, "label": "Column 999"},
    ]

    columns = salesforce_data_source.get_columns()

    assert len(columns) == 3
    assert columns[0]["column_name"] == "Column_Abc"
    assert columns[0]["column_alias"] == "column_abc#Column_Abc"
    assert columns[0]["column_type"] == "VARCHAR(331)"
    assert columns[0]["column_description"] == "Column Abc"

    assert columns[1]["column_name"] == "Column__Abc"
    assert columns[1]["column_alias"] == "column_abc#Column__Abc"
    assert columns[1]["column_type"] == "INT"
    assert columns[1]["column_description"] == "Column Abc"

    assert columns[2]["column_name"] == "RegularColumn"
    assert columns[2]["column_alias"] == "regular_column"
    assert columns[2]["column_type"] == "INT"
    assert columns[2]["column_description"] == "Regular Column"
