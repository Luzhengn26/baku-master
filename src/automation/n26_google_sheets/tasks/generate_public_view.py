"""Generate public view."""

# Python Standard Library
from pathlib import Path

# Baku Dependencies
from api.logger import get_logger
from automation.utils import render_template

logger = get_logger("api")


def generate_public_view(table: str, template_params: dict, pipeline_directory: Path):
    output_file = Path(
        pipeline_directory,
        f"create_public_gsheets_{table}_view.sql.jinja2",
    )

    render_template("create_public_view.sql.jinja2", template_params, output_file)
    logger.info(f"[SUCCESS] Generated public view template at {output_file}")

    return output_file
