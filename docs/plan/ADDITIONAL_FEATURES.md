# Additional features

**Proposed selection below, waiting for the whole team to agree.** The rest of the file sums up every feature, to explain the choice.

## Our selection (proposed)

| Id | Pts | What it is | Why we pick it |
| --- | --- | --- | --- |
| ENG-ADR | 1 | Our big decisions are written down as ADRs. | We already do it: 5 ADRs, including the one on the workflow engine (0005). |
| ENG-EXT | 2 | A new action or reaction is added without touching the engine. | It's how we build the node registry and `about.json` anyway. |
| ENG-RETRY | 2 | Failed steps retry with growing delays, never doing the same side effect twice, and give up into a replayable dead letter list. | Fixes the lost notification bug all three PoCs had, and needs no broker. |
| ENG-TEMPLATES | 3 | Export a workflow to a file without credentials, another user imports it on their own services. | Our workflow format already has no tokens, a `schema_version` and save-time checks, so most of it exists. |
| SEC-CRYPTO | 2 | Third-party tokens are encrypted in the DB, with the key kept outside the repo and the DB. | We store other people's tokens: we should protect them anyway. |
| SYS-HEALTH | 1 | `/health` says which dependency is down (DB, auth providers, hook runner), in under a second. | Small, and it makes the product easier to run and debug. |
| **Total** | **11** | | |

Why this mix:

- **11 points for 6 needed.** We can lose ENG-TEMPLATES (3), or any two 2-point features, and still pass.
- **Mostly ENG, plus one SEC and one SYS.** It matches what we want to learn, and covers three domains as the subject asks.
- **Everything builds on work we do anyway:** node registry, run records, the workflow document, token storage. No new infrastructure (no broker, no Kubernetes, no monitoring stack).
- **Left out on purpose:**
  - ENG-ASYNC: 3 points all-or-nothing, and it adds a worker and a queue.
  - SYS-OBS: heavy infra and UI.
  - ENG-ADMIN: mostly CRUD, little to learn.

Owners per feature: to decide.

## The rules, quickly

- We need **at least 6 points** (2 × 3 members). S = 1, M = 2, L = 3.
- A feature counts **only if every acceptance check can be shown live**.
- So aim a bit above 6, in case one goes wrong.
- We pick at **Plan**. We can change **once**, at **MVP**. Then it's frozen.
- Each feature needs an **owner** and a **"why we learn something from it"**.
- The subject says: pick against our weak spots, and across several domains if we can. Going all ENG is allowed, but we'll have to defend it.

## Every feature in plain words

### ENG (our favorite track)

| Id | Size | In plain words | What we'd have to show |
| --- | --- | --- | --- |
| ENG-ADR | 1 | Write down our big decisions. | 3+ ADRs (one on the workflow engine), each with real alternatives, status, date. Anyone on the team can explain a rejected option. **We're already doing this.** |
| ENG-EXT | 2 | Adding a new action/reaction doesn't touch the engine. | One common node interface. The last node added touches only its own file + its registration. `about.json` picks it up by itself. We add a tiny node live from `HOWTOCONTRIBUTE.md`. **We'd do this anyway.** |
| ENG-RETRY | 2 | When a node fails, try again a few times, without doing the side effect twice. | Retries with growing delays, set in config. A reaction protected against doing its thing twice. Failed-for-good runs go to a "dead letter" list we can look at and replay. **No broker needed.** |
| ENG-ASYNC | 3 | Workflows run in a separate worker, through a real job queue. | The request answers before the work is done. Stop the worker, queue work, restart it: nothing lost. Timeouts on every third-party call. Number of workers set in config. |
| ENG-ADMIN | 2 | An admin page for support people. | Admin role. Admin can see and disable users and services. Can see users' workflows but never their tokens. Every admin action is logged (who, when). |
| ENG-TEMPLATES | 3 | Export a workflow to a file, someone else imports it. | File has no tokens. Import binds it to the other user's own services. Missing service → named error, nothing created. Tampered file → rejected. Format is versioned. |

### SEC

| Id | Size | In plain words | What we'd have to show |
| --- | --- | --- | --- |
| SEC-CRYPTO | 2 | Third-party tokens are encrypted in the DB. | Dump before/after. Authenticated cipher (ex: AES-GCM). Key outside the repo and the DB. Change one byte → refused. Key rotation explained. No token in logs. |
| SEC-AUTH | 2 | Make login hard to abuse. | Exact redirect allow list. Replayed OAuth callback refused. PKCE explained. Same on mobile. Rate limit on login/register with `429` + `Retry-After`. Nobody locked out forever. |
| SEC-SSRF | 2 | Users can't make our server call internal addresses. | Show the attack first. Block private/loopback IPs, DNS tricks, redirects. Timeout + max response size. Blocked calls are logged. |
| SEC-GDPR | 2 | A user can see, export and delete their data. | Data inventory. Export from the web. Delete removes data and revokes tokens. Run history has a retention limit. What happens to backups. |
| SEC-DEPS | 1 | Scan dependencies for known vulnerabilities in CI. | Runs on server + both clients. A severity threshold blocks the PR. We can explain the worst open finding. |
| SEC-THREAT | 3 | Write and play a real attack scenario on our product. | Threat model (assets, entry points, boundaries). One attack chain step by step (MITRE ATT&CK words), played for real. 2 detection alerts built. |

