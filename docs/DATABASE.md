# Database

What the server stores in Postgres, and why it's shaped this way. The choice of Postgres itself is in [ADR 0003](adr/0003-persistence-postgresql.md).

The models are in `server/src/area_server/*/models.py`. When they change, update the [Columns](#columns) below in the same PR.

## In short

- **A user owns everything.** Sessions, connections and workflows point to the user. Runs and hook state point to a workflow. Delete the user, and the database deletes the rest.
- **A workflow is one JSON document**, plus two columns we search on: `enabled` and `trigger_type`.
- **How an event flows:**
  1. A hook sees an event.
  2. In one transaction, it saves the event in `seen_events` and creates a `pending` run.
  3. The engine runs it, and writes one `run_steps` row per node.
- **What the database guarantees on its own:**

  | Guarantee | How |
  | --- | --- |
  | An event never fires twice | Primary key `(workflow_id, event_id)` on `seen_events` |
  | Nothing is left without its owner | Foreign keys with `ON DELETE CASCADE` |
  | No made-up status or duplicate email | `CHECK` and `UNIQUE` constraints |

- **We never store a token we issued**, only its SHA-256 hash. A stolen database dump doesn't give working sessions.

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
| `oauth_states` | Service connections in progress, between `start` and `complete`. Deleted at `complete`, or at `callback` if the user refused. |
| `connections` | A user's connected services and their tokens. One per service per user. |
| `workflows` | The workflow document, as JSON, plus `enabled` and `trigger_type`. |
| `hook_states` | Where each workflow's hook is: ETag, last id seen... Depends on the service. |
| `seen_events` | Every event a workflow already handled. Never handled twice. |
| `runs` | One row per time a workflow fired. |
| `run_steps` | What each node did during a run. |

## Columns

Every table with an `id` uses a UUID v7. *Optional* means the column can be empty (`NULL`). A foreign key (`→ users`) points to another table's `id`.

### `users`

| Column | Type | Notes |
| --- | --- | --- |
| `id` | uuid | Primary key |
| `email` | varchar(320) | Unique, always lowercase |
| `password_hash` | varchar | argon2id |
| `email_confirmed_at` | timestamptz | Optional. Empty until the email is confirmed |
| `created_at` | timestamptz | |

### `email_confirmations`

| Column | Type | Notes |
| --- | --- | --- |
| `token_hash` | bytea | Primary key. SHA-256 of the token sent by email |
| `user_id` | uuid | → `users` |
| `expires_at` | timestamptz | |

### `auth_sessions`

| Column | Type | Notes |
| --- | --- | --- |
| `id` | uuid | Primary key |
| `user_id` | uuid | → `users` |
| `access_token_hash` | bytea | Unique. Looked up on every request |
| `access_expires_at` | timestamptz | Short |
| `refresh_token_hash` | bytea | Unique. Replaced on each refresh |
| `refresh_expires_at` | timestamptz | Long |
| `created_at` | timestamptz | |

### `oauth_states`

| Column | Type | Notes |
| --- | --- | --- |
| `state_hash` | bytea | Primary key. SHA-256 of the OAuth `state` |
| `user_id` | uuid | → `users`. Who started the connection |
| `service` | varchar | `github`, `ntfy`... |
| `redirect_uri` | varchar | Where to send the client back |
| `code_verifier` | varchar | PKCE secret, sent when exchanging the code |
| `expires_at` | timestamptz | 10 minutes. Expired ones are deleted when the same user starts again |

### `connections`

| Column | Type | Notes |
| --- | --- | --- |
| `id` | uuid | Primary key |
| `user_id` | uuid | → `users`. Unique together with `service` |
| `service` | varchar | |
| `access_token` | varchar | Fernet authenticated ciphertext (SEC-CRYPTO) |
| `refresh_token` | varchar | Optional Fernet ciphertext. Not every service gives one |
| `expires_at` | timestamptz | Optional. Empty if the token doesn't expire |
| `scopes` | varchar | Space-separated, as OAuth sends them |
| `account_label` | varchar | Optional. Shown as "connected as ..." |
| `created_at`, `updated_at` | timestamptz | `created_at` is reset when the user connects again |

### `workflows`

| Column | Type | Notes |
| --- | --- | --- |
| `id` | uuid | Primary key |
| `user_id` | uuid | → `users` |
| `enabled` | boolean | Changed by `PATCH` |
| `trigger_type` | varchar | Copy of `trigger.type`. Indexed for enabled workflows |
| `definition` | jsonb | The workflow document, without `enabled` |
| `created_at`, `updated_at` | timestamptz | |

### `hook_states`

| Column | Type | Notes |
| --- | --- | --- |
| `workflow_id` | uuid | Primary key, → `workflows` |
| `cursor` | jsonb | Whatever the hook needs to resume: ETag, last id... |
| `updated_at` | timestamptz | |

### `seen_events`

| Column | Type | Notes |
| --- | --- | --- |
| `workflow_id` | uuid | → `workflows`. Primary key together with `event_id` |
| `event_id` | varchar | The service's id for the event |
| `seen_at` | timestamptz | |

### `runs`

| Column | Type | Notes |
| --- | --- | --- |
| `id` | uuid | Primary key |
| `workflow_id` | uuid | → `workflows` |
| `status` | varchar | `pending`, `running`, `succeeded`, `failed` |
| `definition` | jsonb | Copy of the workflow when the run was created |
| `trigger_output` | jsonb | What the trigger published (`{{ trigger.* }}`) |
| `branch` | varchar | Optional. `then` or `else`, if there was a condition |
| `error` | varchar | Optional. Why the run failed |
| `created_at` | timestamptz | When the event was seen |
| `started_at`, `finished_at` | timestamptz | Optional. Empty until it starts / ends |

Indexes: `(workflow_id, created_at, id)` for the run history pages, and `created_at` for pending runs only, where the engine looks for work.

### `run_steps`

| Column | Type | Notes |
| --- | --- | --- |
| `run_id` | uuid | → `runs`. Primary key together with `position` |
| `position` | integer | Order in the run: 0, 1, 2... |
| `node_id` | varchar | The node's `id` in the workflow document |
| `status` | varchar | `succeeded`, `failed`, `skipped` |
| `output` | jsonb | Optional. What the node published |
| `error` | varchar | Optional |
| `started_at` | timestamptz | |
| `finished_at` | timestamptz | Optional |

## Rules for every table

- **Ids are UUID v7.** Made in Python. They sort by creation time.
- **Dates are `timestamptz`**, in UTC.
- **Fixed lists of values** (like a run's status) are `varchar` with a `CHECK`, not Postgres enums. Alembic handles enums badly.
- **Tokens we issue are stored as a SHA-256 hash**, never in clear. They are long random values, so a slow hash like argon2 adds nothing. Passwords use argon2id.

## Deleting

Deleting a user deletes everything they own: sessions, connections, workflows, and through workflows, their hook state and runs. The database does it (`ON DELETE CASCADE`).

The database can't revoke tokens at GitHub and others. The server must do that before deleting.

## Decisions

### Seen events and pending runs commit together

The background runner records every unseen event and its pending run in the same
transaction. The event primary key is scoped to the workflow, so two workflows
on the same trigger each run once. The cursor advances only after execution of
the complete batch. A restart can re-read that batch safely. Pending runs execute
from their saved definitions; interrupted running runs fail without automatic
replay. Activation changes reset the cursor to establish a fresh baseline.
See [ADR 0006](adr/0006-background-polling.md) for scheduling and external-effect limits.

### `enabled` and `trigger_type` are columns

The rest of the workflow is one JSON column, saved and loaded whole.

- `enabled` is changed alone by `PATCH`, so it lives only in its column. The API puts it back in the document when sending it.
- `trigger_type` lets hooks find "all enabled workflows on `github.new_issue`" with an index.

**Bad:** `trigger_type` is a copy of a value in the JSON. Only the save code may write it.

### The document is stored, not the graph

`definition` holds the workflow as the client sent it, without `enabled`. The graph that the validator and the engine read is compiled from it when needed ([ADR 0005](adr/0005-workflow-graph.md)).

- The API returns what was saved, so the builder shows it unchanged.
- A new graph shape later only changes `compile_workflow`, not the stored rows. `schema_version` says which format a row uses.

**Bad:** the graph is compiled again on every use. It's a few dicts: cheap next to the network calls.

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
| Encrypted service tokens | Implemented for access/refresh tokens; see [SEC-CRYPTO](SECURITY.md). |
| Cleanup of old `seen_events` and runs | To decide. |
