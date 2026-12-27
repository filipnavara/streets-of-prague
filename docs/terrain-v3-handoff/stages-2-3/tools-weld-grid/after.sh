cd $S/seams/next/s3-fix
until grep -q "chain done" logs/chain.out; do sleep 5; done
for p in "T T2" "G W" "G L" "W L" "W T" "G T" "T TL" "G TL"; do echo "== $p"; bash tools/gate.sh H $p; [ "$p" = "T T2" ] && bash tools/py.sh H $S/seams/next/s3-fix/tools/floor.py freeze; done
for n in 0 1 2 3 4 5 6 7 8 9; do rm -rf code/M$n/pipeline/terrain3; bash tools/tree.sh M$n fix > /dev/null; done
for n in 0 1 2 3 4 5 6 7 8 9; do bash tools/py.sh M$n $S/seams/next/s3-fix/tools/mutate.py $n/10 > logs/mut-$n.log 2>&1 & done; wait
echo "after done"
