# Third Party Dependencies
import pytest
import yaml
from generator import BAKU_ROOT_PATH
from generator.deployment_helm_file import DeploymentHelmFile
from generator.helm_factory import HelmFactory
from generator.helm_file import HelmFile, find_all_job_types
from generator.job_helm_file import JobHelmFile
from generator.utils import read_yaml
from yaml import Loader


@pytest.mark.parametrize(
    "resources, result_resources",
    [
        (
            {"cpu": 1, "memory": "1Gb"},
            {
                "cpu": 1,
                "memory": "1Gb",
                "memory_request": "1Gi",
                "memory_limit": "8Gi",
                "cpu_request": "1",
                "cpu_limit": "4",
            },
        ),
        (
            {"cpu": "100m", "memory": "20gi"},
            {
                "cpu": "100m",
                "memory": "20gi",
                "memory_request": "20Gi",
                "memory_limit": "160Gi",
                "cpu_request": "100m",
                "cpu_limit": "400m",
            },
        ),
    ],
)
def test_helm_resources(resources, result_resources):
    resources = HelmFile(pipeline_path="", environment="live", region="fra")._configure_resources(resources=resources)
    assert resources == result_resources


def test_get_envs_for_pipeline(get_test_cronjob_path):
    config = HelmFile(pipeline_path=get_test_cronjob_path, environment="dev", region="fra")._get_config_for_pipeline()
    assert config.get("BAKU_DB_USER") is not None
    assert config.get("BAKU_DB_PASSWORD") is not None


def test_helm_find_all_job_types(get_test_cronjob_path):
    pipeline_config = read_yaml(get_test_cronjob_path)
    types = find_all_job_types(pipeline_config)
    assert len(types) == 1
    assert "RunSqlJob" in types


# Validate that each Kubernetes object type is generated as a valid Helm values file
@pytest.mark.parametrize(
    "expected_results",
    [
        {
            "live": {
                "schedule": "0 0 0 * *",
                "resources": {"memoryRequest": "256Mi", "memoryLimit": "2048Mi", "cpuRequest": 1, "cpuLimit": 4},
            },
            "staging": {
                "schedule": "0 0 * * *",
                "resources": {"memoryRequest": "64Mi", "memoryLimit": "1Gi", "cpuRequest": 1, "cpuLimit": 4},
            },
            "dev": {
                "schedule": "0 0 * * 0",
                "resources": {"memoryRequest": "64Mi", "memoryLimit": "1Gi", "cpuRequest": 1, "cpuLimit": 4},
            },
        }
    ],
)
def test_create_cronjob_helm_file(get_test_cronjob_path, expected_results):
    pipeline_config = read_yaml(BAKU_ROOT_PATH / get_test_cronjob_path)
    regions = pipeline_config.get("regions", ["fra"])
    schedule = pipeline_config.get("schedule")
    envs = pipeline_config.get("environments")

    for env in envs:
        helm_file = HelmFactory.build(get_test_cronjob_path, env, regions[0], schedule)
        assert isinstance(helm_file, JobHelmFile)

        # validate it's a valid yaml and has helm specific parameters
        helm_output = helm_file.render_yaml(pipeline_config)
        out = yaml.load(helm_output, Loader=Loader)

        assert out.get("name") == "baku"
        assert out.get("nameSuffix").startswith("debugging-demo")
        assert out.get("imageName") == "baku-v2"
        assert out.get("schedule") == expected_results[env]["schedule"]
        assert "bash" in out.get("command")
        assert "/app/k8s_cronjob.sh" in out.get("arguments")

        # validate resources
        assert out.get("memoryRequest") == expected_results[env]["resources"]["memoryRequest"]
        assert out.get("memoryLimit") == expected_results[env]["resources"]["memoryLimit"]
        assert out.get("cpuRequest") == expected_results[env]["resources"]["cpuRequest"]
        assert out.get("cpuLimit") == expected_results[env]["resources"]["cpuLimit"]
        assert out.get("kafka") == {"enabled": False, "format": "pem"}
        assert out.get("arguments") is not None


def test_create_deployment_helm_file(get_test_deployment_path):
    pipeline_config = read_yaml(BAKU_ROOT_PATH / get_test_deployment_path)
    envs = pipeline_config.get("environments", ["live"])
    regions = pipeline_config.get("regions", ["fra"])
    schedule = pipeline_config.get("schedule")

    helm_file = HelmFactory.build(get_test_deployment_path, envs[0], regions[0], schedule)
    assert isinstance(helm_file, DeploymentHelmFile)

    # validate it's a valid yaml and has helm specific parameters
    helm_output = helm_file.render_yaml(pipeline_config)
    out = yaml.load(helm_output, Loader=Loader)

    assert out.get("name") == "baku"
    assert out.get("nameSuffix").startswith("debugging-demo-deployment") is True
    assert out.get("imageName") == "baku-v2"
    assert out.get("schedule") is None  # K8s Deployment has no schedule
    assert "bash" in out.get("command")
    assert "/app/k8s_pipeline.sh" in out.get("arguments")

    # validate resources
    assert out.get("memoryRequest") == "5Gi"
    assert out.get("memoryLimit") == "40Gi"
    assert out.get("cpuRequest") == 4
    assert out.get("cpuLimit") == 16
    assert out.get("kafka") == {"enabled": False, "format": "pem"}
    assert out.get("arguments") is not None


def test_skip_helm_file_creation(get_test_no_schedule_path):
    pipeline_config = read_yaml(BAKU_ROOT_PATH / get_test_no_schedule_path)
    envs = pipeline_config.get("environments", ["live"])
    regions = pipeline_config.get("regions", ["fra"])
    schedule = pipeline_config.get("schedule")

    helm_file = HelmFactory.build(get_test_no_schedule_path, envs[0], regions[0], schedule)
    assert helm_file is None
