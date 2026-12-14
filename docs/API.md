# HTTP API

The contract between the server and the two clients.

**Source of truth:** the OpenAPI spec generated from the code in [`server/`](../server/). Pydantic models give both validation and schema ([ADR 0001](adr/0001-backend-fastapi.md)). This file explains the decisions behind it. The exact fields are in the spec.

- Browsable doc: `GET /docs` (Swagger UI)
- Raw spec: `GET /openapi.json`
- Generate the TS client for web and mobile from `/openapi.json`. Never write request types by hand.

## Status

Every route exists. Those not built yet return `501 not_implemented`. Payloads, status codes and errors are fixed, so clients can be built against the spec today.

## Conventions

| Topic | Rule |
| --- | --- |
| Format | JSON, `snake_case` fields. Dates are ISO 8601 UTC. Ids are UUIDs. |
| Auth | `Authorization: Bearer <access_token>`. Routes without a lock in Swagger are public. |
| Errors | Always `application/problem+json` ([RFC 9457](https://www.rfc-editor.org/rfc/rfc9457)). See [Errors](#errors). |
| Lists | Small lists (workflows, connections) come whole. Run history is paginated with a cursor. |
| Versioning | No URL prefix for now. `about.json` has its own `version` field. |

## Authentication

### Tokens

We use **opaque tokens**: random strings, stored hashed in Postgres. We don't use JWTs.

- `access_token` is short-lived (`expires_in` seconds). It goes in every request.
- `refresh_token` is long-lived. `POST /auth/refresh` trades it for a new pair. The old refresh token is revoked (rotation).
- `POST /auth/logout` revokes the session at once.

**Why:** revoking a token is one `DELETE`. Logout, admin disable and account deletion work instantly. The cost is one DB lookup per request, which is fine at our scale. JWTs would avoid that lookup, but revocation would be delayed and there are more pitfalls to defend.

Web and mobile get the same tokens. They keep them differently:

| Client | Access token | Refresh token |
| --- | --- | --- |
| Web | In memory only | `httpOnly` cookie `area_refresh`. Login with `"token_delivery": "cookie"`, refresh with an empty body. |
| Mobile | In memory only | The device's secure storage. Login and refresh with the token in the body, as before. |

| Rule | Why | Otherwise |
| --- | --- | --- |
| On the web, the refresh token is never in a body: login and refresh put it in the cookie and send `refresh_token: null`. | A browser has no secure storage. An XSS reads `localStorage` and anything a script receives. | A script injected into the page steals a token that lasts 30 days. |
| A refresh token that came in a cookie only goes back in a cookie. | Otherwise an XSS calls `/auth/refresh` with the cookie and reads the new token from the body. | The cookie protects nothing. |
| The cookie is `Secure`, `SameSite=Strict`, with `Path=/auth`. | No other site's page sends it. Only `/auth/refresh` and `/auth/logout` receive it. | A page on another site could refresh or log out the user (CSRF). |
| The web client and the API must share a site (same domain, any port or subdomain). CORS allows credentials only for `CORS_ORIGINS`, never `*`. | `SameSite=Strict` cookies don't cross sites. `localhost:8081` and `localhost:8080` are the same site. | The web can't stay logged in after a reload. |

**Known limit:** while the page is open, an XSS can still send requests as the user. Nothing on the client prevents that: it's why the access token lasts 15 minutes. Over plain HTTP on anything but `localhost` (a LAN IP for example), the browser drops the `Secure` cookie: the web client then logs in again on each reload.

| Rule | Why | Otherwise |
| --- | --- | --- |
| The access token lasts 15 minutes, the refresh token 30 days. Each refresh restarts the 30 days. | A stolen access token is useless quickly. Someone who uses the app at least once a month never has to log in again. | A long access token stays usable long after it leaks. A fixed 30 days logs out active users. |
| A refresh overwrites the stored hashes. The old pair stops working at once. | One `UPDATE`: two refreshes with the same token can't both win. | Both old and new refresh tokens would work, and a stolen one would never die. |
| We don't detect the reuse of a rotated refresh token. | Detecting it means keeping every old hash and revoking the whole session family. More tables and code for the MVP. | If someone steals a refresh token and refreshes first, they keep the session and the user is logged out. Nothing warns anyone. |
| `POST /auth/logout` deletes only the session of the token it gets. | Logging out of the web doesn't log out the phone. | Logging out anywhere would log out everywhere. |
| A missing, unknown or expired access token gives `401 unauthenticated`. A bad refresh token gives `401 invalid_token`. | Clients refresh on `unauthenticated`, and send the user to login on `invalid_token`. | A client that can't tell them apart loops on refresh, or logs the user out for nothing. |

**Known limits:** a stolen session can only be ended with its own tokens: there is no "log out everywhere" yet. Expired sessions stay in `auth_sessions`: nothing deletes them yet.

### Local account

1. `POST /auth/register` with `{email, password}`. Returns `201` and sends a confirmation email. `409 email_taken` if the email is already used.
2. `POST /auth/confirm` with the token from the email.
3. `POST /auth/login`. Returns `403 account_not_confirmed` until step 2 is done.

We use the email as the username. It is needed for confirmation anyway.

| Rule | Why | Otherwise |
| --- | --- | --- |
| Passwords are hashed with argon2id, and need at least 12 characters. | Argon2id is slow on purpose and needs memory, so a stolen hash is costly to crack. | A fast hash (SHA-256) is cracked in hours on a GPU, and a short password falls even with argon2id. |
| Emails are lowercased before they are saved or looked up. | `Alice@x.com` and `alice@x.com` are the same person. | The same person gets two accounts, and logging in depends on the case they type. |
| The email links to `<CONFIRM_URL>?token=...`, a page of the web client that calls `POST /auth/confirm`. | Links in emails are opened with `GET`. Confirming changes data, so it stays a `POST`. | A `GET` that confirms would be triggered by mail scanners that open every link. |
| The confirmation token works once, for 24 hours. | A token leaked later (old email, shared inbox) can't be used. | Anyone who finds the email confirms the account. |
| The email is sent before the account is saved. If it can't be sent: `503 email_unavailable`, and nothing is saved. | The user can try again with the same email. | The account exists with no way to confirm it, and the email stays taken. |
| Login checks the password before checking the confirmation. Wrong password and unknown email give the same `401 invalid_credentials`, after the same amount of work. | Login doesn't tell who has an account. | Anyone can test which emails are registered. Register's `409 email_taken` still tells, which we accept: hiding it means sending emails instead of answering. |

**Known limit:** an expired confirmation can't be sent again yet. The account stays unconfirmed and its email taken.

Locally, every email goes to Mailpit: <http://localhost:8025>.

### OIDC login and service connection (same pattern)

The provider always redirects to **the server**, never to a client. The server exchanges the code and keeps the secrets, then sends the browser back to the client.

```mermaid
sequenceDiagram
    participant C as Client (web / mobile)
    participant S as Server
    participant P as Provider
    C->>S: POST .../start {redirect_uri}
    S-->>C: {authorize_url}
    C->>P: open authorize_url in browser
    P->>S: GET .../callback?code&state
    S-->>C: 302 redirect_uri?...
    C->>S: POST .../exchange or .../complete (OAuth2 connection)
```

| | OIDC login | Connect a service (OAuth2) |
| --- | --- | --- |
| Start | `POST /auth/oidc/{provider}/start` (public) | `POST /connections/{service}/start` (needs a token) |
| Callback | `GET /auth/oidc/{provider}/callback` | `GET /connections/{service}/callback`. Saves nothing. |
| Back on the client | `redirect_uri?code=<one-time code>` | `redirect_uri?state=...&code=...`, or `?error=access_denied` / `?error=provider_error` |
| Then | `POST /auth/oidc/exchange {code}` returns tokens | `POST /connections/{service}/complete {state, code}` (needs a token) returns the connection |

Why `start` is a `POST` that returns a URL, instead of a link to open: a browser redirect can't carry the `Authorization` header. The server binds `state` to the logged-in user during `start`, then the client opens the URL.

Why a one-time code and not tokens in the redirect: URLs end up in browser history and logs. The code is single-use and short-lived.

`redirect_uri` must be in a server-side allow list (`REDIRECT_URIS`: web page + mobile deep link), compared exactly. Otherwise the server answers `400 redirect_uri_not_allowed`.

#### Connecting a service

| Rule | Why | Otherwise |
| --- | --- | --- |
| The callback saves no token. The client finishes with `complete`, and the server checks that its user is the one who started. | The callback is a browser redirect: it carries no token, so the server can't tell who is at the browser. See the attack below. | Anyone can attach someone else's GitHub account to their own AREA account. |
| A `state` is 32 random bytes, stored hashed, valid 10 minutes, and used once: `complete` deletes it before anything else, even when it fails. | A leaked or replayed `state` is useless. | An attacker gets as many tries as they want with one `state`. |
| PKCE (S256) on every flow. The verifier never leaves the server. | A `code` is useless without the verifier, even though it passes through the client. | A `code` read in a URL or a log is enough to get the tokens. |
| `redirect_uri` is compared exactly to the allow list. | `https://app.example.evil.io` starts with `https://app.example`. | The provider sends the `code` to a site the attacker controls. |
| Connecting again replaces the tokens. | The old ones may be revoked or expired. | The user is stuck with a dead token. |
| Disconnecting revokes the token at the provider when it can, deletes it whatever happens, and disables the user's workflows that use the service. | The user asked us to forget it. A workflow without its tokens can't run. `PATCH` enables it again once the service is reconnected. | A provider error leaves the user unable to disconnect, or the workflows fail on every event. |
| Client id and secret come from `<SERVICE>_CLIENT_ID` and `<SERVICE>_CLIENT_SECRET`. Not set: `503 service_unavailable`. The service stays in `about.json`. | Saved workflows don't depend on the server config. | Hiding the service would make saved workflows invalid. |

**The attack `complete` stops.** Alice already authorized AREA on GitHub, so GitHub skips the consent screen for her.

1. Mallory, logged in to AREA, starts a GitHub connection. The `state` in the `authorize_url` belongs to her.
2. She sends that URL to Alice, who opens it.
3. GitHub sends Alice's browser to our callback with a `code` for **Alice's** GitHub account and Mallory's `state`.
4. If the callback saved the tokens, they would go to the owner of the `state`: Mallory now runs workflows on Alice's GitHub.

With `complete`, Alice's client sends the `code` with Alice's access token. The `state` belongs to Mallory: `400 invalid_state`, and the `state` is used up. Mallory never sees the `code`: it only went to Alice's browser, then to an allowed `redirect_uri`.

**Known limits:** no token refresh yet (#47). Tokens are stored in clear until SEC-CRYPTO (#50). One account per service per user.

## Catalogue: `GET /about.json`

Public. Clients build the service list and the builder forms from it. Nothing is hard-coded.

```json
{
  "version": 1,
  "services": [
    {
      "id": "github",
      "name": "GitHub",
      "description": "...",
      "auth": "oauth2",
      "actions": [
        {
          "id": "github.new_issue",
          "name": "New issue",
          "description": "...",
          "params": { "type": "object", "properties": { "repo": { "type": "string" } }, "required": ["repo"] },
          "outputs": [ { "key": "title", "type": "string", "description": "Issue title" } ]
        }
      ],
      "reactions": []
    }
  ],
  "condition_operators": ["equals", "not_equals", "contains", "not_contains"],
  "oidc_providers": [ { "id": "google", "name": "Google" } ]
}
```

- `params` is a **JSON Schema**, generated from each node's Pydantic model. The web builder renders the form from it.
- `outputs` are the keys a node declares. They are the only valid targets of key paths.
- `version` is bumped on any breaking change to this shape. Adding a service or node is not a breaking change.
- Generated from the node registry, so a new node shows up without editing this endpoint.

The server creates its registry at startup in `catalogue/registry.py` (`create_registry`).
Register each service's metadata with `register_service`, then its action and reaction
instances with `register_node`. Node ids start with the registered service id followed
by a dot. Each node supplies a Pydantic `params_model`; its JSON Schema is generated
by `to_catalogue`, rather than maintained separately. Duplicate ids are refused.
Conditions are registered by their operator, with case-sensitive string comparisons.

The services, and why they ask for the access they do, are in [SERVICES.md](SERVICES.md).
The OIDC provider list stays empty until OIDC login (#40). The four condition operators
are registered at startup and can already be evaluated independently of the engine.

## Workflows

### Document shape

A workflow is saved **whole**, in one `POST` or `PUT`. The server needs the whole structure to validate it. Saving node by node would leave half-valid workflows in the DB.

```json
{
  "schema_version": 1,
  "name": "Triage new bugs",
  "enabled": true,
  "trigger": { "type": "github.new_issue", "params": { "repo": "owner/repo" } },
  "steps": [
    { "id": "notify", "type": "ntfy.send", "params": { "topic": "my-hard-topic", "message": "New issue: {{ trigger.title }}" } }
  ],
  "condition": {
    "id": "is_bug",
    "left": "{{ trigger.labels }}",
    "operator": "contains",
    "right": "bug",
    "then": [ { "id": "alert", "type": "ntfy.send", "params": { "topic": "my-hard-topic", "message": "Bug: {{ trigger.url }}", "priority": "high" } } ],
    "else": []
  }
}
```

The shape itself enforces the subject's rules:

| Rule from the subject | How the shape enforces it |
| --- | --- |
| Linear chain | `steps` is a list. |
| At most one condition, two successors | `condition` is one optional object with `then` and `else`. |
| Branches end the workflow and don't merge | `condition` comes after `steps`, and nothing comes after it. |
| Conditions are not nested | Branches only hold reactions. Unknown fields are rejected. |
| No fixed maximum of reactions | Plain lists, no length cap. |

Also checked by the model:

- `schema_version` is `1` (the default if left out). It goes up when this format changes, so old saved workflows can still be read.

- Node ids match `^[a-z][a-z0-9_]{0,31}$` and are unique. `trigger` is reserved: the trigger is referenced as `{{ trigger.<key> }}`.
- At least one reaction in total. A trigger alone does nothing.
- **An empty branch is valid** (`"else": []` above). It means "do nothing": the natural way to say "only when X".
- `params` values are JSON scalars (string, number, boolean). Key paths only go in strings.

Checked on save by the server, because these need the catalogue (`workflows/validation.py`). Each check has its own `errors[].code`:

| Check | Code |
| --- | --- |
| `type` exists in `about.json` | `unknown_node_type` |
| An action for `trigger`, a reaction elsewhere | `wrong_node_kind` |
| `params` match the node's JSON Schema | Pydantic's type, e.g. `missing`, `extra_forbidden`, `int_parsing` |
| Key paths are written `{{ node.key }}` | `invalid_key_path` |
| Every key path points to an existing node, and to a key it declares in `outputs` | `unknown_key_path` |
| ... and that node is `trigger` or an **earlier** node: `steps` before it, then, inside a branch, the nodes before it in that same branch | `unavailable_key_path` |
| Every OAuth2 service used is connected | `service_not_connected` |

A param holding a key path, e.g. `"priority": "{{ trigger.level }}"`, only gets its value when the workflow runs: its format (pattern, enum, number) is checked then, after substitution. On save, it must still be a param the node declares.

Validation errors come back as `422 validation_failed` with every error at once. `errors[].loc` points to the field, for example `steps.0.params.message`, so the builder can highlight it.

Inside the server, this document is turned into a graph (nodes + edges) right after validation. The engine and the key path checks only read that graph, so a future format (nested conditions, merging branches) won't need a new engine. See [ADR 0005](adr/0005-workflow-graph.md).

### Runtime key path substitution

`workflows/substitution.py` provides `substitute_params(params, outputs)`. The caller
supplies the step's parameters and outputs indexed by node id, for example
`{"trigger": {"title": "Login broken"}}`. It returns a new parameter dictionary;
neither input is modified. The engine resolves references before validating the node's
parameters and executing it.

- `"New issue: {{ trigger.title }}"` becomes `"New issue: Login broken"`.
- References use `{{ node.key }}`, with optional whitespace around the path.
  Node ids follow the workflow id format; output keys use ASCII identifiers
  (`[A-Za-z_][A-Za-z0-9_]*`). Keys are direct dictionary entries, not attribute access
  or nested traversal.
- Substituted values are always text, even when the whole parameter is a reference.
  Numbers use JSON formatting, booleans become `true` or `false`. Literal numeric
  and boolean parameters retain their types.
- **Missing node, missing key or null value:** raise `ValueError` identifying the
  path. The engine must fail the step and run without invoking the reaction;
  never substitute an empty string or silently skip the step. An existing empty
  string, zero or `false` is a valid value. Non-scalar or non-finite values are refused.
- Substitution runs once. Inserted values are literal text, including `{{ ... }}`,
  backslashes or code-looking content. No evaluation, filters or expressions.
- Complete `{{ ... }}` placeholders with invalid syntax raise `ValueError`.
  Incomplete delimiters remain literal text. Declared outputs and allowed
  predecessor nodes are already checked on save (table above).

The engine resolves a condition's `left` and `right` operands with the same helper,
so the missing-value rule is identical across all nodes.

### Endpoints

| Method | Path | Notes |
| --- | --- | --- |
| `GET` | `/workflows` | Summaries for the list screens: `enabled`, `trigger_type`, last run status and time. |
| `POST` | `/workflows` | `201` with the full workflow. |
| `GET` | `/workflows/{id}` | Full document. |
| `PUT` | `/workflows/{id}` | Replace everything. Same validation as `POST`. |
| `PATCH` | `/workflows/{id}` | `{enabled}` only. This is what mobile uses. |
| `DELETE` | `/workflows/{id}` | `204`. |

Another user's workflow returns `404`, not `403`, so ids can't be probed.

## Runs

| Method | Path | Notes |
| --- | --- | --- |
| `GET` | `/workflows/{id}/runs?limit=20` | Newest first. Pass `next_cursor` as `cursor` until it is `null`. |
| `GET` | `/runs/{id}` | Trigger output, branch taken, then each step with its status, output and error. |

Run status: `pending` (saved, not started yet), `running`, `succeeded`, `failed`. Step status: `succeeded`, `failed`. `skipped` is in the schema but never used today: a node the run never reached has no step at all.

### What a failure does to a run

A run keeps a copy of the workflow and of the trigger's output from when it was created, so editing the workflow later doesn't change what an old run shows.

| What happens | Step | Run | Nodes after it |
| --- | --- | --- | --- |
| A reaction raises (service down, refused call) | `failed`, with the error | `failed`, same error | Not run, no step |
| A key path has no value at runtime (missing node, key or null) | `failed`, the reaction is never called | `failed` | Not run |
| A param is invalid after substitution (e.g. a pattern) | `failed`, the reaction is never called | `failed` | Not run |
| An OAuth2 service has no token anymore | `failed`, the reaction is never called | `failed` | Not run |
| The condition can't be evaluated (missing value) | `failed` | `failed` | No branch is taken |
| The server stops before a run starts | none yet | stays `pending`, runs at the next cycle | |
| The server stops during a run | the steps already saved | `failed`: "Execution interrupted; external effects may have occurred. Not retried." | Not run |
| The trigger's check fails (provider down, rate limit) | no run is created | | The cursor isn't moved: the same events are found at the next check |

Rules behind the table:

- **The first failure stops the run.** A later reaction may depend on an earlier one's output, and a half-run workflow is easier to understand than one that skipped a step silently.
- **Nothing is undone.** A notification already sent stays sent: external effects can't be rolled back in general, and the steps show exactly which ones happened.
- **No retry, no replay.** A failed run stays failed, and an interrupted run is never run again, because its last reaction may already have had its effect. Retrying safely is ENG-RETRY (#45, Final).
- **Errors are shown to the user** as `<exception type>: <message>`. Nodes must keep secrets out of their messages: the ntfy nodes never include the topic, for example.

Both routes are scoped to the workflow owner. Missing resources and another user's
resources return `404`. An owned workflow with no runs returns an empty page.

Pages contain at most `limit` items (1–100, default 20), ordered by `created_at`
and then id, both descending. Cursors are opaque and specific to the workflow;
malformed cursors return `422 validation_failed` with an error at `cursor`.
New runs appear on a fresh first page, without shifting subsequent pages.

Summaries include `created_at`; `started_at` is null until execution starts and
`finished_at` is null until it ends. Details include the run's `error` and steps
in execution order. A step's `output` can be null when it failed before publishing.

## Errors

Every 4xx/5xx response has this body, with `Content-Type: application/problem+json`:

```json
{
  "type": "about:blank",
  "title": "Validation failed",
  "status": 422,
  "code": "validation_failed",
  "detail": null,
  "errors": [ { "loc": "steps.0.params.message", "code": "unknown_key_path", "message": "..." } ]
}
```

- **Clients switch on `code`**, never on `title` or `detail`. `code` is stable and maps to an i18n string in the clients.
- `errors` is only filled for field-level problems (mostly `422`).
- Every route documents its error statuses in the spec. A test checks that all of them use this schema.

| Code | Status | When |
| --- | --- | --- |
| `validation_failed` | 422 | Body, query or path invalid. See `errors`. |
| `unauthenticated` | 401 | Missing, invalid or expired access token. |
| `invalid_credentials` | 401 | Wrong email or password. |
| `account_not_confirmed` | 403 | Login before confirming the email. |
| `email_taken` | 409 | Register with an email already used. |
| `email_unavailable` | 503 | The confirmation email could not be sent. Nothing was saved, try again. |
| `invalid_token` | 400 / 401 | Bad confirmation or refresh token. |
| `redirect_uri_not_allowed` | 400 | `redirect_uri` not in the allow list. |
| `invalid_state` | 400 | OAuth2 `state` unknown, expired, already used, of another service, or started by another user. |
| `provider_error` | 502 | The third-party service refused the code or didn't answer. Start again. |
| `service_unavailable` | 503 | The server has no client id or secret for this service. |
| `not_found` | 404 | Unknown resource, or one the user doesn't own. |
| `service_not_connected` | 409 | Enable a workflow that uses a service that is not connected. On save, it's an `errors[].code` of `validation_failed`, on the node's `type`. |
| `not_implemented` | 501 | Route not built yet (temporary). |

## Health: `GET /health`

Public. Says which dependency is down, in under a second (SYS-HEALTH).

| Check | How | Required |
| --- | --- | --- |
| `database` | `SELECT 1` | Yes |
| `hook_runner` | Its last finished cycle is less than 2 × `HOOK_POLL_INTERVAL` + 10 s old. `disabled` when `HOOK_RUNNER_ENABLED=false`. | Yes |
| `auth_providers.<service>` | `HEAD` on the service's `authorize_url`. Any answer under 500 means reachable. `not_configured` without client id and secret. | No |

`status` is `down` (HTTP 503) when a required check is down, `degraded` (HTTP 200) when an optional one is, `ok` otherwise. The 503 has the same body as the 200: it's a report, not a problem+json error. The `server` container's Docker healthcheck calls it.

| Rule | Why | Otherwise |
| --- | --- | --- |
| Every check runs at the same time, each with an 800 ms timeout. | A hanging dependency must not hang the report. asyncpg waits 60 s to connect by default. | The endpoint is slowest exactly when someone needs it. |
| A check reports a code (`timeout`, `unreachable`, `stale`, `http_<status>`), never a message. | The route is public. | A driver's error message can hold a host, a user or a URL. |
| A provider's result is reused for 30 s. | Anyone can call the route. | Anyone can make the server call GitHub as often as they like. |
| Only a runner cycle that finished counts. | A loop that fails every cycle runs, but detects nothing. | The runner shows `up` while no workflow fires. |
| A provider down only degrades. | The API and the other services still work. | GitHub's outage would mark our server down, and Docker would flag it unhealthy for nothing. |

**Known limit:** a runner that died is reported up to 70 s later (two default intervals plus the grace).

## Running it

With Docker, from the repo root:

```sh
docker compose up --build   # http://localhost:8080/docs
```

Locally, for development. Needs Python 3.14 (pinned in `server/.python-version`, same as the Docker image). If uv can't find it, run `uv python install` in `server/`.

```sh
cd server
uv sync
uv run uvicorn area_server.main:app --reload   # http://localhost:8000/docs
uv run pytest
```

## Not covered yet

- Schemathesis run against the live server (needs real handlers first).
- Endpoints for whichever additional features we pick (admin, dead letter, export, ...).
