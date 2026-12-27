# runs in the background with a log: pyx.sh LOG SCRIPT ARGS
L=$1; shift; bash $S/seams/next/s2/tools/py.sh "$@" > $S/seams/next/s2/logs/$L.log 2>&1; echo "exit $?" >> $S/seams/next/s2/logs/$L.log
