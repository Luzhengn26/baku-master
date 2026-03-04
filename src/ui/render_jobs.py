# Python Standard Library
import os

# Third Party Dependencies
from graph import get_parallel_jobs
from jinja2 import Template


class JobRenderer:
    """Class implements an interface which prepared all necessary data for job rendering"""

    def __init__(self, app_config: dict, pipeline_config: dict, job_name: str):
        self.app_config = app_config
        self.pipeline_config = pipeline_config
        self.job_name = job_name
        self.job_config = self.pipeline_config["jobs"][self.job_name]

    def render_job(self) -> dict:
        """Method returns a dictionary with environment variables for the job page template"""

        # ========= default parameters ==========
        job_render_parameters = {
            "previous_jobs": self.job_config["depends_on"],
            "next_jobs": self.job_config["followed_by"],
            "parallel_jobs": get_parallel_jobs(self.pipeline_config, self.job_name),
            "job_type": self.job_config["job_type"],
            "job_params": {},
        }

        # ========= job parameters ==============
        for param_key, param_value in self.job_config.items():
            if isinstance(param_value, dict):
                for nested_param_key, nested_param_value in param_value.items():
                    job_render_parameters["job_params"][f"{param_key}.{nested_param_key}"] = nested_param_value
            else:
                job_render_parameters["job_params"][param_key] = param_value

        # ========= files =======================
        # How it works:
        # To add a rendering files for specific types of jobs we need
        # to implement a private method according to the following rule:
        #           method name: ._get_files_<job-type-in-lower-case>(self)
        # For example:
        #           job_type: RunSqlJob
        #           method_name: self._get_files_runsqljob() -- need to be implemented
        #
        # Then a class instance is looking for a suitable method and invoke it (code below).
        get_files_method_name = f'_get_files_{self.job_config["job_type"].lower()}'  # e.g. ._get_files_runsqljob
        if hasattr(self, get_files_method_name):
            job_render_parameters["files"] = getattr(self, get_files_method_name)()

        return self._build_render_data(**job_render_parameters)

    @property
    def base_path(self) -> str:
        return os.path.dirname(self.pipeline_config["SOURCE_FILE"])

    @staticmethod
    def _build_render_data(
        previous_jobs: list | None = None,
        next_jobs: list | None = None,
        parallel_jobs: list | None = None,
        job_type: str | None = None,
        job_params: dict | None = None,
        files: list | None = None,
    ) -> dict:
        """
        Interface for the template environment dictionary.
        """
        return {
            "previous_jobs": [] if previous_jobs is None else previous_jobs,
            "next_jobs": [] if next_jobs is None else next_jobs,
            "parallel_jobs": [] if parallel_jobs is None else parallel_jobs,
            "job_type": "" if job_type is None else job_type,
            "job_params": {} if job_params is None else job_params,
            "files": [] if files is None else files,
        }

    def _prepare_rendered_content(self, template: str, env: dict) -> dict:
        """Method returns a dictionary which is needed to render a file
        {
            "name": <file_name>,
            "language": <programming language>,
            "content": <content>
        }
        """
        env["read_schema_prefix"] = self.app_config["read_namespace"]["name"]
        env["write_schema_prefix"] = self.app_config["write_namespace"]["name"]
        if self.app_config["write_namespace"].get("default_owner") is not None:
            env["default_owner"] = self.app_config["write_namespace"]["default_owner"]

        with open(os.path.join(self.base_path, template)) as f:
            return {
                "name": os.path.basename(template),
                "language": "sql",
                "content": Template(f.read()).render(env),
            }

    def _get_files_runsqljob(self) -> list:
        """Private method returns a list of files' content which should be rendered for the RunSqlJob"""
        env = self.job_config.get("params", {}).get("template_variables", {})
        return [
            self._prepare_rendered_content(
                template=template,
                env=env,
            )
            for template in self.job_config["params"]["sql_template_paths"]
        ]

    def _get_files_rdbtokvsexportjob(self) -> list:
        """Private method returns a list of files' content which should be rendered for the RdbToKvsExportJob"""
        return [
            self._prepare_rendered_content(
                template=self.job_config["params"]["export_data_query_filename"],
                env=self.job_config.get("params", {}),
            )
        ]

    def _get_files_redshifttofileexportjob(self) -> list:
        """Private method returns a list of files' content which should be rendered for the RedshiftToFileExportJob"""
        return [
            self._prepare_rendered_content(
                template=self.job_config["params"]["query"]["template"],
                env=self.job_config.get("params", {}).get("query", {}).get("variables", {}),
            )
        ]

    def _get_files_exporttosalesforcejob(self) -> list:
        """Private method returns a list of files' content which should be rendered for the ExportToSalesforceJob"""
        return [
            self._prepare_rendered_content(
                template=self.job_config["params"]["upload_query"]["template_file"],
                env=self.job_config.get("params", {}).get("upload_query", {}).get("template_variables", {}),
            )
        ]
