# Baku Dependencies
from api.models import IdentityName, RelatedJiraTicket, RequestedObjects
from automation.generators.permissions_management import MetabaseFlavor


class MetabaseRevokePermissionUserInput(RelatedJiraTicket, RequestedObjects, IdentityName):
    metabase_flavor: MetabaseFlavor
