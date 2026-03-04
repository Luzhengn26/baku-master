# Python Standard Library
from unittest.mock import Mock

# Third Party Dependencies
import pytest

"""
The following test cases cover the scenarios of PostgreSQLHandler using labels.
They are mainly focused in testing if the query is correctly formatted with label and,
of course, if the results of the query are correct.
It's hard to test both cases at the same time, so there are two different test cases
with similar imput to cover the requirements.

The fixture 'redshift_dwh' is an instance of PostgreSQLHandler so it works well for the tests.
"""


@pytest.mark.parametrize(
    "query,labels,expected_results",
    [
        ("INSERT INTO copy_table(id, field_1) VALUES(1, 'test_insert');", {"team": "dwh"}, []),
        (
            "INSERT INTO copy_table(id, field_1) VALUES(2, 'test_select'); SELECT * FROM copy_table;",
            {"team": "dwh"},
            [[(2, "test_select", None, None)]],
        ),
    ],
)
def test_results_of_queries_with_labels(query, labels, expected_results, redshift_dwh, setup_and_reset_db) -> None:
    redshift_dwh.update_labels(**labels)
    with setup_and_reset_db(redshift_dwh, schema="public"):
        results = list(redshift_dwh.execute(query))
        assert results == expected_results


@pytest.mark.parametrize(
    "query,labels,expected_query",
    [
        (
            "INSERT INTO copy_table(id, field_1) VALUES(1, 'test_insert');",
            {"team": "dwh"},
            '-- {"team": "dwh"} \nINSERT INTO copy_table(id, field_1) VALUES(1, \'test_insert\');',
        ),
        (
            "INSERT INTO copy_table(id, field_1) VALUES(2, 'test_select'); SELECT * FROM copy_table;",
            {"team": "dwh"},
            '-- {"team": "dwh"} \nINSERT INTO copy_table(id, field_1) VALUES(2, \'test_select\'); SELECT * FROM copy_table;',
        ),
    ],
)
def test_usage_of_labels(query, labels, expected_query, redshift_dwh) -> None:
    fake_conn = Mock()
    fake_cursor = Mock()
    fake_conn.cursor = lambda **kwargs: fake_cursor
    redshift_dwh.connection = fake_conn

    redshift_dwh.update_labels(**labels)
    redshift_dwh.execute(query)
    fake_cursor.execute.assert_called_with(expected_query, vars=None)
