cd $S/seams/next/s3-fix
export CAP=4
for t in W T; do bash tools/py.sh $t $S/seams/next/s3-fix/tools/capped.py > logs/suite-$t.log 2>&1 & done; wait
for t in L NLL; do bash tools/py.sh $t $S/seams/next/s3-fix/tools/capped.py > logs/suite-$t.log 2>&1 & done; wait
echo suites done
