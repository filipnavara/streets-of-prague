# seven.sh TREE RUN: the seven tiles where the rule acts
source $S/seams/next/p1/tools/env.sh
K=${3:-60_62,60_63,55_59,57_55,94_40,54_59,54_57}; mkdir -p $D/runs/$2
bash $D/tools/py.sh $1 $D/tools/run.py solve $D/runs/$2 --only $K > $D/logs/$2-solve.log 2>&1; bash $D/tools/py.sh $1 $D/tools/run.py judge $D/runs/$2 --only $K > $D/logs/$2-judge.log 2>&1; grep faults $D/logs/$2-judge.log
