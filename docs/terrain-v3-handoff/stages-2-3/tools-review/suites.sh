# suites.sh: the whole suite on d20026251 and 7447c3955 with all four patches, pools held to 5 each (10 in all)
cd $S/seams/next/review-2-3
export CAP=5
for t in "$@"; do bash tools/py.sh $t $S/seams/next/review-2-3/tools/capped.py > logs/suite-$t.log 2>&1 & done; wait
echo suites done
