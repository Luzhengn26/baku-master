# Python Standard Library
import os

# Third Party Dependencies
from google.oauth2.service_account import Credentials
from googleapiclient.discovery import build

# Baku Dependencies
from scripts.iam_automation.models import UserProvisionRequest

CHAT_SCOPE = "https://www.googleapis.com/auth/chat.messages.create"
SERVICE_ACCOUNT_ENV_VAR = "GOOGLE_SERVICE_ACCOUNT_FILE"


def format_notification(request: UserProvisionRequest, share_link: str) -> str:
    first_name = request.email.split("@")[0].split(".")[0].capitalize()
    groups = ", ".join(request.role_names)
    return (
        f"Hi {first_name}! 👋\n"
        f"Your Redshift DWH access has been provisioned ✅\n"
        f"\n"
        f"Username: {request.redshift_username}\n"
        f"Groups: {groups}\n"
        f"\n"
        f"Next steps:\n"
        f"1. 🔑 Open the 1Password link below and save the credentials to your personal vault\n"
        f"   {share_link}\n"
        f"2. 📖 Follow the onboarding guide to get started\n"
        f"   https://chat.google.com/room/AAAAHR4VlB4/GQUcLc1xtk4/GQUcLc1xtk4?cls=10"
    )


def notify_user(email: str, message: str) -> bool:
    try:
        service = _build_chat_service(delegate_email=email)
        space = (
            service.spaces()
            .setup(
                body={
                    "space": {"spaceType": "DIRECT_MESSAGE"},
                    "memberships": [{"member": {"name": f"users/{email}", "type": "HUMAN"}}],
                }
            )
            .execute()
        )
        space_name = space["name"]
        service.spaces().messages().create(parent=space_name, body={"text": message}).execute()
        return True
    except Exception as exc:
        print(f"[Google Chat notification failed: {exc} — please send manually]" f"\n\nTo: {email}\n\n{message}")
        return False


def _build_chat_service(delegate_email: str):
    sa_file = os.environ[SERVICE_ACCOUNT_ENV_VAR]
    credentials = Credentials.from_service_account_file(sa_file, scopes=[CHAT_SCOPE])
    delegated_credentials = credentials.with_subject(delegate_email)
    return build("chat", "v1", credentials=delegated_credentials)
