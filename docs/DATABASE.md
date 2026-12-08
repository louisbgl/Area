# Database

What the server stores in Postgres, and why it's shaped this way. The choice of Postgres itself is in [ADR 0003](adr/0003-persistence-postgresql.md).

The exact columns are in the models (`server/src/area_server/*/models.py`). This page explains the decisions.

## Tables

```mermaid
erDiagram
    users ||--o{ email_confirmations : confirms
    users ||--o{ auth_sessions : "logs in"
    users ||--o{ oauth_states : "starts OAuth"
    users ||--o{ connections : connects
    users ||--o{ workflows : owns
    workflows ||--o| hook_states : "polled with"
    workflows ||--o{ seen_events : "already saw"
    workflows ||--o{ runs : runs
    runs ||--|{ run_steps : "made of"
```

| Table | What's in it |
| --- | --- |
| `users` | One row per account. The email is the username, unique whatever its case. |
| `email_confirmations` | Pending email confirmations. Deleted once used. |
| `auth_sessions` | One row per login: the access token and the refresh token, both hashed. |
| `oauth_states` | Service connections in progress, between `start` and `callback`. Deleted at callback. |
| `connections` | A user's connected services and their tokens. One per service per user. |
| `workflows` | The workflow document, as JSON, plus `enabled` and `trigger_type`. |
| `hook_states` | Where each workflow's hook is: ETag, last id seen... Depends on the service. |
| `seen_events` | Every event a workflow already handled. Never handled twice. |
| `runs` | One row per time a workflow fired. |
| `run_steps` | What each node did during a run. |

## Rules for every table

- **Ids are UUID v7.** Made in Python. They sort by creation time.
- **Dates are `timestamptz`**, in UTC.
- **Fixed lists of values** (like a run's status) are `text` with a `CHECK`, not Postgres enums. Alembic handles enums badly.
- **Tokens we issue are stored as a SHA-256 hash**, never in clear. They are long random values, so a slow hash like argon2 adds nothing. Passwords use argon2id.

## Deleting

Deleting a user deletes everything they own: sessions, connections, workflows, and through workflows, their hook state and runs. The database does it (`ON DELETE CASCADE`).

The database can't revoke tokens at GitHub and others. The server must do that before deleting.

## Decisions

### `enabled` and `trigger_type` are columns

The rest of the workflow is one JSON column, saved and loaded whole.

- `enabled` is changed alone by `PATCH`, so it lives only in its column. The API puts it back in the document when sending it.
- `trigger_type` lets hooks find "all enabled workflows on `github.new_issue`" with an index.

**Bad:** `trigger_type` is a copy of a value in the JSON. Only the save code may write it.

### Hook state belongs to each workflow

Each workflow has its own `hook_states` row and its own `seen_events`.

**Bad:**

- Two identical workflows poll the same thing twice.
- When a `PUT` changes the trigger, the server must reset that state. Otherwise old events could fire on the new trigger.

### A run is saved before anything happens

When a hook sees a new event, it saves the `seen_events` row **and** a `pending` run in one transaction. The engine then picks up pending runs.

If the server crashes or a reaction fails, the run is still there. Nothing is lost, and retries (ENG-RETRY) build on it without a broker. This fixes the "lost notifications" problem of the PoCs (ADR 0001).

Run status: `pending`, `running`, `succeeded`, `failed`.

**Bad:** runs and steps grow forever until we decide how long to keep them.

### A run keeps a copy of its workflow

The workflow can be edited after a run. The run keeps the definition it ran with, so its history still makes sense.

**Bad:** the definition is stored again in each run.

### Refreshing replaces the refresh token

`POST /auth/refresh` overwrites the refresh token hash in the session. An old refresh token matches nothing, so it's refused.

**Bad:** we can't tell a reused (maybe stolen) token from a wrong one, so we can't kill the whole session when it happens.

### One connection per service per user

**Bad:** a user can't connect two GitHub accounts.

## Not in the database yet

| What | When |
| --- | --- |
| OIDC identities (Google login...) | With OIDC login (#40). `password_hash` becomes optional then. |
| Encrypted service tokens | With SEC-CRYPTO (#50). Stored in clear until then. |
| Cleanup of old `seen_events` and runs | To decide. |
