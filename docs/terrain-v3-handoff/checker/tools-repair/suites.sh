# suites.sh TREE..: the whole suite on each tree, one after the other (records copied in)
source "$(dirname "$0")/env.sh"
for t in "$@"; do mkdir -p $R/$t/pipeline/.cache/terrain3; [ $t = N ] || cp $R/N/pipeline/.cache/terrain3/*.* $R/$t/pipeline/.cache/terrain3/
(cd $R/$t/pipeline && PYTHONPATH=. $PY -m unittest discover -p "test_terrain3*.py" > $R/logs/suite-$t.log 2>&1; echo "exit $?" >> $R/logs/suite-$t.log); done
