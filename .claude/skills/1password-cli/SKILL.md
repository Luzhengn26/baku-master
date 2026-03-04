---
name: 1password-cli
description: This skill should be used when the user asks to retrieve, manage, inject, or share secrets using the 1Password CLI (`op`). This includes reading passwords or credentials, creating or editing vault items, injecting secrets into config files, running commands with secret environment variables, sharing credentials, and managing vault access. Trigger on mentions of "1password", "op cli", "vault", "secret", "credential", or requests to fetch/inject passwords.
---

# 1Password CLI (`op`)

## Overview

Interact with 1Password vaults and secrets via the `op` CLI. This skill covers reading secrets, managing items, injecting secrets into configuration files, running processes with secret env vars, sharing credentials, and managing vault access.

## Prerequisites

The `op` CLI must be installed and the user must be signed in. To verify:

```bash
op whoami
```

If not signed in, run `op signin` first. The CLI connects to the 1Password desktop app for biometric authentication.

## Common Tasks

### Read a Secret

To retrieve a secret value, use the `op://` URI format (`op://<vault>/<item>/<field>`):

```bash
op read "op://VaultName/ItemName/fieldName"
```

To get a specific field from an item by name:

```bash
op item get "ItemName" --fields password
```

For full command reference, see `references/op-commands.md`.

### Inject Secrets into Config Files

To populate a template file containing `{{ op://... }}` placeholders with real values:

```bash
op inject -i template.tpl -o output.env
```

Template format uses double-brace placeholders:
```
DB_PASSWORD={{ op://Vault/Database/password }}
```

### Run a Process with Secret Env Vars

To pass secrets as environment variables to a process without persisting them:

```bash
op run --env-file .env -- <command>
```

The `.env` file uses bare `op://` references (no braces):
```
API_KEY=op://Vault/Item/credential
```

Secrets exist only for the lifetime of the spawned process.

### Create or Edit Items

To create a new login item:

```bash
op item create --category login --title "Title" --vault "Vault" username=user password=pass
```

To edit an existing item's field:

```bash
op item edit "Title" password=new-value
```

### Share Credentials

To generate a shareable link (works with non-1Password users):

```bash
op item share "ItemName"
```

Add `--view-once` for single-view links, `--emails` to restrict recipients, `--expires-in` for custom expiry.

### Manage Vault Access

To grant or revoke vault permissions:

```bash
op vault user grant --vault "Vault" --user "user@company.com" --permissions allow_viewing
op vault user revoke --vault "Vault" --user "user@company.com" --permissions allow_editing
```

## Resources

### references/

- **`op-commands.md`** — Full command reference for all `op` CLI operations including setup, reading, creating, editing, deleting, injecting, running, sharing, vault access management, and shell plugins. Consult this file for exact flag syntax and advanced usage patterns.
