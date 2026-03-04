# Python Standard Library
import sys
from unittest.mock import seal

# Third Party Dependencies
import pytest

# Baku Dependencies
from baku.exceptions import UnknownJobError
from baku.jobs import JobInterface
from baku.utils.importer import get_class_object


@pytest.fixture
def mock_module(mocker):
    """Fixture to allow us to assert if the correct job has been imported"""

    sys.modules["mock_module"] = mocker.MagicMock()
    sys.modules["mock_module"].MockJob = mocker.MagicMock(spec=JobInterface)
    sys.modules["mock_module"].MockJob.return_value = None

    # lock our mock object so no further attributes are created
    seal(sys.modules["mock_module"])

    yield sys.modules["mock_module"]

    # cleanup after test case ends
    del sys.modules["mock_module"]


def test_get_class_object(mock_module):
    module_path = "mock_module"
    class_name = "MockJob"

    # get class object
    klass = get_class_object(module_path, class_name)

    # instantiate a new job from class
    _ = klass()

    assert mock_module.MockJob.called
    assert isinstance(mock_module.MockJob, JobInterface)


def test_get_invalid_class_object(mock_module):
    module_path = "mock_module"
    class_name = "InvalidMockJob"

    with pytest.raises(UnknownJobError):
        # get class object
        _ = get_class_object(module_path, class_name)
