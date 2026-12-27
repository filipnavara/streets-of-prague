source $S/seams/next/p1/tools/env.sh
bash $D/tools/full.sh P F; bash $D/tools/photo.sh P F; bash $D/tools/gate.sh P U F
cd $D/code/P/pipeline; PYTHONPATH=. $PY -m unittest discover -p "test_terrain3*.py" > $D/logs/suite.log 2>&1; echo "suite $?"
