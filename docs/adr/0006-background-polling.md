# 0006. Background polling with durable event deduplication

- **Status:** Accepted
- **Date:** 2026-12-14
- **Deciders:** Mathys, Louis
- **Why this deserves a record:** a restart must not lose detected events or create duplicate runs.

## Context

The engine executes a compiled graph and records its steps (ADR 0005). Issue #43
adds detection without an open client. PostgreSQL already provides `hook_states`,
`seen_events` and pending runs. Retries and a separate worker are out of scope.

## Options considered

| Option | Benefit | Cost for this project |
| --- | --- | --- |
| Poll inside the API process | No public callback URL, uses the existing action contract | Detection latency, API quota, sequential processing |
| Provider webhooks | Low latency, fewer polling requests | Public HTTPS endpoint, provider-specific signature and delivery handling |
| Separate worker or broker | Independent scaling and scheduling | Another process to deploy; ENG-ASYNC is not selected |

## How we compared

The implementation reuses `ActionDefinition.poll`, `EventBatch` and PostgreSQL
transactions. Tests use a paginated fake provider and real PostgreSQL, with
interruptions before execution, during an external effect and before cursor saving.
No live provider integration or production throughput benchmark is claimed here.

## Decision

Use one asynchronous loop in the API lifespan, with a configurable delay between
cycles (`HOOK_POLL_INTERVAL`, 30 seconds by default). No web client is required.
`HOOK_RUNNER_ENABLED=false` disables it for isolated API tests or maintenance.
The main criteria are a small deployment and durable progress across restarts.

Each cycle holds a PostgreSQL transaction advisory lock on a dedicated connection.
Other API processes skip that cycle. The lock survives the engine's commits and
is released on transaction end or connection loss. Workflows run sequentially.
Provider errors are isolated per workflow and logs contain ids and exception types,
not provider exception text or tokens.

### Polling contract and service choices

| Service | Detection | Event identity and pagination |
| --- | --- | --- |
| ntfy (`ntfy.message_received`) | Polling the topic's cache | ntfy's message id. ntfy may resend a few messages; the runner drops them by id. |
| GitHub (`github.new_issue`) | Polling, with ETag | The issue's global id. The cursor is the highest issue number seen: numbers only go up. |
| Future actions | Polling through `ActionDefinition.poll` | Stable id within the configured trigger, complete baseline and complete incremental batches required |

Each action's details are in [SERVICES.md](../SERVICES.md). *Updated 2026-12-14 when
both actions landed; the decision itself is unchanged.*

The runner does not know provider pagination or HTTP details. A poll must return
only after **all** relevant pages succeed. It must not move its lower boundary
while paging, or use a mutable title or array position as an event id. Rate limits,
network timeouts, ordering and any overlap window belong to the action implementation.
Its service issue must test these rules with the provider's actual API behavior.

### First activation and reactivation

No `HookState` means initialization. The action receives `cursor=None` and returns a
baseline without events, which must cover **every** existing event. Reading every page
is the default way. An action may read less only when the provider's order proves
nothing older can be new: GitHub's first page holds the highest issue number. The runner also discards
events returned during initialization defensively. Detection starts at that baseline,
not at the instant the user clicked enable.

Disabling or enabling through PATCH or PUT resets the cursor; reactivation creates
a fresh baseline, ignoring events produced while disabled. Existing seen ids remain.
Changing the trigger clears both cursor and seen ids, as already specified by CRUD.
Pending runs accepted before disabling still execute using their saved definitions.

### Detection and execution

1. Load and lock an enabled workflow, its cursor and its user's service credentials.
2. Poll the action for a complete batch. On failure, commit nothing.
3. In **one transaction for the whole batch**, insert each unseen
   `(workflow_id, event_id)` and its pending run, with definition and event snapshots.
   A duplicate id creates no run. Two workflows therefore each get their own run.
4. Commit that transaction, keeping the previous cursor.
5. Execute pending runs through the engine. A failed reaction produces a failed
   run and is not retried; other events still execute.
6. Save the batch cursor only after its runs reach a terminal state. If the workflow
   changed during execution, discard this cursor rather than overwrite newer state.

### Restart behavior and exact scope of the guarantee

| Interruption | Next cycle |
| --- | --- |
| Before the batch transaction commits | Neither seen ids nor runs exist; poll again |
| After commit, before execution | Execute the persisted pending runs |
| After execution, before cursor saving | Poll the old boundary again; seen ids prevent duplicate runs |
| After a run starts, including during an external call | Mark it failed as interrupted; never replay it automatically |

The durable guarantee is **one run per detected event per workflow**. Exactly-once
external effects cannot be promised: a provider may accept a reaction just before
the process dies, while its step result has not committed. Replaying could duplicate
that effect. We preserve earlier steps, mark the run failed with an explicit error,
and leave replay/idempotence to ENG-RETRY (#45). A pending run may also fail before
its first step if its stored definition or required credentials cannot be loaded.

## Consequences

**Good:** no extra worker, no browser dependency, atomic event/run recording,
restart-safe deduplication and deterministic tests through `poll_once`.

**Bad (accepted):**

- One slow provider or reaction delays the other workflows. Service network calls
  need timeouts; future concurrency requires another decision.
- The leader holds a database connection and transaction during the cycle. This
  design assumes a live database connection while working; it is not a distributed
  fencing protocol for network partitions.
- Polling consumes quota and may miss events the provider removes before a check.
  The guarantee depends on the action returning all events since its saved cursor.
- A crash can leave a partially executed run failed, without automatic completion.
- `seen_events` and run history grow until a retention policy is defined.

## Open points

- Implement and verify GitHub's exact pagination, cursor and rate-limit behavior in #54.
- Define provider idempotency and safe replay separately in #45.
- Add token refresh and broken connection handling in #47.
