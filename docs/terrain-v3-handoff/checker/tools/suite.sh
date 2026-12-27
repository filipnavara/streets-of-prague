# suite.sh NAME: the whole Terrain V3 suite on X/NAME
source $S/seams/build/gate/tools/env.sh; X=$S/seams/next/s1c
cd $X/$1/pipeline && PYTHONPATH=. $PY -m unittest discover -p "test_terrain3*.py" > $X/logs/suite-$1.log 2>&1; echo "exit $?" >> $X/logs/suite-$1.log; tail -5 $X/logs/suite-$1.log
