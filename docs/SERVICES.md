# Services

The services the server talks to: how users connect them, what we ask for, and why.
How to add one: [HOWTOCONTRIBUTE.md](../HOWTOCONTRIBUTE.md). The live list of actions and reactions is `GET /about.json`.

| Service | Connection | Access asked | Actions | Reactions |
| --- | --- | --- | --- | --- |
| ntfy | None | None | `ntfy.message_received` | `ntfy.send` |
| GitHub | OAuth App | `public_repo`: write to public repositories | `github.new_issue` | `github.create_issue` |
| YouTube | Google OAuth client | `youtube`: the whole account | `youtube.new_liked_video` | `youtube.add_to_playlist` |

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

We register an **OAuth App** and ask for **`public_repo`**. "Create issue" needs to write, and reading needs nothing.

| Option | What the token can do | Why not |
| --- | --- | --- |
| OAuth App, no scope | Read public repositories. | Can't create issues. It was our choice until `github.create_issue`. |
| **OAuth App, `public_repo`** (chosen) | Read **and write** every public repository of the user: issues, but also code. | |
| OAuth App, `repo` | The same, on private repositories too. OAuth Apps have no scope for "issues only". | Far too broad: a leaked token can push to private code. |
| GitHub App, "Issues: read and write" | Issues only, on the repositories where the user installed the app, private ones included. | The user must also install the app on each repository, a step our flow doesn't have. Its tokens expire after 8 hours unless we opt out, and refreshing them is #47. |

**Bad:** a leaked token can push code to every public repository of the user, not only open issues. We accept it, as we accepted the whole account for YouTube: tokens never leave the server (they aren't returned to clients or logged). The GitHub App is the fix, when we need it.

**Bad:** an action or reaction on a private repository fails with `404 Not Found`.

**Bad:** connections made before `github.create_issue` have no scope. "New issue" still works with them, but "Create issue" fails and tells the user to connect GitHub again.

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

### Create issue (`github.create_issue`)

`POST /repos/{owner}/{repo}/issues` opens an issue. Anyone can open one on a public repository, not only its owner.

| Rule | Why | Otherwise |
| --- | --- | --- |
| `labels` is a comma-separated string. Empty names are dropped. | The builder has no list field, and `github.new_issue` outputs labels the same way, so `{{ trigger.labels }}` can be passed on. | |
| An empty `body` or `labels` is left out of the request. | A key path that resolves to an empty string shouldn't send an empty field. | |
| A refusal from a token without `public_repo` or `repo` says to connect again. | GitHub answers `404 Not Found`, as for a missing repository. Its `X-OAuth-Scopes` header tells the two apart. | Users with an old connection see "Not Found" on a repository that exists. |

**Bad:** GitHub silently drops labels when the user isn't a collaborator of the repository. The issue is still created.

## YouTube

### Access

We register a Google OAuth client ("Web application") and ask for the `youtube` scope.

| Option | What the token can do | Why not |
| --- | --- | --- |
| **`youtube`** (chosen) | Read **and manage** the whole YouTube account: playlists, likes, subscriptions, comments. | |
| `youtube.readonly` | Read the account, liked videos included. | Can't add to a playlist. |
| `youtube.force-ssl` | The same as `youtube`, plus deleting comments and captions. | Broader, for nothing. |

Google has no scope for "playlists only": adding to a playlist takes the whole account.

The authorize URL carries `access_type=offline` and `prompt=consent`. Without the first,
Google sends no refresh token, and the connection breaks when the access token expires,
after an hour. Without the second, Google only sends it on the very first consent.

**Bad:** the app stays in Google's "Testing" mode. Only the test users listed in the
Google Auth Platform (100 at most) can connect, and their refresh tokens expire after
7 days: they must connect again every week. Publishing the app needs Google's review of
the `youtube` scope.

**Bad:** the API gives the project 10,000 quota units a day, for every user together.

To set it up: in Google Cloud, enable "YouTube Data API v3", then in the Google Auth
Platform add the test users, the `youtube` scope, and a "Web application" client with
the redirect URI `<PUBLIC_URL>/connections/youtube/callback`. Its id and secret go in
`YOUTUBE_CLIENT_ID` and `YOUTUBE_CLIENT_SECRET`.

### New liked video (`youtube.new_liked_video`)

Polls the liked videos playlist (`GET /playlistItems?playlistId=LL`), newest like first.
Its `snippet.publishedAt` is when the video was liked, not when it was published.

| Rule | Why | Otherwise |
| --- | --- | --- |
| The cursor is the date of the newest like, plus the videos liked in that same second. | Likes are sorted by date, and two can share a second. | With the date alone, a like in the cursor's second is lost. |
| The baseline reads the first page only. | Its first item is the newest like. | Reading all likes costs a unit per 50, for nothing. |
| New likes are read page after page, until a page holds an old one. | More than 50 likes can happen between two checks. | Likes past the first page are missed. |
| The event id is the video id plus the like date. | Unliking and liking again is a new like. | Liking a video again never fires. |
| A workflow is checked at most once per `YOUTUBE_MIN_POLL_SECONDS` (300 by default), whatever `HOOK_POLL_INTERVAL` is. | The quota is shared by everyone. | At the runner's 30 seconds, 3 workflows use the whole quota. |
| `is_short` is `true` for videos of at most 3 minutes that are vertical or square. | The API has no "is a Short" flag. The player's size, asked at a fixed width (`maxWidth`), follows the video's ratio. | |
| A video without details (deleted, private, live) still fires, with `duration_seconds` 0 and `is_short` false. | We'd rather fire too often than miss a like. | |

Cost: 1 unit per check, plus 1 (`GET /videos`) when there are new likes.

**Bad:** a vertical video of 3 minutes or less that isn't a Short counts as one. So does a
square one.

### Add to playlist (`youtube.add_to_playlist`)

`POST /playlistItems` adds the video at the end of a playlist the user owns or collaborates on.
Collaborating works: two users' workflows can fill one shared playlist.
It costs 50 units, so the quota allows about 200 a day.

It doesn't check whether the video is already in the playlist: that would cost a call
per run. A video ends up twice only when liked again, or when two workflows add to the
same playlist.

## Delegated credential lifecycle

The server obtains tokens through the generic OAuth2 code flow with PKCE and stores
provider expiry, granted scopes and the optional refresh token. Tokens and secrets
are never returned to the client or written to logs. Access and refresh tokens are
encrypted at rest with Fernet; SQLAlchemy decrypts them only when loading them for
server use. See [SEC-CRYPTO](SECURITY.md) for evidence and key management.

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
Google revokes the refresh token along with the access token.
