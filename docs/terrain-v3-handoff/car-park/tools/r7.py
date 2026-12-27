import sys
exec(open(__file__.replace('r7.py','r1.py'),encoding='utf-8').read().split("s=open(B+'corridors.py'")[0])
ed('corridors.py',('''    - [(outline, height(xy))]: where the ground is solid up to it. Not where something goes
      through the building under it at''','''    - [(outline, height(xy))]: where the ground is solid up to it: on the building, and as far as
      it goes on past the building (owner's E1: solid, unless something is told to be below). Not
      where something goes under it at'''),
('[g.intersection(houses).buffer(FOOTPRINT) for g, t in ways if not sunk(t) and layer(t) < 1 and g.intersects(houses)] + [floored(data)])\n    bridges','[g.intersection(built).buffer(FOOTPRINT) for g, t in ways if not sunk(t) and layer(t) < 1 and g.intersects(built)] + [floored(data)])\n    bridges'),
('''    lower = shapely.union_all([polygon(a) for a in data["areas"] if a["level"] == 0 and a["kind"] in ("road", "tram", "rail")] +
''','''    built = shapely.union_all([houses] + [g for _, g in tops if g.intersects(houses)])
    lower = shapely.union_all([polygon(a) for a in data["areas"] if a["level"] == 0 and a["kind"] in ("road", "tram", "rail")] +
'''),
('''        g = whole.intersection(houses).difference(shapely.union(lower, higher))
        height = edged(a, whole, lines, tree) if g.area > 0.05 else None
''','''        g = whole.difference(shapely.union(lower, higher))
        height = edged(a, whole, lines, tree) if g.intersection(houses).area > 0.05 else None
'''),
('''    wide = shapely.union_all(parts(all_.buffer(-1.0).buffer(1.0), 4))
''','''    wide = shapely.union_all(parts(all_.intersection(houses).buffer(-1.0).buffer(1.0), 4))
'''))
