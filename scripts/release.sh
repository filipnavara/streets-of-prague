#!/usr/bin/env bash
# Cut a release: tag the committed main, publish it as a GitHub release with notes
# written from the comparison with the previous release, then deploy to Cloudflare.
# Usage: scripts/release.sh patch|minor|major|vX.Y.Z --notes-file <file> [--no-deploy]
# patch, minor and major count up from the latest release: after v0.2.3 they give
# v0.2.4, v0.3.0 and v1.0.0.
set -euo pipefail
cd "$(dirname "$0")/.."
USAGE='Usage: scripts/release.sh patch|minor|major|vX.Y.Z --notes-file <file> [--no-deploy]'
TAG=${1:?$USAGE}
shift
NOTES=
NO_DEPLOY=
while [[ $# -gt 0 ]]; do
  case $1 in
    --notes-file) [[ $# -ge 2 ]] || { echo "$USAGE" >&2; exit 1; }; NOTES=$2; shift 2 ;;
    --no-deploy) NO_DEPLOY=1; shift ;;
    *) echo "$USAGE" >&2; exit 1 ;;
  esac
done
[[ -n $NOTES && -s $NOTES ]] && grep -q '[^[:space:]]' -- "$NOTES" || {
  echo 'Write release notes comparing this release with the previous one, then pass --notes-file <file>.' >&2
  exit 1
}
[[ $(git branch --show-current) == main ]] || { echo 'Release from main.' >&2; exit 1; }
git diff --quiet HEAD || { echo 'Commit your changes first.' >&2; exit 1; }
git fetch --tags origin
if [[ $TAG =~ ^(patch|minor|major)$ ]]; then
  LAST=$(git tag -l 'v[0-9]*.[0-9]*.[0-9]*' --sort=-v:refname | head -n 1)
  [[ $LAST =~ ^v([0-9]+)\.([0-9]+)\.([0-9]+)$ ]] || { echo 'There is no release to count up from: give the first one as vX.Y.Z.' >&2; exit 1; }
  case $TAG in
    patch) TAG=v${BASH_REMATCH[1]}.${BASH_REMATCH[2]}.$((BASH_REMATCH[3] + 1)) ;;
    minor) TAG=v${BASH_REMATCH[1]}.$((BASH_REMATCH[2] + 1)).0 ;;
    major) TAG=v$((BASH_REMATCH[1] + 1)).0.0 ;;
  esac
  echo "Releasing $TAG (after $LAST)."
fi
[[ $TAG =~ ^v[0-9]+\.[0-9]+\.[0-9]+$ ]] || { echo 'The tag must look like v1.2.3.' >&2; exit 1; }
[[ -z $(git tag -l "$TAG") ]] || { echo "$TAG already exists." >&2; exit 1; }
[[ -z $(git tag -l 'v[0-9]*' --points-at HEAD) ]] || { echo "This commit is already released as $(git tag -l 'v[0-9]*' --points-at HEAD | head -n 1)." >&2; exit 1; }
[[ $(git rev-parse HEAD) == $(git rev-parse origin/main) ]] || { echo 'Push main first (or pull).' >&2; exit 1; }
PREV=$(git tag -l 'v[0-9]*.[0-9]*.[0-9]*' --sort=-v:refname | head -n 1)
if [[ -n $PREV ]] && ! grep -Fq "$PREV...$TAG" -- "$NOTES"; then
  echo "Release notes must include the comparison $PREV...$TAG with the previous release." >&2
  exit 1
fi
# Everything that could stop the deploy is checked before the tag exists: the code
# typechecks, the Worker behaves, and the map this commit names is on R2 in the format
# the code reads.
DATA=$(tr -d '\n' < deploy/data-version)
npm run typecheck
node scripts/check-worker.mjs
node scripts/check-data-format.mjs "https://data.streetsofprague.com/$DATA/"
node scripts/check-data-versions.mjs

# One line of notes on the maps this version works with. "Needs" when the oldest map
# changed since the last release; a release from before deploy/data-oldest existed counts
# as changed only if the map format changed.
OLDEST=$(tr -d '\n' < deploy/data-oldest)
NEEDS=
if [[ -n $PREV ]]; then
  if PREV_OLDEST=$(git show "$PREV:deploy/data-oldest" 2>/dev/null); then
    [[ $(printf %s "$PREV_OLDEST" | tr -d '\n') == "$OLDEST" ]] || NEEDS=1
  else
    format() { git show "$1:src/data.ts" 2>/dev/null | sed -n 's/^export const DATA_FORMAT = \([0-9]*\);.*/\1/p'; }
    [[ $(format "$PREV") == $(format HEAD) ]] || NEEDS=1
  fi
fi
if [[ -n $NEEDS ]]; then MAPS="Needs map $OLDEST or newer"; else MAPS="Works with maps from $OLDEST"; fi
NOTES_BODY=$(mktemp "${TMPDIR:-/tmp}/sop-release-notes.XXXXXX")
cat -- "$NOTES" > "$NOTES_BODY"
printf '\n\nMap data: %s. %s.\n' "$DATA" "$MAPS" >> "$NOTES_BODY"

git tag -a "$TAG" -m "$TAG"
git push origin "$TAG"
gh release create "$TAG" --title "$TAG" --verify-tag --notes-file "$NOTES_BODY"
# Built from the tag, so the settings panel shows exactly this version.
[[ -n $NO_DEPLOY ]] || scripts/deploy-cloudflare.sh
