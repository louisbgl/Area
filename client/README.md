# AREA client

React Native + Expo Router, with strict TypeScript. This first step contains a
temporary home page and a not-found page, translated into French and English.
API calls come next.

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
npm run typecheck
npm run build
```

The build writes static files to `dist/`. Configure hosting to serve
`+not-found.html` for unknown paths with HTTP status 404.

## Routes

- `app/_layout.tsx`: shared navigation and page titles.
- `app/index.tsx`: temporary home page at `/`.
- `app/+not-found.tsx`: unknown routes, with a link back home.

Add a file inside `app/` to add a route. For example, `app/login.tsx`
will become `/login`.

## Translations

`i18n/index.ts` initializes i18next with `fr.json` and `en.json`. Add the same
keys to both files, then use `t('section.key')` from `useTranslation()` in screens.

The globe button in the header switches the page text and navigation titles.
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
