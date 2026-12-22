"""The tracks where they really are: OpenStreetMap's tram, railway and funicular tracks
moved onto the surveyed track axes of the digital technical map.

    uv run di_tracks.py      # download what's new, match, and report how far tracks moved

OSM's tram tracks are traced by hand from aerial photos and are typically 0.3 m off,
in places 2-3 m, enough to run a track into a kerb or onto a stop's island. The DTM's
transport infrastructure set (DI, "dopravní infrastruktura", JVF) has every track's
centre line surveyed ("osa koleje tramvajové dráhy", position accuracy class 3), and
the same for the railways ("osa koleje železniční tratě") and Petřín's funicular
("osa koleje pozemní lanové dráhy"). It
isn't in set 2 or 3 that dtm.py reads: the set is downloaded on its own, one zip per
district (all 57, about 31 MB), into pipeline/.cache/dtm/DI/.

The network, the switches, bridges and tunnels and which way a line goes all stay
OSM's: only the position of each OSM node on a track changes. The axis has to be of
the same kind, run the same way and belong to that track. Railways are matched as
continuous runs across OSM way boundaries (rail_alignment.py). moved()
gives the moves keyed by the node's WGS84 coordinates, so osm_area (the rails drawn in
the tiles) and build_lines (the lines the trams run along) move the very same nodes the
same way, and the lines keep sharing their points. Where DI has no axis near a track,
OSM's position is kept.

A DI axis belongs to the OSM track nearest to it: with two tracks side by side 3 m
apart and OSM's one drawn 2 m off towards its neighbour, the neighbour's axis is
nearer to it, but that axis is nearer still to the neighbour's own OSM line, so the
node goes to the next axis, its own.

Source: DTM kraje – DI, datový podklad © IPR Praha (CC BY 4.0).
"""

import json
import math
import pickle
import re
import subprocess
import urllib.request
import zipfile
from pathlib import Path

import numpy as np
import shapely
from pyproj import Transformer
from shapely import STRtree

import rail_alignment

CACHE = Path(__file__).parent / ".cache" / "dtm" / "DI"
LIST = "https://geoportalpraha.cz/api/get-dtm-download-metadata?code=07"
FILE = "https://isdtmk.dtm-praha-sck.cz/api/istem/vydej/download/path/"
LIST_TIMEOUT = 30  # s, as dtm.py's: when the server hangs, a build goes on with the map it has
AXES = CACHE / "axes.pkl"
MOVES = CACHE / "moves.pkl"
SOURCE = Path(__file__).parent / ".cache" / "osm" / "di_tracks_works.osm.pbf"  # includes lifecycle tags
# The DI object type of each kind of track, by OSM's railway=… value. A node on tracks of
# two kinds (where a siding meets a tram track) goes by the last.
TAGS = {"rail": "OsaKolejeZeleznicniTrate", "funicular": "OsaKolejePozemniLanoveDrahy",
        "tram": "OsaKolejeTramvajoveDrahy"}

REACH = 3.2      # m: farthest an OSM node is moved (a track's neighbour is ~3 m away)
TURN = math.radians(25)  # an axis at more than this to the OSM track is another track
OWN = 0.05       # m of slack when checking that an axis is nearest to the node's own track

_memo = {}  # moved()'s last result in this process

TO_JTSK = Transformer.from_crs("EPSG:4326", "EPSG:5514", always_xy=True)
TO_WGS = Transformer.from_crs("EPSG:5514", "EPSG:4326", always_xy=True)


def key(lon, lat):
    """The coordinates OSM gives a node, as osm_area and build_lines both read them."""
    return round(float(lon), 7), round(float(lat), 7)


