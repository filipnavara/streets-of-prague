import sys
exec(open(__file__.replace('r6.py','r1.py'),encoding='utf-8').read().split("s=open(B+'corridors.py'")[0])
ed('corridors.py',('''[floored(data)] +
                              [shapely.LineString(''','''[floored(data)])
    bridges = shapely.union_all([shapely.LineString('''),
('''for w in data["ways"] if len(w["pts"]) > 1 and w["tags"].get("bridge", "no") != "no"])
''','''for w in data["ways"] if len(w["pts"]) > 1 and w["tags"].get("bridge", "no") != "no"])
    past = lambda g: g.difference(paved).difference(bridges)
'''),
('all_ = shapely.union_all([g.difference(paved) for','all_ = shapely.union_all([past(g) for'),('parts(g.difference(paved).intersection(keep), 0.05)','parts(past(g).intersection(keep), 0.05)'))
