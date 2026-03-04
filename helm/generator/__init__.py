# Python Standard Library
from pathlib import Path

BAKU_ROOT_PATH = Path(__file__).parents[2]
ENV_VARIABLES = {
    "fra": {
        "live": BAKU_ROOT_PATH / "configs/envs_live_fra.yaml",
        "dev": BAKU_ROOT_PATH / "configs/envs_dev_fra.yaml",
        "staging": BAKU_ROOT_PATH / "configs/envs_staging_fra.yaml",
    }
}
ENV_CONFIGS = {
    "fra": {
        "live": BAKU_ROOT_PATH / "configs/config_live_fra.yaml",
        "dev": BAKU_ROOT_PATH / "configs/config_dev_fra.yaml",
        "staging": BAKU_ROOT_PATH / "configs/config_staging_fra.yaml",
    }
}
METADATA_SERVICE = ["baku_db"]

DEFAULT_CPU_REQUEST = "1"
DEFAULT_RAM_REQUEST = "64Mi"
DEFAULT_CPU_LIMIT = "4"
DEFAULT_RAM_LIMIT = "1Gi"

DEV_SCHEDULE = "0 0 * * 0"
STG_SCHEDULE = "0 0 * * *"
