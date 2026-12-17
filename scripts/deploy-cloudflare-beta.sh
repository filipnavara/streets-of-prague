#!/usr/bin/env bash
# Deploy the current commit to the beta on Cloudflare (https://beta.streetsofprague.com),
# the way production is deployed but with the local map: no release needed.
# When the local map (public/data) is the one production serves (deploy/data-version, file
# for file), the beta uses it under that name. Otherwise it goes to R2 as beta-<id>, where
# the id is a fingerprint of its files, the same as on mbxp: a changed map gets a new
# name, so open tabs keep the map they started with. An unchanged map isn't sent again, and an interrupted upload is
# finished by running this again (nothing is deployed before the upload is checked).
# The game's files are static assets of their own Worker, streets-of-prague-beta; the
# forms and statistics go to production's Worker, as they did from mbxp.
# --dry-run builds and checks everything and deploys nothing (the map is still uploaded).
set -euo pipefail
cd "$(dirname "$0")/.."
[[ -z ${1:-} || ${1:-} == --dry-run ]] || { echo 'Usage: scripts/deploy-cloudflare-beta.sh [--dry-run]' >&2; exit 1; }
if [[ -z ${MAP_RETENTION_LOCKED:-} ]]; then
  if [[ ${1:-} == --dry-run ]]; then
    # A beta dry run uploads map files, so serialize it too, without pruning.
    exec node scripts/map-retention.mjs preview scripts/deploy-cloudflare-beta.sh "$@"
  fi
  exec node scripts/map-retention.mjs deploy beta scripts/deploy-cloudflare-beta.sh "$@"
fi
git diff --quiet HEAD || { echo 'Commit your changes first.' >&2; exit 1; }
echo "Deploying $(git describe --tags --always) to the beta on Cloudflare."
# The beta is the test version, with notes on what differs from the regular game.
node scripts/beta-notes.mjs
export VITE_CHANNEL=beta

node scripts/check-data-format.mjs public/data
# Roads and decks no worse than the live map's (deploy/road-baseline-praha.json). To deploy
# past it, give the reason: ROAD_GATE_ACCEPT="why" scripts/deploy-cloudflare-beta.sh
node scripts/road-gate.mjs praha ${ROAD_GATE_ACCEPT:+--warn} --list 30
[[ -z ${ROAD_GATE_ACCEPT:-} ]] || echo "Road gate overridden: $ROAD_GATE_ACCEPT (recorded once the game is built)"
npm run typecheck
REMOTE=${R2_REMOTE:-streets:streets-of-prague-data}
PROD=$(cat deploy/data-version)
# Nothing the live map has may be missing from this one: a build step that ran without one
# of its inputs leaves a whole kind of data out (the paid-parking zones and the trees'
# canopy, December 2026). To go past it, give the reason: MAP_CHECK_ACCEPT="why" scripts/deploy-cloudflare-beta.sh
LIVE_FILES=$(mktemp)
rclone lsf "$REMOTE/$(cat deploy/data-version)/praha_now" --max-depth 1 > "$LIVE_FILES"
node scripts/check-map-against-live.mjs public/data --live "https://data.streetsofprague.com/$(cat deploy/data-version)/" \
  --live-files "$LIVE_FILES" || { [[ -n ${MAP_CHECK_ACCEPT:-} ]] && echo "Map check overridden: $MAP_CHECK_ACCEPT"; } || exit 1
rm -f "$LIVE_FILES"
if rclone check public/data/ "$REMOTE/$PROD" --exclude .DS_Store --checksum --checkers 32 --log-level ERROR 2>/dev/null; then
  # The local map is the one production serves: the beta uses it under its name.
  VERSION=$PROD
  echo "Map data: $VERSION (the same as production's)"
