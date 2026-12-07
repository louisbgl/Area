# 0004. Project management: Kanban on GitHub Projects

- **Status:** Accepted
- **Date:** 2026-12-02
- **Deciders:** Louis, Mathys, Lucas
- **Why this deserves a record:** the subject asks for the method and tools, and the task board is what proves our plan is real.

## Context

- Three people, three milestones: **Plan** (week 1), **MVP** (week 4), **Final**.
- Every task must be actionable, scheduled, assigned, with its dependencies.
- The plan will change. The MVP asks us to explain what changed and why.
- Our code is on GitHub already.

## Options considered

| Option | Why we looked at it |
| --- | --- |
| **Kanban on GitHub Projects** | Board next to the code. Issues, PRs and tasks in one place. |
| **Scrum (sprints) on GitHub Projects** | Fixed sprints, planning and review each time. |
| **Kanban on Trello / Notion** | Nice boards, easy to use. |

## How we compared

From what we already know. No trial run.

## Criteria and scores

| Criterion | Weight | Kanban + GH Projects | Scrum + GH Projects | Trello / Notion |
| --- | --- | --- | --- | --- |
| Tasks linked to code (PR closes the task) | 3 | **5** | **5** | **2**: separate tool, links by hand. |
| Dependencies between tasks | 3 | **4**: "blocked by" links on issues. | **4**: same. | **2**: plugins or text. |
| Little overhead for 3 people | 2 | **5**: no ceremony. | **2**: planning, review and retro every sprint is heavy for 3 people over a few weeks. | **4** |
| Shows who is stuck | 2 | **4**: WIP limits + "Blocked" column. | **3** | **4** |
| **Total (max 50)** | | **45** | **37** | **28** |

## Decision

**Kanban on GitHub Projects**, with a short weekly check-in.

### Board

Columns: `Backlog` → `Todo` → `In progress` → `In review` → `Done`, plus a `Blocked` column.

- **WIP limit**: 2 tasks `In progress` per person. Full? Help unblock or review before starting something new.
- **Blocked**: say why in a comment and who/what we're waiting on.

### Fields on each task

| Field | Values |
| --- | --- |
| Milestone | Plan / MVP / Final |
| Area | server, web, mobile, infra, docs, feature |
| Priority (MoSCoW) | Must / Should / Could / Won't |
| Size | S (≤ half a day), M (≤ 1 day), L (> 1 day: split it) |
| Start / end date | for the timeline view |
| Assignee | one person |
| Blocked by | links to other issues |

### Habits

- **One task = one issue = one branch = one PR.** The PR says `Closes #N`.
- **A PR needs one review and green CI** (lint, tests, build) before merging.
- **Weekly check-in, 15 min**: what moved, what's blocked, is the MVP date still OK. Notes go in `docs/plan/`.
- **When the plan changes**, we write it down: what changed, why, what it costs. That's what the MVP review asks for.

## Consequences

**Good:**

- Board, code and reviews live in one place. A merged PR moves its task to `Done`.
- The timeline view gives us a schedule without a separate Gantt tool.

**Bad (accepted):**

- **No fixed sprint rhythm.** Easy to drift. The weekly check-in is there to catch it.
- **GitHub Projects is less nice to use than Trello.** We accept it for the link with the code.
- **Dependencies are only links.** GitHub doesn't compute a critical path for us. We look at it by hand during the check-in.
