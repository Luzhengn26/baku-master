# Python Standard Library
from importlib import import_module

# Baku Dependencies
from baku.exceptions import UnknownJobError


def get_class_object(module_path: str, class_name: str):
    """Dynamically instantiate an object from a string representing the class name.

    Usage:
        job_class = get_class_object("baku.jobs", "PassthroughJob")
        job_instance = job_class(params...)
    """

    try:
        module = import_module(module_path)
        return getattr(module, class_name)
    except AttributeError as err:
        raise UnknownJobError(f"Invalid job type: {class_name}") from err
