# AREA

Connect your services and let them work for you.
When something happens on one service, AREA does something on others.
Like "a new issue on GitHub with the bug label → a push notification on my phone".

You build these workflows from the web. There's also an Android app, built from the same code.

## What you need

- Docker, with Compose.
- That's it. The server, the web client and the APK all build inside Docker.

## Run it

```sh
cp .env.example .env
```

Open `.env` and set `POSTGRES_PASSWORD`. Any random string works:

```sh
openssl rand -hex 24
```

Then:

```sh
docker compose up --build
```

The first run is slow. The APK alone takes about 10 minutes, because it downloads the Android SDK. Next runs reuse it.

Every variable is explained in `.env.example`. Only the password is required.

## What you get

| What | Where |
| --- | --- |
| Web client | <http://localhost:8081> |
| API | <http://localhost:8080> |
| API docs (Swagger) | <http://localhost:8080/docs> |
| OpenAPI spec | <http://localhost:8080/openapi.json> |
| Services, actions, reactions | <http://localhost:8080/about.json> |
| Health of each dependency | <http://localhost:8080/health> |
| Android APK | <http://localhost:8081/apk/area.apk> (404 until the build is done) |
| Emails the server sends | <http://localhost:8025> (Mailpit, nothing leaves your machine) |

Signing up sends a confirmation email. Open it in Mailpit.

## Connect GitHub

Optional. Without it, the GitHub service answers `503`.
You need your own OAuth App: the steps are in [CONTRIBUTING.md](CONTRIBUTING.md#connecting-github-locally).

## The API

Swagger is the source of truth: it's generated from the code, so it's always up to date.
[docs/API.md](docs/API.md) explains the decisions behind it: auth, errors, workflows, runs.

To try the API by hand, there's a [Bruno](https://www.usebruno.com) collection in [`bruno/`](bruno/README.md).

## Docs

| Doc | What's in it |
| --- | --- |
| [API](docs/API.md) | Routes, auth, errors, the workflow format |
| [Architecture](docs/ARCHITECTURE.md) | The pieces and how a workflow runs |
| [Database](docs/DATABASE.md) | Tables and why they look like this |
| [Services](docs/SERVICES.md) | Each service, what access it asks for, and why |
| [Mobile](docs/MOBILE.md) | The APK, installing it, pointing it at a server |
| [Performance](docs/PERFORMANCE.md) | Lighthouse scores, what we fixed, how to measure |
| [Client](client/README.md) | Running the web and mobile client outside Docker |
| [Decisions](docs/adr/README.md) | Our ADRs |
| [Contributing](CONTRIBUTING.md) | Branches, PRs, checks, local setup |
| [Adding a service](HOWTOCONTRIBUTE.md) | New services, actions and reactions |
