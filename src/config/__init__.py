from .config import Config
from .utils import load_configurations

""" Holds a reference of the Baku's configuration.
It's lazy loaded so it has an empty configuration at first that should be initialized with the application.
"""
config = None
