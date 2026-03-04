# Python Standard Library
import secrets
import shutil
import subprocess
import tempfile
from pathlib import Path

# Third Party Dependencies
# Third-Party Libraries
from jinja2 import Template

# Baku Dependencies
from scripts.iam_automation.config import BAKU_REPO, JIRA_BASE_URL, USER_GROUPS_YAML_PATH
from scripts.iam_automation.models import UserProvisionRequest

_TEMPLATE_PATH = Path(__file__).parent / "templates" / "pr_description.md.jinja2"


def format_branch_name(request: UserProvisionRequest) -> str:
    slug = request.redshift_username.replace("_", "-")
    suffix = secrets.token_hex(3)
    return f"{request.first_ticket_key}-add-{slug}-{suffix}"


def format_commit_message(request: UserProvisionRequest, modified_groups: list[str]) -> str:
    groups_str = ", ".join(modified_groups)
    return f"[{request.first_ticket_key}] Add {request.redshift_username} to {groups_str}"


def format_pr_body(request: UserProvisionRequest) -> str:
    template_text = _TEMPLATE_PATH.read_text()
    return Template(template_text).render(
        email=request.email,
        redshift_username=request.redshift_username,
        roles=request.roles,
        jira_base_url=JIRA_BASE_URL,
        yaml_path=USER_GROUPS_YAML_PATH,
    )


def create_pr(repo_dir: Path, request: UserProvisionRequest, modified_groups: list[str]) -> str:
    branch_name = format_branch_name(request)
    commit_message = format_commit_message(request, modified_groups)
    body = format_pr_body(request)

    yaml_path = repo_dir / USER_GROUPS_YAML_PATH
    modified_yaml = yaml_path.read_text()

    tmp_dir = Path(tempfile.mkdtemp(prefix="iam-pr-"))
    try:
        _setup_worktree(repo_dir, tmp_dir, branch_name)
        _apply_and_push(tmp_dir, modified_yaml, commit_message, branch_name)
        return _open_pr(tmp_dir, branch_name, commit_message, body)
    finally:
        _cleanup_worktree(repo_dir, tmp_dir, branch_name)


def _setup_worktree(repo_dir: Path, tmp_dir: Path, branch_name: str) -> None:
    """Fetch latest master and create a temporary worktree from it."""
    run_kwargs = {"capture_output": True, "text": True, "check": True, "cwd": repo_dir}
    subprocess.run(["git", "fetch", "origin", "master"], **run_kwargs)
    subprocess.run(
        ["git", "worktree", "add", "-b", branch_name, str(tmp_dir), "origin/master"],
        **run_kwargs,
    )


def _apply_and_push(tmp_dir: Path, modified_yaml: str, commit_message: str, branch_name: str) -> None:
    """Apply the YAML change in the worktree, commit, and push."""
    wt_kwargs = {"capture_output": True, "text": True, "check": True, "cwd": tmp_dir}
    wt_yaml = tmp_dir / USER_GROUPS_YAML_PATH
    wt_yaml.write_text(modified_yaml)
    subprocess.run(["git", "add", USER_GROUPS_YAML_PATH], **wt_kwargs)
    subprocess.run(["git", "commit", "-m", commit_message], **wt_kwargs)
    subprocess.run(["git", "push", "-u", "origin", branch_name], **wt_kwargs)


def _open_pr(tmp_dir: Path, branch_name: str, title: str, body: str) -> str:
    """Create a GitHub PR and return its URL."""
    wt_kwargs = {"capture_output": True, "text": True, "check": True, "cwd": tmp_dir}
    result = subprocess.run(
        [
            "gh",
            "pr",
            "create",
            "--repo",
            BAKU_REPO,
            "--title",
            title,
            "--body",
            body,
            "--head",
            branch_name,
            "--base",
            "master",
        ],
        **wt_kwargs,
    )
    lines = result.stdout.strip().splitlines()
    if not lines:
        raise RuntimeError(f"gh pr create returned empty output for branch {branch_name}")
    return lines[-1]


def _cleanup_worktree(repo_dir: Path, tmp_dir: Path, branch_name: str) -> None:
    """Remove the temporary worktree and local branch. Failures are suppressed."""
    try:
        subprocess.run(
            ["git", "worktree", "remove", "--force", str(tmp_dir)],
            capture_output=True,
            text=True,
            cwd=repo_dir,
        )
    except OSError:
        pass
    try:
        subprocess.run(
            ["git", "branch", "-D", branch_name],
            capture_output=True,
            text=True,
            cwd=repo_dir,
        )
    except OSError:
        pass
    try:
        if tmp_dir.exists():
            shutil.rmtree(tmp_dir)
    except OSError:
        pass
