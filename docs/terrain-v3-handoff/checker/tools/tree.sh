# tree.sh NAME COMMIT: a plain checkout of repo's COMMIT in X/NAME, linked to the data, verdict.py with the worktree's bytes
source $S/seams/build/gate/tools/env.sh; X=$S/seams/next/s1c; W=B:/streets-of-prague/.claude/worktrees/terrain-v3-street-faults-a1af8c
rm -rf $X/$1.tmp; mkdir -p $X/$1; cd $X/repo; git -c core.autocrlf=true archive $2 pipeline docs scripts | tar x -C $X/$1; cp $W/pipeline/terrain3/verdict.py $X/$1/pipeline/terrain3/verdict.py
pwsh -NoProfile -File $S/perf/batch1/repair2/land/tools/link.ps1 -Copy "$X/$1"
