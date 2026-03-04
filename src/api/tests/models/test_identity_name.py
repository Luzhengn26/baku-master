# Third Party Dependencies
import pytest
from pydantic import ValidationError

# Baku Dependencies
from api.models import IdentityName


@pytest.mark.parametrize(
    "identity_name",
    [
        # Happy path tests
        ("valid_group"),
        ("another_valid_group"),
        ("my_group"),
    ],
)
def test_revoke_permission_user_input_happy_path(identity_name):
    """Test valid inputs for the IdentityName model."""
    model = IdentityName(identity_name=identity_name)
    assert model.identity_name == identity_name


@pytest.mark.parametrize(
    "identity_name",
    [
        # Invalid identity_name
        ("1invalid_group",),
        ("",),
    ],
)
def test_revoke_permission_user_input_sad_path(identity_name):
    """Test invalid inputs for the IdentityName model."""
    with pytest.raises(ValidationError):
        IdentityName(identity_name=identity_name)
