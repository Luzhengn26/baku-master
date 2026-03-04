# Baku Dependencies
from api.models import IdentityName, RelatedJiraTicket, RequestedObjects


class DwhGrantPermissionUserInput(RelatedJiraTicket, RequestedObjects, IdentityName):
    bypass_checks: bool = False
