# Python Standard Library
import hashlib
import secrets
import subprocess

# Baku Dependencies
from scripts.iam_automation.config import ONEPASSWORD_VAULT, REDSHIFT_DATABASE, REDSHIFT_PORT, REDSHIFT_SERVER


def _item_title(username: str) -> str:
    return f"Redshift - Live - Fra - {username}"


def run_op(*args: str) -> str:
    result = subprocess.run(["op", *args], capture_output=True, text=True, check=True)
    return result.stdout.strip()


def generate_password() -> str:
    return secrets.token_urlsafe(24)


def store_credentials(username: str, password: str) -> None:
    run_op(
        "item",
        "create",
        "--category",
        "database",
        "--title",
        _item_title(username),
        "--vault",
        ONEPASSWORD_VAULT,
        "type=postgresql",
        f"server={REDSHIFT_SERVER}",
        f"port={REDSHIFT_PORT}",
        f"database={REDSHIFT_DATABASE}",
        f"username={username}",
        f"password={password}",
    )


def share_credentials(username: str, email: str) -> str:
    share_url = run_op(
        "item",
        "share",
        _item_title(username),
        "--vault",
        ONEPASSWORD_VAULT,
        "--emails",
        email,
        "--expires-in",
        "7d",
    )
    return share_url


def md5_hash_password(password: str, username: str) -> str:
    """Redshift MD5 password hash: 'md5' + MD5(password + username)."""
    digest = hashlib.md5((password + username).encode("utf-8")).hexdigest()
    return f"md5{digest}"


def store_and_share(username: str, email: str) -> tuple[str, str, str]:
    password = generate_password()
    password_md5 = md5_hash_password(password, username)
    store_credentials(username, password)
    try:
        share_url = share_credentials(username, email)
    except subprocess.CalledProcessError as exc:
        print(
            f"[1Password share failed: {exc}]\n"
            f"Item was created but could not be shared. "
            f"Generated password for {username}: {password}\n"
            f"Please share the item manually via 1Password."
        )
        raise
    return password_md5, share_url, password
