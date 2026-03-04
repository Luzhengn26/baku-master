# Python Standard Library
from functools import cached_property
from os import getenv

# Third Party Dependencies
import pyiceberg
from pyiceberg.catalog import load_catalog


class IcebergCatalogHandler:
    """Implementation of StorageHandlerInterface for Iceberg tables.
    Similar to the AWSS3Handler, but reduced to bare minimum.
    This class is used to interact with Iceberg catalog in Glue or local SQL catalog
    and requires different options how to interact with AWS services
    """

    driver = "Iceberg"

    def __init__(
        self,
        catalog_name: str,
        catalog_type: str,
        catalog_uri: str | None = None,
        aws_region: str | None = "eu-central-1",
    ):
        self.catalog_name = catalog_name
        self.catalog_type = catalog_type
        self.aws_region = aws_region
        self.catalog_uri = catalog_uri

    @cached_property
    def catalog(self) -> pyiceberg.catalog.Catalog:
        """
        Create Iceberg catalog object of type Glue or SQL (local) based on the configuration.

        The catalog is loaded using the `load_catalog` function from the `pyiceberg.catalog` module.
        The configuration parameters for the catalog are retrieved from the handler's keyword arguments.
        How credentials are passed might be different in next pyiceberg versions.

        Returns:
            Catalog: The loaded Iceberg catalog.
        """

        catalog = load_catalog(
            name=self.catalog_name,
            type=self.catalog_type,
            uri=self.catalog_uri,
            **{
                # Minimal set of parameters required to create a catalog
                "client.region": self.aws_region,
                # S3 endpoint is required to be overridden for local testing by localstack endpoint
                "s3.endpoint": getenv("AWS_S3_ADDR", "s3.eu-central-1.amazonaws.com"),
                # FileIO implementation to be used by the catalog for working with underlying files
                # see https://py.iceberg.apache.org/configuration/#fileio
                "py-io-impl": "pyiceberg.io.pyarrow.PyArrowFileIO",
            },
        )
        return catalog
