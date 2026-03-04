"""CLI entrypoint for IAM automation — provisions Redshift DWH access."""

from __future__ import annotations

# Python Standard Library
import argparse
import shutil
import subprocess
from pathlib import Path

# Baku Dependencies
from scripts.iam_automation.config import USER_GROUPS_YAML_PATH
from scripts.iam_automation.gchat_notifier import format_notification, notify_user
from scripts.iam_automation.github_pr import create_pr
from scripts.iam_automation.jira_client import assign_tickets, fetch_tickets, group_by_email, transition_tickets
from scripts.iam_automation.onepassword import store_and_share
from scripts.iam_automation.redshift import RedshiftClient
from scripts.iam_automation.yaml_modifier import add_user_to_groups, load_groups, user_exists


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Provision Redshift DWH access from Jira grant tickets.",
    )
    parser.add_argument(
        "ticket_keys",
        nargs="*",
        metavar="TICKET_KEY",
        help="Specific ticket keys (e.g. DWH-6354). If omitted, auto-fetches open grants via JQL.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Show what would be done without making changes.",
    )
    parser.add_argument(
        "--skip-1password",
        action="store_true",
        help="Skip credential storage and sharing via 1Password.",
    )
    parser.add_argument(
        "--skip-gchat",
        action="store_true",
        help="Skip Google Chat notification.",
    )
    parser.add_argument(
        "--skip-redshift",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="Skip Redshift CREATE USER execution (default: skipped).",
    )
    parser.add_argument(
        "--jql",
        default=None,
        help="Custom JQL query override for ticket fetching.",
    )
    parser.add_argument(
        "--repo-dir",
        default=".",
        help="Path to the baku repository working directory (default: current dir).",
    )
    return parser


def _check_prerequisites(args: argparse.Namespace) -> None:
    """Validate that required CLI tools are available on PATH."""
    tools = ["acli", "git", "gh"]
    if not args.skip_1password:
        tools.append("op")
    missing = [t for t in tools if shutil.which(t) is None]
    if missing:
        raise RuntimeError(f"Required CLI tools not found on PATH: {', '.join(missing)}")


def _print_dry_run(request, args: argparse.Namespace, groups_str: str, *, is_new_user: bool) -> None:
    """Print what would be done for a single user without making changes."""
    print("    [DRY RUN] Would assign tickets to current user")
    print("    [DRY RUN] Would transition tickets to In Progress")
    print(f"    [DRY RUN] Would add {request.redshift_username} to {groups_str} in {USER_GROUPS_YAML_PATH}")
    print("    [DRY RUN] Would create PR via gh")
    if is_new_user and not args.skip_1password:
        print("    [DRY RUN] Would store/share credentials via 1Password")
    if is_new_user and not args.skip_redshift:
        print("    [DRY RUN] Would execute against Redshift:")
        for stmt in RedshiftClient.build_create_user_statements(request.redshift_username, "md5***"):
            print(f"      {stmt};")
    if is_new_user and not args.skip_gchat:
        print("    [DRY RUN] Would send Google Chat DM")
    print("    [DRY RUN] Would transition tickets to Done")
    print()


def _reset_yaml(repo_dir: Path, yaml_path: Path) -> None:
    """Restore the YAML file to its origin/master state."""
    result = subprocess.run(
        ["git", "show", f"origin/master:{USER_GROUPS_YAML_PATH}"],
        capture_output=True,
        text=True,
        check=True,
        cwd=repo_dir,
    )
    yaml_path.write_text(result.stdout)


