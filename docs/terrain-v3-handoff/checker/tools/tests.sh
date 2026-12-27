# tests.sh: each rule's tests on the code before it (must fail) and with it (must pass). In a copy of the tests' folder: X/tt.
source "$(dirname "$0")/env.sh"; rm -rf $X/tt; mkdir -p $X/tt; prev=head; body=$X/tests/00.py; acc="$X/tests/00.py"
R=$X/repo/pipeline
for n in ${1:-M A B C F ST L X U H}; do
  acc="$acc $X/tests/$n.py"; cat $acc $X/tests/zz.py > $X/tt/test_terrain3_checker.py
  cls=$(grep -o "^class [A-Za-z]*" $X/tests/$n.py | cut -d' ' -f2)
  for v in $prev $n; do
    printf 'import sys\nsys.path[:0]=["%s","%s"]\nimport kit\nE,A=kit.variant("%s")\nimport terrain3,terrain3_compare\nsys.modules["terrain3.expect"]=E;terrain3.expect=E;sys.modules["terrain3_compare.area"]=A;terrain3_compare.area=A\nimport unittest\nunittest.main(module="test_terrain3_checker",argv=["t"]+sys.argv[1:])\n' "$(cygpath -m $X/tools)" "$(cygpath -m $X/tt)" $v > $X/tt/go.py
    if [ $v = $n ]; then sel=""; else sel="$cls"; fi
    (cd $X/tools; P ../tt/go.py $sel) > $X/tt/$n-on-$v.log 2>&1; echo "$n on $v: $(grep -c '^FAIL\|^ERROR' $X/tt/$n-on-$v.log) bad; $(tail -1 $X/tt/$n-on-$v.log)"
  done; prev=$n
done
