# Python Standard Library
import os
from collections import OrderedDict, defaultdict

# Third Party Dependencies
import graph
import metadata
import yaml


class Config:
    """Load pipeline configurations for the app and maintain their state.

    In debug mode, files are reloaded for every request.
    """

    def __init__(self, app_config, logger):
        self.modified_configs = defaultdict(int)
        self.pipeline_configs = OrderedDict()
        self.messages = {}

        self.app_config = app_config
        self.logger = logger
        self._load_pipelines()

    def _load_pipelines(self):  # noqa: C901
        # Read available pipeline configs.
        available = find_pipeline_configs(self.app_config["pipeline_folders"])
        tmp = []
        for f in available:
            try:
                last_modified = os.stat(f).st_mtime
            except Exception:
                last_modified = -1
            if self.modified_configs[f] < last_modified:
                self.modified_configs[f] = last_modified
                try:
                    content = read_config(f)
                    if self.app_config["region"] in content["regions"]:
                        tmp.append({"path": f, "content": content})
                except Exception as err:
                    self.logger.debug(err)

        tmp.sort(key=lambda p: p["content"]["name"].upper())
        for data in tmp:
            data["content"]["SOURCE_FILE"] = data["path"]
            self.messages[data["content"]["name"]] = graph.validate_graph(data["content"])
            graph.add_reverse_dependencies(data["content"])
            self.pipeline_configs[data["content"]["name"]] = data["content"]

        # Try to get metadata for pipelines.
        read_namespace = self.app_config["read_namespace"]["name"]
        metadata = self._get_all_pipeline_metadata(read_namespace)
        for m in metadata["last_run"]:
            if m["pipeline_name"] in self.pipeline_configs:
                self.pipeline_configs[m["pipeline_name"]]["last_run"] = m
                if m["last_status"] == "Failed":
                    tags = self.pipeline_configs[m["pipeline_name"]].get("tags", [])
                    if "Broken" not in tags:
                        tags.append("Broken")
                        self.pipeline_configs[m["pipeline_name"]]["tags"] = tags
                else:
                    try:
                        self.pipeline_configs[m["pipeline_name"]]["tags"].remove("Broken")
                    except KeyError:
                        pass
        for m in metadata["status"]:
            if m["pipeline_name"] in self.pipeline_configs:
                self.pipeline_configs[m["pipeline_name"]]["is_active"] = m["is_active"]
                self.pipeline_configs[m["pipeline_name"]]["is_locked"] = m["is_locked"]

    def _get_all_pipeline_metadata(self, read_namespace):
        # TODO: only call these for the catalog page / relevant pipelines.
        return {
            "last_run": metadata.get_pipeline_last_run(read_namespace),
            "status": metadata.get_pipeline_status(read_namespace),
        }

    def get_all_pipelines(self, tags=None):
        if self.app_config.get("debug", False):
            self._load_pipelines()

        result = self.pipeline_configs
        if tags:
            # Filter pipelines for requested tags.
            result = {}
            for k, v in self.pipeline_configs.items():
                ltags = [t.lower() for t in v.get("tags", [])]
                for tag in tags:
                    if tag.lower() in ltags:
                        result[k] = v
                        break

        return result

    def get_pipeline(self, pipeline_name):
        if self.app_config.get("debug", False):
            self._load_pipelines()
        return self.pipeline_configs[pipeline_name]


def read_config(config_file):
    with open(config_file, "r") as f:
        config = yaml.safe_load(f)
    return config


def find_pipeline_configs(folders):
    """Find all pipeline configs within the specified folders."""
    # TODO: we probably should verify the .yaml files as actual Baku pipeline
    # configs somehow...
    pipeline_configs = []
    for folder in folders:
        for dirpath, _, filenames in os.walk(folder):
            for f in filenames:
                if f.endswith(".yaml"):
                    config = os.path.abspath(os.path.join(dirpath, f))
                    pipeline_configs.append(config)

    return pipeline_configs