else
  # Paths, sizes and modification times of every file, as scripts/deploy-mbxp.sh has it
  # (GNU stat's options where it is GNU's, as in Git for Windows: the same three fields).
  if stat -c '%n' . >/dev/null 2>&1; then STAT=(-c '%n %s %Y'); else STAT=(-f '%N %z %m'); fi
  ID=$(cd public/data && find . -type f ! -name .DS_Store -exec stat "${STAT[@]}" {} + | LC_ALL=C sort | shasum -a 256 | cut -c1-12)
  VERSION=beta-$ID
  echo "Map data: $VERSION"
  # --immutable: files already there must be the same, so a rerun only sends what's missing.
  rclone copy public/data/ "$REMOTE/$VERSION" --exclude .DS_Store --checksum --immutable --transfers 32 --checkers 32 \
    --header-upload 'Cache-Control: public, max-age=31536000, immutable' \
    --stats 20s --stats-one-line --log-level NOTICE
  rclone check public/data/ "$REMOTE/$VERSION" --exclude .DS_Store --checksum --checkers 32
fi
DATA_URL=https://data.streetsofprague.com/$VERSION/
node scripts/check-data-format.mjs "$DATA_URL"

source deploy/newsletter; source deploy/feedback; source deploy/address
API=https://${GAME_MOVED:+play.}streetsofprague.com/api
if [[ -n ${BREVO_LIST_ID:-} && -n ${BREVO_DOI_TEMPLATE_ID:-} ]]; then export VITE_SUBSCRIBE_URL=$API/subscribe; fi
if [[ -n ${FEEDBACK_TO:-} ]]; then export VITE_FEEDBACK_URL=$API/feedback; fi
if [[ -n ${TURNSTILE_SITE_KEY:-} ]]; then export VITE_TURNSTILE_SITE_KEY=$TURNSTILE_SITE_KEY; fi
OUT=dist-cf-beta
VITE_TELEMETRY_URL=$API/report VITE_DATA_URL=$DATA_URL VITE_DATA_VERSION=$VERSION node --input-type=module -e "import { build } from 'vite'; await build({ publicDir: false, build: { outDir: '$OUT' } })"
(cd public && git ls-files -z | tar -cf - --null -T -) | tar -xf - -C "$OUT"
cat > "$OUT/_headers" <<'HEADERS'
/assets/*
  Cache-Control: public, max-age=31536000, immutable
/version.json
  Cache-Control: no-store
HEADERS
node scripts/write-version-json.mjs "$OUT" "$VERSION"
# The override goes into its tracked record only now: written before the build, it made the
# working tree dirty and every such beta called itself "-dirty". Commit the line afterwards.
if [[ -n ${ROAD_GATE_ACCEPT:-} && ${1:-} != --dry-run ]]; then
  printf '%s\t%s\t%s\n' "$(date -u +%FT%TZ)" "beta $(git describe --tags --always)" "$ROAD_GATE_ACCEPT" >> deploy/road-gate-accepted.tsv
fi

if [[ -d .cloudflare/output ]]; then if command -v trash >/dev/null; then trash .cloudflare/output; else rm -rf .cloudflare/output; fi; fi
# (cf reads Build Output v1: the account comes from CLOUDFLARE_ACCOUNT_ID below, not config.json.)
OUTPUT=.cloudflare/output/v1
mkdir -p "$OUTPUT/workers/default/assets"
cat > "$OUTPUT/config.json" <<'CONFIG'
{"buildContext":{"isPreview":false}}
CONFIG
# The assets answer everything they have; the Worker (worker/beta.js) only marks a
# missing file's 404 as not to be kept by browsers.
mkdir -p "$OUTPUT/workers/default/bundle"
cp worker/beta.js worker/assets.js "$OUTPUT/workers/default/bundle/"
cat > "$OUTPUT/workers/default/worker.config.json" <<'CONFIG'
{"name":"streets-of-prague-beta","compatibilityDate":"2026-10-01","workersDev":true,"domains":["beta.streetsofprague.com"],"manifest":{"type":"partial","mainModule":"beta.js","modules":{}},"env":{"ASSETS":{"type":"assets"}}}
CONFIG
cp -R "$OUT/." "$OUTPUT/workers/default/assets/"
export CLOUDFLARE_ACCOUNT_ID=7756b12931ecfb3900a31049e157d706
cf deploy --prebuilt --dry-run
[[ ${1:-} == --dry-run ]] || cf deploy --prebuilt
