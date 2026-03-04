# Third Party Dependencies
import pytest
from pydantic import ValidationError

# Baku Dependencies
from api.models import RequestedObjects


@pytest.mark.parametrize(
    "requested_objects, expected_requested_objects",
    [
        # Happy path tests
        (
            ["schema1.object1"],
            ["schema1.object1"],
        ),
        # Test comma separated values
        (
            ["schema1.object1,schema2.object2"],
            ["schema1.object1", "schema2.object2"],
        ),
        # Test newline separated values
        (
            ["schema1.object1\nschema2.object2"],
            ["schema1.object1", "schema2.object2"],
        ),
        # Test newline and comma separated values
        (
            ["schema1.object1\nschema2.object2, schema3.object3"],
            ["schema1.object1", "schema2.object2", "schema3.object3"],
        ),
        # Test newline and comma separated values not in first position
        (
            ["schema1.object1", "schema2.object2,\n schema3.object3"],
            ["schema1.object1", "schema2.object2", "schema3.object3"],
        ),
        # Test defaults
        (
            ["etl_reporting.your_requested_object"],
            ["etl_reporting.your_requested_object"],
        ),
    ],
)
def test_revoke_permission_user_input_happy_path(requested_objects, expected_requested_objects):
    """Test valid inputs for the RequestedObjects model."""
    model = RequestedObjects(requested_objects=requested_objects)
    assert model.requested_objects == expected_requested_objects


@pytest.mark.parametrize(
    "requested_objects",
    [
        # Invalid requested_objects
        (["invalid_object_name"],),
        (["schema1.object1,schema2"],),
        (["invalid_object_name\nschema2"],),
    ],
)
def test_revoke_permission_user_input_sad_path(requested_objects):
    """Test invalid inputs for the RequestedObjects model."""
    with pytest.raises(ValidationError):
        RequestedObjects(requested_objects=requested_objects)
