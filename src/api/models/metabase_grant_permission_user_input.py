# Baku Dependencies
from api.models import IdentityName, RelatedJiraTicket, RequestedObjects
from automation.generators.permissions_management import MetabaseFlavor


class MetabaseGrantPermissionUserInput(RelatedJiraTicket, RequestedObjects, IdentityName):
    metabase_flavor: MetabaseFlavor
    bypass_checks: bool = False
