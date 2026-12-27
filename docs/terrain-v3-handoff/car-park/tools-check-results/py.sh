# py.sh TREE ARGS: python in u1-gate/code/TREE
source $S/seams/next/p1-check-results/tools/env.sh
C=$D/code/$1; shift; cd $C/pipeline || exit 1
PYTHONPATH="$C/pipeline;$S/perf/batch1/repair2/runner;$S/perf/batch1/repair2/land/tools;$D/tools" exec $PY "$@"
