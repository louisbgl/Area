# Web performance (Lighthouse)

We check the web client with Google Lighthouse. We don't aim for perfect scores, but we measure, fix the biggest causes, and keep an eye on it.

## How we measure

- Lighthouse 13, from the command line, in headless Chrome
- The page `/` (signed out, so it shows the login page)
- 3 runs each for mobile and desktop, we keep the median
- Mobile is the hard one: Lighthouse simulates a slow 4G phone

```sh
npx lighthouse http://localhost:8081/ --chrome-flags="--headless=new" --view                 # mobile
npx lighthouse http://localhost:8081/ --chrome-flags="--headless=new" --view --preset=desktop
```

Use the command line or a private window: browser extensions add their own scripts to the report.

## Results

| | Performance | Accessibility | Best practices | SEO |
| --- | --- | --- | --- | --- |
| Mobile, before | 59 | 96 | 96 | 80 |
| Mobile, after | **81** | **100** | 96 | **100** |
| Desktop, before | 90 | 96 | 96 | 80 |
| Desktop, after | **99** | **100** | 96 | **100** |

| Mobile | Before | After |
| --- | --- | --- |
| Downloaded | 1,854 KiB | 566 KiB |
| Largest content shown | 11.5 s | 4.6 s |
| Speed index | 6.5 s | 2.4 s |

Measured on 2026-12-15. Best practices is 96 only because the test ran on a port the server's CORS list doesn't allow. On the real stack (port 8081) it's 100.

## What we changed

| Problem | Fix |
| --- | --- |
| nginx sent everything uncompressed: the 1.1 MB bundle went over the wire as is | gzip in `client/nginx.conf`: the bundle is now 302 KB |
| No cache headers, so the browser downloaded everything on every visit | `/_expo/static/`, `/assets/` and fonts are cached for a year. Their names contain a hash, so a new build gets new names. |
| nginx doesn't know `.ttf`, so fonts had no type and no compression | A location that types and caches them |
| No page title or description | `<title>` and `<meta name="description">` in `client/app/+html.tsx` |
| No favicon, so the browser got a 404 | `client/public/favicon.svg` |

## What's left

These would raise the mobile score further. They're planned for the final product:

- **First paint waits for everything:** the app shows nothing until the fonts and the session check are done. Showing the layout right away, with skeletons, fixes both the score and the feeling of waiting.
- **One big bundle:** every page ships in the same file (725 KiB unused on the first page). Loading each page's code when it's opened would cut it.
- **Fonts:** four weights of a 98 KB `.ttf`. Fewer weights, or `.woff2`, would help.
