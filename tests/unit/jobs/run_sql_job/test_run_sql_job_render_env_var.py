# Python Standard Library
import os


def test_run_sql_job_render_env_var(run_sql_job):
    run_sql_job.params["params"] = {
        "sql_template_paths": [
            "template_with_environment_variable.sql.jinja2",
        ],
        "template_variables": {"env_var__current_env_name": "N26_ENV"},
    }

    run_sql_job._parse_input()

    assert run_sql_job.template_variables["env_var__current_env_name"] == os.getenv("N26_ENV")
    assert run_sql_job.rendered_sql_template == f"""SELECT '{os.getenv("N26_ENV")}' AS environment_name\n"""
