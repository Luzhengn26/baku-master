# Python Standard Library
from pathlib import Path

# Third Party Dependencies
from jinja2 import Template


def get_pull_request_description(template_filename: str, **kwargs):
    """
    Render the template provided according to the parameters provided,
        and returns it
    """
    with open(
        Path(__file__).parent / "templates" / template_filename,
        encoding="utf-8",
    ) as f:
        template = Template(f.read())
        return template.render(kwargs)
