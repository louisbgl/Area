# 0005. Workflow engine: strict document outside, graph inside

- **Status:** Proposed
- **Date:** 2026-12-07
- **Deciders:** Lucas (to review with Louis and Mathys)
- **Why this deserves a record:** the workflow format is the center of the product. The API, the database, the builder, the engine and the run history all depend on it.

## Context

- The subject limits workflows for now: one linear chain, at most one condition, not nested, two branches that don't merge.
- We may want more later: nested conditions, or branches that join back together (a real graph).
- Nothing reads the workflow format yet: no engine, no database, no client. So this is the cheapest moment to choose.
- A key path may only point to a node that is sure to have run before. With merging branches, "sure to have run" gets tricky: after A and B join, neither A nor B is guaranteed.

## Options considered

| Option | Why we looked at it |
| --- | --- |
| A. Engine reads the API document directly | Simplest. The document already matches the subject. |
| B. Generic node list in the API (`nodes` with a `kind`), limits checked by the validator | Nested conditions later = remove one rule. |
| C. Full graph in the API now (`nodes` + `edges`) | Nothing to change later. |
| D. Keep the strict document in the API, turn it into a graph inside the server | Clients stay simple, engine is ready for graphs. |

## How we compared

No separate PoC. We built option D for real (`server/src/area_server/workflows/graph.py`, about 60 lines) with tests. The tests include a merge and a loop that today's format can't even express. That shows the graph side already handles them.

## Criteria and scores

Weights: 3 = required by the subject or can sink the project, 2 = matters every day, 1 = nice to have.

| Criterion | Weight | Why this weight |
| --- | --- | --- |
| Matches the subject, easy to defend | 3 | Structure checks on save are graded. |
| Cost for the MVP | 3 | 4 weeks, lots else to build. |
| Simple for the clients | 2 | Two clients, generated TS types, a list-style builder. |
| Cost of going to graphs later | 2 | Possible, but not promised. |

| Criterion (weight) | A | B | C | D |
| --- | --- | --- | --- | --- |
| Subject (3) | **5**: the shape can't express a broken workflow | **3**: limits live in validator code, more to test | **2**: we'd have to forbid most of what the format allows | **5**: same document as A |
| MVP cost (3) | **5** | **4** | **1**: canvas builder, graph validation, merge rules | **4**: +60 lines and tests |
| Clients (2) | **5**: plain fields | **3**: union of node kinds | **2**: edges to manage | **5**: same as A |
| Later (2) | **1**: engine and validator rewritten | **3**: nesting is easy, merging still a rewrite | **5** | **4**: new document format + `compile_workflow`, rest unchanged |
| **Total (max 50)** | 42 | 33 | 23 | **45** |

## Decision

**D.** Clients send the strict document. On save, the server turns it into a graph (`compile_workflow`). The validator and the engine only read the graph.

Two criteria decided it:

1. **Subject:** the API still makes invalid workflows impossible to write, like A.
2. **Later cost:** the hardest piece of a graph engine is already written and tested: which outputs a node may use (`ran_before`). Going further means changing the document format and `compile_workflow` only.

How the engine walks the graph: start at `trigger`, run the node, follow one outgoing edge (`next`, or `then` / `else` after a condition), stop when there's none. A condition always picks one edge, so a run is always one path, even once branches merge.

The document gets a `schema_version` (now `1`). When the format changes, old saved workflows can still be read and migrated.

## Consequences

**Good:**

- Clients and the subject see the simple format. The engine sees one general shape.
- Key path scoping is written once and already correct for merges.
- `compile_workflow` and `ran_before` are pure functions, easy to test.

**Bad (accepted):**

- **Two shapes for the same thing.** Someone reading the code must know the document isn't what the engine reads. The module docstrings and this ADR say so.
- **The builder doesn't benefit.** A real graph would still need a canvas in the web client. Nothing on the server side helps there.
- **Saved workflows will need a migration** if the format changes. `schema_version` makes it possible, not free.
- **Parallel branches** ("do A and B at the same time") would break the one-path rule. Out of scope.

## Open points

- Run history stores node ids. They stay the same across formats, but check this when the run tables are designed.
- Store only the document (the graph is rebuilt on load), or both? We lean towards the document only.
