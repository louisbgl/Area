# API flows (Bruno)

This folder is a [Bruno](https://www.usebruno.com) collection: requests chained into flows, saved as plain YAML files in the repo. Bruno needs no account and works offline.

| Install | Command |
| --- | --- |
| App | Download from [usebruno.com/downloads](https://www.usebruno.com/downloads). |
| CLI (optional) | `npm i -g @usebruno/cli` |

1. Start the stack (`docker compose up --build`).
2. In the app: **Open Collection**, pick this `bruno/` folder. Don't use **Create Collection**: it writes to `~/Documents/bruno`.
3. Select the `local` environment (top right).
4. Right-click a folder, **Run**. Or from `bruno/`: `bru run --env local` (everything) or `bru run auth --env local` (one folder). Without using the cli, you can right click in the app and click "Run".

| Rule | Why |
| --- | --- |
| One folder per feature, named like `server/src/area_server/` (`auth`, `connections`, `workflows`...). | You find the requests where you find the code. |
| Requests in a folder run in order (`seq`), as a flow: register, read the email, confirm, log in. | A flow tests what a client really does, which Swagger can't. |
| Tokens are saved with `bru.setVar` only, never in an environment file. | Runtime variables stay in memory. An environment file is committed, so the token would be too. |
| Public routes: **No Auth**. Others: **inherit** (the collection sends `Bearer {{accessToken}}`). | If a public request sends a token, it still passes when its route wrongly requires one. |
| A folder with protected routes sets its own auth to **Inherit** (folder settings, **Auth** tab), saved as `request: auth: inherit` in `folder.yml`. | The app doesn't send the collection's token through a folder without it. The CLI does. | `bru run` is green, and the same requests get `401` in the app. |
| Every request has a test on its status code. | Without it, a failed step shows green and the next one fails for an unclear reason. |

`connections` needs the GitHub OAuth App from [CONTRIBUTING.md](../CONTRIBUTING.md#connecting-github-locally), and runs after `auth`: it logs in again with the account `auth` created. **Start GitHub** logs an URL: open it in a browser and consent. GitHub sends you to `http://localhost:8081/connections?state=...&code=...`: the page may not exist yet, only the address bar matters. **Complete GitHub** asks for `state` and `code`. The CLI skips it, since it can't ask.

Bruno is for trying the API by hand. The OpenAPI contract test (Schemathesis, #37) is what catches the code and the spec disagreeing.
