## K8s deployment with Helm.

> **TL;DR:**
> This folder holds the Helm files that will be used for deployment in K8s.
> If you wish to deploy something every time, just create a static Helm file.
> If you wish to deploy something only when it's changed, just set the attribute `schedule:` accordingly.

It works as follows.

- Jenkinsfile was configured to read the content of this folder to deploy Baku in K8s.
- Every YAML file under `helm/<region>/<environment>` will be considered valid for deployment.
- Static files commited in this folder will be deployed everytime.
- Files will be dynamically generated during deployment based on changes in the latest commit.
- Files can also be dynamically generated based on an input with pipeline path during deployment.

______________________________

### Generator

The `helm.generator` module is used to dynamically generate Helm files for Baku pipelines.
Usage:

```
# Generates Helm file to deploy a pipeline in Live environment.
python3 -m helm.generator --path=<pipeline_path> --destination=helm/fra/live --environment=live --region=fra
```

```
# Given that src/changes.txt contains a list of files changed recently.
# Generates Helm files to deploy all pipelines with recent changes in Live environment.
python3 -m helm.generator --changelog=src/changes.txt --destination=helm/fra/live --environment=live --region=fra
```

#### K8s Deployment vs K8s CronJobs
The type of deployment will be chosen based on the `schedule` attribute of each pipeline.

- `schedule: "* * * * *"`: When using cron syntax, the pipeline will be deployed as K8s CronJob.
- `schedule: always|continuous`: The keywords `always` and `continuous` will make the pipeline be deployed as K8s Deployment.
