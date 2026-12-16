# Contributing

Team workflow: branches, issues, pull requests and releases.
To extend the product (services, actions, reactions, workflow nodes), see [HOWTOCONTRIBUTE.md](HOWTOCONTRIBUTE.md).

## Local setup

1. Copy `.env.example` to `.env` and set `POSTGRES_PASSWORD` (`openssl rand -hex 24`) and `TOKEN_ENCRYPTION_KEYS` (see below). Use the same password in `DATABASE_URL`.
2. `docker compose up --build`. The server waits for Postgres, applies the migrations, then starts. The web client is on <http://localhost:8081>, the API on <http://localhost:8080>, Swagger on `/docs`. Emails sent by the server land in Mailpit: <http://localhost:8025>.

The database and Mailpit's SMTP ports are not published. To reach them from your machine (to run Alembic or the server outside Docker), create a `compose.override.yml`. Compose loads it automatically, and git ignores it:

```yaml
services:
  db:
    ports:
      - "127.0.0.1:5432:5432"
  mail:
    ports:
      - "127.0.0.1:1025:1025"
```

### Connecting GitHub locally

Needed only to try the GitHub service. Without it, connecting GitHub answers `503 service_unavailable`.

1. On GitHub: **Settings → Developer settings → OAuth Apps → New OAuth App**.
   - Homepage URL: `http://localhost:8081`
   - Authorization callback URL: `http://localhost:8080/connections/github/callback`
2. Generate a client secret. Put both values in `.env` as `GITHUB_CLIENT_ID` and `GITHUB_CLIENT_SECRET`, then restart the server.

Each developer creates their own app: never share or commit the secret. Why the app asks for no scope: [docs/SERVICES.md](docs/SERVICES.md).

### Server checks

From `server/`. The tests need Docker running: the migration test starts its own Postgres.

```sh
uv run ruff format --check . && uv run ruff check . && uv run mypy src tests && uv run pytest
```

The same checks run on every pull request (`Server` workflow), plus a Docker build and a CodeQL security scan. A red check means the PR can't be merged.

#### OpenAPI contract tests

```sh
uv run pytest tests/test_api_contract.py -v
```

Schemathesis generates up to 10 requests per operation in anonymous and authenticated modes,
against the real FastAPI app and an isolated Postgres with the real migrations. The
authenticated mode registers and confirms a local account, then obtains real session
tokens. A successful scenario also checks registration, confirmation, login, refresh,
logout, profile, connections list, workflow CRUD and persisted run history/details.
No live GitHub or ntfy account is needed; the workflow stays disabled.

Checks reject server errors, undocumented status codes, wrong content types, missing
required response headers and response bodies that violate the schema. They do not
require every schema-valid input to succeed: a generated token may be expired or a
workflow may violate business rules. Two deliberate response mutations verify that an
undocumented status and an invalid body are rejected.

The three `/auth/oidc/` operations are explicitly skipped until #40 implements them:
their current placeholders always return `501`. Remove that skip when implementing
OIDC. Other OAuth2 connection routes are included in generated tests, but successful
provider exchanges remain covered by `test_connections.py` with a fake provider;
contract generation does not complete a live external OAuth2 login.

These tests run in the existing required `Server / Tests` job on every pull request.

### Manual API testing

