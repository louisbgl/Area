# Architecture decision records (ADR)

One file per important decision. Each one says what we picked, what else we looked at, and what it costs us.

## Index

| # | Decision | Status | Date |
| --- | --- | --- | --- |
| [0001](0001-backend-fastapi.md) | Back-end: Python + FastAPI | Accepted | 2026-12-02 |
| [0002](0002-frontend-expo.md) | Front-end: React Native + Expo, one codebase for web and Android | Accepted | 2026-12-02 |
| [0003](0003-persistence-postgresql.md) | Persistence: PostgreSQL | Accepted | 2026-12-02 |
| [0004](0004-project-management.md) | Project management: Kanban on GitHub Projects | Accepted | 2026-12-02 |
| [0005](0005-workflow-graph.md) | Workflow engine: strict document outside, graph inside | Proposed | 2026-12-07 |
| [0006](0006-background-polling.md) | Background polling with durable event deduplication | Proposed | 2026-12-14 |

## Rules

- **Never delete an ADR.** If we change our mind, write a new one, set the old one to `Superseded by 00XX`, and link both ways.
- **Every ADR names at least one bad consequence.** No cost = not a decision.
- **Rejected options are rejected for this project**, not "bad in general".
- Any of us must be able to say what the product would look like with a rejected option.

## Template

Copy this into `docs/adr/00XX-<slug>.md`.

```md
# 00XX. <Decision in a few words>

- **Status:** Proposed | Accepted | Superseded by 00YY
- **Date:** YYYY-MM-DD
- **Deciders:** names
- **Why this deserves a record:** one line

## Context

What we need, from the subject and from our situation. Short bullets.

## Options considered

| Option | Why we looked at it |
| --- | --- |

## How we compared

PoC, docs, measurements. Say what was tried and what wasn't.

## Criteria and scores

Weights: 3 = required by the subject or can sink the project, 2 = matters every day, 1 = nice to have.
Scores: 1 (bad) to 5 (great). Each score says why.

## Decision

What we pick, and the 2 criteria that decided it.

## Consequences

**Good:**

**Bad (accepted):** and how we deal with each one.

## Open points

Things still to decide or check.
```