def download():
    """The DI zips of every district, fetched when the month's map is new; their paths."""
    CACHE.mkdir(parents=True, exist_ok=True)
    with urllib.request.urlopen(LIST, timeout=LIST_TIMEOUT) as r:
        listing = json.load(r)
    paths = []
    for district in listing:
        for f in district["formats"]:
            if f["kraj"] != "CZ010" or f["format"] != "JVF":
                continue
            path = CACHE / f["soubor_nazev"]
            if not (path.exists() and path.stat().st_size == int(f["velikost"])):
                print(f"di_tracks: downloading {f['soubor_nazev']}")
                with urllib.request.urlopen(FILE + f["kod_stazeni"], timeout=300) as r:
                    path.write_bytes(r.read())
            paths.append(path)
    return sorted(paths)


def local():
    """The newest DI zip of each district already downloaded, for running offline."""
    newest = {}
    for path in sorted(CACHE.glob("VS_CZ010_MOMC_*_DI.jvf.zip")):
        newest[re.search(r"MOMC_(\d+)_", path.name).group(1)] = path
    return sorted(newest.values())


def axes(paths):
    """Every surveyed track axis in the zips, {kind: [[n, 2] arrays in S-JTSK (EPSG:5514)]}.
    Only those object types are read, with regular expressions rather than a full XML
    parse (Praha 1's file alone is 13 MB of XML)."""
    stamp = [[(p.name, p.stat().st_size) for p in paths], sorted(TAGS)]
    if AXES.exists():
        cached = pickle.loads(AXES.read_bytes())
        if cached["stamp"] == stamp:
            return cached["axes"]
    out = {kind: [] for kind in TAGS}
    for path in paths:
        with zipfile.ZipFile(path) as z:
            text = z.read(next(n for n in z.namelist() if n.endswith(".xml"))).decode("utf-8")
        for kind, tag in TAGS.items():
            a, b = text.find(f"<objtyp:{tag}>"), text.find(f"</objtyp:{tag}>")
            if a < 0:
                continue
            for pos in re.findall(r"<gml:posList>([^<]+)<", text[a:b]):
                xy = np.array(pos.split(), float).reshape(-1, 3)[:, :2]
                if len(xy) > 1:
                    out[kind].append(xy)
    AXES.write_bytes(pickle.dumps({"stamp": stamp, "axes": out}))
    return out


