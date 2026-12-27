# py.sh TREE ARGS: python in review-2-3/trees/TREE
source $S/seams/next/review-2-3/tools/env.sh
C=$D/trees/$1; shift; cd $C/pipeline || exit 1
PYTHONPATH="$C/pipeline;$S/perf/batch1/repair2/runner;$S/perf/batch1/repair2/land/tools;$D/tools" exec $PY -B "$@"
