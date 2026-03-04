# Third Party Dependencies
import pytest
from pydantic import ValidationError

# Baku Dependencies
from api.models import PipelineOwnerEmail


# Positive Scenarios: Happy Days
@pytest.mark.parametrize(
    "pipeline_owner_email",
    [
        # Valid cases
        ("owner@n26.com"),
        ("user@n26.com"),
        # Edge cases
        ("valid@n26.com"),
        (None),
        ("data-team@n26.com"),
    ],
)
def test_pipeline_owner_email_happy_paths(pipeline_owner_email):
    base_user_input = PipelineOwnerEmail(
        pipeline_owner_email=pipeline_owner_email,
    )
    assert base_user_input.pipeline_owner_email == pipeline_owner_email


# Negative Scenarios: Sad Days
@pytest.mark.parametrize(
    "pipeline_owner_email",
    [
        ("owner@NotN26.com"),
        ("@n26.com"),
        ("owner@Not@n26.com"),
        ("owner@@n26.com"),
        ("@n26.com"),
    ],
)
def test_base_user_input_unhappy_path(pipeline_owner_email):
    with pytest.raises(ValidationError):
        PipelineOwnerEmail(
            pipeline_owner_email=pipeline_owner_email,
        )
