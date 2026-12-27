# mut.sh: mutants of the patched tree, the patches' own 11 tests on each
D=$S/seams/next/p1-check-rule; cd $D
mkdir -p code/M; rm -rf code/M/M*
run(){ n=$1; f=$2; a=$3; b=$4; mkdir -p code/M/$n/pipeline; cp -r code/P/pipeline/terrain3 code/P/pipeline/test_terrain3_{raised,roofdeck,build}.py code/M/$n/pipeline/
python_=$(A="$a" B="$b" F=code/M/$n/pipeline/terrain3/$f bash -c 'source tools/env.sh; $PY -c "
import os;f=os.environ[\"F\"];s=open(f,encoding=\"utf-8\").read();a=os.environ[\"A\"];print(s.count(a));assert s.count(a)==1;open(f,\"w\",encoding=\"utf-8\",newline=\"\").write(s.replace(a,os.environ[\"B\"]))"' 2>&1|tail -1)
( source tools/env.sh; cd code/M/$n/pipeline; PYTHONPATH="$D/code/M/$n/pipeline;$D/code/P/pipeline" $PY -m unittest test_terrain3_raised test_terrain3_roofdeck > $D/logs/$n.log 2>&1; echo "$n [$python_] $(tail -1 $D/logs/$n.log) $(grep -E '^(FAIL|ERROR)' $D/logs/$n.log | cut -c1-90 | tr '\n' ';') :: $f: $a => $b" ) & 
while [ $(jobs -r | wc -l) -ge 6 ]; do sleep .5; done; }
run M0 fill.py '(as LiDAR is read in the open)' '(same)'
run M1 fill.py 'pins_ += [(g, f, False) for g, f in data.get("raised", ())]' 'pins_ += []'
run M2 fill.py 'dark.difference(faces.brinks.buffer(0.3))' 'dark'
run M3 faces.py 'every, tops = np.column_stack([x.ravel(), y.ravel()]), data.get("raised", ())' 'every, tops = np.column_stack([x.ravel(), y.ravel()]), ()'
run M4 afoot.py 'step += float(np.hypot(*(x - p).T).max()) if len(x) else 0.0' 'step += 0.0'
run M5 corridors.py '(own if level == a["level"] else others)' '(own if True else others)'
run M6 corridors.py 'others = others[~shapely.dwithin(shapely.multipoints(own[:, :2]), shapely.points(others[:, :2]), 0.5)]' 'others = others[:0]'
run M7 corridors.py '+ [floored(data)])
    tree' ')
    tree'
run M8 corridors.py '[g.intersection(houses).buffer(FOOTPRINT) for g, t in ways if not sunk(t) and layer(t) < 1 and g.intersects(houses)] + [floored' '[floored'
run M9 corridors.py 'a["level"] == 0 and a["kind"] in ("road", "tram", "rail")]' 'a["level"] == 0 and a["kind"] in ()]'
run M10 corridors.py 'if not sunk(t) and layer(t) < 1 and g.inter' 'if layer(t) < 1 and g.inter'
run M11 corridors.py 'g = whole.intersection(houses).difference(lower).buffer' 'g = whole.difference(lower).buffer'
run M12 corridors.py 'for a in data["areas"] if a["level"] > 0 and a["kind"] not in ("building", "rail", "bridge")]
    houses' 'for a in data["areas"] if a["level"] == 1 and a["kind"] not in ("building", "rail", "bridge")]
    houses'
run M13 corridors.py 'EDGES = ("transport edge", "wall", "building edge")' 'EDGES = ("transport edge",)'
run M14 afoot.py 'w["tags"]["highway"] != "steps" and shapely.intersects_xy(front[0], *p)' 'shapely.intersects_xy(front[0], *p)'
run M15 fill.py 'f is not None and C.sunk(t) and foot' 'f is not None and foot'
run M16 fill.py 'foot = foot.difference(houses) if housed else shapely.Polygon()' 'foot = shapely.Polygon()'
run M17 corridors.py 'and r.area > 4])
        if g.is_empty:' 'and r.area > 400])
        if g.is_empty:'
run M18 faces.py 'tops]).buffer(1.0)) if tops' 'tops]).buffer(0.0)) if tops'
wait
