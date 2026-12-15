# How to contribute

How to extend the product: services, actions, reactions and workflow nodes.
For the team workflow (branches, issues, pull requests), see [CONTRIBUTING.md](CONTRIBUTING.md).

## Node contracts

The contracts live in `server/src/area_server/catalogue/nodes.py`:

- `ActionDefinition[Params]`: detects events through asynchronous `poll`.
- `ReactionDefinition[Params]`: performs an operation through asynchronous `execute`.
- `ConditionDefinition`: evaluates two resolved strings through synchronous `evaluate`.

Each action and reaction defines `id`, `name`, `description`, `params_model` and
`outputs`. The id is `<service>.<name>` and must be unique across both categories.
`params_model` is a Pydantic model: `validate_params(values)` validates user input,
and `to_catalogue()` generates the public description, including its JSON Schema.
Do not maintain a separate schema or a second list of nodes for `/about.json`.

Declare each published output with `OutputKey(key=..., type=..., description=...)`.
The supported public output types are `string`, `number` and `boolean`.
The implementation must return those declared keys and compatible JSON values;
the contracts do not automatically validate returned outputs.

Credentials come from `NodeContext.access_token`, never from workflow parameters.
The caller supplies them; the context does not load or refresh credentials itself.
Never include credentials in outputs or errors. For services without authentication,
use `NodeContext()`.

## Add a service and a reaction

1. Put the implementation in a module for the service, for example
   `server/src/area_server/services/<service>.py`. `services/ntfy.py` is a real,
   small example. Keep service-specific code out of the catalogue.
2. Define its parameters and implement `ReactionDefinition`. Here is a minimal
   local-only example; it does not send anything to an external service:

   ```python
   from typing import Any

   from pydantic import BaseModel, ConfigDict, Field

   from area_server.catalogue.nodes import NodeContext, ReactionDefinition
   from area_server.catalogue.schemas import OutputKey


   class EchoParams(BaseModel):
       model_config = ConfigDict(extra="forbid")
       message: str = Field(min_length=1)


   class Echo(ReactionDefinition[EchoParams]):
       id = "local.echo"
       name = "Echo"
       description = "Return the supplied message."
       params_model = EchoParams

       def __init__(self) -> None:
           self.outputs = [
               OutputKey(key="message", type="string", description="Original message")
           ]

       async def execute(self, params: EchoParams, context: NodeContext) -> dict[str, Any]:
           return {"message": params.message}
   ```

   `execute` receives an already validated `EchoParams`, not a raw dictionary.
   Key paths such as `{{ trigger.title }}` must be resolved by the caller before
   validation and execution. Raise an exception on failure; do not report a
   failed operation as a successful output. Network calls must have timeouts.

