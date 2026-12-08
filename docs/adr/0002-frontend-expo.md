# 0002. Front-end: React Native + Expo, one codebase for web and Android

- **Status:** Accepted
- **Date:** 2026-12-02
- **Deciders:** Louis, Mathys, Lucas
- **Why this deserves a record:** it decides how much of the client work we do once or twice, and how hard the accessibility audit will be.

## Context

From the subject:

- **Web client**: everything, including the **builder** (where users assemble workflows). The builder is web only.
- **Mobile client (Android)**: log in, connect services, list workflows, turn them on/off, see what they did. No building.
- The mobile app lets the user **set the server address**.
- Both clients: **WCAG AA**, with a committed audit report.
- Both clients: **2 languages minimum**, on the whole main flow (sign up → create an AREA).
- Both talk to the server **only through the OpenAPI spec**. No business logic in the clients.
- `docker compose` must serve the web client and **produce an installable APK**.
- Full-stack frameworks (Next.js and co.) are discouraged: the client/server split must stay clear.

Most screens exist on both clients: login, sign up, server address, services, workflow list, run history. Only the builder is web-only. So sharing code between web and mobile saves a lot of work.

## Options considered

| Option | What it is |
| --- | --- |
| **Expo (universal)** | One React Native codebase. Runs on Android, and in the browser through `react-native-web`. |
| **React (Vite) + Expo** | Two apps: a normal React web app, and a React Native app for Android. A shared package holds the API client, types and translations. |
| **Flutter** | One Dart codebase for web and Android. |

## How we compared

**No PoC for the front-end.** Scores come from each tool's docs, from what we know of React, and from the constraints above. When a score depends on something we haven't tried, the cell says so.

## Criteria and scores

Weights: **3** = required by the subject or can sink the project, **2** = matters every day, **1** = nice to have.

| Criterion | Weight | Why this weight |
| --- | --- | --- |
| Code shared between web and mobile | 3 | Most screens exist twice. Writing them twice doubles the work and the bugs. |
| Accessibility (WCAG AA) on the web | 3 | Required. The evaluator audits both clients. |
| Team skills | 3 | Three people, a few weeks. |
| Security | 3 | Required. The clients hold session tokens and run OAuth logins. |
| Web-only builder | 2 | Biggest screen of the project, and only on the web. |
| Typed API client from OpenAPI | 2 | The spec is the contract. A generated client catches drift at compile time. |
| Docker build + APK | 2 | `docker compose` must output the web app and the APK. |
| Translations (i18n) | 1 | Required, but every option does it fine. |

Scores: 1 (bad) to 5 (great).

| Criterion (weight) | Expo (universal) | React (Vite) + Expo | Flutter |
| --- | --- | --- | --- |
| Code sharing (3) | **5**: one codebase. Web-only parts go in `.web.tsx` files. | **2**: only logic is shared. Every shared screen is written twice. | **5**: one codebase. |
| Accessibility on web (3) | **3**: `role` and `aria-*` props become real ARIA in the browser. But we don't write the HTML ourselves, so we must check the output with axe. Not tried yet. | **5**: real HTML. Every a11y tool and guide applies as is. | **2**: draws on a canvas. A hidden "semantics" layer has to be turned on. Hard to audit. |
| Team skills (3) | **4**: React + TS. React Native primitives are new, but needed for Android anyway. | **4**: same. React Native is still needed for the mobile app. | **1**: nobody knows Dart. |
| Security (3) | **4**: `expo-secure-store` for tokens on Android. `expo-auth-session` does OAuth with PKCE. npm brings many packages. | **4**: same libs on mobile. Same npm risk, on two apps. | **4**: same features (`flutter_secure_storage`, `flutter_appauth`). Smaller dependency tree. |
| Web-only builder (2) | **4**: written in `.web.tsx`, so it can use web libraries. | **5**: plain React, any library. | **3**: fewer ready-made libraries. |
| OpenAPI client (2) | **5**: `openapi-typescript` + `openapi-fetch`. | **5**: same. | **3**: `openapi-generator` for Dart works, but heavier. |
| Docker build + APK (2) | **4**: one project. `expo export` for the web, Gradle for the APK. | **3**: two projects, two builds. | **4**: one SDK does both. |
| Translations (1) | **5**: `i18next`, one set of files. | **4**: shared files, wired twice. | **4**: Flutter's own i18n tools. |

### Result

| | Expo (universal) | React (Vite) + Expo | Flutter |
| --- | --- | --- | --- |
| **Weighted total (max 95)** | **79** | **75** | **60** |

Flutter is out: nobody knows Dart, and web accessibility is hard to prove.

Expo and Vite + Expo are close. If web accessibility were the only thing that mattered, Vite would win. It isn't: writing every shared screen twice costs more than checking the ARIA output.

## Decision

We pick **React Native + Expo, one codebase for web and Android.**

Two criteria decided it:

1. **Code sharing.** One version of each screen, one set of translations, one API client.
2. **Team skills.** It's React + TypeScript. We need React Native for Android no matter what, so a separate web app adds work without removing any.

### The stack in short

| Need | Tool |
| --- | --- |
| Framework and routing | Expo + Expo Router |
| Language | TypeScript (strict) |
| API calls | Client generated from the server's OpenAPI spec (`openapi-typescript` + `openapi-fetch`) |
| Server data (cache, loading, refresh) | TanStack Query |
| Translations | `i18next` + `react-i18next`, language detected with `expo-localization` |
| Tokens on Android | `expo-secure-store` |
| OAuth / OIDC on Android | `expo-auth-session` + `expo-web-browser` (PKCE, deep link back into the app) |
| Tests | Jest + React Native Testing Library |
| Accessibility checks | axe + Lighthouse on the web. Accessibility Scanner + TalkBack on Android. |

### Builder idea: a list, not a canvas

The subject lets us pick the builder's shape. We suggest a **list of steps**, not a drag-and-drop canvas:

- Our workflows are almost a straight line: one trigger, some reactions, at most one condition with two branches. A list fits that.
- A canvas is hard to make WCAG AA: drag and drop must also work with the keyboard and a screen reader. A list of buttons and forms already does.
- The condition shows as a split into two columns ("if yes" / "if no").

The builder lives in `.web.tsx` files, so a canvas library can still be added later if we change our mind.

## Consequences

**Good:**

- Each shared screen is written, translated and tested once.
- The API client is generated, so a spec change breaks the client build, not the user.
- The web and Android apps look and behave the same, which the final review asks for.

**Bad (accepted):**

- **Web accessibility needs extra care.** We don't write the HTML ourselves. We run axe on the web build from the first screens, not at the end.
- **Expo Router can do server-side stuff** (API routes). We don't use it. All logic stays in FastAPI.
- **The APK build in Docker is heavy.** The Android SDK image is big and slow. We cache it in CI.
- **Android blocks plain HTTP by default.** To reach a server like `http://192.168.1.10:8080`, cleartext traffic must be allowed in the app config (`expo-build-properties`). We document it.
- **Lots of npm packages.** Versions are locked and scanned (see `SEC-DEPS`).

## Open points

- **Where the web keeps its session.** A token in `localStorage` can be stolen by any XSS. An `httpOnly` cookie can't, but then web and mobile log in differently. To decide with the auth design.
- **Can mobile create a simple AREA?** The builder is web only, but the subject also says both clients cover "registration to the creation of an AREA". To ask our local manager.
