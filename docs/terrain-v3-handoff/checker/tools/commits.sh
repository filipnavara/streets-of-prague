# commits.sh: the rules' commits from X/variants (chain 2) and X/tests, then the gate's, then rule C
source "$(dirname "$0")/env.sh"; cd $X/repo; W=B:/streets-of-prague/.claude/worktrees/terrain-v3-street-faults-a1af8c; G=$(git log --all --format=%h --grep='^gate$' -1)
git checkout -q -f -B handed 467f5aeac; acc="$X/tests/00.py"; crlf() { tr -d '\r' | sed 's/$/\r/'; }
one() { n=$1; acc="$acc $X/tests/$n.py"; v=2$n; [ $n = M ] && v=M
 crlf < $X/variants/expect_$v.py > pipeline/terrain3/expect.py; cat $acc $X/tests/zz.py | crlf > pipeline/test_terrain3_checker.py; }
for n in M A B F ST L X U H; do one $n; crlf < $X/variants/area_$v.py > pipeline/terrain3_compare/area.py
 [ $n = A ] && git apply --ignore-whitespace $X/out/gateline.diff
 git add pipeline/terrain3/expect.py pipeline/terrain3_compare/{area,gate}.py pipeline/test_terrain3_checker.py; git commit -qm "rule $n"; done
git cherry-pick $G > /dev/null 2>&1 || echo PICK FAILED
one C; $PY $X/tools/e13.py pipeline/test_terrain3_build.py; git add pipeline/terrain3/expect.py pipeline/test_terrain3_checker.py pipeline/test_terrain3_build.py; git commit -qm "rule C"
cp $W/pipeline/terrain3/verdict.py pipeline/terrain3/verdict.py
git log --oneline -15; git status --short; git diff --stat final HEAD
