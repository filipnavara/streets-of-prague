cd $S/seams/next/s3-fix
bash tools/full.sh L L --weld --one; bash tools/photo.sh L L
bash tools/full.sh T T --weld --grid T; bash tools/photo.sh T T
bash tools/full.sh T T2 --weld --grid T2; bash tools/photo.sh T T2
bash tools/full.sh L TL --weld --one --grid T; bash tools/photo.sh L TL
bash tools/py.sh L $S/seams/next/s3-fix/tools/run.py solve $S/seams/next/s3-fix/runs/off
echo "chain done $(date)"
