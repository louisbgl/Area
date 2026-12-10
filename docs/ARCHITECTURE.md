# Architecture overview

First version, written at Plan. It will change: big changes get an ADR in [`docs/adr/`](adr/README.md).

## The pieces

```mermaid
flowchart LR
    web[Web client<br/>Expo web build] -->|HTTP + OpenAPI| api
    mobile[Android app<br/>Expo] -->|HTTP + OpenAPI| api
    subgraph server[Application server - FastAPI]
        api[HTTP API]
        hooks[Hook runner]
        engine[Workflow engine]
        nodes[Node registry<br/>actions, reactions, conditions]
        hooks --> engine --> nodes
        api --> nodes
    end
    server --> db[(PostgreSQL)]
    hooks -->|poll / webhooks| ext[Third-party services]
    nodes -->|reactions| ext
```

| Piece | Job | Decision |
| --- | --- | --- |
| Web client | Everything, including the builder. | [0002](adr/0002-frontend-expo.md) |
| Android app | Log in, connect services, list / toggle workflows, see runs. | [0002](adr/0002-frontend-expo.md) |
| HTTP API | Auth, services, workflows, runs, `about.json`. Serves the OpenAPI spec and Swagger. | [0001](adr/0001-backend-fastapi.md) |
| Hook runner | Detects actions with no client open. Remembers what it already saw. | to write |
| Workflow engine | Walks the nodes in order, fills key paths, follows the condition. | to write |
| Node registry | Each action / reaction / condition is one class with a common interface. Also feeds `about.json`. | to write |
| PostgreSQL | Users, connections, workflows, hook state, runs. | [0003](adr/0003-persistence-postgresql.md) |

## How a workflow runs

1. A **hook** checks its service (poll, or webhook if the service has one).
2. It saves the event id. Already there? Skip. That's how we never fire twice.
3. The **engine** starts a **run** for each workflow on that trigger.
4. It walks the nodes in order. Each node gets the values published by earlier nodes (`{{ trigger.subject }}`, `{{ node_2.file_id }}`).
5. At a **condition**, it takes one of the two branches. Branches end the workflow, they never merge.
6. Each step is saved in the run, so users can see what happened.

## Workflow rules (from the subject)

- Linear chain. At most **one condition**, not nested, with **two branches** that don't merge.
- No condition, or one single reaction: still valid.
- No fixed max of reactions (the demo needs 4+).
- Checked **when saved**: structure, and every key path points to a key the earlier node declares.
- Key paths only **replace data**, never run user code.
- At runtime, `workflows/substitution.py` resolves references once, before parameter
  validation and execution. Missing nodes, keys or null values fail the step and run;
  the reaction must not be called. Inserted text is never evaluated or substituted
  again. See [runtime substitution](API.md#runtime-key-path-substitution).

## Decisions still open

These need an answer (and a line in the docs) before or during the MVP:

| Question | Why it matters |
| --- | --- |
| Is an empty branch valid? | Subject leaves it to us. |
| What happens when a reaction fails halfway? Does the run stop? | Our "failure semantics" doc. |
| How each action identifies an event (issue id, message id, file id + version...) | Core of "never fire twice". |
| Hooks inside the server process, or a separate worker? | Simple first, but `ENG-ASYNC` would force a worker. |
| How OIDC accounts link to local accounts (same email = same user?) | Subject asks us to document it. Email-based linking can be abused. |
| When and how third-party tokens are refreshed, and what happens when refresh fails | Subject asks for the "lifecycle of delegated credentials". |
| Polling vs. webhooks per service | Webhooks need a public URL. Polling costs API quota. |
| Shape of `about.json` and how it's versioned | Subject asks it to be documented and versionable. |
