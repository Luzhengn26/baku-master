# Python Standard Library
from dataclasses import dataclass

from .helm_file import BAKU_ROOT_PATH, HelmFile


@dataclass
class DeploymentHelmFile(HelmFile):
    @property
    def _template_path(self):
        return BAKU_ROOT_PATH / "helm/generator/templates/deployment_helm_file_template.yaml"
