# AREA client

React Native + Expo Router, with strict TypeScript. This first step contains a
temporary home page and a not-found page, translated into French and English.
It also includes a typed API client generated from the FastAPI OpenAPI contract.

## Run locally

Use Node.js 22.13 or later in the 22.x series (`nvm use` with nvm installed).

```sh
cd client
nvm use
npm ci
npm run web
```

Expo prints the local URL. Open it in your browser.

## Checks and production build

```sh
npm run lint
npm run typecheck
npm test
npm run build
npx expo export --platform android --output-dir dist/android
```

ESLint uses the Expo configuration. Generated API types, build output and native
project directories are excluded. Warnings fail `npm run lint`.

The client GitHub Actions workflow runs four jobs on pull requests and pushes to
`dev`: lint, type checking, server-address and workflow tests, and web/Android exports. Each job
uses the Node version from `.nvmrc`, caches npm downloads and runs `npm ci`.
The Android export checks the JavaScript bundle and assets; it does not build an
installable APK (issue #25).

The build writes static files to `dist/`. Configure hosting to serve
`+not-found.html` for unknown paths with HTTP status 404.

## Routes

Each file in `app/` only exports a screen from `screens/`. `app/login.tsx` is `/login`.

Ids go in the query (`?id=`), not in the path (`/runs/[id]`): the static export writes a
path route as a file named `[id].html`, which nginx never matches, so the page would be a 404.

| Route | Who sees it |
| --- | --- |
| `/`, `/workflows`, `/workflows/runs?id=`, `/run?id=`, `/workflows/builder` (web only) | Logged in |
| `/login`, `/signup`, `/signup-sent` | Logged out |
| `/confirm?token=`, `/server`, unknown routes | Everyone |

`layouts/AppStack.tsx` lists every route and guards them with `Stack.Protected`.
A guarded route sends the others to the first route they may see.
Add a new route there too, inside the right guard. Otherwise anyone can open it.

## Session

| Rule | Otherwise |
| --- | --- |
| The access token only lives in memory, in `auth/currentSession.ts`. | It would be on disk, where anything that reads the disk takes it. |
| Web: the refresh token is an `httpOnly` cookie set by the server. The client never sees it. | An XSS reads `localStorage` and steals a token that lasts 30 days. |
| Android: the refresh token is in SecureStore (`auth/refreshStore.ts`), never AsyncStorage. | AsyncStorage is plain text. |
| Call the API through `getApi()` only. Its `fetch` adds the token and refreshes it once when it expired. | A raw `fetch` sends no token, and gets `401`. |
| Changing the server forgets the session. | The old server's tokens would go to the new one. |

`useSession()` gives the state (`loading`, `signedOut`, `signedIn` with the user), `login` and `logout`.
The logic is in `auth/session.ts`, without React, so `npm test` covers it.

## Components

| Folder | What's in it |
| --- | --- |
| `components/ui/` | Our shadcn: `Button`, `Input`, `Label`, `Card`, `TextLink`, `Icon`, `IconButton`, `Badge`, `Switch`. Same names and variants as shadcn, written with `StyleSheet` so they work on Android. Generic: no app logic. |
| `components/form/` | Fields built from `ui/`: `FormField`, `EmailField`, `PasswordField` (with its show/hide toggle), `SubmitButton`... |
| `components/layout/` | Page bricks: `Page`, `PageHeader`, `LoadState` (spinner or error with retry), `RefreshButton`, `Inline`, `MutedText`. |
| `components/auth/`, ... | One folder per feature. Each component is one small brick. |

A form's state lives in a hook (`auth/useLoginForm.ts`). The component only draws it.
A page's data too: `api/useLoad.ts` loads it, and gives `reload` for the retry and refresh buttons.

## Component styles

Keep each component's styles in a neighboring `Component.styles.ts` file.
Use React Native `StyleSheet` so the same styles work on web and Android.
Styles that depend on the theme use a `createStyles` function, called with the
current theme or its colors. Components select styles for interaction states
(pressed, hovered, loading) without defining style values in JSX.

Every size comes from `tokens.ts`: spacing, radius, border, control height,
font sizes, icon size and stroke, opacity, form width. Never write a raw number
in a style; if a size is missing, add it to `tokens.ts` first. Otherwise two
screens drift apart by 2 pixels, then by 10. Colors come from the theme
(`theme.ts`), never a hex value in a component. Icons go through `ui/Icon`
or `ui/IconButton`, which apply the size and stroke.

Screen implementations live in `screens/`, and the root layout in `layouts/`,
alongside their styles. Keep only route files in `app/`: Expo Router would treat
style files there as routes. Components without their own styles do not need a
`.styles.ts` file.

## Translations

`i18n/index.ts` initializes i18next with `fr.json` and `en.json`. Add the same
keys to both files, then use `t('section.key')` from `useTranslation()` in screens.

The translation icon in the header switches the page text and navigation titles.
Its accessible label describes the target language.
French is the default language. The selection lasts while the app is open;
reloading resets it to French.

## Themes

The sun/moon button switches the whole app between light and dark mode.
The first launch follows the system theme. An explicit choice is saved locally
with AsyncStorage and restored on the next launch, on web and Android.

`theme.ts` defines the two palettes and loads the preference. The root layout
passes the selected theme to Expo Router. Use `useTheme()` from `expo-router`
in new components, with `colors.background`, `colors.card`, `colors.text`,
`colors.primary` and `colors.border`, instead of hard-coded colors.

Header icons use `lucide-react-native`: Languages, Sun and Moon.

Manrope is bundled locally with `@expo-google-fonts/manrope` and loaded by
`expo-font` in the root layout. Use the `fonts` names from `typography.ts` for
text styles; each name already includes its weight, so no `fontWeight` is needed.
Navigation uses the same font through the theme.

## Docker

From the repository root, run `docker compose up --build` to start the whole
stack. The web client is available at http://localhost:8081 and calls the API
at http://localhost:8080 from the browser.

The client image builds the static Expo export with Node, then serves `dist/`
with Nginx. Node is only needed during the build. Local `.env` files are excluded
from the image build, so the client uses its default local API address.

After changing the frontend, run `docker compose up -d --build web` to rebuild
and restart it. For development with live reload, keep using `npm run web`.
Stop that development server before starting the Docker web service: both use
port 8081.

## API client

Start the FastAPI server first (`docker compose up server` from the repository
root exposes it on port 8080). The default API address is `http://localhost:8080`.
Users can change the runtime address from **Server** on the home page. It is
checked and saved on the device, then used by subsequent API calls, including
after restarting the app.

For the initial address and API generation, copy `.env.example` to `.env.local`
and set `EXPO_PUBLIC_API_URL`. Restart Expo after changing this environment
variable. A device's saved address takes precedence for runtime calls; the
generator always uses the environment variable. On a physical Android device,
use your computer's LAN address instead of `localhost`. See
[Android setup and acceptance checks](../docs/MOBILE.md).

```sh
npm run api:generate
```

This reads the server's `/openapi.json` and writes `api/schema.d.ts` using
`openapi-typescript`. Do not edit that file manually. Regenerate and commit it
whenever the API contract changes. The generated file is committed so client
typechecks and builds do not need a running server.

`api/client.ts` configures `openapi-fetch` with those generated types:

```ts
import { getApi } from '../api/client';

const api = await getApi();
const { data, error } = await api.GET('/workflows');
```

Call `getApi()` inside each action: it reads the saved address before creating
the client, so an address change applies without restarting the app.

Routes, parameters, request bodies and response types come from the server.
The current backend still returns `501` for unimplemented endpoints. The server
allows web origins `http://localhost:8081` and `http://127.0.0.1:8081` by default.
For another web port or a deployed client, set the server's `CORS_ORIGINS` to a
comma-separated list of exact origins (scheme, hostname and port). Rebuild the
server after updating its code: `docker compose up -d --build server`.

TypeScript stays on 5.9 because openapi-typescript 7 requires TypeScript 5.
It is excluded from Expo's version upgrades to preserve that compatibility.

## Web workflow builder

Open `/workflows/builder` from the home page to create a workflow. To edit an
existing workflow, open `/workflows/builder?id=<workflow-id>`. The web editor uses
HTML controls and its neighboring CSS file; Android shows a web-only notice.

1. Use the shared authenticated API session once the authentication ticket is integrated.
2. Name the workflow and choose its trigger service and event.
3. Add reactions, fill their parameters, and use **Variables** to map outputs
   from earlier nodes. Reactions can be moved or removed.
4. Optionally add a condition and reactions in its **If true** / **Otherwise**
   branches. Each branch only offers data from its own preceding nodes.
   With a condition, each reaction card has a menu (**Always**, **If true**, **Otherwise**)
   to move it, id and params kept. Removing the condition moves its reactions to
   **Always** instead of deleting them.
5. Save. The URL gains the saved workflow id; subsequent saves update it.
   Workflows start disabled; use the activation checkbox when ready.

Services, node types, scalar parameter forms, defaults, enums and output keys
come from `about.json`. Services requiring authentication are available once
connected. **Refresh services** reloads the catalogue and connections while
preserving the draft. The services connection screen is a separate feature.

Authentication is handled by the shared API client, outside this builder: it
sends the session's access token. The page is only reachable when logged in. Navigation and browser reload
warn about unsaved changes.

`workflows/model.ts` handles editable documents, unique node ids and available
references. `workflows/parameters.ts` reads the node parameter schemas.
`workflows/api.ts` loads catalogue, connections and optional saved workflow and
saves via POST or PUT. The form translates the API's field error codes and
highlights the exact location, including fields inside either condition branch.
Validation of parameters and references remains server-side.

`npm test` checks loading, saving, field error locations, schema
parsing and reference visibility without external services. For a manual check
with the local stack:

- Create an ntfy **Message received** trigger, add two **Send notification**
  reactions and insert trigger data into their messages without writing JSON.
- Add a condition on the trigger message, with one reaction in each branch.
  Check that the other branch and later nodes never appear in the data picker.
- Use an invalid topic (for example `bad topic`) and save: the API's `422` must
  highlight that topic field and focus it. Correct it and save successfully.
- Reload the saved URL and check the values, references and
  branches. Change a field and save: the workflow id must stay the same.
- Check a narrow browser window, dark mode and both languages.

## Workflows and runs

`/workflows` lists the user's workflows: what starts each one, an on/off switch, the last
run, and links to its runs and to the builder (web only). `/workflows/runs?id=` lists
a workflow's runs, newest first, with **Load more**. `/run?id=` shows one run: its status,
duration and branch, then each step (the trigger first) with its output or error.

| Rule | Otherwise |
| --- | --- |
| The switch flips at once, and back with the error under it if the server refuses. | A slow server makes the switch feel broken, or a refusal goes unseen. |
| No auto refresh: each page has a **Refresh** button. | Polling every page for a demo: more code, more load. |
| A step is named from the workflow as it is now. A node deleted since shows its raw id. | The API only gives a step's `node_id`. |

The pages use the `ui/` bricks, not the builder's web-only CSS, so they work on Android too.

## API errors

Place `ApiErrorNotice` next to the action that failed and pass the server's
`code`. It reads `apiErrors.messages` in both translation files, falls back to
a generic message for unknown codes, and never displays the raw server message.
Pass `onRetry` only when repeating the action is useful and safe, and `retrying`
while that request runs. Network failures use the client code `network_error`.

```tsx
<ApiErrorNotice code={getErrorCode(error)} />
<ApiErrorNotice code="network_error" onRetry={reload} retrying={loading} />
```

Service logos in `public/services/` come from [Simple Icons](https://github.com/simple-icons/simple-icons), distributed under CC0. New catalogue services without a bundled logo display their initial.

## Web service connections

Open **Services** from home (`/services`). Cards combine the public catalogue with
`/connections`: OAuth2 services offer **Connect**, connected accounts show their label,
and services with no authentication are ready to use immediately.

Connecting opens the provider in the same tab. On return, the client validates the
pending service/state/server from session storage and calls
`/connections/{service}/complete` using the restored AREA session. It then replaces
the callback URL with `/services`, keeping the result message across navigation.
Provider cancellation, expired requests and API failures show translated messages.
The server must allow the exact web origin followed by `/services` in `REDIRECT_URIS`
and have the provider credentials configured. **Disconnect** asks for confirmation,
revokes the connection through the API and refreshes the list. Workflows using that
service are disabled by the server; reconnecting does not re-enable them automatically.


## Web navigation

Signed-in web pages share a sidebar: Home, My workflows, Create a workflow, Services
and Server. Run history and run details stay within their workflow's navigation.
The active page is highlighted; on small screens a menu button opens the sidebar.
Theme and language controls sit in the top bar, with logout at the far right.
The shell reuses the shared `TextLink`, `IconButton` and `LogoutButton`/`Button`
components. These are our React Native primitives inspired by shadcn, not an
installation of the official web-only shadcn/ui components.
Home remains separate from the workflow list. Authentication screens keep their
centered layout, and Android keeps its existing navigation.
