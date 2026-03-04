def test_templates_ordering(run_sql_job):

    run_sql_job.params["params"] = {
        "sql_template_paths": [
            "templates/create_table.sql.jinja2",
            "create_view.sql.jinja2",
        ]
    }

    run_sql_job._parse_input()

    assert run_sql_job.sql_template_paths == [
        "templates/create_table.sql.jinja2",
        "create_view.sql.jinja2",
    ]


def test_templates_ordering_with_wildcard(run_sql_job):
    run_sql_job.params["params"] = {
        "sql_template_paths": [
            "create_view.sql.jinja2",
            "templates/create_*.sql.jinja2",
        ]
    }

    run_sql_job._parse_input()

    assert run_sql_job.sql_template_paths == [
        "create_view.sql.jinja2",
        "templates/create_table.sql.jinja2",
    ]
