# Python Standard Library
from datetime import datetime, timedelta

# Third Party Dependencies
from airflow import DAG
from airflow.providers.cncf.kubernetes.operators.pod import KubernetesPodOperator
from kubernetes.client import models as k8s

default_args = {
    "owner": "test_team",
    "depends_on_past": False,
    "start_date": datetime(2025, 1, 1),
    "retries": 2,
    "retry_delay": timedelta(seconds=10),
    "provide_context": True,
}

kube_config_path = "/usr/local/airflow/dags/kubeconfig.yaml"

with DAG(
    "Test_Pipeline",
    default_args=default_args,
    schedule="0 12 * * *",
    catchup=False,
    max_active_runs=1,
    description="""Test pipeline for DAG generation
[Source pipeline: https://github.com/n26/baku/blob/master/fixtures/test_pipeline/test_pipeline.yaml]
""",
    tags=["baku", "test", "import", "airflow", "fra", "live"],
) as dag:
    pod_run = KubernetesPodOperator(
        namespace="baku",
        image="artifactory.cd-tech26.de/docker-n26/n26/baku-v2:latest",
        cmds=[
            "/bin/sh",
            "-c",
        ],
        # TODO: Rename k8s_cronjob.sh after cronjob deprecation is complete
        arguments=["bash /app/k8s_cronjob.sh fixtures/test_pipeline/test_pipeline.yaml live fra"],
        labels={"app": "baku-v2"},
        name="baku-test-pipeline",
        task_id="test-pipeline",
        get_logs=True,
        log_events_on_failure=True,
        is_delete_operator_pod=True,
        in_cluster=False,
        reattach_on_restart=True,
        env_vars={
            "BAKU_DB_USER": "vault:databases/data/psql/DWH_realtime/baku/admin#user",
            "BAKU_DB_PASSWORD": "vault:databases/data/psql/DWH_realtime/baku/admin#password",
        },
        container_resources=k8s.V1ResourceRequirements(
            requests={
                "cpu": "100m",
                "memory": "128Mi",
            },
            limits={
                "cpu": "400m",
                "memory": "1024Mi",
            },
        ),
        startup_timeout_seconds=300,
        active_deadline_seconds=7200,
        on_finish_action="delete_pod",
        config_file=kube_config_path,
        dag=dag,
    )

    pod_run
