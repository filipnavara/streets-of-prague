source $S/seams/build/gate/tools/env.sh
cd $S/seams/next/s1c-check/$1/pipeline && PYTHONPATH=. $PY -m unittest discover -p "test_terrain3*.py" > $S/seams/next/s1c-check/logs/suite-$1.log 2>&1; echo "exit $?" >> $S/seams/next/s1c-check/logs/suite-$1.log
