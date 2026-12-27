# patches.sh: the patches from N's chain, then applied in order on fresh archives of d20026251 and of the worktree's HEAD (autocrlf), compared with the chain
source "$(dirname "$0")/env.sh"; W=B:/streets-of-prague/.claude/worktrees/terrain-v3-street-faults-a1af8c; cd $R/N; rm -f $R/patches/*
i=0; names=(01-rails 02-parity 03-parity2 04-M-hidden-floors 05-A-absent 06-B-covered 07-F-lidar 08-ST-steps 09-L-floor-edges 10-X-blame 11-U-heights 12-H-tram 13-gate 14-C-track-record-HELD)
for c in $(git log --reverse --format=%h d20026251..mended); do git diff --binary $c~1 $c > $R/patches/${names[$i]}.patch; i=$((i+1)); done; ls -la $R/patches | awk '{print $5,$9}'
for b in "d20026251 A0 01" "$(git -C $W rev-parse --short HEAD) A1 02"; do set -- $b; D=$R/$2; rm -rf $D; mkdir -p $D
 (cd $D && git init -q . && git config core.autocrlf true && git config user.name x && git config user.email x@x && git -C $W archive $1 | tar x --exclude=public --exclude=screenshots && git add -A >/dev/null 2>&1 && git commit -qm base
 for p in $R/patches/*.patch; do n=$(basename $p); [[ ${n:0:2} < $3 || $n == *HELD* ]] && continue; git apply --index $p || { echo "FAILED $1 $n"; exit; }; done; rm -f .git/index.x; git checkout-index -f -a; git -C $W show $1:pipeline/terrain3/verdict.py > pipeline/terrain3/verdict.py
 cmp $W/pipeline/terrain3/verdict.py pipeline/terrain3/verdict.py && echo "$1: all apply; verdict.py keeps its bytes"
 for f in pipeline/terrain3/expect.py pipeline/terrain3_compare/area.py pipeline/terrain3_compare/gate.py pipeline/terrain3_compare/parity.py pipeline/test_terrain3_checker.py; do [ "$(git show :$f | sha1sum)" = "$(git -C $R/N show series:$f | sha1sum)" ] || echo "differs from the chain: $f"; done); done
