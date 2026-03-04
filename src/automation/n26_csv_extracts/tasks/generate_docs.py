"""Generate public view."""

# Python Standard Library
from pathlib import Path

# Third Party Dependencies
import yaml

# Baku Dependencies
from api.logger import get_logger
from automation.constants import DOC_FILE_NAME

logger = get_logger("api")


def generate_docs(asset_name: str, column_descriptions: dict, pipeline_directory: Path) -> str:
    """Generate docs file for the asset.
    Args:
        asset_name (str): Name of the asset.
        column_descriptions (dict): Dictionary with column names as keys and their descriptions as values.
        pipeline_directory (Path): Path to the pipeline directory where the docs file will be created.

    Returns:
        str: Path to the generated docs file.
    """
    docs_file_path = pipeline_directory / DOC_FILE_NAME
    docs_dict = {
        "name": asset_name,
        "description": "",
        "columns": [
            {
                "name": col,
                "description": description,
            }
            for col, description in column_descriptions.items()
        ],
    }
    with open(docs_file_path, "w", encoding="utf-8") as docs_file:
        yaml.dump(docs_dict, docs_file, sort_keys=False)

    return str(docs_file_path)
