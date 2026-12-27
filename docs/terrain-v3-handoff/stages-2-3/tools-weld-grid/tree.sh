# tree.sh NAME COMMIT: a plain copy of a commit of s3-fix/git (made afresh; linked data kept)
source $S/seams/next/s3-fix/tools/env.sh
new=0; [ -d $D/code/$1 ] || new=1; mkdir -p $D/code/$1
git -C $D/git archive $2 pipeline docs scripts | tar xf - -C $D/code/$1
if [ $new = 1 ]; then powershell -NoProfile -ExecutionPolicy Bypass -File $S/perf/batch1/repair2/land/tools/link.ps1 -Copy $D/code/$1; bash $D/tools/py.sh $1 -m terrain3.osm_index build | tail -1; fi
