# 0001. Back-end: Python + FastAPI

- **Status:** Accepted
- **Date:** 2026-12-02
- **Deciders:** Louis, Mathys, Lucas
- **Why this deserves a record:** every other part (OAuth, hooks, OpenAPI contract, tests) is built on it. Changing it later means rewriting the server.

## Context

From the subject, the back-end must:

- Serve an OpenAPI description and a browsable doc. Tests must fail when the code and the spec disagree.
- Do local login, OIDC login, and one OAuth2 flow per connected service.
- Run hooks in the background, with no client open, and never fire the same event twice.
- Validate workflows and key paths when they are saved.
- Build and run with Docker Compose.

The back-end is mostly glue. It spends its time waiting on external APIs and Postgres, not computing.

## Options considered

| Option | Why we looked at it |
| --- | --- |
| Python + FastAPI | Generates OpenAPI from types. Mature OAuth/OIDC libraries. |
| TypeScript + NestJS | Same language as the web and mobile clients. Clear project structure. |
| C++ + Drogon | Small and fast. Full control. |

## How we compared

Each of us built the same PoC in one stack: GitHub new issue → ntfy notification. All three use GitHub OAuth, Postgres, and a polling hook inside the server with an ETag and a `seen_events` table.

Same demo for all three:

1. `docker compose up`, log in with GitHub.
2. Create a subscription from Swagger. Existing issues don't notify.
3. Open an issue. A notification arrives on the phone.
4. Restart the server. No duplicate.

All three passed.

| PoC | Author | Repo |
| --- | --- | --- |
| Python / FastAPI | Lucas | `area-poc-fastapi` |
| TS / NestJS | Mathys | TODO link |
| C++ / Drogon | Louis | TODO link |

### Measured

| | FastAPI | NestJS | Drogon |
| --- | --- | --- | --- |
| Time spent | < 1 h | ~25 min (AI-assisted, first checks only) | ~1 h 45 |
| Lines of code (no blanks, no comments) | 211 | 523 | ~830 |
| OpenAPI | Generated | Generated | Hand-written (119 lines) |
| OAuth | Library (Authlib) | By hand | By hand (~100 lines) |
| Request validation | Pydantic models | class-validator decorators | By hand |
| DB access | SQLAlchemy, parameterized | `pg`, raw SQL, parameterized | Drogon client, raw SQL, parameterized |
| Tests | None | 10 unit + 7 integration | None |
| Docker image | 294 MB | 368 MB | 132 MB |
| Cold build | ~25 s | 13 s (base image cached) | ~95 s |
| RAM at idle | not measured | not measured | 6.3 MiB |

Time figures are not a fair comparison. Setups, AI help and what was counted all differ.

## Criteria and scores

Weights:

- **3**: required by the subject, or can sink the project on its own.
- **2**: matters every day.
- **1**: nice to have.

| Criterion | Weight | Why this weight |
| --- | --- | --- |
| OAuth/OIDC and integration libraries | 3 | AREA adds one OAuth flow per service. Writing each by hand means more code and more security review. |
| API contract and validation | 3 | The subject makes the OpenAPI spec the contract between members. It must match the code. |
| Security | 3 | Required by the subject. We store third-party tokens for other people. |
| Team skills | 3 | Three people, a few weeks. Learning a hard stack eats the schedule. |
| Dev speed and code size | 2 | We have to ship many services, actions and reactions. |
| Testability | 2 | The MVP needs tests in CI on every contribution. |
| Same language as the clients | 1 | It would help, but the clients talk to the server through the OpenAPI spec, and we can generate a TS client from it. |
| Runtime footprint | 1 | The server waits on network calls. Size and speed barely matter at our scale. |

Scores go from 1 (bad) to 5 (great). Each one points to something seen in a PoC.

