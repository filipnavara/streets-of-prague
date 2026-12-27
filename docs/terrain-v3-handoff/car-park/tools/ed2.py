import sys
from pathlib import Path
P=Path(sys.argv[1])/'pipeline/terrain3'
def sub(f,a,b,n=1):
    s=(P/f).read_bytes().decode().replace('\r\n','\n'); assert s.count(a)==n,(f,a[:60],s.count(a)); (P/f).write_bytes(s.replace(a,b).replace('\n','\r\n').encode())
sub('fill.py','''    map (`below_deck`); where nothing gives one, the deck stays solid over it, and that is told,
    never dropped.''','''    map (`below_deck`); where nothing gives one, the deck stays solid over it, and that is told,
    never dropped. So it is over a way below the ground (a metro, a subway) where the deck stands
    on a survey building: such a way is under the building's floor, not under the deck, and the
    ground outside the building says nothing of what is between them.''')
sub('fill.py','''    tree = shapely.STRtree([f for _, f in feet]) if feet else None
    made,''','''    tree = shapely.STRtree([f for _, f in feet]) if feet else None
    houses = shapely.union_all([C.polygon(a) for a in data["areas"] if a["kind"] == "building"])
    made,''')
sub('fill.py','''                f = below_deck(w, poly, s, profiles, seen, ground)
                if f is None:
                    # (Nothing says how high it is: solid, and told.)
                    piece = shapely.LineString(w["pts"][:, :2]).intersection(poly)
''','''                f = below_deck(w, poly, s, profiles, seen, ground)
                housed = f is not None and C.sunk(t) and foot.intersection(poly).intersects(houses)
                if f is None or housed:
                    # (Nothing says how high it is: solid, and told.)
                    piece = shapely.LineString(w["pts"][:, :2]).intersection(poly.intersection(houses) if housed else poly)
''')
sub('fill.py','''                                        "why": f"under {s.name} with nothing in the survey or the map to give its height: kept solid"})
                    continue
''','''                                        "why": f"under {s.name} with nothing in the survey or the map to give its height: kept solid"})
                    foot = foot.difference(houses) if housed else shapely.Polygon()
                    if not foot.intersects(poly):
                        continue
''')
