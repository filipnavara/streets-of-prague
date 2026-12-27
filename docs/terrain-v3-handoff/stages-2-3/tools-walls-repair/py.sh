# py.sh SCRIPT ARGS: the worktree's code (read only; records and caches are found from it), with walls.py taken from s2/tree
source $S/seams/build/gate/tools/env.sh
W=B:/streets-of-prague/.claude/worktrees/terrain-v3-street-faults-a1af8c/pipeline
P=$S/seams/next/s2; R=$P/repair; cd $P
PYTHONPATH="$R/tools;$P/tools;$W;$S/perf/batch1/repair2/runner;$S/perf/batch1/repair2/land/tools;$G/tools" exec $PY -B "$@"