### SYS

| Id | Size | In plain words | What we'd have to show |
| --- | --- | --- | --- |
| SYS-HEALTH | 1 | A `/health` endpoint that says which dependency is down. | DB, auth providers, hook runner checked separately. Answers in < 1 s even if one is down. No secrets in the output. |
| SYS-SECRETS | 1 | Prove secrets don't leak. | Secret scan on the repo + history. Full `.env.example`. Fresh clone works. No secret in images or logs. |
| SYS-BACKUP | 2 | Real backups, and a restore that works. | Scheduled, timestamped dumps outside the DB container. One command restores. Evaluator deletes data, we restore. Worst-case data loss stated. |
| SYS-OBS | 3 | See what workflows did, and stats over time. | Every run saved with inputs/outputs, never rewritten. Prometheus metrics. Grafana dashboard that comes up with the stack. Web page: runs per period, most failing AREA. |
| SYS-RELEASE | 2 | Versioned releases we can roll back. | Images tagged by commit and pushed to a registry. Git tag → release with APK + changelog. Failed deploy rolls back on its own. One command to redeploy an old version. |
| SYS-K8S | 3 | Run it all on Kubernetes. | Manifests in the repo. Several server replicas, kill one, still works. Config/secrets from the cluster. Debug a broken part with `kubectl`. |

### AI

| Id | Size | In plain words | What we'd have to show |
| --- | --- | --- | --- |
| AI-NODE | 3 | A workflow node that calls an LLM. | Provider behind an interface, with a fake one for tests. Cost limits (quota, timeout, size). Cache for identical calls. Dry run. 2 real use cases. |
| AI-EVAL | 2 | Measure how good the AI node is. | 15+ labelled examples. One command computes a score. 2 dated measurements. **Needs AI-NODE.** |
| AI-PROMPT | 1 | Prompts are versioned files, easy to roll back. | Prompts outside the code, with version + date. Version picked in config. One command compares 2 versions on 10+ inputs. |
| AI-GUARD | 2 | Outside text can't steer the AI, and names don't reach the provider. | 20+ attack payloads tested by one command. Personal data removed before sending, put back after. Blocked attempts logged. |
| AI-MULTIMODAL | 2 | Turn voice notes / photos into text for the next node. | Size/duration limits. Bad format refused cleanly. Same input → same output (fake model). |
| AI-REVIEW | 2 | A node that waits for a human to approve. | Run pauses, survives a restart. Approve/edit/reject from the web. Timeout after a set delay. Mobile lists pending reviews. |

## Our thoughts so far

- **ENG-EXT** is almost free: a clean node interface is how we'd build the engine anyway. The extra work is the "last commit touches only the node" proof and the live demo.
- **ENG-ADR** is almost free too: these docs already follow the format. Cheap point, but only 1.
- **ENG-RETRY** fixes a real bug found in all three PoCs: a failed ntfy call loses the notification. It also fits Postgres well (retry table, no broker).
- **ENG-ASYNC** is big (3). It changes the architecture (separate worker container). Pairs well with RETRY, but RETRY doesn't need it.
- **SEC-CRYPTO** is a strong candidate even outside ENG: we store other people's tokens. We should encrypt them anyway.
- Some features share work: `SEC-CRYPTO` + `SYS-BACKUP` (encrypted tokens in backups), `SYS-OBS` + `ENG-ADMIN` (admin links to run history), `ENG-RETRY` + `ENG-ASYNC`.

## Possible combos

| Combo | Features | Points | Note |
| --- | --- | --- | --- |
| A. All ENG, safe | ENG-EXT, ENG-RETRY, ENG-ADMIN, ENG-ADR | 7 | Lots of overlap with work we do anyway. Easy to defend? Less so on "learn something new". |
| B. ENG + one SEC | ENG-EXT, ENG-RETRY, SEC-CRYPTO, ENG-ADR | 7 | Covers two domains. CRYPTO protects something real. |
| C. ENG, ambitious | ENG-EXT, ENG-RETRY, ENG-ASYNC | 7 | One big architecture piece. Risky: 3 points lost if ASYNC isn't fully done. |
| D. Mixed | ENG-EXT, ENG-RETRY, SEC-CRYPTO, SYS-HEALTH | 7 | Three domains. Mostly small, solid pieces. |

## To decide together

- [ ] Agree on the selection above (or change it).
- [ ] One owner per feature, spread fairly across the three of us.
- [ ] For each feature: one line on what we learn from it.
