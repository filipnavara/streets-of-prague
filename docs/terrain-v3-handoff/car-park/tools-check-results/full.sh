# full.sh TREE RUN [switches]: solve, judge, measure, draw the tuning tiles (3 processes at most, one step after another)
source $S/seams/next/p1-check-results/tools/env.sh
T=$1; R=$2; shift 2; O=$D/runs/$R; mkdir -p $O; P="bash $D/tools/py.sh $T"
$P $D/tools/run.py solve $O "$@" > $D/logs/$R-solve.log 2>&1; echo "solve $?"
$P $D/tools/run.py judge $O "$@" > $D/logs/$R-judge.log 2>&1; echo "judge $?"
for s in census regions; do
 $P -m terrain3_compare.measures $O/$s/mesh $O/$s/measures --jobs 7 > $D/logs/$R-measure-$s.log 2>&1; echo "measure $s $?"
 $P -m terrain3_compare.photo_nearer draw $O/$s/mesh $O/$s/floors --jobs 7 > $D/logs/$R-draw-$s.log 2>&1; echo "draw $s $?"
done
cat > $O/run.json <<J
{"name": "$R", "sets": {"census": {"reports": "census/reports", "measures": "census/measures", "floors": "census/floors"}, "regions": {"reports": "regions/reports", "measures": "regions/measures", "floors": "regions/floors"}}, "photo": "photo", "floors": "regions/floors"}
J
echo "done $(date)"
