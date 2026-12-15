# Services

The services the server talks to: how users connect them, what we ask for, and why.
How to add one: [HOWTOCONTRIBUTE.md](../HOWTOCONTRIBUTE.md). The live list of actions and reactions is `GET /about.json`.

| Service | Connection | Access asked | Actions | Reactions |
| --- | --- | --- | --- | --- |
| ntfy | None | None | `ntfy.message_received` | `ntfy.send` |
| GitHub | OAuth App | No scope: public data, read-only | `github.new_issue` | |

## ntfy

No account. Anyone who knows a topic can read it, so the topic is the only secret: users must pick a hard one.
The server URL comes from `NTFY_URL` (ntfy.sh by default), never from workflow params.

### Message received (`ntfy.message_received`)

Starts a workflow from a phone: post a message to the topic from the ntfy app.
Polls `GET <NTFY_URL>/<topic>/json?poll=1&since=<last id>`, which reads ntfy's cache.

| Rule | Why | Otherwise |
| --- | --- | --- |
| The cursor is the id of the last message seen. | ntfy returns what was cached after it. | |
| The event id is ntfy's message id. | It never changes. | |
| No filtering by time. | ntfy.sh writes its cache in batches, about a second late, and on purpose still returns a late message after the cursor even when its `time` is older. | Late messages are lost. |
| Messages ntfy resends are left to the hook runner. | ntfy resends messages from the cursor's second, and the whole cache when the cursor message expired. The runner drops ids it already saw. | |
| `title` is an empty string when the sender set none. | Key paths refuse null. | A workflow using `{{ trigger.title }}` fails on every untitled message. |

**Bad:** ntfy.sh keeps messages 12 hours, and returns only part of a large backlog: messages older than that between two checks are missed. Messages sent with `Cache: no` are never seen.

**Bad:** anyone who knows the topic can start the workflow. Pick a hard topic, and keep what the workflow does harmless if a stranger triggers it.

## GitHub

### Access

We register an **OAuth App** and ask for **no scope**. The token reads public data only.

| Option | What the token can do | Why not |
| --- | --- | --- |
| **OAuth App, no scope** (chosen) | Read public repositories. | Private repositories are out of reach. |
| OAuth App, `repo` | Read **and write** every private repository of the user. OAuth Apps have no read-only scope for private repositories. | Far too broad for reading issues: a leaked token can push code. |
| GitHub App, "Issues: read" | Read issues of the repositories where the user installed the app, private ones included. | The user must also install the app on each repository, a step our flow doesn't have. Its tokens expire after 8 hours unless we opt out, and refreshing them is #47. |

**Bad:** an action on a private repository fails with `404 Not Found` while polling. The GitHub App is the way there, when we need it.

**Bad:** a future reaction that writes (comment, create an issue) needs a new scope. Users connected before must connect again to grant it.

Disconnecting deletes the whole grant (`DELETE /applications/{client_id}/grant`), not only the token: the app leaves the user's "Authorized OAuth Apps", and the next connection shows the consent screen again.

### New issue (`github.new_issue`)

Polls `GET /repos/{owner}/{repo}/issues`, newest first.

| Rule | Why | Otherwise |
| --- | --- | --- |
| The cursor is the highest issue number seen. | Numbers only go up. Pull requests share them, so a pull request moves the cursor too. | With the last update date (`since`), every edited issue comes back. A list of seen ids grows forever. |
| The baseline reads the first page only. | Sorted newest first, its first item has the highest number. Everything at or below it is old, on every page. | Reading every page of a big repository costs one request per 100 issues, for nothing. |
| New issues are read page after page, until a page holds an old one. | More issues than one page can be opened between two polls. | Issues past the first page are missed. |
| Pull requests are dropped. | The issues endpoint lists them too. | Every pull request fires "New issue". |
| The ETag of the first page is sent back (`If-None-Match`). | A `304 Not Modified` doesn't count in the rate limit (5000 calls per hour per user). | Every poll of every workflow uses the user's quota. |
| The event id is the issue's global `id`. | It never changes, even if the issue moves. | |
| `body` is an empty string when the issue has none. `labels` are the names, comma-separated. | Key paths only take scalars, and refuse null. | A workflow using `{{ trigger.body }}` fails on every issue without a description. |

## Delegated credential lifecycle

The server obtains tokens through the generic OAuth2 code flow with PKCE and stores
provider expiry, granted scopes and the optional refresh token. Tokens and secrets
are never returned to the client or written to logs. Encryption is a separate concern.

Before each hook-runner cycle, tokens expiring within 60 seconds are refreshed at the
provider token endpoint. A database row lock serializes refresh-token rotation. A
replacement refresh token is saved atomically with the access token; omitted refresh
tokens and scopes retain their previous values. Tokens without an expiry (including
GitHub OAuth App tokens) are used without scheduled refresh.

A refused, unreachable or malformed refresh, or an expired grant without a refresh
token, marks the connection `broken`. `GET /connections` exposes `status` as
`connected` or `broken`, without exposing credentials. Broken connections are not
accepted when enabling a workflow. Hooks and pending runs needing an unavailable
OAuth connection are suspended, including when that connection belongs to a reaction
rather than the trigger. Their cursor is retained and pending runs wait for recovery.
Dependent workflows are set to `enabled=false`, so their API state reflects the
suspension. An internal `oauth_suspended` marker distinguishes this from a user
decision. Reconnecting replaces the credentials, clears `broken`, and reactivates
only suspended workflows whose required services are all connected. Explicit edits,
disabling or disconnecting cancel automatic recovery. Already running calls are
not cancelled. Before polling and before each OAuth reaction, expiry is checked
again and the token is refreshed if needed; a failed refresh prevents the call.

Missing server-side provider configuration prevents refresh without invalidating the
grant; expired credentials still cannot be used. Restoring configuration allows retry.
A broken connection requires user reconnection rather than repeated refresh attempts.

Disconnecting asks the provider to revoke the grant when supported, then deletes the
stored credentials and disables dependent workflows even if revocation fails. These
workflows require explicit reactivation after a new connection. GitHub revokes the
whole app grant; providers using RFC 7009 may revoke only the submitted access token.
