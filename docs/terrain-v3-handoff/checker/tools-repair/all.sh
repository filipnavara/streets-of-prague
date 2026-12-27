source "$(dirname "$0")/env.sh"; cd $R; rm -f logs/all.done
for w in nine regions census; do P run.py $w 10 S2 > logs/S2-$w.log 2>&1; done; echo tiles >> logs/stage
P plants.py 10 head,S2 > logs/plants-S2.log 2>&1; echo plants >> logs/stage
P cplants.py 3 0 plants2 regions,59_60 regions,61_65 census,76_39 > logs/cplants2-S2.log 2>&1 & P cplants.py 7 > logs/cplants-S2.log 2>&1; wait; echo finished > logs/all.done
