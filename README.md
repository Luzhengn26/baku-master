[![Baku CI Workflow](https://github.com/n26/baku/actions/workflows/baku-ci-workflow.yaml/badge.svg)](https://github.com/n26/baku/actions/workflows/baku-ci-workflow.yaml)

# Baku 2.0

N26's ETL framework.

<p align="center">
  <img src="static/baku.png" width="650" height="500"/>
</p>

<p align="center">
    <a href="https://chat.google.com/room/AAAA14n6rC0?cls=7">
    <img src="static/gchat.png" width="16" height="16">
    </a>
    -|-
    <a href="https://opensearch-live-fra.tech26.de/" target="_blank">
    <img src="static/opensearch.png" width="16" height="16">
    </a>
    -|-
    <a href="https://sonarqube-default-fra.tech26.de/dashboard?id=baku"
    target="_blank">
    <img src="static/sonarqube.png" width="16" height="16">
    </a>
    -|-
    <a href="https://jenkins-default-fra.tech26.de/blue/organizations/jenkins/data%2Fbaku/activity/" target="_blank">
    <img src="static/jenkins.png" width="14" height="18">
    </a>
    -|-
    <a href="https://metabase-product.tech26.de/dashboard/373" target="_blank">
    <img src="static/metabase.png" width="16" height="18">
    </a>
    -|-
    <a href="https://number26-jira.atlassian.net/wiki/spaces/DATA/pages/1621951035/Baku" target="_blank">
    <img src="static/confluence.png" width="16" height="16">
    </a>
    -|-
    <a href="https://dashboard.backend.tech26.de/#/workloads?namespace=baku" target="_blank">
    <img src="static/k8s-logo.png" width="18" height="18">
    </a>
    -|-
    <a href="https://n26eu.datadoghq.com/dashboard/u2x-dpk-aup/baku-detailed-resource-usage" target="_blank">
    <img src="static/datadog.png" width="17" height="17">
    </a>
</p>

## Table of Contents

- [Baku 2.0](#baku-20)
  - [Table of Contents](#table-of-contents)
  - [Introduction to Baku](#introduction-to-baku)
  - [Prerequisites](#prerequisites)
  - [Setup](#setup)
  - [Running Pipelines](#run-pipelines)
  - [Debugging](#debugging)
  - [Linting](#linting)
  - [Formatting](#formatting)
  - [Using the CLI](#using-the-cli)
  - [Using pre-commit hooks](#using-pre-commit-hooks)
  - [Dependency Management](#dependency-management)
  - [Baku Frontend](#baku-frontend)
  - [Versioning](#versioning)
  - [Deploying](#deploying)
  - [Observability](#observability)
    - [Logs](#logs)
    - [Notifications](#notifications)
  - [Contributing](#contributing)
  - [To be implemented soon™️](#to-be-implemented-soon™️)
  - [FAQ](#faq)

## Introduction to Baku

Baku is the N26 ETL framework intended for self-service data pipeline creation, execution and management. It is the central part of the Data Platform DWH infrastructure at N26.

### Baku Pipelines
A `Pipeline` consists of:
- A declarative YAML file which contains a collection of job declarations with configuration parameters.
- This collection of jobs must be a [DAG](https://en.wikipedia.org/wiki/Directed_acyclic_graph) structure, defined via the `depends_on` parameter of the jobs. The resulting dependency graph is used to determine a valid order in which to run the jobs of a pipeline.

Each job has a specific type that defines its basic functionality. Each configured job within a pipeline consists of:

- A set of parameters used to configure the behavior of the specific job. For example an extract job will specify the exact data source, the batch size for each extraction run, and possibly other parameters.
- All different [job types](https://github.com/n26/baku/tree/master/src/baku/jobs) are implementations of the [`baku.jobs.JobInterface`](https://github.com/n26/baku/blob/master/src/baku/jobs/job_interface.py).
- Jobs are independent building blocks that implement their own logic via the `_run()` method. They may use [handlers](https://github.com/n26/baku/tree/master/src/baku/handlers) to interact with external resources. These handlers are for sharing code between different jobs, for example the connection to a Postgres database.
- Jobs communicate with other jobs via external storage, preferably the catalog. For example a job that transforms CSV files on S3 will read a list of new files that it hasn't processed yet from a catalog table, and then add the location of the transformed files to another catalog table from where the next job can read them.
- The catalog is a collection of tables in the `baku_catalog` schema at baku's backend metadata database.

### Baku Backend Metadata DB
- To know more about the current structure of baku's backend database, please follow this [link](https://www.figma.com/file/3qlTtOrBQNYgd4gT8vkAy5/Baku-RDS-Instance?type=whiteboard&node-id=0-1&t=aehYculXu7uqob33-0)

## Prerequisites

- Python 3.13. We recommend using [pyenv](https://github.com/pyenv/pyenv).
- Docker, Docker Compose OR Colima.
- While generating ssh-key for your local git access use the legacy way as described [here](https://docs.github.com/en/authentication/connecting-to-github-with-ssh/generating-a-new-ssh-key-and-adding-it-to-the-ssh-agent) in blue background; Avoid `ed25519` algorithm
- Before cloning the repo, make sure you [install our pre-commit hook](https://github.com/n26/git-hooks#install). The hook will automatically prefix all commit messages with the JIRA ticket number (which is necessary for Jenkins builds to succeed) so you don't have to add it manually.
- Login to [https://artifactory.cd-tech26.de/](https://artifactory.cd-tech26.de/), then generate your API key [here](https://artifactory.cd-tech26.de/ui/admin/artifactory/user_profile). Then in terminal try: `docker login artifactory.cd-tech26.de` (make sure you are on TZ2 VPN/ In office)
- Add the following environment variables to your local environment (in `~/.zshrc`):
```bash
export N26_ARTIFACTORY_URL='https://artifactory.cd-tech26.de/artifactory'
export N26_ARTIFACTORY_USERNAME='<your.username>'
export N26_ARTIFACTORY_PASSWORD='<your.password>'
export N26_PIP_INDEX_URL="https://${N26_ARTIFACTORY_USERNAME}:${N26_ARTIFACTORY_PASSWORD}@artifactory.cd-tech26.de/artifactory/api/pypi/pypi/simple"
```

## Setup
- Clone the [Repo](https://github.com/n26/baku):
  ```
  git clone git@github.com:n26/baku.git
  ```

- Copy env variables
  ```shell
  cp .env.common .env
  ```
  - If running locally, it may be helpful to use a tool such as [direnv](https://github.com/direnv/direnv) to automatically populate your local environment with values from `.env`.
  - Make necessary changes to .env if necessary

- Baku uses [Argon](https://github.com/n26/argon) dependency for proto files, which is installed as Python artefact in Docker build.
- If you use Apple M(x) chips:
  <details>
  <summary>details</summary>
    you should enable the `Rosetta` in order to avoid issues with x86 docker containers (particularly with mssql one). In the native docker app go to settings -> "Features in development" -> select the checkbox "Use Rosetta for x86/amd64 emulation on Apple Silicon".
    ![img.png](static/docker_rosetta_configuration.png)
  </details>

- Build/start the `docker-compose`:
  ```shell
  make docker-up
  ```

## Run Pipelines
### Run a pipeline at Local environment
Once all the local containers inside Baku eco-system are up and running,
one can do at [src](src)
  ```shell
  make run-pipeline ./tests/integration/run_sql_job/regular/run-sql-test.yaml
  ```
### Schedule a pipeline run at Production/Live environment
The **pipeline execution queue** stores the reference to the pipelines and is consumed by Baku every minute to trigger the execution of those pipelines.
To trigger the execution of a pipeline, out of its schedule, just insert a new record in the **pipeline execution queue** and wait to be consumed in, at most, in 1 minute.

- Log into Postgres DWH (e.g. at `live`/`fra` host: `dwh-live-fra-rds.tech26.de`; port: `5432`)
- Run the below queries against db: `DWH_realtime`
  ```sql
  INSERT INTO baku_metadata.pipeline_execution_queue (pipeline_config) VALUES ('./tests/integration/run_sql_job/regular/run-sql-test.yaml');
  ```

### Schedule future pipeline runs at Production/Live environment
Pipeline executions may be scheduled to run after a certain point in time - for example maintanance or resource heavy pipelines. To schedule a pipeline, we would take advantage of the `run_after` column in the `baku_metadata.pipeline_execution_queue` table.

We may benefit from this functionality even further for scheduling recurring future runs. In the example bellow, we use `generate_series` function to generate record series starting with `CURRENT_TIMESTAMP` incrementing by five minutes for on hour. The interval is inclusive so the bellow function generates 13 records.

```sql
INSERT INTO baku_metadata.pipeline_execution_queue (pipeline_config, run_after)
    SELECT './pipelines/maintenance/postgres/baku-metadata/baku-metadata.yaml' AS pipeline_config, run_after
    FROM generate_series(CURRENT_TIMESTAMP, CURRENT_TIMESTAMP + INTERVAL '1 hour', '5 minutes') run_after;
```

## Using the CLI

```shell
usage: baku [-h] [--log-level {DEBUG,INFO,WARN,ERROR,FATAL}]
            [--elk-addr ELK_ADDR] [--s3-addr S3_ADDR] [--log-dir LOG_DIR]
            [--proto-dir PROTO_DIR] --env-config ENV_CONFIG --pipeline-config
            PIPELINE_CONFIG --logging-config LOGGING_CONFIG
            [--secrets-addr SECRETS_ADDR]

Process one data pipeline.

optional arguments:
  -h, --help            show this help message and exit
  --log-level {DEBUG,INFO,WARN,ERROR,FATAL}
                        Loglevel for the pipeline execution.
  --elk-addr ELK_ADDR   Qualified host:port URL used to connect to ELK. If
                        this is defined, the logging config must contain a
                        SocketHandler connecting to this. Optionally provided
                        via the ELK_ADDR environment variable.
  --s3-addr S3_ADDR     Override the default S3 endpoint URL. Only useful for
                        local testing. Optionally provided via the AWS_S3_ADDR
                        environment variable.
  --log-dir LOG_DIR     Base directory to use for writing logs. Optionally
                        provided via the LOG_PATH environment variable.
                        Default: /var/log/baku
  --proto-dir PROTO_DIR
                        Base directory to use for importing parsed Protobuf
                        Python source files. The specified directory will be
                        added to sys.path, and any underlying modules will be
                        then available for importing. Optionally provided via
                        the BAKU_PROTO_DIR environment variable. Default: None

required named arguments:
  --env-config ENV_CONFIG, -s ENV_CONFIG
                        Path to JSON configuration file for the environment.
  --pipeline-config PIPELINE_CONFIG, -p PIPELINE_CONFIG
                        Path to JSON configuration file for the pipeline.
  --logging-config LOGGING_CONFIG, -l LOGGING_CONFIG
                        Path to JSON configuration file for the logger.
  --secrets-addr SECRETS_ADDR
                        Qualified host:port URL to connect to secrets
                        provider. Optionally provided via the SECRETS_ADDR
                        environment variable.
```

## Debugging

### Using VSCode and containerized environment (recommended)
<details>
<summary>details</summary>

This option spins up the whole local Baku environment comprising of: Baku, localstack, PostgreSql databases, Redis, sftp server, vault server.
Because of this, one gets an environment as close to what we're running in production. Identical:
- Linux version
- Python
- requirements

Once the environment is up, one can easily use their VSCode to attach to Baku container and develop and debug with the same easy and comfort as in local environment. For this reason, this is the most practical and recommended way of developping.

#### Prerequisities
- Visual Studio Code
- Extension: Python (Microsoft)
- Extension: Remote - Containers (Microsoft)
#### Attaching to container
First, let's start our local infrastructure using:
```bash
make docker-up
```
In VSCode open the command pallete (Command + Shift + P) and start typing: `Remote Containers - Attach to Running Containers` and select baku_local. A new VSCode window attached to the baku's container will pop up. The new window's left bottom corner should read `Container 20_baku (baku_local)`

VSCode starts installing VSCode Server and VSCode extensions one has installed locally. Some extensions might require VSCode to reload (a prompt would be displayed in the bottom left corner) so once the installation finishes, open command pallete and type: `Developer: Reload Window`.

Make sure that your root path is set to `/app/`. To change your VSCode's root path open the command pallete (Command + Shift + P) and start typing: `Open Folder`. Hit enter on the option and navigate to `/app/`.

In newly opened VSCode, switch to Run and Debug, click `create a launch.json file` and copy&past the following configuration:

```json
{
    "version": "0.2.0",
    "configurations": [
        {
            "name": "Python: Debugging Demo",
            "type": "python",
            "request": "launch",
            "program": "./baku/__main__.py",
            "console": "integratedTerminal",
            "cwd": "${workspaceFolder}",
            "env": { "PYTHONPATH": "${workspaceRoot}"},
            "args": [
                "--pipeline-config=./pipelines/debugging-demo/debugging-demo.yaml",
                "--environment=local",
                "--region=local"
            ],
        },
        {
            "name": "FastAPI",
            "type": "python",
            "request": "launch",
            "program": "main.py",
            "console": "integratedTerminal",
            "cwd": "${workspaceFolder}/api/",
            "justMyCode": true,
            "env": { "PYTHONPATH": "${workspaceRoot}"},
        },
    ],
}
```
Note to the configuration:
- `program` ensures the debugger always starts at the Baku's entry point regardless of active file
- `cwd` sets working directory so our relative paths are valid

No we can simply place a brake point to `__main__` on the first line of the try-catch block and hit F% or Play icon with a bug on Mac's touchbar.

Since Baku's volume maps to the local folder id `docker-compose-[local|linux].yaml`, any changes from the attached VSCode window are visible to the host.

#### Note for Mac M1 users

Please set environment variable (DOCKER_DEFAULT_PLATFORM) using below command:
```
export DOCKER_DEFAULT_PLATFORM=linux/amd64
```
</details>

### Using the terminal

<details>
<summary>details</summary>
Add a breakpoint anywhere in the code. Ex:

***src/baku/__main__.py***
```python

# run pipeline
# catch all unhandled exceptions here
try:
    # parse input arguments
    args = vars(parse_args())

    breakpoint()

```

Use the `make run-pipeline` task.
```sh
$ make run-pipeline pipelines/cardops/arrears-pts.yaml

> /app/baku/__main__.py(56)<module>()
-> config = load_configurations(environment=args["environment"], region=args["region"])
(Pdb)
```
An interactive console will take place in the terminal using [Python PDB](https://docs.python.org/3/library/pdb.html).
</details>



### Via virtualenvs
<details>
<summary>details</summary>
Install dependencies & activate your virtualenv

```shell
make venv && \
source venv/bin/activate
```

Run a sample pipeline

```shell
python -m baku \
  -s ./configs/config_dev.yaml \
  -p ./pipelines/baku-tests/redshift-query-test/redshift-query-test.yaml \
  -l ./configs/logging_dev.yaml \
  --pipeline-parameters '{"run-sql-job": {"limit": "10"}}'
  --log-level=DEBUG
```

This will run a dummy pipeline that executes a simple query against the local Postgres container. You can then access that database at `postgres://data_admin:test_user@127.0.0.1/baku`.
</details>

### Testing the pipelines consuming from S3
In order to test a pipeline that reads data from S3, at first it's necessary to use the Localstack (which emulates AWS services locally) and upload a sample file. To upload the files in your local machine, please use the following:
(Make sure the prefix used in the S3 target matches the necessary for the pipeline.)
```shell
make upload-to-localstack ./static/upload-to-localstack-data.csv s3://n26-etl-local/data_uploads/upload-to-localstack-data.csv
```
Just run the pipeline after that.

## Testing
`type` is an optional parameter that can be one of these values: `unit`/`static`/`integration`; if not specified, all the above `type` of tests will be performed
```shell
make test [type]
```

## Linting

```shell
make lint
```

## Formatting
this is a dry-run that shows which files would be modified
```shell
make check_format
```
this formats files in-place
```
make format
```

## Using pre-commit hooks
Pre-commit is a tool which allows you to automatically run a short script (hook) before committing your code. This script can be a checking tool, formatter or anything else. If the script passes, then the commit is made, else, the commit is denied.

Pre-commit hook scripts are useful for identifying simple issues before submission to code review. Pointing these issues out before code review allows a code reviewer to focus on the essence of a change while not wasting time with trivial style nitpicks.

Example pre-commit pipeline with `black`, `ruff` and `sqlfluff` is shown below:
<p align="center">
  <img src="static/precommit.png"  width="500" height="150"/>
</p>
This is how the pre-commit hooks were set up for the project:

1. Install pre-commit:
  - using pip: `pip install pre-commit`
  - or using homebrew: `brew install pre-commit`
2. Define `.pre-commit-config.yaml` with the hooks you want to include.
3. Execute `pre-commit install` to install git hooks in your `.git/` directory.

Current list of used pre-commit hooks (see [.pre-commit-config.yaml](src/.pre-commit-config.yaml) for details):
1. `black` - opinionated python formatter.
2. `ruff` - python static checker.
3. `isort` - python imports formatter.
4. `sqlfluff` - opinionated sql formatter.
5. `end-of-file-fixer` - ensures that a file is either empty, or ends with one newline.
6. `trailing-whitespace` - trims trailing whitespace.
7. `check-yaml` - checks yaml files for parseable syntax.

## Dependency Management
For automatic dependency management we use [pip-tools](https://github.com/jazzband/pip-tools). It helps to keep dependencies up to date, pinned and consistent with each other.

`pip-tools` requires so-called input files with defined dependencies (generally non-pinned) and it compiles them into corresponding `requirement.txt` files.

<p align="center">
  <img src="static/pip-tools-workflow.png" height="200"/>
</p>

We have 3 input files in the `./requirements` folder:
* core-requirements.in
* dev-requirements.in
* api-requirements.in

Later two are "constrained" by the `core-requirements.in` - dependencies defined in the `core-requirements.in` automatically propagate to the `dev-requirements.in` and `api-requirements.in` and take precedence over any dependencies defined in these files.


To simplify and automate usage of `pip-tools` there are several targets implemented in the `Makefile`:
* `update-baku-core-deps` - to update core dependencies file `core-requirements.txt`
* `update-baku-dev-deps` - to update core development dependencies file `dev-requirements.txt`
* `update-baku-api-deps` - to update core dependencies file for API module `api-requirements.txt`

There are three basic use cases:
1. You need to introduce a completely new dependency:
   1. Add new dependency to the corresponding input file.
   2. Run:
```shell
make update-baku-deps
```
2. You need to upgrade an existing dependency to a newer version:
```shell
make update-baku-deps ARGS="--upgrade-package <package_name>"
```
3. You need to upgrade all dependencies:
```shell
make update-baku-deps ARGS="--upgrade"
```

**NOTE: Do not edit ANY \*requirements.txt files directly! Any changes not reflected in input files will be overwritten.**

## Baku Frontend

Baku also provides a web interface for visualizing all existing pipelines. For setup and running it, navigate to: `src/ui/README.md`

## Versioning

The project follows semantic versioning. Current version can be found in [`baku/version.py`](https://github.com/n26/baku/blob/master/src/baku/version.py).

We try to keep all changes to the project documented and referenced in [`CHANGELOG.md`](https://github.com/n26/baku/blob/master/src/CHANGELOG.md).

## Deploying

We currently deploy Baku 2.0 along with the previous version of Baku (at the root of this repository). Deployment is handled by Jenkins via [Jenkinsfile](https://github.com/n26/baku/blob/master/Jenkinsfile).

You can monitor deployments [here (Blue Ocean)](https://jenkins-default-fra.tech26.de/blue/organizations/jenkins/data%2Fbaku/activity/) or [here (Jenkins UI)](https://jenkins-default-fra.tech26.de/job/data/job/baku/).

Unit test results are also available as Github PR checks, and can also be monitored [here](https://jenkins-default-fra.tech26.de/blue/organizations/jenkins/data%2Fbaku/pr) (Blue Ocean, find your pull request, then click on the "Tests" tab at the top) and here (Jenkins UI, find your pull request, then click on "Latest Test Result").

Our deployment currently also runs Baku 2.0 unit tests as a mandatory prerequisite. If tests are failing but you still need to force a deploy (at your own risk), you can temporarily bypass this behavior by setting `AbortOnFailedTests = false` in the Jenkinsfile.


## Observability

### Logs

- Any relevant information should be logged.
- Carefully make sure to **never** expose sensitive information or secrets in logs.
- Logs can be accessed in OpenSearch: [live-fra](https://opensearch-live-fra.tech26.de), [dev-fra](https://opensearch-dev-fra.dev-tech26.de)
- Logging behavior is configured via [logging.yaml](https://github.com/n26/baku/blob/master/configs/logging.yaml) (and [logging_dev.yaml](https://github.com/n26/baku/blob/master/configs/logging_dev.yaml) locally)

### Baku Logger (optional)
<details>
<summary>details</summary>

## Setup Logging

### There are formats:
```
formatters:
  # TODO: [py3.8]
  # validate: true
  general:
    format: "%(asctime)s %(levelname)s: %(name)s: %(message)s"
    datefmt: "%Y-%m-%dT%H:%M:%S"
    default_msec_format: "%s.%03d"
  json:
    class: baku.logger.JSONFormatter
```

### There are handler which uses the above mentioned formats:
```
handlers:
  elk:
    class: baku.handlers.log.ELKHandler
    formatter: json
    level: INFO
    host: "{elk_host}"
    port: "{elk_port}"

  stdout:
    class: logging.StreamHandler
    formatter: general
    level: INFO
    stream: ext://sys.stdout

  stderr:
    class: logging.StreamHandler
    formatter: general
    level: ERROR
    stream: ext://sys.stderr

  info_file:
    class: logging.handlers.RotatingFileHandler
    filename: "{log_dir}/baku.log"
    formatter: json
    level: INFO
    encoding: utf8
    maxBytes: 10485760 #10MB
    backupCount: 4

  error_file:
    class: logging.handlers.RotatingFileHandler
    filename: "{log_dir}/baku_error.log"
    formatter: json
    level: ERROR
    encoding: utf8
    maxBytes: 10485760 #10MB
    backupCount: 4
```
### Summing up `root` level logging
```
root:
  level: INFO
  handlers:
    - stdout
    - stderr
    - info_file
    - error_file
    - elk
```
##  How Baku Logging Works
- It's called in baku main module: `src/__main__.py`:
    ```
    from baku.logger import wrap_logger
    from config import load_configurations

    .
    .
    .

    config = load_configurations(environment=args["environment"], region=args["region"])
    config.setup_logging(environment=args["environment"])
    logger = wrap_logger(config.logger, pipeline_filename=args["pipeline_config"])
    ```
- `wrap_logger`? It's a helper function in `src/baku/logger.py` to return logger adapter:
    ```
    class BakuLoggerAdapter(logging.LoggerAdapter):
        def process(self, msg, kwargs):
            # make sure we don't overwrite kwargs["extra"] if it exists
            kwargs["extra"] = {**self.extra, **kwargs.get("extra", {})}
            return msg, kwargs


    def wrap_logger(logger: logging.Logger, **kwargs):
        return BakuLoggerAdapter(logger, kwargs)
    ```
- `setup_logging`? It's a helper function in `src/config/config.py` as a helper function:
    ```
    def setup_logging(self, environment: str):
        log_config_file_name = "logging_dev" if environment in ("dev", "local") else "logging"
        log_config_path = os.path.join(os.path.dirname(__file__), f"../configs/{log_config_file_name}.yaml")
        os.makedirs(self.env_config["log_dir"], exist_ok=True)
        log_dir = os.getenv("LOG_DIR", self.env_config["log_dir"])
        elk_addr = os.getenv("ELK_ADDR", self.env_config["elk_addr"])

        config_logger(
            log_config_path,
            log_dir=log_dir,
            elk_addr=elk_addr,
            name="baku",
        )
    ```
- `config_logger`? It's a helper function in `src/baku/logger.py` to config the logging from the config which is written in `configs/logging.yaml` (described in the start) at line 9:
    ```
    def config_logger(
        config_file: str,
        log_dir: str = None,
        elk_addr: str = None,
        name: str = None,
    ):
        # configure root logger
        logging_config = parse_logging_config(config_file, log_dir, elk_addr)
        logging.config.dictConfig(logging_config)  # <>|<>|<>|<>|<>|<>|<> this were logging is getting configured
        return logging_config
    ```

- But wait let's go back to the top: `config.logger`? in `src/config/config.py` we have
    ```
    from baku.logger import config_logger, get_logger

    .
    .
    .

    @property
    def logger(self):
        return get_logger("baku")

    ```
- `get_logger` is in `src/baku/logger.py`
    ```
    def get_logger(name: str, level: int = None):
        if level is None:
            level = logging.root.level

        logger = logging.getLogger(name)  # <><><><><><><> this were logging is getting configured <><><><><><><>
        logger.setLevel(level)  # <><><><><><><> this were logging is getting configured <><><><><><><>

        # add the environment parameter as extra context
        return BakuLoggerAdapter(logger, {"context": name})
    ```
-  I know your head's still spinning! Let's start again
    ```
    >>> from config import load_configurations
    >>> from baku.logger import wrap_logger
    >>>
    >>> config = load_configurations(environment="live", region="fra")
    >>> config.setup_logging(environment="live")
    >>> logger = wrap_logger(config.logger, pipeline_filename="pipelines/n26-google-sheets/tsy/import-tsy-data.yaml")
    >>> logger.info("hello")
    ```
</details>

### Notifications

- Any useful event notifications should be sent.
- Completion (Success/Failure/Warning) events can be accessed in DataDog: [live-fra](https://n26eu.datadoghq.com/)

## Contributing

Refer to our [Workflow](https://number26-jira.atlassian.net/wiki/spaces/DATA/pages/1622804063/Workflow)

## To be implemented soon™️

- There is still no way to define dependencies between different Pipelines
- Provisioned instances for storing states in different environments
- DAG visualization and UI based backfilling/execution
- Parallel execution of jobs inside pipeline DAGs

## Development Workflow
<details>
### Points to Consider


- Create a ticket in DWH project with the name of what you want to do. For example “DWH-123 change Baku query to do x“.
    - If you are planning to change some core part of Baku’s functionality then you should first create a Baku Design Proposal to outline and get agreement on the changes.
- Create a branch locally in Baku with the roughly same name. For example: “DWH-123-change-baku-query-x”.
- Make your changes, commit them and push to GitHub. If you’re changes impact core Baku functionality in some way then you should run `docker-compose-local.yml` to make sure the tests still pass (or rather that some core functionality of Baku has not broken). Additionally, once pushed, you can check for passing Baku 2.0 tests by looking for your branch [here](https://jenkins-default-fra.tech26.de/blue/organizations/jenkins/data%2Fbaku/branches).
- Open a pull request in Baku for the changes you pushed. Call the PR with the title of the ticket. Following the example again: “DWH-123 Change Baku query to do x”. In the PR description link the ticket and provide a short description.
- If you intend to make further commits to the branch then make the pull request above a draft. It’s preferred to make a draft PR for work in progress and push changes frequently to get faster feedback.
- All PRs created on Github will also have Jenkins checks that run Baku 2.0 unit tests. Please pay attention to these and fix any broken tests where applicable.
- When you’re ready to merge or get feedback for the changes post the pull request to the `#data-dwh-public` [GChat channel](https://chat.google.com/room/AAAA14n6rC0?cls=7) to ask for a review (if your PR is a draft mark it as ready for review).
- In general try not to make too many changes with one pull request. Try to break down these changes into smaller parts so they can be reviewed and merged more quickly.
- When someone from the team has approved the pull request (can be approved or something like disagree but merge anyway) and the Jenkins checks are passing you can merge it.
- Some considerations before merging your pull request:
  - Try not to merge late in the evening and especially not late on Friday evening (unless Baku is broken and requires a bug fix).
  - Because deployment is slow check if there are other pull requests that can be merged together. If there are several PRs you can merge them all and cancel the jobs in Jenkins to collect the changes into one deployment. This prevents Baku from being interrupted frequently which can cause pipelines to fall behind. Jenkins: [https://jenkins-default-fra.tech26.de/job/data/job/baku/job/master]
  - If you would like to deploy up to staging only then disable the live deploy flag for the deployment pipeline:
  - By default Jenkins will abort the deployment if any unit test fails. You can optionally disable this behavior by setting `AbortOnFailedTests` to false in `baku`’s [Jenkinsfile](https://github.com/n26/baku/blob/master/Jenkinsfile).
- Once you’re changes are deployed check they are working as intended (OpenSearch, DWH, AWS console, etc) before closing the ticket.

</details>

## Baku Pipelines Style Guide
<details>
#### Naming

- Pipeline folders and configuration files should use dashes to separate all lower case words. Examples: `pipelines/credit-risk/credit-risk.yaml`.
- Pipeline names should use camel case with additional underscores. They may include words in all caps. Examples: `Credit_Risk_Import` and `DWH_To_Salesforce_Account_Export`.
- Job names within pipelines should use dashes to separate all lower case words. Examples: `create-credit-risk-table`.
- Template files should use underscores to separate all lower case words. Examples: `credit-risk/create_credit_risk_table.jinja2`.

## Directory Structure

- Pipelines should be placed on subdirectories inside [/pipelines](https://github.com/n26/baku/tree/master/pipelines). There are plans to move this folder into a separate repository.
- No pipeline file (`.yaml`) or template file (`*.sql.jinja2`, `*.sql`, `*.jinja2`) should be placed in the root `pipelines` directory.
- When a pipeline contains many template files, these can optionally be placed in a separate `{pipeline_dir}/templates` directory.
  - Region-agnostic templates (those that can be shared across regions) should then go in `{pipeline_dir}/templates`, and region-specific templates should go into separate region directories, such as `{pipeline_dir}/templates/eu`.

</details>