def match(nodes, ways, lines, *, railway=False):
    """{node id: (x, y)} in S-JTSK for the OSM nodes fitted to the survey.
    `nodes`: {id: (x, y)} in S-JTSK; `ways`: node id sequences of the tracks;
    `lines`: the surveyed axes (axes())."""
    if not lines:
        return {}
    # The surveyed axes cut into segments.
    sa = np.concatenate([c[:-1] for c in lines])
    sb = np.concatenate([c[1:] for c in lines])
    keep = np.hypot(*(sb - sa).T) > 1e-3
    sa, sb = sa[keep], sb[keep]
    survey = STRtree(shapely.linestrings(np.stack([sa, sb], axis=1)))
    # OSM's tracks cut into segments, each with its way, and each node's ways and the
    # directions of its segments.
    oa, ob, owner = [], [], []
    node_ways, dirs = {}, {}
    for w, nds in enumerate(ways):
        nds = [n for n in nds if n in nodes]
        for a, b in zip(nds, nds[1:]):
            pa, pb = np.array(nodes[a]), np.array(nodes[b])
            d = pb - pa
            if np.hypot(*d) < 1e-3:
                continue
            oa.append(pa)
            ob.append(pb)
            owner.append(w)
            for n in (a, b):
                node_ways.setdefault(n, set()).add(w)
                dirs.setdefault(n, []).append(d / np.hypot(*d))
    if not oa:
        return {}
    oa, ob, owner = np.array(oa), np.array(ob), np.array(owner)
    osm = STRtree(shapely.linestrings(np.stack([oa, ob], axis=1)))

    ids = list(dirs)
    pts = np.array([nodes[n] for n in ids])
    near_n, near_s = survey.query(shapely.points(pts), predicate="dwithin", distance=REACH)
    cands = {}
    for i, s in zip(near_n, near_s):
        cands.setdefault(i, []).append(s)
    moved = {}
    candidates = {}
    for i, segs in cands.items():
        n, p = ids[i], pts[i]
        segs = np.array(segs)
        a, b = sa[segs], sb[segs]
        d = b - a
        length = np.hypot(*d.T)
        u = d / length[:, None]
        t = np.clip(((p - a) * u).sum(1), 0, length)
        foot = a + u * t[:, None]
        dist = np.hypot(*(foot - p).T)
        # Same way as the OSM track: at a switch, the same way as any of its branches.
        cos = np.abs(np.array(dirs[n]) @ u.T).max(0)
        ok = cos >= math.cos(TURN)
        for k in np.argsort(dist):
            if not ok[k]:
                continue
            if railway:
                # Ignore distant segment tips and duplicate feet where adjacent
                # survey segments meet or two districts report the same axis.
                offset = foot[k] - p
                along = abs(offset @ u[k])
                if along > .45 or any(math.dist(offset, d) < .005 for d, _ in candidates.get(n, ())):
                    continue
            # The axis must be nearest to this node's own track.
            q = shapely.points(foot[k])
            near = osm.query(q, predicate="dwithin", distance=dist[k] + OWN)
            if len(near):
                gap = shapely.distance(q, osm.geometries[near])
                own = gap[np.isin(owner[near], list(node_ways[n]))]
                other = gap[~np.isin(owner[near], list(node_ways[n]))]
                if len(other) and (not len(own) or other.min() + OWN < own.min()):
                    continue
            if railway:
                cost = .085 * dist[k]**2 + max(0., 1 - cos[k]**2) / .15**2 + (along / .28)**2
                candidates.setdefault(n, []).append((offset, cost))
            else:
                moved[n] = tuple(foot[k])
                break
    if railway and candidates:
        # Include unsurveyed neighbours in the spacing check, even where an
        # entire siding is missing from DI. The extract covers the country.
        xy = np.array([nodes[n] for n in candidates])
        bounds = shapely.box(*(xy.min(axis=0) - 4 * REACH), *(xy.max(axis=0) + 4 * REACH))
        local = [ways[w] for w in np.unique(owner[osm.query(bounds)])]
        return rail_alignment.align(nodes, local, candidates, REACH)
    return moved


def osm_tracks(pbf):
    """OSM's tram, railway and funicular tracks from the local extract, via osmium's OPL:
    ({node id: (lon, lat)}, {way id: ({"railway": kind}, node ids)})."""
    SOURCE.parent.mkdir(parents=True, exist_ok=True)
    if not SOURCE.exists() or SOURCE.stat().st_mtime < pbf.stat().st_mtime:
        subprocess.run(["osmium", "tags-filter", "--overwrite", "-o", str(SOURCE), str(pbf),
                        "w/railway=" + ",".join([*TAGS, "disused", "construction"])], check=True)
    opl = subprocess.run(["osmium", "cat", "-f", "opl,add_metadata=false", str(SOURCE)],
                         check=True, capture_output=True, text=True, encoding="utf-8").stdout
    nodes, ways = {}, {}
    for line in opl.splitlines():
        head, *fields = line.split(" ")
        f = {x[0]: x[1:] for x in fields if x}
        if head[0] == "n":
            nodes[int(head[1:])] = (float(f["x"]), float(f["y"]))
        elif head[0] == "w":
            tags = dict(pair.split("=", 1) for pair in f.get("T", "").split(",") if "=" in pair)
            ways[int(head[1:])] = (tags, [int(n[1:]) for n in f.get("N", "").split(",") if n])
    return nodes, ways


def retained():
    """IDs of physical railways confirmed by both sources, shared by tiles and trains."""
    return _fit()[1]


