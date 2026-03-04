# Python Standard Library
from typing import Annotated

# Third Party Dependencies
from pydantic import BaseModel, StringConstraints


class RelatedJiraTicket(BaseModel):
    related_jira_ticket: Annotated[
        str,
        StringConstraints(strip_whitespace=True, strict=True, pattern=r"^[A-Z]+-\d+"),
    ] = "Jira ticket goes here 😎🚀 Example: XXL-666"  # regex for UPPERCASE letters followed by a dash, followed by numbers
