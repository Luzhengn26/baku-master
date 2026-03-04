# Python Standard Library
from pathlib import Path
from typing import Optional

from .deployment_helm_file import DeploymentHelmFile
from .helm_file import HelmFile
from .job_helm_file import JobHelmFile


class HelmFactoryError(Exception):
    pass


class HelmFactory:
    """
    Simple wrapper to return an instance of HelmFile for a given pipeline.
    If a pipeline has an applied schedule, it will be handled as job, otherwise as deployment.
    """

    @classmethod
    def build(cls, pipeline_path: Path, environment: str, region: str, schedule: Optional[str]) -> HelmFile:
        if not schedule:
            print(f"Warning! Pipeline {pipeline_path} don't have a schedule, hence skipping ...!")
            return

        schedule = schedule.strip().lower()
        if "always" in schedule or "continuous" in schedule:
            return DeploymentHelmFile(str(pipeline_path), environment, region, schedule)
        else:
            return JobHelmFile(str(pipeline_path), environment, region, schedule)
