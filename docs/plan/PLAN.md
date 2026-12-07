# Plan (Milestone 1)

## Milestone 1 checklist

| Deliverable | Where | State |
| --- | --- | --- |
| Back-end tech choice | [ADR 0001](../adr/0001-backend-fastapi.md) | Done |
| Front-end tech choice | [ADR 0002](../adr/0002-frontend-expo.md) | Done |
| Persistence tech choice | [ADR 0003](../adr/0003-persistence-postgresql.md) | Done |
| Project management method + tools | [ADR 0004](../adr/0004-project-management.md) | Done |
| Additional features + owners | [ADDITIONAL_FEATURES.md](ADDITIONAL_FEATURES.md) | Ideas listed, to decide |
| One architecture question per member | [below](#one-architecture-question-each) | To pick |
| Full task breakdown (scheduled, assigned, dependencies) | GitHub Project | Work in progress |

## The numbers we must reach

We are 3 (M = 3). Counted on the **weakest client** (web or mobile).

| What | Rule | For us |
| --- | --- | --- |
| Services | ≥ 1 + M, half of them with OAuth2 | **≥ 4 services, ≥ 2 with OAuth2** |
| Actions + reactions | ≥ 2M + 2 | **≥ 8 in total** |
| Additional features | ≥ 2M points | **≥ 6 points** |

Services must be ones we really use. Workflows must save someone real time.

## Milestones

| Milestone | When | What must be there |
| --- | --- | --- |
| Plan | start + 1 week | This folder + ADRs + task board |
| MVP | start + 4 weeks | Deployable with `docker compose`. One workflow end to end: 1 trigger, 2+ reactions, 1 condition. First tech docs. Updated plan with what changed. Tests + CI (lint, tests, build) on every PR. OpenAPI covers MVP endpoints. 1/3 of our feature points visibly progressing. |
| Final | end | Everything below. |

## Task ideas, by area

Not the final breakdown. Big lines only, but covering the whole project so nothing is forgotten. Each line will become one or more issues on the board. **(MVP)** = needed for the MVP.

### Setup and infra

- Repo layout (`server/`, `client/`, `docs/`), branch rules, PR template **(MVP)**
- `docker compose` for the whole stack: DB, server, web, APK build **(MVP)**
- APK build in Docker (Android SDK image), APK downloadable from the stack **(MVP)**
- `.env.example` with every variable explained **(MVP)**
- CI: lint, type check, tests, build for server + client on every PR **(MVP)**
- CD: deploy without manual steps (Final)

### Server: accounts and auth

- Local sign up + login (password hashing), account confirmation **(MVP)**
- Sessions / tokens for web and mobile **(MVP)**
- OIDC login (at least one provider), linking to local accounts
- OAuth2 "connect a service" flow, generic for every provider **(MVP)**
- Token storage, refresh, revoke on disconnect

### Server: catalogue and workflows

- Node interface (validate, run, declared output keys) + registry **(MVP)**
- `about.json`: services, actions, reactions, their parameters, generated from the registry **(MVP)**
- Workflow model + save-time validation (structure, key paths) **(MVP)**
- Key path substitution (data only, no code), missing value rule **(MVP)**
- Condition node **(MVP)**
- Workflow CRUD + enable/disable endpoints **(MVP)**

### Server: hooks and engine

- Hook runner in the background, no client needed **(MVP)**
- Event dedupe (seen events), cursor/ETag saved after processing **(MVP)**
- Engine: walk the nodes, follow the condition, save each run and step **(MVP)**
- Failure rules: what a failed step does to the run
- Run history endpoints (for both clients)

### Services (≥ 4, ≥ 2 OAuth2, ≥ 8 actions + reactions)

- Pick services we actually use, and one real use case each
- One task per service: auth + its actions + its reactions **(MVP: at least the ones in the demo workflow)**
- The final demo workflow with 4+ reactions, something useful

### Web client

- App shell, routing, generated API client, i18n setup **(MVP)**
- Sign up / login / OIDC login **(MVP)**
- Services page: connect / disconnect **(MVP)**
- Builder (list of steps, condition split, key path picker) **(MVP: basic version)**
- Workflow list, enable/disable, run history
- 2 languages on the whole main flow
- WCAG AA: axe checks while building, not at the end

### Mobile client

- Server address screen **(MVP)**
- Login (local + OIDC with PKCE), token in secure storage **(MVP)**
- Services page: connect / disconnect
- Workflow list, enable/disable, run history
- 2 languages
- WCAG AA: TalkBack + Accessibility Scanner

### Tests

- Server unit tests: validation, key paths, condition, dedupe **(MVP)**
- Server functional tests: real Postgres, fake third-party APIs **(MVP)**
- OpenAPI vs. code test (Schemathesis) **(MVP for MVP endpoints)**
- Client tests on key screens

### Additional features

- One block per selected feature: build it, then prove every check (and the evidence note for SEC ones)

### Docs

- `README.md`: setup, run, public API **(MVP: first version)**
- `HOWTOCONTRIBUTE.md`: add a service / action / reaction / node
- Workflow model + failure semantics **(MVP: first version)**
- Persistence model and data structures
- Features: where each acceptance check can be seen
- ADRs for every big decision, kept up to date
- Accessibility audit report (both clients)
- Post-mortem

### Defense

- Updated plan at each milestone, with what changed and why
- Each member: one architecture decision they can defend end to end
- Final presentation + live demo
- Fallback recording for demos that rely on third-party services

## One architecture question each

The subject asks each of us to own one real technical question at Plan, and to defend one decision at Final. Ideas (pick one each, or add yours):

| Question | Why it's a real question |
| --- | --- |
| How do hooks detect each event **exactly once**, even after a crash? (event ids, cursors, polling vs. webhooks) | Our PoCs found 4 different ways to miss or repeat events. |
| How do we store, refresh and revoke **third-party tokens**? | Subject asks for the credential lifecycle. Security-heavy. |
| What does the **workflow model** look like, and how is it validated on save? (key paths, condition, missing values) | Center of the whole product. |
| What happens when a **step fails**? (retry, stop the run, dead letter) | Subject asks for failure semantics. Links to `ENG-RETRY`. |
| How do we **link OIDC accounts to local accounts**, and keep it safe? | Subject asks it to be documented. Easy to get wrong. |
| How do we keep **one Expo codebase** accessible on the web, with a web-only builder? | The main risk of ADR 0002. |
| How does `docker compose` **produce the APK** reliably? | Heavy, slow, easy to break. |

| Member | Question |
| --- | --- |
| Louis | TBD |
| Mathys | TBD |
| Lucas | TBD |

## Questions for our local manager

- Can the mobile app create a simple AREA (trigger + reaction), or is it fully out of scope? The subject says the builder is web-only, but also that both clients cover "registration to the creation of an AREA".
- For `ENG-ASYNC`: does a job queue stored in Postgres (ex: `procrastinate`) count as "an existing job queue"?
