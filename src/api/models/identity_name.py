# Python Standard Library
from typing import Annotated

# Third Party Dependencies
from pydantic import BaseModel, StringConstraints


class IdentityName(BaseModel):
    identity_name: Annotated[
        str,
        StringConstraints(min_length=1, strip_whitespace=True, strict=True, pattern=r"^[a-zA-Z][a-zA-Z0-9_]{0,127}$"),
    ] = "my_group"
