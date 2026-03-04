# Python Standard Library
import logging
import multiprocessing
import re
import signal
import sys
import time
import uuid
from datetime import UTC, datetime

# Baku Dependencies
from baku import exceptions, state
from baku.handlers.alerts import AlertHandlerInterface
from baku.handlers.db import RDBHandlerInterface
from baku.handlers.secrets import SecretsHandlerInterface
from baku.jobs import all_job_schemas, all_jobs
from baku.logger import wrap_logger
from baku.utils import filter_dict as get_params
from baku.utils import flatten_dict
from baku.utils.graph import reverse_directed_graph, sort_directed_graph
from baku.utils.importer import get_class_object

DEFAULT_LOCK_TIME_MINUTES = 120


class Pipeline:
    schema: dict = {
        "$schema": "https://json-schema.org/draft/2019-09/schema#",
        "$defs": {"jobs": all_job_schemas},
        "type": "object",
        "properties": {
            "name": {
                "type": "string",
                "format": "pipeline-name",
                "description": "Unique name identifier for the pipeline",
            },
            "tags": {
                "type": "array",
                "items": {"type": "string"},
                "description": "Custom tags for pipeline categorization and filtering",
            },
            "description": {
                "type": "string",
                "description": "Human-readable description of the pipeline's purpose and functionality",
            },
            "regions": {
                "type": "array",
                "items": {"type": "string", "enum": ["FRA", "ORE", "fra", "ore", "local"]},
                "description": "List of AWS regions where this pipeline should execute (FRA=Frankfurt, ORE=Oregon, local=development)",
            },
            "environments": {
                "type": "array",
                "items": {"type": "string", "enum": ["live", "dev", "staging"]},
                "description": "List of deployment environments where pipeline runs (live=production, dev=development, staging=pre-production)",
            },
            "schedule": {
                "type": "string",
                "description": "Cron-like schedule expression defining when the pipeline runs (e.g., '0 2 * * *' for daily at 2 AM)",
            },
            "owner": {
                "type": ["string", "null"],
                "description": "Owner of the pipeline, used for alerting and notifications.",
            },
            "allow_parallel_pipelines": {
                "type": "boolean",
                "description": "If set to true, allows multiple instances of the same pipeline to run in parallel.",
            },
            "default_active_state": {
                "type": "boolean",
                "description": "If set to true, the pipeline is active by default. If false, the pipeline is inactive.",
            },
            "pipeline_lock_time_minutes": {
                "type": "integer",
                "description": "Time in minutes for which the pipeline lock is held.",
            },
            "lock_key_params": {
                "type": "array",
                "items": {"type": "string"},
                "description": "List of parameters used to generate the lock key. "
                "If not provided, the lock key is generated from the pipeline name.",
            },
            "resources": {
                "type": "object",
                "description": "Kubernetes resource requests and limits for pipeline pods",
                "properties": {
                    "cpu": {
                        "oneOf": [
                            {"type": "string", "pattern": r"^\d+(\.\d+)?m$"},  # e.g. "500m"
                            {"type": "number", "exclusiveMinimum": 0},
                        ],
                        "description": "CPU resource request/limit: string with 'm' suffix for millicores (e.g., '500m') or numeric value for cores (e.g., 1.5)",
                    },
                    "memory": {
                        "type": "string",
                        "description": "Memory resource request/limit in Kubernetes format (e.g., '512Mi', '2Gi')",
                    },
                },
                "additionalProperties": False,
            },
            "active_deadline_seconds": {
                "type": "integer",
                "description": "Maximum seconds pipeline can run before being terminated (Kubernetes CronJob activeDeadlineSeconds)",
            },
            "jobs": {
                "type": "object",
                "description": "Collection of jobs to execute in this pipeline, defined as key-value pairs where keys are job names",
                "propertyNames": {"format": "job-name"},
                "additionalProperties": {
                    "allOf": [
                        {  # Apply custom Job schemas conditionally based on job type
                            "if": {"properties": {"job_type": {"const": job.__name__}}},
                            "then": {"$ref": f"#/$defs/jobs/{job.type}"},
                        }
                        for job in all_jobs
                    ]
                },
            },
        },
        "required": ["name", "description", "regions", "jobs"],
        "additionalProperties": False,
        "default": {},
    }

    def __init__(
        self,
        env_config: dict,
        pipeline_config: dict,
        secrets_handler: SecretsHandlerInterface,
        metadata_handler: RDBHandlerInterface,
        alert_handler: AlertHandlerInterface,
        logger: logging.Logger,
        pipeline_base_directory: str,
        jobs_params: dict | None = None,
        id: str | None = None,
    ):
        self.id = str(uuid.uuid4()) if id is None else id
        self.created = int(time.time() * 1e6)
        self.env_config = env_config
        self.pipeline_config = pipeline_config
        self.jobs_params = {} if jobs_params is None else jobs_params
        self.name = self.pipeline_config["name"]
        self.owners = self.pipeline_config.get("owner") or ""
        self.exception = None
        self.secrets_handler = secrets_handler
        self.metadata_handler = metadata_handler
        self.alert_handler = alert_handler
        self.logger = logger
        self.pipeline_base_directory = pipeline_base_directory
        self._jobs = {}

        # default tag
        self.tags = [
            f"service_name:{self.env_config['service_name']}",
            f"region:{self.env_config['region']}",
            f"environment:{self.env_config['environment']}",
            f"pipeline_name:{self.name}",
            f"@timestamp:{datetime.now(UTC).strftime('%Y%m%dT%H%M%S')}",
            f"pipeline_id:{self.id}",
        ]
        if self.pipeline_config.get("tags"):
            self.tags.extend(self.pipeline_config["tags"])

        # Render dynamic params and update pipeline_config.
        #
        # Dynamic params in the pipeline_config can be used to generate lock keys,
        # so the pipeline_config must be ready from the beginning.
        self._render_dynamic_params()

        # The lock_key is shared with the jobs so they can check for
        # existing locks appropriately.
        self.lock_key = self._get_lock_key()

        # setup our pipeline logger, adding pipeline_id and context
        self.logger = wrap_logger(logger, context=__name__, pipeline_id=self.id)

        # mark pipeline as not started
        self._update_pipeline_state(state.NOT_STARTED)

        if not self.pipeline_config.get("allow_parallel_pipelines", False):
            self.logger.debug("Creating pipeline lock")
            self._create_pipeline_lock()

        # In the future this could be implemented as a deque for thread safety and
        # parallelization of independent tasks. Right now it's just an ordered list
        self.logger.debug("Generating dependency graph")
        self.graph = self._generate_dependency_graph()

        # register graceful shutdown hook
        signal.signal(signal.SIGTERM, self._exit_gracefully)

    def __repr__(self):
        return str(self.pipeline_config)

    @property
    def jobs(self):
        if not self._jobs:
            for job, job_config in self.pipeline_config["jobs"].items():
                self.logger.debug(
                    f"Job {job} params: {job_config.get('params')} and dynamic_params: "
                    f"{job_config.get('dynamic_params')}"
                )

                self._jobs[job] = get_class_object("baku.jobs", job_config["job_type"])(
                    name=job,
                    pipeline_id=self.id,
                    pipeline_name=self.name,
                    pipeline_lock_key=self.lock_key,
                    params=job_config,
                    env_config=self.env_config,
                    secrets_handler=self.secrets_handler,
                    metadata_handler=self.metadata_handler,
                    logger=self.logger,
                    pipeline_base_directory=self.pipeline_base_directory,
                )
        return self._jobs

    def _exit_gracefully(self, signum, frame):
        self.logger.info(f"Shutting down pipeline run due to signal {signum}. Name: {self.name}, id: {self.id}")
        if self._is_active() and not self._is_paused():
            self.logger.info("Stopping child processes ...")
            children = multiprocessing.active_children()
            for child in children:
                self.logger.info(f"Stopping child job(s) with PID: {child.pid}")
                child.terminate()
            self.set_pipeline_failed()
        else:
            self.logger.info(f"Pipeline is not active. Setting to INACTIVE state. Name: {self.name}, id: {self.id}")
            self._update_pipeline_state(state.SKIPPED_INACTIVE)
        # As lock is always created it needs to be released anyway
        if not self.pipeline_config.get("allow_parallel_pipelines", False):
            self._delete_pipeline_lock()
            self.logger.info(f"Successfully released lock for pipeline. Name: {self.name}, id: {self.id}")
        self.logger.info(f"Termination process finished. Name: {self.name}, id: {self.id}")
        sys.exit(0)

    def _get_lock_key(self):
        # The lock_key is generated from a custom list of parameters or
        # concatenating the name of the pipeline by default.
        if self.pipeline_config.get("lock_key_params"):
            required_params = ["name"]
            lk_params_names = required_params + [
                p for p in self.pipeline_config.get("lock_key_params") if p not in required_params
            ]

            lk_params, _metrics = get_params(self.pipeline_config, lk_params_names)
            lk_params = flatten_dict(lk_params)
            missing_params = [k for k, v in lk_params.items() if not v]

            if missing_params:
                raise exceptions.InvalidArgumentError(f"Missing lock key params: {missing_params}")
            else:
                return "_".join([v for k, v in lk_params.items()])
        else:
            return self.name

    def _create_pipeline_lock(self):
        """Creates a lock to prevent multiple copies of the pipeline running at the same time
        * This pipeline lock relies on Postgres primary keys and 'unique_violation'
          errors to prevent duplicate locks being created
        * primary key: pipeline_name, and lock_key
        """

        pipeline_lock_time_minutes = self.pipeline_config.get(
            "pipeline_lock_time_minutes",
            self.env_config.get("pipeline_lock_time_minutes", DEFAULT_LOCK_TIME_MINUTES),
        )
        if not pipeline_lock_time_minutes:
            raise exceptions.BakuError(
                "Pipeline_lock_time_minutes parameter missing from both pipeline and environment config"
            )

        stmt = """
        SET lock_timeout TO '1';
        DELETE FROM {schema}.{table}
        WHERE pipeline_name = %(pipeline_name)s
            AND lock_key = %(lock_key)s
            AND expires_at < clock_timestamp();

        INSERT INTO {schema}.{table}
            (
                lock_key,
                pipeline_name,
                pipeline_id,
                expires_at
            )
        VALUES
            (
                %(lock_key)s,
                %(pipeline_name)s,
                %(pipeline_id)s,
                clock_timestamp() + interval '{pipeline_lock_time_minutes} minutes'
            );
        SET lock_timeout TO 0;
        """.format(
            schema=self.env_config["metadata_schema"],
            table=self.env_config["metadata_lock_table"],
            pipeline_lock_time_minutes=pipeline_lock_time_minutes,
        )
        try:
            self.metadata_handler.execute(
                stmt,
                {
                    "lock_key": self.lock_key,
                    "pipeline_name": self.name,
                    "pipeline_id": self.id,
                },
            )
        except exceptions.UniqueViolationError as exc:
            # if lock already exists, make sure the pipeline is set to skipped state
            self._update_pipeline_state(state.SKIPPED_LOCKED)
            self.logger.info(f"Pipeline {self.name} skipped: lock already exists")
            raise exceptions.PipelineLockNotAvailableError(f"Pipeline lock already exists for: '{self.name}'") from exc
        except exceptions.LockNotAvailableError as exc:
            # if lock already exists, make sure the pipeline is set to skipped state
            self._update_pipeline_state(state.SKIPPED_LOCKED)
            self.logger.info(f"Pipeline {self.name} skipped: lock_timeout (1ms)")
            raise exceptions.PipelineLockNotAvailableError(
                f"Pipeline row lock already exists for: '{self.name}'"
            ) from exc

    def _delete_pipeline_lock(self):
        """Cleanup of the pipeline lock after successful run
        Raises: exceptions.LockNotAvailableError upon trying to reset non-existing lock.
                Details: [SQLState 55P03] LockNotAvailable error caused by query SET lock_timeout TO '1'.
        """
        self.logger.debug(f"Releasing the lock for pipeline {self.name}")
        stmt = """SET lock_timeout TO '1';
        DELETE FROM {schema}.{table} WHERE pipeline_id = %s;
        SET lock_timeout TO 0;
        """.format(
            schema=self.env_config["metadata_schema"],
            table=self.env_config["metadata_lock_table"],
        )
        self.metadata_handler.execute(stmt, (self.id,))

    def _build_result(self) -> dict:
        # TODO: Abstract this into a Result object in the future, supporting maybe even Protobuf
        """Build pipeline result object.

        The result object should always contain *at least* state and result
        as keys.
        """
        return {
            "id": self.id,
            "name": self.name,
            "state": self.state,
            "exception": self.exception,
        }

    def _register_pipeline(self, default_state: bool = False):
        """Register pipeline in the metadata control table"""

        stmt = """
        INSERT INTO {schema}.{table} (pipeline_name, is_active)
        VALUES
            (%(pipeline_name)s, %(is_active)s::bool);
        """.format(
            schema=self.env_config["metadata_schema"],
            table=self.env_config["metadata_control_table"],
        )

        self.metadata_handler.execute(
            stmt,
            {
                "pipeline_name": self.name,
                "is_active": default_state,
            },
        )

    def _is_active(self) -> bool:
        """Check if pipeline is active in metadata store."""

        stmt = """
        SELECT is_active
        FROM {schema}.{table}
        WHERE pipeline_name = %(pipeline_name)s;
        """.format(
            schema=self.env_config["metadata_schema"],
            table=self.env_config["metadata_control_table"],
        )

        result = list(self.metadata_handler.execute(stmt, {"pipeline_name": self.name}))

        if not result:
            raise exceptions.UnknownPipelineError(
                f'pipeline not found in {self.env_config["metadata_control_table"]} table'
            )

        # TODO: improve RDBHandlerInterface's execute logic (fetchone vs fetchall vs iterator)
        return result[0][0][0]

    def _is_paused(self) -> bool:
        """Check if a pipeline is paused (for example during a maintenance)."""
        stmt = """
        SELECT is_paused
        FROM {schema}.{table}
        WHERE pipeline_name = %(pipeline_name)s;
        """.format(
            schema=self.env_config["metadata_schema"],
            table=self.env_config["metadata_control_table"],
        )
        result = list(self.metadata_handler.execute(stmt, {"pipeline_name": self.name}))
        return result[0][0][0]

    def run(self):  # noqa: C901
        # check if pipeline is active
        try:
            is_active = self._is_active()
        except exceptions.UnknownPipelineError:
            # pipeline doesn't exist in control table
            is_active = self.pipeline_config.get("default_active_state", True)
            self.logger.info(
                f"Pipeline {self.name} doesn't exist in "
                f"control table, registering with default active state '{is_active}'"
            )
            self._register_pipeline(default_state=is_active)

        is_paused = self._is_paused()

        # initializing partial success
        partial_success = False

        if is_active and not is_paused:
            self.logger.info(f"Started pipeline {self.name}, id {self.id}. Parameters: {self.jobs_params}")

            # set pipeline state to IN_PROGRESS
            self._update_pipeline_state(state.IN_PROGRESS)

            result_object = None

            for job, _ in self._get_next_job():
                self.logger.info(f"Starting job {job}")
                result_object = self.jobs[job].run()

                # check job state
                if result_object["state"] == state.FAILED:
                    self.logger.error(f"Job {job} failed: {result_object['exception']}")

                    job_on_failure = self.pipeline_config["jobs"][job].get("on_failure", "fail")
                    if job_on_failure == "fail":
                        # we fail the pipeline (default/on_failure = "fail")
                        self.logger.critical(f"Pipeline {self.name}, id {self.id} failed on step {job}")
                        # send user email notifications only for failures in live env
                        # to know more abt dd notifications:
                        # https://docs.datadoghq.com/monitors/notify/#notifications
                        owners = [f"@{owner}" for owner in re.split(r"[, |]", self.owners) if owner]

                        self.alert_handler.send_failure_alert(
                            f"Pipeline: {self.name}, id {self.id} failed",
                            "Pipeline: {} failed on step: {}\nowner: {} at env/region {}/{}".format(
                                self.name,
                                job,
                                " ".join(owners) if (self.env_config["environment"] == "live" and owners) else "",
                                self.env_config["environment"],
                                self.env_config["region"],
                            ),
                            self.tags,
                        )

                        self.set_pipeline_failed()

                        # store exception in pipeline result object for the scheduler to re-raise
                        self.exception = result_object["exception"]

                        if not self.pipeline_config.get("allow_parallel_pipelines", False):
                            self._delete_pipeline_lock()

                        return self._build_result()

                    elif job_on_failure == "continue":
                        # we let the pipeline continue as usual
                        self.logger.info("Pipeline will continue executing without WARNING")
                        continue

                    elif job_on_failure == "warning":
                        # we let the pipeline continue with warning
                        self.logger.info("Pipeline will continue executing with WARNING")
                        partial_success = True
                        continue
                else:
                    self.logger.info(f"Job {job} completed successfully")
                    self.logger.debug(f"Job {job} returned: {result_object}")

            if partial_success is True:
                self.alert_handler.send_warning_alert(
                    f"Pipeline: {self.name} finished",
                    f"Pipeline: {self.name} continued despite failures in intermediate steps",
                    self.tags,
                )
                self._update_pipeline_state(state.WARNING)
                self.logger.info("Pipeline finished with warning")
            else:
                self.alert_handler.send_success_alert(
                    f"Pipeline: {self.name} finished",
                    f"Pipeline: {self.name} finished successfully",
                    self.tags,
                )
                self._update_pipeline_state(state.SUCCESS)
                self.logger.info(f"Pipeline: {self.name}, id {self.id} finished successfully")
        else:
            self.exception = None
            self.alert_handler.send_info_alert(
                f"Pipeline: {self.name} skipped",
                f"Pipeline: {self.name} skipped as the config is_active: {is_active} and is_paused: {is_paused}",
                self.tags,
            )
            self._update_pipeline_state(state.SKIPPED_INACTIVE)
            self.logger.info(f"Pipeline {self.name} skipped. is_active: {is_active}, is_paused: {is_paused}")

        if not self.pipeline_config.get("allow_parallel_pipelines", False):
            self._delete_pipeline_lock()

        return self._build_result()

    def set_pipeline_failed(self):
        """
        Set pipeline to FAILED state
        """
        self._update_pipeline_state(state.FAILED)

    def _update_pipeline_state(self, state: state.BakuState):
        self.logger.debug(f"Setting pipeline state to {state}")

        stmt, vars = self._build_event_log_statement(state)

        # if pushing an event to the metadata store fails, the pipeline also fails.
        # the reason for this has been discussed in:
        # https://number26-jira.atlassian.net/wiki/spaces/DATA/pages/1629325619?focusedCommentId=1630438601#comment-1630438601
        self.metadata_handler.execute(stmt, vars)

        self.state = state

    def _generate_dependency_graph(self):
        """
        Generates a topologically-sorted graph of the dependencies.

        This will be a list of tuples where each tuple consists of (node, [dependants]).

        eg.:

            A    B
            │    │
            │    ▼
            └───►C ──┐
                 │   │
                 ▼   ▼
                 D   E

        Read: C depends on A and B, D depends on C and E depends on C.

        [
            ("D", []),
            ("E", []),
            ("C", ["D", "E]),
            ("A", ["C"]),
            ("B", ["C"]),
        ]
        """  # noqa

        # Generate graph mapping a node to it's *dependencies*, then reverse it into
        # a graph mapping a node to it's *dependants*, and finally apply a topological
        # sort to the resulting graph.
        # The result is that we can treat the resulting list as a stack of items that we
        # can safely process sequentially.
        graph = [(i[0], i[1]["depends_on"]) for i in self.pipeline_config["jobs"].items()]
        reversed_graph = reverse_directed_graph(graph)

        try:
            sorted_graph = sort_directed_graph(reversed_graph)
        except exceptions.CyclicDependencyError as err:
            # add some context to exception & re-raise
            self.set_pipeline_failed()
            raise exceptions.CyclicDependencyError(
                f"Dependency graph for {self.pipeline_config['name']} is cyclic."
            ) from err

        return sorted_graph

    def _get_next_job(self):
        """Generator that yields atomic jobs to be processed in the correct order.

        Assumes graph is already topologically sorted.
        """
        # TODO: add support for parallel execution when one job has multiple dependants
        # TODO: consider not modifying self.graph?
        while True:
            try:
                next_job = self.graph.pop()
                yield next_job
            except IndexError:
                return

    def _build_event_log_statement(self, state):
        stmt = """
        INSERT INTO {schema}.{table} (
            id,
            created,
            pipeline_id,
            pipeline_name,
            pipeline_state)
        VALUES (%s, %s, %s, %s, %s);
        """.format(
            schema=self.env_config["metadata_schema"],
            table=self.env_config["metadata_pipeline_table"],
        )
        vars = (
            str(uuid.uuid4()),
            datetime.utcnow(),
            self.id,
            self.name,
            state.code,
        )

        return stmt, vars

    def _render_dynamic_params(self):
        """Update the pipeline_config according to the custom
        parameters.
        """
        jobs_config = {}

        for job_name, job_config in self.pipeline_config["jobs"].items():
            # Although custom params are allowed, we must filter only the
            # permitted dynamic_params for the job to prevent parameter injection.
            dynamic_params_list = job_config.get("dynamic_params", [])
            job_params = self.jobs_params.get(job_name, {})
            job_config["dynamic_params"] = {k: job_params.get(k) for k in dynamic_params_list}

            jobs_config[job_name] = job_config

        self.pipeline_config["jobs"] = jobs_config