| Criterion (weight) | FastAPI | NestJS | Drogon |
| --- | --- | --- | --- |
| OAuth/OIDC libraries (3) | **5**: Authlib did the whole flow and checks `state`. It also covers OIDC. | **4**: Good libraries exist, but the PoC did OAuth by hand. | **1**: No library that fits Drogon. Every provider is written by hand. |
| API contract and validation (3) | **5**: One Pydantic model gives both validation and schema. Error responses must be declared by hand. | **4**: Generated, but validation and Swagger need separate decorators. | **1**: Spec written by hand and can drift. JSON fields checked by hand. |
| Security (3) | **4**: Reviewed OAuth library, validated input, parameterized SQL, non-root. We found and fixed a path traversal in the `repo` field. | **4**: Careful work: constant-time `state` check, redirects refused, URL encoding. OAuth is hand-made and npm brings many packages. | **2**: Memory-safety bugs are possible. Hand-made OAuth and validation. Few dependencies, pinned well. |
| Team skills (3) | **4**: The language the team knows best. | **3**: Known, but NestJS adds DI, decorators and ESM setup to learn. | **2**: Async coroutines and CMake are hard. Lifetime bugs only caught in review. |
| Dev speed and code size (2) | **5**: 211 lines. | **3**: 523 lines, more structure. | **1**: ~830 lines, four framework surprises only solved by reading Drogon's source. |
| Testability (2) | **3**: pytest and Schemathesis exist, but our PoC has no tests. | **5**: 17 tests with real Postgres and fake GitHub/ntfy. | **2**: No tests, slow builds. |
| Same language as clients (1) | **2** | **5** | **1** |
| Runtime footprint (1) | **3**: 294 MB image. | **3**: 368 MB image. | **5**: 132 MB image, 2.7 MB binary, 6 MiB RAM. |

### Result

| | FastAPI | NestJS | Drogon |
| --- | --- | --- | --- |
| **Weighted total (max 90)** | **75** | **69** | **30** |

Drogon is far behind. It is a good tool for a small, fast service, but AREA is the opposite case.

FastAPI and NestJS are close. The result flips if "same language as the clients" gets weight 3 instead of 1: both reach 79. We kept weight 1 because the OpenAPI spec already connects the server and the clients.

## Decision

We pick **Python + FastAPI**.

Two criteria decided it:

1. **OAuth/OIDC libraries.** AREA needs local login, OIDC, and one OAuth flow per service. In FastAPI, Authlib handled the whole GitHub flow, including `state`. In both other PoCs it was written by hand. Doing that again for every provider is slow and risky.
2. **API contract and validation.** One Pydantic model gives validation and the OpenAPI schema at the same time. The subject makes that spec the contract between the people writing the server and the clients.

Team skills tip it further: Python is what we know best.

## Consequences

**Good:**

- OAuth/OIDC flows come from a reviewed library, not from our code.
- The OpenAPI spec is generated from the same models that validate requests.
- Smallest code of the three PoCs.

**Bad (accepted):**

- **Two languages in the project.** Python on the server, TypeScript on the clients. We will generate the TS client from the OpenAPI spec so types stay in sync.
- **Error responses are not added to the spec automatically.** We will run Schemathesis in CI so a missing or wrong response fails the build.
- **Python types are not checked at runtime**, except inside Pydantic models. We will run a type checker (mypy or pyright) in CI.
- **No tests in our PoC.** NestJS showed testing best. We will write tests from the start, with the same approach: real Postgres, fake external APIs.

## Shared limits found by all three PoCs

These are design issues, not stack issues. We fix them in the real product.

- **Lost notifications.** The event is saved before notifying, so there are no duplicates, but a failed ntfy call loses the notification. Fix: an outbox table with retries.
- **30-issue window.** More than 30 new issues between two polls means some are missed.
- **Baseline.** Only the first page is baselined in FastAPI and Drogon. Closing recent issues can slide an older one in and fire it. NestJS baselines every page.
- **ETag order.** Saving the ETag before processing can hide issues after a crash. Save it after.
- **Tokens.** Stored in clear, never refreshed. GitHub "expire user access tokens" must be off for the PoC.
- **No real auth.** `user_id` is passed in plain text.
- **Scope `repo` is too broad.** It gives write access to all private repos.
- **Polling is sequential**, and OAuth `state` lives in one process.
