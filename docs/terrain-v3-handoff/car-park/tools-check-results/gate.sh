# gate.sh TREE A B: photo_nearer and the gate's rule "floors" of run A against run B
source $S/seams/next/p1-check-results/tools/env.sh
P="bash $D/tools/py.sh $1"; R=$D/runs; G=$N; O=$D/out
$P -m terrain3_compare.photo_nearer $S/seams/next/u1-gate/runs/U/run.json $R/$3/run.json $O/nearer-$2-$3.json --jobs 7 > $D/logs/nearer-$2-$3.log 2>&1; echo "nearer $?"
$P -m terrain3_compare.gate $S/seams/next/u1-gate/runs/U/run.json $R/$3/run.json --rule floors --nearer $O/nearer-$2-$3.json --sets census,regions --json $O/gate-$2-$3.json > $O/gate-$2-$3.txt 2>&1; echo "gate $? (1: not passed)"