def run(args: argparse.Namespace) -> None:
    repo_dir = Path(args.repo_dir).resolve()
    yaml_path = repo_dir / USER_GROUPS_YAML_PATH

    _check_prerequisites(args)

    # 1. Fetch and group tickets
    ticket_keys = args.ticket_keys or None
    tickets = fetch_tickets(ticket_keys, jql_override=args.jql)
    if not tickets:
        print("No matching tickets found.")
        return

    requests = group_by_email(tickets)
    print(f"Found {len(tickets)} ticket(s) for {len(requests)} user(s).\n")

    successes: list[str] = []
    failures: list[tuple[str, str]] = []

    for request in requests:
        ticket_keys_str = ", ".join(request.ticket_keys)
        groups_str = ", ".join(request.role_names)
        print(f"--- {request.email} ({request.redshift_username}) ---")
        print(f"    Tickets: {ticket_keys_str}")
        print(f"    Groups:  {groups_str}")

        _, groups = load_groups(yaml_path)
        is_new_user = not user_exists(groups, request.redshift_username)
        print(f"    Status:  {'new user' if is_new_user else 'existing user'}")

        if args.dry_run:
            _print_dry_run(request, args, groups_str, is_new_user=is_new_user)
            continue

        try:
            # 2. Assign tickets to current user
            assign_tickets(request)
            print("    Assigned to current user.")

            # 3. Transition tickets to In Progress
            transition_tickets(request, "In Progress")
            print("    Transitioned to In Progress.")

            # 4. Modify YAML
            modified_groups = add_user_to_groups(yaml_path, request.redshift_username, request.role_names)
            if not modified_groups:
                print("    User already in all requested groups — skipping PR.")
            else:
                print(f"    Added to groups: {', '.join(modified_groups)}")

            # 5. Create PR
            pr_url = ""
            if modified_groups:
                pr_url = create_pr(repo_dir, request, modified_groups)
                print(f"    PR: {pr_url}")

            # Reset YAML to origin/master for next user
            _reset_yaml(repo_dir, yaml_path)

            # 6. Store/share credentials via 1Password
            share_link = ""
            password_md5 = ""
            if is_new_user and not args.skip_1password:
                password_md5, share_link, _password = store_and_share(request.redshift_username, request.email)
                print("    1Password: credentials stored and shared (expires in 7d)")
                print(f"    Share link: {share_link}")
            elif not is_new_user:
                print("    1Password: skipped (existing user)")

            # 6b. Create Redshift user (or print SQL for manual execution)
            if not args.skip_redshift:
                if not password_md5:
                    raise RuntimeError("Cannot create Redshift user without 1Password credentials (--skip-1password)")
                with RedshiftClient() as rs:
                    rs.create_user(request.redshift_username, password_md5)
                print("    Redshift: user created.")
            elif password_md5:
                print("    Redshift: skipped (run manually):")
                for stmt in RedshiftClient.build_create_user_statements(request.redshift_username, password_md5):
                    print(f"      {stmt};")

            # 7. Google Chat notification
            if is_new_user:
                message = format_notification(request, share_link)
                if not args.skip_gchat:
                    success = notify_user(request.email, message)
                    if success:
                        print("    Google Chat: notification sent.")
                else:
                    print(f"\n    --- Message for {request.email} ---")
                    print(f"    {message.replace(chr(10), chr(10) + '    ')}")
                    print("    ---")
            else:
                print("    Google Chat: skipped (existing user)")

            # 8. Transition tickets to Done
            transition_tickets(request, "Done")
            print("    Transitioned to Done.")
            print()

            successes.append(request.email)

        except (subprocess.CalledProcessError, ValueError, RuntimeError) as exc:
            print(f"    ERROR: {exc}")
            # Attempt to revert tickets back to Open
            try:
                transition_tickets(request, "Open")
                print("    Reverted tickets to Open.")
            except Exception:
                print("    WARNING: Could not revert tickets to Open — manual cleanup needed.")
            # Reset YAML for the next user
            try:
                _reset_yaml(repo_dir, yaml_path)
            except Exception:
                pass
            failures.append((request.email, str(exc)))
            print()
            continue

    if failures:
        print(f"Completed with errors: {len(successes)} succeeded, {len(failures)} failed.")
        for email, error in failures:
            print(f"  FAILED: {email} — {error}")
    else:
        print("All done.")


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()
    run(args)


if __name__ == "__main__":
    main()
