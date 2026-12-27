D=$S/seams/next/p1-check-results
bash $D/tools/full.sh P F; bash $D/tools/photo.sh P F; bash $D/tools/gate.sh P U F
bash $D/tools/py.sh H $D/tools/run.py solve $D/runs/H --only 54_59,54_57,94_40,60_63,52_57
echo ALL