def moved(nodes=None, ways=None):
    """{key(lon, lat): (lon, lat)}: where each OSM track node goes. Without arguments, from
    the local OSM extract's tracks (osm_tracks), cached until the extract, the DI files
    or this code change; {} without either, so OSM's tracks are used as they are.
    `nodes`: {id: (lon, lat, ...)}, `ways`: {id: (tags, node ids)}, as build_lines.load_pbf
    and load_overpass give."""
    return _fit(nodes, ways)[0]


def _fit(nodes=None, ways=None):
    paths = local()
    if not paths:
        return {}, frozenset()
    if nodes is None:
        import build_lines
        if not build_lines.PBF.exists():
            return {}, frozenset()
        stamp = ([(p.name, p.stat().st_size) for p in paths], build_lines.PBF.stat().st_mtime,
                 Path(__file__).stat().st_mtime_ns, Path(rail_alignment.__file__).stat().st_mtime_ns)
        if _memo.get("stamp") == stamp:
            return _memo["moves"], _memo["retained"]
        if MOVES.exists():
            cached = pickle.loads(MOVES.read_bytes())
            if cached["stamp"] == stamp:
                _memo.update(cached)
                return cached["moves"], cached["retained"]
        nodes, ways = osm_tracks(build_lines.PBF)
    else:
        stamp = None
    surveyed = axes(paths)
    extra = set()
    if stamp is not None and surveyed["rail"]:
        ids = sorted({n for tags, nds in ways.values() if tags.get("railway") in ("disused", "construction")
                      for n in nds if n in nodes})
        if ids:
            x, y = TO_JTSK.transform(*np.array([nodes[n] for n in ids]).T)
            extra = rail_alignment.retained_links(dict(zip(ids, zip(x, y))), ways, surveyed["rail"])
    out = {}
    for kind in TAGS:
        tracks = [nds for k, (tags, nds) in ways.items() if tags.get("railway") == kind or kind == "rail" and k in extra]
        ids = list({n for nds in tracks for n in nds if n in nodes})
        if not ids or not surveyed[kind]:
            continue
        x, y = TO_JTSK.transform(np.array([nodes[n][0] for n in ids]), np.array([nodes[n][1] for n in ids]))
        got = match(dict(zip(ids, zip(x, y))), tracks, surveyed[kind], railway=kind == "rail")
        if got:
            gid = list(got)
            glon, glat = TO_WGS.transform(*np.array([got[n] for n in gid]).T)
            out |= {key(*nodes[n][:2]): (float(a), float(b)) for n, a, b in zip(gid, glon, glat)}
    if stamp is not None:
        fitted = {"stamp": stamp, "moves": out, "retained": frozenset(extra)}
        MOVES.write_bytes(pickle.dumps(fitted))
        _memo.update(fitted)
    return out, frozenset(extra)


def move_lines(geoms, moves):
    """The tram track geometries (WGS84 LineStrings) with their OSM nodes moved."""
    def f(c):
        out = c.copy()
        for k, (lo, la) in enumerate(c):
            m = moves.get(key(lo, la))
            if m is not None:
                out[k] = m
        return out
    return shapely.transform(geoms, f)


if __name__ == "__main__":
    import build_lines
    download()
    moves = moved()
    nodes, ways = osm_tracks(build_lines.PBF)
    pw, ps, pe, pn = 14.2244, 49.9419, 14.7068, 50.1774  # osm_area.AREAS["praha"]
    for kind in TAGS:
        ids = {n for tags, nds in ways.values() if tags["railway"] == kind for n in nds
               if n in nodes and pw < nodes[n][0] < pe and ps < nodes[n][1] < pn}
        shift = np.array([math.dist(TO_JTSK.transform(*nodes[n]), TO_JTSK.transform(*moves[key(*nodes[n])]))
                          for n in ids if key(*nodes[n]) in moves])
        if len(shift):
            print(f"{kind}: {len(shift)} of {len(ids)} OSM nodes in Prague moved onto a surveyed axis; "
                  f"median {np.median(shift):.2f} m, 90% {np.percentile(shift, 90):.2f} m, "
                  f"{np.sum(shift > 2)} by more than 2 m")
