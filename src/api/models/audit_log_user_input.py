# Python Standard Library
from typing import Annotated

# Third Party Dependencies
from pydantic import StringConstraints

# Baku Dependencies
from api.models import PipelineOwnerEmail, RelatedJiraTicket


class AuditLogUserInput(RelatedJiraTicket, PipelineOwnerEmail):
    source_database: Annotated[
        str,
        StringConstraints(min_length=1, strip_whitespace=True, strict=True, pattern=r"^[a-z_][a-z0-9_]{0,62}$"),
    ] = "database"
    source_schema: Annotated[
        str,
        StringConstraints(min_length=1, strip_whitespace=True, strict=True, pattern=r"^[a-z_][a-z0-9_]{0,62}$"),
    ] = "schema"
    source_table: Annotated[
        str,
        StringConstraints(min_length=1, strip_whitespace=True, strict=True, pattern=r"^[a-z_][a-z0-9_]{0,62}$"),
    ] = "table_name"
