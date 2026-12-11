#!/usr/bin/env bash
# Upload and verify an immutable public/data version with an R2 S3 remote.
# A version is uploaded once and never added to: a name that already exists is refused,
# unless --resume says this is the same upload being finished after it was interrupted.
set -euo pipefail
cd "$(dirname "$0")/.."
VERSION=${1:-}
if [[ ! $VERSION =~ ^[a-zA-Z0-9][a-zA-Z0-9._-]*$ || ${2:---resume} != --resume ]]; then
  echo 'Usage: scripts/upload-data.sh <version> [--resume]' >&2
  exit 1
fi
if [[ -z ${MAP_RETENTION_LOCKED:-} ]]; then
  exec node scripts/map-retention.mjs upload scripts/upload-data.sh "$@"
fi
REMOTE=${R2_REMOTE:-streets:streets-of-prague-data}
TARGET=$REMOTE/$VERSION
node scripts/check-data-format.mjs public/data
# Roads and decks no worse than the live map's, before anything is locked into the bucket.
# To upload past it, give the reason: ROAD_GATE_ACCEPT="why" scripts/upload-data.sh <version>
node scripts/road-gate.mjs praha ${ROAD_GATE_ACCEPT:+--warn} --list 30
rclone lsd "$REMOTE" >/dev/null
# Nothing the live map has may be missing from this one: a build step that ran without one
# of its inputs leaves a whole kind of data out (the paid-parking zones and the trees'
# canopy, December 2026). To go past it, give the reason: MAP_CHECK_ACCEPT="why" scripts/upload-data.sh <version>
LIVE_FILES=$(mktemp)
rclone lsf "$REMOTE/$(cat deploy/data-version)/praha_now" --max-depth 1 > "$LIVE_FILES"
node scripts/check-map-against-live.mjs public/data --live "https://data.streetsofprague.com/$(cat deploy/data-version)/" \
  --live-files "$LIVE_FILES" || { [[ -n ${MAP_CHECK_ACCEPT:-} ]] && echo "Map check overridden: $MAP_CHECK_ACCEPT"; } || exit 1
rm -f "$LIVE_FILES"
if [[ ${2:-} != --resume && -n $(rclone lsf "$TARGET" --max-depth 1 2>/dev/null | head -n 1) ]]; then
  echo "Version $VERSION is already on R2. Pick a new name, or pass --resume to finish an interrupted upload of the same files." >&2
  exit 1
fi
# Only the areas the game ships (scripts/download-map.mjs), their parking and the countryside:
# other folders in public/data (lattice builds, previews) are working copies. The bucket
# locks what it is sent, so a stray folder can't be taken out of a version afterwards.
RELEASE=(--filter '+ /{praha,centrum,ujezd}_now/**' --filter '+ /{praha,centrum,ujezd}_parking.json'
  --filter '+ /countryside/**' --filter '- *')
# --immutable permits safe resume: existing files must have identical checksums.
rclone copy public/data/ "$TARGET" "${RELEASE[@]}" --checksum --immutable --transfers 32 --checkers 32 \
  --header-upload 'Cache-Control: public, max-age=31536000, immutable' \
  --stats 20s --stats-one-line --log-level INFO
rclone check public/data/ "$TARGET" "${RELEASE[@]}" --checksum --checkers 32
printf '%s\n' "$VERSION" > deploy/data-version
if [[ -n ${ROAD_GATE_ACCEPT:-} ]]; then
  # Uploaded past the gate: logged, and the baseline stays the last map that passed, so the
  # next map is still held to the roads this one was let off (none of it is kept for good).
  printf '%s\t%s\t%s\n' "$(date -u +%FT%TZ)" "$VERSION" "$ROAD_GATE_ACCEPT" >> deploy/road-gate-accepted.tsv
  echo "Road gate overridden for $VERSION: $ROAD_GATE_ACCEPT. The road baseline is kept as it was."
else
  # This map passed and is the live one now: the next map is held to its roads.
  node scripts/road-gate.mjs praha --baseline off --write-baseline deploy/road-baseline-praha.json --version "$VERSION" > /dev/null
fi
# The order maps were uploaded in (oldest first), which deploy/data-oldest is read against.
# --resume finishes a version that may already be recorded.
grep -qxF "$VERSION" deploy/data-history || printf '%s\n' "$VERSION" >> deploy/data-history
printf 'Verified R2 data version: %s\n' "$VERSION"
