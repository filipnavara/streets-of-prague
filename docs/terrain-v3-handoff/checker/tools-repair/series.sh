# series.sh: the builder's chain with this repair's edits put into the commits they belong to; branch `mended` of N
source "$(dirname "$0")/env.sh"; cd $R/N; W=B:/streets-of-prague/.claude/worktrees/terrain-v3-street-faults-a1af8c
git update-index --assume-unchanged pipeline/terrain3/verdict.py
git checkout -q -B mended 467f5aeac || exit 1
git config user.name x; git config user.email x@x
for c in "M 43bc70b6d" "A d8c9227ff" "B 079a53013" "F 7270ccebd" "ST 539504dad" "L 45cfc3b47" "X ceafdbacb" "U ab7d401c4" "H bafd81231" "gate f9974bacf" "C a8fefe8a1"; do set -- $c
 git cherry-pick $2 > /dev/null 2>&1 || [ "$(git diff --name-only --diff-filter=U)" = pipeline/terrain3/expect.py ] || { echo "PICK FAILED $1"; git status --short | head; exit 1; }
 case $1 in M|A) ;; *) git show $2:pipeline/terrain3/expect.py | tr -d '\r' | sed 's/$/\r/' > pipeline/terrain3/expect.py; (cd $R/tools && $PY mend.py + $R/N) || exit 1
  if [ -f "$(git rev-parse --git-dir)/CHERRY_PICK_HEAD" ]; then git add pipeline/terrain3/expect.py; git -c core.editor=true cherry-pick --continue > /dev/null; else git commit -qa --amend --no-edit; fi;; esac
 case $1 in M|A|B|X|gate) (cd $R/tools && $PY mend.py $1 $R/N) || exit 1; git commit -qam "$(git log -1 --format=%s)" --amend;; esac
 [ $1 = gate ] && git branch -f series; done
git update-index --no-assume-unchanged pipeline/terrain3/verdict.py; git log --oneline -14; git status --short; cmp $W/pipeline/terrain3/verdict.py pipeline/terrain3/verdict.py && echo verdict same
