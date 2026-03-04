# Python Standard Library
import os
import pathlib

# Third Party Dependencies
import yaml

N26_ENV = os.getenv("N26_ENV", "local")
API_ROOT_PATH = pathlib.Path(__file__).parent

# read common config
with open(API_ROOT_PATH / "configs/config.yaml", "r", encoding="utf-8") as stream:
    common_config = yaml.safe_load(stream.read().format(environment=N26_ENV))

# read env config
with open(API_ROOT_PATH / f"configs/config_{N26_ENV}.yaml", "r", encoding="utf-8") as stream:
    config = yaml.safe_load(stream)

# combine all config
api_config = config | common_config
