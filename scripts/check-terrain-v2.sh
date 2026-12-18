#!/bin/bash
# Keep the original map, regression overlay and unseen windows independent.
# Run from a clone of the built Prague map with the worktree server started.
set -eu
cd "$(dirname "$0")/.."
work=${1:-$(mktemp -d)}
mkdir -p "$work"
work="$(cd "$work" && pwd)"
echo "Terrain V2 outputs in $work"
build_window() {
  uv run --project pipeline python pipeline/terrain_v2.py "$work/$1" \
    --cache "$work/rasters" --regions "scenarios/terrain-v2-$1.json"
}

run_scenes() {
  local data="$1"
  shift
  node scripts/scene.mjs run "$@" --fresh --map "$work/$data" --out "$work/$data-views" \
    >"$work/$data.log" 2>&1 || { cat "$work/$data.log"; return 1; }
  cat "$work/$data.log"
}

status=0
build_window regions
run_scenes regions terrain-v2-lanes terrain-v2-portals terrain-v2-crossings terrain-v2 \
  terrain-v2-station terrain-v2-walk terrain-v2-edges || status=1
build_window holdouts
run_scenes holdouts terrain-v2-holdouts || status=1
exit "$status"
