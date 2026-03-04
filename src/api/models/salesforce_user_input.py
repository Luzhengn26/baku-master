# Python Standard Library
from typing import Annotated

# Third Party Dependencies
from pydantic import StringConstraints

# Baku Dependencies
from api.models import PipelineOwnerEmail, RelatedJiraTicket


class SalesforceUserInput(RelatedJiraTicket, PipelineOwnerEmail):
    source_table: Annotated[
        str,
        StringConstraints(
            min_length=1,
            strip_whitespace=True,
            strict=True,
            to_lower=True,
            pattern=r"^[a-zA-Z][a-zA-Z0-9_]{0,76}$",
        ),
    ] = "salesforce_table"
