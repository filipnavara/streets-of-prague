# solve8.sh TREE RUN [run.py args]
O=$S/seams/next/p1; mkdir -p $O/runs/$2
T=$1; R=$2; shift 2
bash $O/tools/py.sh $T $O/tools/run.py solve $O/runs/$R "$@" > $O/logs/$R-solve.log 2>&1; echo solve $?
bash $O/tools/py.sh $T $O/tools/run.py judge $O/runs/$R "$@" > $O/logs/$R-judge.log 2>&1; echo judge $?
