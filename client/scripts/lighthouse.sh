#!/bin/sh
# Lighthouse on the web client as Docker serves it: a fresh build behind our nginx.conf, on port 8090.
# Mobile, 3 runs per page (lighthouserc.json). Reports end up in .lighthouseci/reports/.
set -eu
cd "$(dirname "$0")/.."

# Same API address everywhere, so a local .env.local doesn't change the score
EXPO_PUBLIC_API_URL=http://localhost:8080 npm run build

container=area-lighthouse
docker rm -f "$container" >/dev/null 2>&1 || true
docker run -d --rm --name "$container" -p 8090:80 \
  -v "$PWD/dist:/usr/share/nginx/html:ro" \
  -v "$PWD/nginx.conf:/etc/nginx/conf.d/default.conf:ro" \
  nginx:stable-alpine >/dev/null
trap 'docker rm -f "$container" >/dev/null 2>&1' EXIT

rm -rf .lighthouseci
npx --yes @lhci/cli@0.17.0 autorun
