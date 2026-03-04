# Python Standard Library
from typing import Annotated

# Third Party Dependencies
from pydantic import StringConstraints

# Baku Dependencies
from api.models import PipelineOwnerEmail, RelatedJiraTicket


class GoogleSheetsUserInput(RelatedJiraTicket, PipelineOwnerEmail):
    sheet_url: Annotated[
        str,
        StringConstraints(
            min_length=1,
            strip_whitespace=True,
            strict=True,
            pattern=r"^https:\/\/docs.google.com\/spreadsheets\/d\/[a-zA-Z0-9_-]{30,50}(\/edit|$)",
        ),
    ] = "https://docs.google.com/spreadsheets/d/your_google_sheet_link"
    tab_name: Annotated[
        str,
        StringConstraints(
            min_length=1,
            strip_whitespace=True,
        ),
    ] = "tab_name"
