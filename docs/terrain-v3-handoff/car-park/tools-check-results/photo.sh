# photo.sh TREE RUN: the photo mesh's report by region, of the region tiles this run has (3 processes)
source $S/seams/next/p1-check-results/tools/env.sh
export JOBS=7; O=$D/runs/$2; mkdir -p $O/photo
for r in R1 R2; do bash $D/tools/py.sh $1 $S/perf/batch1/repair2/land/tools/photo_v4.py judge $O/regions/floors $r $O/photo/photo-v4-$r.json > $D/logs/$2-photo-$r.log 2>&1; echo "photo $2 $r $?"; done
