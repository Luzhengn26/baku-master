# Python Standard Library
import pathlib
import sys

# Append root path of automation module to sys.path so we can import the modules inside tests.
sys.path.append(str(pathlib.Path(__file__).absolute().parents[2]))

# Append Baku's root path to sys.path so we can import the modules inside tests.
sys.path.append(str(pathlib.Path(__file__).absolute().parents[3]))
