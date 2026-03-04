# Baku Dependencies
from api.models import IdentityName, RelatedJiraTicket, RequestedObjects


class DwhRevokePermissionUserInput(RelatedJiraTicket, RequestedObjects, IdentityName):
    pass
