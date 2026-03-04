# Python Standard Library
from pathlib import Path

# Third Party Dependencies
import yaml

# Baku Dependencies
from scripts.iam_automation.config import BASE_GROUP

GROUPS_PATH = ("jobs", "manage-redshift-user-groups", "params", "groups-users")


def load_groups(yaml_path: Path) -> tuple[dict, dict[str, list[str]]]:
    """Load YAML file and return (full_data, groups_dict)."""
    data = yaml.safe_load(yaml_path.read_text())
    groups = data
    for key in GROUPS_PATH:
        groups = groups[key]
    return data, groups


def user_exists(groups: dict[str, list[str]], username: str) -> bool:
    """Return True if username appears in any group."""
    return any(username in members for members in groups.values())


def add_user_to_groups(yaml_path: Path, username: str, roles: list[str]) -> list[str]:
    """Add username to each role group. Returns list of modified groups.

    Raises ValueError if:
    - A requested group does not exist in the YAML
    - The user is new (not in any group) and n26_users is not in roles
    """
    data, groups = load_groups(yaml_path)

    # Validate all groups exist before making any changes
    for role in roles:
        if role not in groups:
            raise ValueError(f"Group '{role}' not found in YAML file")

    # If user doesn't exist anywhere, n26_users must be in the request
    if not user_exists(groups, username) and BASE_GROUP not in roles:
        raise ValueError(f"New user '{username}' must be added to '{BASE_GROUP}' — " f"include it in the request")

    modified = []
    for role in roles:
        if username in groups[role]:
            print(f"    WARNING: {username} already in {role} — skipping")
            continue
        groups[role].append(username)
        groups[role].sort()
        modified.append(role)

    if modified:
        yaml_path.write_text(yaml.dump(data, sort_keys=False, default_flow_style=False))

    return modified
