# Architecture overview

Written at Plan, updated at MVP. It will change: big changes get an ADR in [`docs/adr/`](adr/README.md).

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
| Workflow engine | Walks the nodes in order, fills key paths, follows the condition, records each step. | [0005](adr/0005-workflow-graph.md), [failure rules](API.md#what-a-failure-does-to-a-run) |
| Node registry | Each action / reaction / condition is one class with a common interface. Also feeds `about.json`. | [HOWTOCONTRIBUTE](../HOWTOCONTRIBUTE.md), [services](SERVICES.md) |
| PostgreSQL | Users, connections, workflows, hook state, runs. | [0003](adr/0003-persistence-postgresql.md) |

## How a workflow runs

1. The **hook runner** polls each enabled workflow's action, which returns every new event since the last check.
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

## Decisions

The questions we listed at Plan, and where each answer lives.

| Question | Answer |
| --- | --- |
| Is an empty branch valid? | Yes: it means "do nothing", the natural way to say "only when X". See [document shape](API.md#document-shape). |
| What happens when a step fails? Does the run stop? | Yes: the step and the run fail, nothing after it runs, nothing before it is undone. See [what a failure does to a run](API.md#what-a-failure-does-to-a-run). |
| How each action identifies an event | Each action returns a stable service id per event, and the runner remembers it per workflow. See [ADR 0006](adr/0006-background-polling.md) and [services](SERVICES.md). |
| Hooks inside the server process, or a separate worker? | Inside the API process. See [ADR 0006](adr/0006-background-polling.md). |
| Polling vs. webhooks per service | Polling for every service so far: no public URL needed. See [ADR 0006](adr/0006-background-polling.md). |
| Shape of `about.json` and how it's versioned | Its own `version` field, bumped on breaking changes only. See [catalogue](API.md#catalogue-get-aboutjson). |
| How OIDC accounts link to local accounts | Still open, for Final: #40. |
| When and how third-party tokens are refreshed, and what happens when refresh fails | Still open, for Final: #47. GitHub tokens don't expire, so nothing needs refreshing yet. |
