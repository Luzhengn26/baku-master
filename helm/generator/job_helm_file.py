# Python Standard Library
from dataclasses import dataclass

from . import BAKU_ROOT_PATH
from .helm_file import HelmFile


@dataclass
class JobHelmFile(HelmFile):
    active_deadline_seconds: str = "7200"
    ttl_seconds_after_finished: str = "900"
    starting_deadline_seconds: str = "180"
    backoffLimit: str = "0"

    @property
    def _template_path(self):
        return BAKU_ROOT_PATH / "helm/generator/templates/job_helm_file_template.yaml"
