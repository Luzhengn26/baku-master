# Python Standard Library
from pathlib import Path

# Third Party Dependencies
import yaml

AUTOMATION_ROOT_PATH = Path(__file__).parent

# read config
with open(AUTOMATION_ROOT_PATH / "configs/config.yaml", "r", encoding="utf-8") as stream:
    try:
        automation_config = yaml.safe_load(stream)
    except Exception as e:
        raise ValueError(
            f'Error while reading configs as {Path(AUTOMATION_ROOT_PATH, "configs", "config.yaml")}',
            e,
        ) from e
