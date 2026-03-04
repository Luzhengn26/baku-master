# Python Standard Library
from typing import Annotated

# Third Party Dependencies
from pydantic import StringConstraints

# Baku Dependencies
from api.models import PipelineOwnerEmail, RelatedJiraTicket


class CsvExtractUserInput(RelatedJiraTicket, PipelineOwnerEmail):
    # TODO change s3 URL to URI (just the variable name)
    # s3 URL = https://my-bucket.s3.amazonaws.com/my-file.txt
    # s3 URI = s3://my-bucket/my-file.txt
    s3_file_url: Annotated[
        str,
        StringConstraints(
            min_length=1, strip_whitespace=True, strict=True, pattern=r"^s3:\/\/([a-zA-Z0-9.\-_]+)\/(.+)$"
        ),
    ] = "s3://my-bucket/my-file.txt"
    table_name: Annotated[
        str,
        StringConstraints(
            min_length=1,
            strip_whitespace=True,
        ),
    ] = "table_name"
    delimiter: str
