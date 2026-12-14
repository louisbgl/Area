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
| Hook runner | Polls enabled workflows in the API process. Remembers events and pending runs atomically. | [0006](adr/0006-background-polling.md) |
| Workflow engine | Walks the nodes in order, fills key paths, follows the condition. | to write |
| Node registry | Each action / reaction / condition is one class with a common interface. Also feeds `about.json`. | to write |
| PostgreSQL | Users, connections, workflows, hook state, runs. | [0003](adr/0003-persistence-postgresql.md) |

## How a workflow runs

1. The **hook runner** polls each enabled workflow's action, covering every page.
2. It saves each unseen event id and a pending run in one transaction. Duplicate ids are skipped per workflow.
3. The **engine** executes each saved pending run. After an interruption, only pending runs resume; started runs fail without replay.
4. It walks the nodes in order. Each node gets the values published by earlier nodes (`{{ trigger.subject }}`, `{{ node_2.file_id }}`).
5. At a **condition**, it takes one of the two branches. Branches end the workflow, they never merge.
6. Each step is saved in the run, so users can see what happened.
7. The cursor is saved after the batch's runs finish. Re-reading a batch after a restart creates no duplicate runs. See [ADR 0006](adr/0006-background-polling.md) for the limits of exactly-once detection versus external effects.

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
| How OIDC accounts link to local accounts (same email = same user?) | Subject asks us to document it. Email-based linking can be abused. |
| When and how third-party tokens are refreshed, and what happens when refresh fails | Subject asks for the "lifecycle of delegated credentials". |
| Shape of `about.json` and how it's versioned | Subject asks it to be documented and versionable. |
