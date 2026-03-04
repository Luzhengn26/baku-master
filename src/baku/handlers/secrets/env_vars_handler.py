# Python Standard Library
import os
from copy import deepcopy

# Baku Dependencies
from baku import exceptions
from baku.handlers.secrets import SecretsHandlerInterface


class EnvVarHandler(SecretsHandlerInterface):
    def __init__(self):
        """Verbose."""
        pass

    def _read_secrets(self, env_vars: list) -> dict:
        secrets = {}
        try:
            for var in env_vars:
                secrets[var] = os.environ[var]
        except Exception as err:
            raise exceptions.MissingEnvironmentVariable(
                f"No environment variables were found against name {var} {err}"
            ) from err
        return secrets

    def get_service(self, service_name, env_config, mode="readonly"):
        """
        Build a service handler object based on the service name and environment config.

        Based on service name and environment config, this automatically authenticates with
        the specified service based on it's defined secrets path.
        """
        # initiate service object
        env_config, service_object, handler_kwargs = self._init_service_object(service_name, env_config, mode)

        # if a service is defined without a secret oid, we assume its credentials can be
        # found in environment variables. this is only the case for aws s3 at the moment.
        secrets = {}
        if service_object.get("secret"):
            # copy the content of the secret to secrets key
            service_object["secret"] = deepcopy(service_object["secret"])
            # get values to be extracted from env vars
            env_vars = list(service_object["secret"]["keys_mapping"].values())
            # get actual secrets from env vars
            secrets = self._read_secrets(env_vars)

        # parse service secrets
        secrets = self._parse_service_secrets(service_object, secrets)
        service_handler = self._get_service_handler(service_name, service_object, secrets, env_config, handler_kwargs)
        return service_handler
