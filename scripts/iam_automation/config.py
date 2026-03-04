# Python Standard Library
import re

BAKU_REPO = "n26/baku"
USER_GROUPS_YAML_PATH = "pipelines/maintenance/redshift/security/redshift-manage-user-groups-eu.yaml"
JIRA_BASE_URL = "https://number26-jira.atlassian.net/browse"
ONEPASSWORD_VAULT = "Employee"
REDSHIFT_SERVER = "n26-dwh.teleport.access26.de"
REDSHIFT_PORT = "80"
REDSHIFT_DATABASE = "n26"

SUMMARY_PATTERN = re.compile(r"\[Grant\]\s*\[(.+?)\]\s*\((.+?)\):\s*(.+)")

BASE_GROUP = "n26_users"
HUMAN_CONNECTION_LIMIT = 3

JQL_OPEN_GRANTS = (
    'project = IAM AND summary ~ "Grant" '
    'AND summary ~ "redshift_data_warehouse" '
    'AND status in ("Open", "To Do") '
    "AND (assignee is EMPTY OR assignee = currentUser())"
)
