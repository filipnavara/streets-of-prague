cd /b/streets-of-prague/.claude/worktrees/terrain-v3-street-faults-a1af8c
export MSYS_NO_PATHCONV=1
node scripts/scene.mjs eval --stdin --port ${P:-5612} --map ${MAP:-$S/codex/check-game/map} --out $S/codex/check-game/shots --idle 15 --extra "${X:-}"
