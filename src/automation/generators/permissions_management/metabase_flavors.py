# Python Standard Library
from enum import Enum


class MetabaseFlavor(Enum):
    """
    Simple Enum to explicit the currently supported and existing metabase flavor
    """

    BIZOPS = "bizops"
    PRODUCT = "product"
    GENERIC = "generic"
    FINCRIME = "fincrime"
    MARKETING = "marketing"
    PROVISIONED = "provisioned"