Open `bruno/` in [Bruno](https://www.usebruno.com) to run the API flows by hand. Setup and conventions: [bruno/README.md](bruno/README.md).

### Database migrations

Every schema change is a migration file in `server/src/area_server/migrations/versions/`. Never change the database by hand.

1. Change the models.
2. From `server/`, with the database running and the override above:

   ```sh
   uv run --env-file ../.env alembic upgrade head
   uv run --env-file ../.env alembic revision --autogenerate -m "add users"
   ```

3. **Read the generated file.** Autogenerate misses some changes: a rename becomes a drop + an add, and data is lost.
4. Apply it: `uv run --env-file ../.env alembic upgrade head`, or restart the server container.

The migration test fails if the models and the migrations don't match.

## Branches

| Branch | Role | Merged by |
| --- | --- | --- |
| `main` | Releases. Every merge is a release and is mirrored to the school repository. | Merge commit, from `dev` only |
| `dev` | Integration: features land here, get tested, and are prepared for the next release. | Squash |
| `<type>/<short-description>` | One branch per issue, created from `dev`. | |

Branch names use the same types as commits: `feat/timer-action`, `fix/oauth-callback`, `docs/adr-queue`.

Create the branch from the issue, so it is linked to it: **Development → Create a branch** on the issue page (source: `dev`), or:

```sh
gh issue develop <number> --base dev --name <type>/<short-description> --checkout
```

Never push directly to `main` or `dev`: both require a pull request.

## Issues

1. Open an issue from a template (**Bug report** or **Feature request**). The type label is set by the template.
2. Add the labels:

   | Prefix | Values | Meaning |
   | --- | --- | --- |
   | `type:` | `bug`, `feature`, `docs`, `refactor`, `chore` | Kind of work |
   | `prio:` | `critical`, `high`, `medium`, `low` | Urgency |
   | `area:` | `server`, `web`, `mobile`, `infra` | Part of the codebase, several allowed |
   | `status:` | `blocked`, `needs-info` | Only when the issue cannot move forward |

3. Assign yourself before starting the work.

Each issue should be a unit of work that fits in one pull request.

## Commits and pull requests

Commit messages follow [Conventional Commits](https://www.conventionalcommits.org):

```
<type>(<optional scope>): <lowercase subject>
```

Types: `feat`, `fix`, `docs`, `style`, `refactor`, `perf`, `test`, `build`, `ci`, `chore`, `revert`.
Scopes are free, usually the area: `feat(server): add timer action`, `fix(web): keep session after refresh`.

Pull requests are squashed into `dev`, so **the PR title becomes the commit message**. The `PR title` check rejects any title that is not a Conventional Commit. Commits inside the branch are not checked.

1. Open the pull request against `dev`. A PR opened against `main` is moved to `dev` automatically.
2. Fill the template and link the issue with `Closes #<number>`. The issue closes when the change reaches `main`.
3. Code owners are requested for review automatically.
4. Merge once checks pass and conversations are resolved. The branch is deleted on merge.

| Target | Approvals | Merge method |
| --- | --- | --- |
| `dev` | 0 (review still requested) | Squash |
| `main` | 1, from a code owner | Merge commit |

## Board

The `Board` workflow moves the issue's card on the [project board](https://github.com/users/louisbgl/projects/3), forward only:

| When | Card moves to |
| --- | --- |
| A branch is created from the issue | `In progress` |
| A draft PR into `dev` says `Closes #N` | `In progress` |
| A ready PR into `dev` says `Closes #N` | `In review` |
| That PR is merged into `dev` | `On dev` |
| The release PR to `main` closes the issue | `Done` |

`Backlog` → `Todo` stays manual. A branch linked to an issue after it was created moves the card only when its PR is opened.

## Releases

1. Open a pull request from `dev` to `main`, titled `chore(release): vX.Y.Z`.
2. Once approved and merged, `main` is pushed to the school repository by the `Mirror` workflow.

## OAuth token encryption

`connections.access_token` and `refresh_token` are encrypted with authenticated
[Fernet encryption](https://cryptography.io/en/latest/fernet/). Area session tokens
remain hashed. Configure `TOKEN_ENCRYPTION_KEYS` for both the server and Alembic;
startup and migrations refuse a missing or invalid key. From `server/`, generate a key:

```sh
uv run python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
```

Store it in the ignored `.env` for development or inject it from your deployment's
secret store. Never commit it, store it in the database, or log it. Keep a separate,
secure backup: losing all keys makes the connected accounts unusable.

Stop all server instances before upgrading an existing deployment. With the key
configured, `alembic upgrade head` encrypts existing tokens in one transaction.
Restart only the new server after migration; old code cannot read encrypted tokens.
This migration refuses downgrade to avoid restoring plaintext secrets. Backups made
before this migration still contain plaintext tokens and must be protected or retired.

To rotate keys:

1. Generate a new key and set `TOKEN_ENCRYPTION_KEYS=new,old` on every instance
   (substitute the actual keys). The first key encrypts new writes; all keys can read.
2. Stop all instances and, from `server/` with the same configuration, run:
   `uv run --env-file ../.env python -m area_server.connections.crypto`.
   This re-encrypts all existing access and refresh tokens atomically; any invalid
   token aborts the transaction. No tokens or keys are printed.
3. Set `TOKEN_ENCRYPTION_KEYS=new` and restart the instances. Retain the old key
   separately only while backups encrypted with it still need to be restored.

Verify from `server/`:

```sh
uv run pytest tests/test_token_crypto.py tests/test_connections.py tests/test_migrations.py
```

Coverage includes a raw SQL snapshot before/after migration
using fake tokens, rejection after changing one ciphertext byte, rotation of existing
data, and DEBUG log capture during connection, refresh, listing and revocation.
