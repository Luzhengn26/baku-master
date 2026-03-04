"""Common module for automation."""

# Python Standard Library
import hashlib
import os
import pathlib
import random

# Third Party Dependencies
import jinja2
import yaml

# region mapping
region_mapping = {
    "fra": "eu",
    "ore": "us",
}

# default sql template file
jinja_prefix = "create"
jinja_suffix = "table"

# basic column types with encoding
TYPE_MAPPING_DICT = {
    "text": "VARCHAR(256)",
    "bool": "BOOLEAN",
    "numeric": "NUMERIC(32, 16)",
    "int": "INT",
    "bigint": "BIGINT",
    "date": "DATE",
    "timestamp": "TIMESTAMP WITH TIME ZONE",
}


class YamlDumper(yaml.Dumper):
    def increase_indent(self, flow=False, indentless=False):
        return super().increase_indent(flow, False)

    def write_line_break(self, data=None):
        super().write_line_break(data)
        if len(self.indents) == 2:
            super().write_line_break()


app_root_path = pathlib.Path(__file__).absolute().parents[1]


def generate_pipeline_config(
    path_params,
    template_params,
    old_audit_log: bool = False,
    root_path: pathlib.Path | None = None,
    pipeline_template: str | None = "pipeline.yaml.jinja2",
):
    # Sideeffect from refactoring of using pipeline_template function parameter
    # instead of base_pipeline. Doing damage control as scope of this function
    # ~ generate_pipeline_config has already been exceeded
    base_pipeline = True if pipeline_template == "base_pipeline.yaml.jinja2" else False

    """Generate Pipeline config."""
    # get directory specific params
    sub_directory = path_params["sub_directory"]
    yaml_file = path_params["yaml_file"]
    jinja_file = None if base_pipeline is True else path_params["jinja_file"]
    entry_type = path_params["entry_type"]
    root_path = app_root_path if root_path is None else root_path

    # create pipeline dir
    pipelines_directory = os.path.join(root_path, "pipelines", entry_type)
    pipeline_directory = os.path.join(pipelines_directory, f"{sub_directory}")
    os.makedirs(pipeline_directory, exist_ok=True)
    print(f"[SUCCESS] Created folder {pipeline_directory}")

    path_prefix = ""
    if old_audit_log:
        path_prefix = "old_audit_log"

    # create pipeline config
    pipeline_config = os.path.join(pipeline_directory, f"{yaml_file}.yaml")

    render_template(
        os.path.join(path_prefix, pipeline_template),
        template_params,
        pipeline_config,
    )
    print(f"[SUCCESS] Created pipeline config {pipeline_config}")

    # create sql/jinja config
    table_ddl = None
    if not base_pipeline:
        table_ddl = os.path.join(pipeline_directory, f"{jinja_file}.sql.jinja2")
        render_template(os.path.join(path_prefix, "table.sql.jinja2"), template_params, table_ddl)
        print(f"[SUCCESS] Created table DDL {table_ddl}")

    return {
        "pipeline_directory": pipeline_directory,
        "pipeline_config": pipeline_config,
        "table_ddl": table_ddl,
    }


def generate_crontab_entry(cron_params):
    """Generate crontab entry."""
    # get inputs
    frequency = cron_params["frequency"]

    # cron time
    # if the pipeline runs every x mins then hour should be * (means every hour every x mins)
    # if the pipeline runs every x hours then min should be 0 (means every hour at 0th minute rather than every minute)
    hour = "/".join(["*", frequency.get("hour", "0")]) if frequency.get("hour") else "*"
    if frequency.get("minute"):
        frequency = int(frequency.get("minute", "0"))
        scattered_minute = random.randint(0, frequency - 1)
        minute = f"{scattered_minute}-59/{frequency}"
    else:
        minute = "0"
    cron_entry = f"{minute} {hour} * * *"
    return cron_entry


def get_offseted_hourly_cron_entry(pipeline_name: str, interval: int) -> str:
    """
    Returns an every {interval} minute crontab entry with a deterministic offset based on the string entry.
    Recommended is pipeline name.

    Note, cron doesn't wrap around the clock, so the interval should divide 60 without remainder
    """
    offset = int(hashlib.md5(pipeline_name.encode("utf-8")).hexdigest(), 16) % interval
    cron_entry = f"{offset}-59/{interval} * * * *"

    return cron_entry


def get_path_variables(database, table_name):
    """Produce paths for pipeline config."""
    sub_directory = "/".join(filter(None, [database, table_name.replace("_", "-")]))
    yaml_file = "-".join(filter(None, [database, table_name.replace("_", "-")]))
    jinja_file = "_".join(filter(None, [jinja_prefix, database, table_name, jinja_suffix]))
    return sub_directory, yaml_file, jinja_file


def get_template_env(entry_type):
    """Get env variables from template."""
    module_name = entry_type.replace("-", "_")
    script_directory = pathlib.Path(__file__).parent.absolute().joinpath(module_name)
    template_loader = jinja2.FileSystemLoader(searchpath=os.path.join(script_directory, "templates"))
    template_env = jinja2.Environment(loader=template_loader)
    return template_env


def render_template(template_name, params, output_file):
    """Render template."""
    template_env = get_template_env(params["entry_type"])
    template = template_env.get_template(template_name)
    output = template.render(**params)
    with open(output_file, "w") as f:
        f.write(output)
        if not output.endswith("\n"):
            f.write("\n")


def render_ddl(template_params):
    """Render DDL from templates."""
    pipeline_file = template_params["pipeline_config"]
    with open(pipeline_file, "r") as f:
        pipeline_conf = yaml.safe_load(f)

    sql_template_paths = pipeline_conf["jobs"]["create-table"]["params"]["sql_template_paths"]

    sql_template_string = ""
    for base_template_path in sql_template_paths:
        template_path = pathlib.Path(pipeline_file).parent.absolute().joinpath(base_template_path)
        with open(template_path, "r") as f:
            template_content = f.read()
        sql_template_string += template_content
        sql_template_string += "\n\n"

    sql_template = jinja2.Template(sql_template_string)

    region = template_params["region"]
    config_name = f"config_live_{region}.yaml"
    env_config_file = os.path.join(pathlib.Path(__file__).absolute().parents[1], "configs", config_name)
    with open(env_config_file, "r") as f:
        env_config = yaml.safe_load(f)

    template_variables = pipeline_conf["jobs"]["create-table"]["params"]["template_variables"]
    service_name = pipeline_conf["jobs"]["create-table"]["database"]["service_name"]
    template_variables["default_owner"] = env_config["services"][service_name]["default_owner"]

    return sql_template.render(template_variables)
