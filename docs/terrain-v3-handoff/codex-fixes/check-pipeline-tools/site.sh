source $S/codex/check-pipe/env.sh
t=$1; shift; cd $C/$t/pipeline
for s in "$@"; do PYTHONPATH=. $PY -m terrain3.build --site $s > $C/build-$t-$s.log 2>&1; echo "build $t $s $?"; PYTHONPATH=. $PY -m terrain3.verify --site $s > $C/verify-$t-$s.log 2>&1; echo "verify $t $s $?"; done
