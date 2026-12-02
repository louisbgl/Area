# 0003. Persistence: PostgreSQL

- **Status:** Accepted
- **Date:** 2026-12-02
- **Deciders:** Louis, Mathys, Lucas
- **Why this deserves a record:** hooks, runs, tokens and workflows all live here. Swapping the database later means rewriting the data layer and migrating real data.

## Context

What we have to store:

- **Users and how they log in**: password hash, OIDC identities (one user can have several).
- **Service connections**: third-party OAuth tokens, their expiry and refresh token. Must be encrypted if we pick `SEC-CRYPTO`.
- **Workflows**: a trigger, reactions, maybe one condition, and the key paths between them. Saved and loaded as a whole.
- **Hook state**: what each hook already saw, so the same event never fires twice. Must survive a restart.
- **Runs**: what each workflow did, step by step.

What the subject and our features ask:

- Never treat the same event as new twice, even after a crash.
- The server, and maybe a separate worker (`ENG-ASYNC`), read and write at the same time.
- Backups and restore (`SYS-BACKUP`), data export and delete (`SEC-GDPR`), if we pick them.

## Options considered

| Option | Why we looked at it |
| --- | --- |
| **PostgreSQL** | Relational, transactions, JSON columns. Used by all three back-end PoCs. |
| **SQLite** | No server, one file. Simplest possible setup. |
| **MongoDB** | Documents. A workflow is a JSON document, so it fits naturally. |

## How we compared

All three back-end PoCs (see [0001](0001-backend-fastapi.md)) ran on **Postgres 17** in Docker Compose. That's our practical evidence:

- Duplicates are avoided with one statement: `INSERT ... ON CONFLICT DO NOTHING RETURNING event_id`. Only the new ids come back.
- We restarted the server in the middle of the demo. No duplicate notification, in all three PoCs.
- Every query was parameterized, in three different languages.

SQLite and MongoDB were **not** tried. Their scores come from their docs.

## Criteria and scores

Weights: **3** = required by the subject or can sink the project, **2** = matters every day, **1** = nice to have.

| Criterion | Weight | Why this weight |
| --- | --- | --- |
| Data integrity (relations, constraints) | 3 | Users, identities, connections, workflows and runs all point to each other. A broken link = a hook running with no owner. |
| Transactions and no duplicate events | 3 | Core of hooks. Required. |
| Security | 3 | Required. We store other people's tokens. |
| Several processes at the same time | 2 | Server + hook runner, maybe a worker or replicas later. |
| Flexible data (workflow definitions) | 2 | Each node type has its own config. |
| Team skills | 2 | Few weeks, no time to learn a new query model. |
| Python tools (ORM, migrations, backups) | 2 | We write the data layer every day. |
| Can be a job queue too | 1 | Lets us retry work without adding a broker (`ENG-RETRY` forbids needing one). |

Scores: 1 (bad) to 5 (great).

| Criterion (weight) | PostgreSQL | SQLite | MongoDB |
| --- | --- | --- | --- |
| Data integrity (3) | **5**: foreign keys, unique, check constraints. | **4**: same, but foreign keys must be turned on (`PRAGMA foreign_keys`). | **2**: no foreign keys. Links are checked in our code. |
| Transactions, no duplicates (3) | **5**: seen working in 3 PoCs with `ON CONFLICT`. | **4**: same SQL works. Not tried. | **3**: unique index + upsert works. Multi-document transactions need a replica set. |
| Security (3) | **4**: users and roles, password auth, TLS. Tokens are encrypted by our code anyway. | **2**: no users, no auth. Only file permissions. | **3**: auth must be turned on by hand. Queries built from raw JSON can be injected (`$ne`, `$gt`). |
| Several processes (2) | **5**: made for it. | **2**: one writer at a time. A file shared between containers is fragile. | **5**: made for it. |
| Flexible data (2) | **4**: `JSONB` columns for node configs. | **3**: JSON functions, less handy. | **5**: everything is a document. |
| Team skills (2) | **4**: we all used it in the PoCs. | **4**: same SQL. | **3**: different query model. |
| Python tools (2) | **5**: SQLAlchemy 2 async + asyncpg (in the PoC), Alembic, `pg_dump`. | **4**: SQLAlchemy and Alembic work. Async is less mature. | **3**: no SQLAlchemy. Other libs (Motor, Beanie), migrations by hand. |
| Job queue (1) | **4**: `SELECT ... FOR UPDATE SKIP LOCKED`, `LISTEN/NOTIFY`. | **1**: one writer, no locking tricks. | **2**: possible, not made for it. |

### Result

| | PostgreSQL | SQLite | MongoDB |
| --- | --- | --- | --- |
| **Weighted total (max 90)** | **82** | **57** | **58** |

We also asked ourselves if something was way better than Postgres for us. We didn't find one. MongoDB only wins on flexible data, and `JSONB` already covers that.

## Decision

We pick **PostgreSQL**, with **SQLAlchemy 2 (async) + asyncpg** and **Alembic** for migrations.

Two criteria decided it:

1. **Transactions and no duplicates.** The hook dedupe worked in all three PoCs, with one SQL statement.
2. **Data integrity.** Our data is full of links (user → identities → connections → workflows → runs). The database enforces them, not our code.

### How we store things (first idea)

| Data | How |
| --- | --- |
| Users, identities, service connections | Normal tables with foreign keys |
| Workflow definition (nodes, condition, key paths) | One `JSONB` column, validated by Pydantic when saved |
| Hook state (cursor, ETag) and seen events | Tables, with a unique key on `(hook, event_id)` |
| Runs and steps | Tables. A finished run is never rewritten. |
| Pending work / retries | A table read with `SKIP LOCKED` (if we go that way) |

Why `JSONB` for workflows: they are always loaded and saved as a whole, the shape is checked in Python anyway, and exporting one (`ENG-TEMPLATES`) is just dumping the JSON.

## Consequences

**Good:**

- The duplicate protection the subject asks for is one constraint + one statement.
- One database for everything: no extra service to run, back up or secure.
- `pg_dump` / `pg_restore` give us backups for free.

**Bad (accepted):**

- **One more container**, with a password to manage. The DB port stays private to the Compose network.
- **Workflows in `JSONB` can't use foreign keys.** If a workflow points to a service connection that gets deleted, the database won't stop it. Our code checks it when saving and when running.
- **Migrations are mandatory.** The PoC used `create_all`. We switch to Alembic from day one, so the schema history lives in the repo.
- **Tokens are only as safe as our encryption.** Postgres doesn't encrypt columns for us. We do it in Python, with a key kept outside the database (see `SEC-CRYPTO`).

## Open points

- **If we pick `ENG-ASYNC`**: does a Postgres-based queue (like `procrastinate`) count as "an existing job queue", or do we need Redis? To check with our local manager.
- **Run history retention**: how long we keep runs (needed for `SEC-GDPR` and disk size).