3. Import the implementation in `catalogue/registry.py` and register it in
   `create_registry()` before `return registry`:

   ```python
   registry.register_service(
       ServiceDefinition("local", "Local", "Local operations")
   )
   registry.register_node(Echo())
   ```

   Register a service once, before its nodes. A service users must connect gets an
   `oauth=OAuth2Config(...)`: see [Add an OAuth2 service](#add-an-oauth2-service).
   Registration rejects unknown services and duplicate ids.
   The registry is created once per application startup in `main.py`.

4. Start the server and inspect `GET /about.json` (public, no token). The service
   appears with `local.echo` under `reactions`, its required `message` parameter
   and declared output. No change to the route or workflow graph is needed.

## Add an OAuth2 service

The connection flow is generic (`connections/`): a service only brings its config.

```python
ServiceDefinition(
    "example",
    "Example",
    "What it does",
    oauth=OAuth2Config(
        authorize_url="https://example.com/oauth/authorize",
        token_url="https://example.com/oauth/token",
        scopes=("issues:read",),
        revoke=rfc7009("https://example.com/oauth/revoke"),
        fetch_account=example.fetch_login,
    ),
)
```

| Field | Rule | Otherwise |
| --- | --- | --- |
| `scopes` | The narrowest that work. Write down why in [docs/SERVICES.md](docs/SERVICES.md). | Users consent to more than we use, and a leaked token can do more. |
| `revoke` | `rfc7009(url)` if the provider follows RFC 7009, your own function if not, `None` if it can't revoke. Raise `ProviderError` on failure. | Disconnecting leaves a live token at the provider. |
| `fetch_account` | Optional. Returns the name shown as "connected as ...". Raise `ProviderError` on failure. | Any other exception fails the whole connection for a display name. |
| `authorize_params` | Optional. What the provider needs on top of the standard authorize URL, like Google's `access_type=offline`. It can't replace the standard parameters (state, PKCE). | No refresh token: the connection breaks when the access token expires. |

1. Register an app at the provider, with the callback `<PUBLIC_URL>/connections/<service>/callback`.
2. Set `<SERVICE>_CLIENT_ID` and `<SERVICE>_CLIENT_SECRET` (service id in capitals) in `.env`.
   Add both to `.env.example` and to the `server` environment in `docker-compose.yml`.
   Without them, `start` answers `503 service_unavailable`.
3. Test it like `server/tests/test_connections.py`: a fake provider behind `httpx2.MockTransport`.

## Add an action

Follow the same metadata, parameter and registration steps, but subclass
`ActionDefinition[YourParams]` and implement:

```python
async def poll(
    self, params: YourParams, context: NodeContext, cursor: Mapping[str, Any] | None
) -> EventBatch:
    ...
```

`Mapping` comes from `collections.abc`; `Event` and `EventBatch` come from
`catalogue.nodes`. Polling is the initial detection contract:

- `cursor is None`: establish a baseline without returning existing events.
  It must cover every existing event: read every page, unless the provider's order
  proves nothing older can be new (GitHub's first page holds the highest issue number).
- Otherwise, return new events and the next cursor. Each `Event` carries a stable
  service event `id` and an `output` dictionary matching the declared outputs.
- Fetch every relevant page before returning a batch. If any page fails, raise
  without returning a partial batch or advancing the saved boundary. Cover equal
  timestamps and overlapping pages in the service's tests.
- Return JSON-serializable cursor state. Do not write to the database or start runs
  inside `poll`. The hook runner owns deduplication, persistence and scheduling,
  and saves the cursor only after processing all events.

Register the instance with `register_node`; it appears under `actions` automatically.
Webhook delivery is not implemented by this polling contract.

## Conditions and verification

Conditions are keyed by `ConditionOperator`, rather than service node ids. The
current operators are `equals`, `not_equals`, `contains` and `not_contains`, implemented
by `Comparison` and registered at startup. They compare strings case-sensitively.
The caller resolves both operands first. To add an operator, update the literal in
`catalogue/schemas.py`, its evaluation in `catalogue/conditions.py`, and the tests.
No registry or route change is needed for these built-in comparisons.

For each new action or reaction, test valid and invalid parameters, outputs and
failure propagation. Mock external calls; exercise the implementation through
the registry. Check that the generated parameter schema and outputs appear in
`/about.json`. `server/tests/test_node_registry.py` demonstrates this with test-only
nodes, and `server/tests/test_ntfy.py` with a real reaction and a fake HTTP server
(`httpx2.MockTransport`). Server URLs come from config, never from params.

Run the server checks from `server/`:

```sh
uv run ruff format --check .
uv run ruff check .
uv run mypy src tests
uv run pytest
```

The complete test suite requires Docker for database tests. Adding a node should
touch its implementation, registration and tests, without changing the engine or
the `/about.json` route.

## Execute a workflow

`workflows/engine.py` exposes `execute_workflow(db, workflow, graph, event, registry,
contexts=None)`. The caller supplies the saved workflow, its validated compiled
graph, an `Event`, and optional `NodeContext` instances keyed by service id. Use a
dedicated `AsyncSession` with `expire_on_commit=False`: the engine commits its own
progress. It returns the persisted `Run`.

The engine copies the workflow definition and event output into a running run,
then walks from `trigger`. The trigger publishes the event without polling.
Reactions resolve key paths, validate the resolved parameters, then execute through
the registry. Conditions resolve both operands and follow only `then` or `else`.
An empty chosen branch ends the run successfully.

Each visited node gets a `RunStep` in execution order, including the trigger and
condition (whose output is `{"result": true}` or `{"result": false}`). Unvisited
nodes have no step. Each completed step is committed with its output or error and
UTC start/end dates. A node failure marks both the step and run as failed and stops
execution, preserving previous successes. Database failures propagate to the caller.
Service implementations must keep credentials out of their errors and outputs.

This function has no HTTP endpoint, scheduler, polling, deduplication or retries.
Those remain the caller's responsibility; calling it twice creates two runs.

## Background detection

The API starts `hooks/runner.py` in its lifespan. `HOOK_POLL_INTERVAL` configures
seconds between cycles (default 30); `HOOK_RUNNER_ENABLED=false` disables it.
`poll_once(sessions, registry)` runs one cycle directly for deterministic tests.
The PostgreSQL advisory lock permits one active cycle across API processes.

The runner calls each enabled workflow's action with its user's credentials and
saved cursor, creates seen-event records and pending runs atomically, then calls
`execute_run(db, run, graph, registry, contexts)` on those existing runs. This avoids
the second run that calling `execute_workflow` would create. Only pending runs can
start. On restart, previously running runs fail as interrupted and are not replayed.

Test with `uv run pytest tests/test_hook_runner.py tests/test_hook_lifecycle.py`
from `server/`, with Docker running. Tests use a fake paginated provider and real
PostgreSQL: no OAuth account or external API call is needed.
See [ADR 0006](docs/adr/0006-background-polling.md) for baseline, cursor, crash and
external-effect guarantees, and the planned GitHub polling contract.
