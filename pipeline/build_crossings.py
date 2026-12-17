"""What OpenStreetMap says about each end of the area's pedestrian crossings: whether it
has tactile paving and whether its kerb is lowered, for the game to lay the paving and
lower the kerb at the zebras it draws (src/crossingInfo.ts).

    uv run --with osmium build_crossings.py praha   # → public/data/praha_now/crossings.json

A crossing is a footway=crossing way. Each of its two ends gets what the end's node says
(it is usually the kerb: barrier=kerb with kerb=* and tactile_paving=*), else what the way
says, else what a highway=crossing node on the way says (where most of Prague's crossings
carry tactile_paving).

crossings.json: {"ends": [[x, y, tactile, kerb], ...]} in the area's local metres (+x east,
+y north), only the ends OSM says anything about. tactile: 1 there is some, 0 none, null
not said; kerb: 0 raised, 1 lowered, 2 flush, null not said.

Separate from the tiles so that it can be made again in a minute when OSM or these rules
change, without rebuilding the ground.
"""
import json
import sys

from pyproj import Transformer

from build_tiles import PBF, cut
from osm_area import AREAS, OUT

TACTILE = {"no": 0, "yes": 1, "incorrect": 1, "partial": 1, "contrasted": 1, "primitive": 1}
KERB = {"raised": 0, "regular": 0, "rolled": 0, "no": 2, "lowered": 1, "flush": 2}


def read(pbf, tf):
    """The crossing ways (tags, node ids) and the tags and places of their nodes."""
    import osmium

    ways, wanted = [], set()

    class Ways(osmium.SimpleHandler):
        def way(self, w):
            if w.tags.get("footway") == "crossing" and len(w.nodes) > 1:
                refs = [n.ref for n in w.nodes]
                ways.append(({t.k: t.v for t in w.tags}, refs))
                wanted.update(refs)

    Ways().apply_file(str(pbf))
    nodes = {}

    class Nodes(osmium.SimpleHandler):
        def node(self, n):
            if n.id in wanted:
                nodes[n.id] = ({t.k: t.v for t in n.tags}, tf.transform(n.location.lon, n.location.lat))

    Nodes().apply_file(str(pbf))
    return ways, nodes


def ends(ways, nodes):
    out = []
    for tags, refs in ways:
        if any(r not in nodes for r in (refs[0], refs[-1])):
            continue
        middle = [nodes[r][0] for r in refs[1:-1] if r in nodes and nodes[r][0].get("highway") == "crossing"]
        way_tactile = TACTILE.get(tags.get("tactile_paving"))
        if way_tactile is None:
            said = [TACTILE[t["tactile_paving"]] for t in middle if t.get("tactile_paving") in TACTILE]
            way_tactile = max(said) if said else None
        way_kerb = KERB.get(tags.get("kerb"))
        for r in (refs[0], refs[-1]):
            ntags, (x, y) = nodes[r]
            tactile = TACTILE.get(ntags.get("tactile_paving"), way_tactile)
            kerb = KERB.get(ntags.get("kerb"), way_kerb)
            if tactile is not None or kerb is not None:
                out.append([round(x, 1), round(y, 1), tactile, kerb])
    return out


def build(area):
    w, s, e, n = AREAS[area]
    tf = Transformer.from_crs("EPSG:4326", f"+proj=tmerc +lat_0={(s + n) / 2} +lon_0={(w + e) / 2} +k=1 +x_0=0 "
                              "+y_0=0 +ellps=WGS84 +units=m", always_xy=True)
    pbf = PBF.parent / f"{area}.osm.pbf"
    if not pbf.exists():
        if not PBF.exists():
            sys.exit(f"needs the OSM extract {PBF} (see 'Building the map' in docs/handbook.md)")
        pbf = cut((w - 0.01, s - 0.01, e + 0.01, n + 0.01), pbf)
    ways, nodes = read(pbf, tf)
    found = ends(ways, nodes)
    count = lambda k, v: sum(1 for f in found if f[k] == v)
    print(f"{area}: {len(ways)} crossings, {len(found)} ends with something said: tactile paving "
          f"{count(2, 1)} yes, {count(2, 0)} no; kerb {count(3, 1)} lowered, {count(3, 2)} flush, {count(3, 0)} raised")
    return {"ends": found}


if __name__ == "__main__":
    area = sys.argv[1] if len(sys.argv) > 1 else "centrum"
    path = OUT / f"{area}_now" / "crossings.json"
    path.write_text(json.dumps(build(area), separators=(",", ":")), encoding="utf-8")
    print("wrote", path, path.stat().st_size, "bytes")
