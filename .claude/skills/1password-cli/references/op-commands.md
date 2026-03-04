# 1Password CLI (`op`) Command Reference

## Setup & Authentication

```bash
# Sign in (connects to 1Password desktop app or prompts for credentials)
op signin

# Check current session
op whoami
```

## Reading Secrets

```bash
# List all vaults
op vault list

# List items in a vault
op item list --vault "VaultName"

# Get a full item (all fields)
op item get "ItemName"

# Get a single field value
op item get "ItemName" --fields password

# Read by secret reference URI
op read "op://VaultName/ItemName/fieldName"
```

## Managing Items

```bash
# Create a login item
op item create --category login --title "ItemTitle" \
  --vault "VaultName" username=me password=secret

# Edit a field on an existing item
op item edit "ItemTitle" password=new-secret

# Delete an item
op item delete "ItemTitle"
```

## Injecting Secrets into Config Files

Given a template file (e.g., `config.tpl`) with `{{ op://Vault/Item/field }}` placeholders:

```
DB_HOST=localhost
DB_PASSWORD={{ op://Vault/Database/password }}
API_KEY={{ op://Vault/API/credential }}
```

Inject real values:

```bash
op inject -i config.tpl -o config.env
```

## Running Commands with Secrets as Env Vars

Given an `.env` file with `op://` secret references:

```
API_KEY=op://Vault/Item/credential
DB_PASSWORD=op://Vault/Database/password
```

Pass them to a process (secrets only live for the process lifetime):

```bash
op run --env-file .env -- ./my-app
```

## Sharing Credentials

```bash
# Share an item — returns a unique link (works with non-1Password users)
op item share "ItemName"

# Restrict to specific email addresses
op item share "ItemName" --emails "user@company.com,other@example.com"

# Expire after custom duration (default 7 days)
op item share "ItemName" --expires-in 1d

# Single-view link
op item share "ItemName" --view-once

# Combined: single-view, restricted recipient
op item share "ItemName" --emails "user@company.com" --view-once
```

## Vault Access Management (Teams/Families/Business)

```bash
# List users with access to a vault
op vault user list --vault "VaultName"

# Grant view access
op vault user grant --vault "VaultName" --user "user@company.com" \
  --permissions allow_viewing

# Grant view and edit access
op vault user grant --vault "VaultName" --user "user@company.com" \
  --permissions allow_viewing,allow_editing

# Revoke access
op vault user revoke --vault "VaultName" --user "user@company.com" \
  --permissions allow_editing

# Grant access via group membership
op group user grant --group "GroupName" --user "user@company.com"
```

## Shell Plugins

Lets CLIs like `aws`, `gh`, or `ssh` authenticate through 1Password instead of storing credentials in dotfiles.

```bash
# List available plugins
op plugin list

# Set up a plugin (e.g., aws, gh, ssh)
op plugin init aws
```

## Secret Reference URI Format

The `op://` URI format is: `op://<vault>/<item>/<field>`

Examples:
- `op://Personal/GitHub/password`
- `op://Shared/Database/connection_string`
- `op://DevOps/AWS/access_key_id`

This format is used in:
- `op read` commands
- Template injection placeholders (`{{ op://... }}`)
- `.env` files for `op run`
