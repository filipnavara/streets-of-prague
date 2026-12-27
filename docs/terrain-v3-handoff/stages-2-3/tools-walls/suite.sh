# suite.sh LOG ARGS: unittest in s2/tree (a plain copy), as the gate's suite.sh runs it
source $S/seams/build/gate/tools/env.sh
P=$S/seams/next/s2/tree/pipeline; mkdir -p $P/.cache/terrain3; cp -n $S/seams/build/L2/pipeline/.cache/terrain3/* $P/.cache/terrain3/ 2>/dev/null
L=$1; shift; cd $P && PYTHONPATH=. $PY -B -m unittest "$@" > $S/seams/next/s2/logs/$L.log 2>&1; echo "exit $?" >> $S/seams/next/s2/logs/$L.log
