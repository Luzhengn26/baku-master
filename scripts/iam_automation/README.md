# IAM Automation — Redshift DWH Access Provisioning

Automates Redshift DWH access provisioning from Jira grant tickets.

## Workflow

![IAM Automation Workflow](docs/iam-automation-workflow.png)

Each user is processed independently. **New users** get the full flow (YAML + PR + 1Password + GChat). **Existing users** requesting additional groups only get YAML + PR + Jira transitions — 1Password and GChat are skipped. On failure the automation reverts the ticket to "Open", resets the YAML, and continues to the next user.

## Prerequisites

| Tool | Purpose | Required |
|------|---------|----------|
| `acli` | Jira ticket operations | Yes |
| `git` | Branch/worktree operations | Yes |
| `gh` | GitHub PR creation | Yes |
| `op` | 1Password credentials | No (`--skip-1password`) |
| `python3` | Runtime (3.13+) | Yes |

Optional: set `GOOGLE_SERVICE_ACCOUNT_FILE` env var for Google Chat notifications (or use `--skip-gchat`).

## Installation

`run.sh` auto-creates a virtualenv on first run. Manual setup:

```bash
cd scripts/iam_automation
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
```

## Usage

```bash
./scripts/iam_automation/run.sh [OPTIONS] [TICKET_KEYS...]
```

| Option | Description |
|--------|-------------|
| `TICKET_KEYS...` | Specific tickets (e.g. `DWH-6354`). Omit to auto-fetch via JQL. |
| `--dry-run` | Preview without making changes |
| `--skip-1password` | Skip credential storage |
| `--skip-gchat` | Skip Google Chat notification |
| `--jql <QUERY>` | Custom JQL override |
| `--repo-dir <PATH>` | Baku repo path (default: `.`) |

```bash
./scripts/iam_automation/run.sh --dry-run                          # Preview all open grants
./scripts/iam_automation/run.sh DWH-6354 DWH-6355                  # Specific tickets
./scripts/iam_automation/run.sh --skip-1password --skip-gchat DWH-6354  # Skip integrations
```

## Jira Ticket Format

Expected summary: `[Grant] [<application>] (<role>): <email>`

Example: `[Grant] [redshift_data_warehouse_(dwh)] (credit_risk): jane.doe@example.com`

Username derivation: `jane.doe@example.com` → `jane_doe_reader` (local part, dots to underscores, append `_reader`).

## Target YAML

Modifies `pipelines/maintenance/redshift/security/redshift-manage-user-groups-eu.yaml` at path `jobs > manage-redshift-user-groups > params > groups-users`.

- New users **must** include `n26_users` as a base group.
- Requested groups must already exist in the YAML.
- Members are kept sorted alphabetically.

## Testing

```bash
cd scripts/iam_automation && python -m pytest tests/ -v
```

All external CLI calls are mocked — no credentials needed.

## Troubleshooting

| Symptom | Fix |
|---------|-----|
| `Required CLI tools not found on PATH` | Install missing tool and ensure it's on PATH |
| `Summary does not match expected pattern` | Check ticket summary matches `[Grant] [app] (role): email` |
| `Group 'xxx' not found in YAML file` | Verify group exists in the target YAML |
| `New user must be added to 'n26_users'` | Include `n26_users` grant in the request |
| `gh pr create returned empty output` | Re-authenticate: `gh auth login` |
| `1Password share failed` | Check `op whoami`; password is printed for manual recovery |
| `Google Chat notification failed` | Set `GOOGLE_SERVICE_ACCOUNT_FILE` or use `--skip-gchat` |

## Future Work

### Google Chat Authentication

Currently requires a Google service account with domain-wide delegation and the `chat.messages.create` scope. Could be improved by using a shared service account or OAuth2 user credentials.

### Redshift User Provisioning

The `CREATE USER` SQL step is still manual (see [Confluence](https://number26-jira.atlassian.net/wiki/spaces/PLE/pages/3883073578/Redshift+User+Management)). Key gaps to automate:

- **MD5 password hashing** — Redshift requires `md5` + MD5(password + username) format
- **SQL execution** via Teleport (`CREATE USER`, `ALTER USER`, connection limits)
- **Pre-existence check** — query `svl_user_info` before creation

Password generation and 1Password storage already exist in `onepassword.py`.
