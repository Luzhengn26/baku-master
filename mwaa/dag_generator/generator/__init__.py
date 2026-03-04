# Python Standard Library
from pathlib import Path

BAKU_ROOT_PATH = Path(__file__).parents[3]
BAKU_GITHUB_REPO = "https://github.com/n26/baku/blob/master/"
BAKU_IMAGE_NAME = "artifactory.cd-tech26.de/docker-n26/n26/baku-v2"

DEFAULT_CPU_REQUEST = "300m"
DEFAULT_MEMORY_REQUEST = "256Mi"
DEFAULT_CPU_LIMIT = "1200m"  # 4x CPU request
DEFAULT_MEMORY_LIMIT = "512Mi"
