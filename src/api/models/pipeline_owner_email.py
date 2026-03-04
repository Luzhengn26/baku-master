# Python Standard Library
from typing import Annotated

# Third Party Dependencies
from pydantic import BaseModel, StringConstraints


class PipelineOwnerEmail(BaseModel):
    pipeline_owner_email: (
        Annotated[
            str,
            StringConstraints(strip_whitespace=True, strict=True, pattern=r"^(([a-zA-Z]+[.-])*[a-zA-Z]+@n26.com)?$"),
        ]
        | None
    ) = "name.surname@n26.com"
