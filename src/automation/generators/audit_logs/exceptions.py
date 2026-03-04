# Baku Dependencies
from automation.generators.exceptions import DataSourceException


class DataSourceNotAuditLogsCompliant(DataSourceException):
    """
    Raise this exception when the data source defined is not audit log compliant
    """


class ConfigException(Exception):
    """
    Generic exception raised when something went wrong with the configs
    """


class HelmChartNotConformingToStandard(ConfigException):
    """
    Raise this exception when the helm chart does not conform to standards
    """


class MismatchedRDSShardsConfigError(ConfigException):
    """
    Raise this exception when the RDS shards configuration does not match expected values
    """


class InvalidRDSInstanceNameError(ConfigException):
    """
    Raise this exception when an RDS instance name in Terraform does not match the expected pattern
    """


class InvalidShardRangeError(ConfigException):
    """
    Raise this exception when the shard range extracted from the RDS instance name is invalid or does not match expected values
    """
