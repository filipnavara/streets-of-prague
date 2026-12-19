"""Refresh Prague's train platforms from the local OSM extract and assembled track axes.

    cd pipeline && uv run rail_platforms.py

Keep this small overlay with the game so it also works on already published maps.
Source: © OpenStreetMap contributors (ODbL), axes adjusted by di_tracks.py.
"""
import json
import math
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from pyproj import Transformer
from shapely import STRtree, union_all
from shapely.geometry import LineString, Point, Polygon, box, shape
from shapely.ops import transform

from bridge_surface_preview import local_crs

ROOT = Path(__file__).resolve().parents[1]


def extract(source):
    with TemporaryDirectory() as tmp:
        path = Path(tmp) / 'platforms.osm.pbf'
        subprocess.run(['osmium', 'tags-filter', source, 'wr/railway=platform,turntable,traverser', 'n/railway=buffer_stop', '-o', path], check=True)
        return json.loads(subprocess.check_output(['osmium', 'export', path, '-f', 'geojson']))['features']


def parts(geom, kind):
    if geom.is_empty:
        return
    if geom.geom_type == kind:
        yield geom
    elif hasattr(geom, 'geoms'):
        for part in geom.geoms:
            yield from parts(part, kind)


def coords(line):
    return [[round(x, 2), round(y, 2)] for x, y in line.coords]


def sections(p, spacing):
    """Transverse cuts of a long, possibly tapering footprint."""
    hull = list(p.convex_hull.exterior.coords)
    # Minimum-area bounding rectangle. Work along its longer dimension.
    def frame(a, b):
        length = math.dist(a, b)
        dx, dy = (b[0]-a[0])/length, (b[1]-a[1])/length
        u = [x*dx+y*dy for x, y in hull]
        v = [y*dx-x*dy for x, y in hull]
        du, dv = max(u)-min(u), max(v)-min(v)
        area = du*dv
        if dv > du:
            dx, dy, du = -dy, dx, dv
        return area, du, dx, dy
    _, length, ux, uy = min(frame(a, b) for a, b in zip(hull, hull[1:]) if a != b)
    start = min(x*ux+y*uy for x, y in hull)
    offset = p.centroid.y*ux-p.centroid.x*uy
    a = (ux*start-uy*offset, uy*start+ux*offset)
    count = max(1, round(length/spacing))
    for k in range(count):
        d = (k+.5)*length/count
        x, y = a[0]+ux*d, a[1]+uy*d
        cut = LineString([(x+uy*60, y-ux*60), (x-uy*60, y+ux*60)])
        lines = list(parts(p.intersection(cut), 'LineString'))
        if lines:
            section = max(lines, key=lambda l: l.length)
            yield section, ux, uy


def fittings(tiles, path):
    """Replace only mapped station sheds. Keep posts and benches on usable paving."""
    platforms = union_all([Polygon(r[0], r[1:]).buffer(0) for t in tiles.values() for r in t['tops']])
    safe = platforms.buffer(-.85)
    posts = platforms.buffer(-.86)
    roofs, replaced = {}, []
    for key, data in tiles.items():
        tile = json.loads((path/f'{key}.json').read_text(encoding='utf-8'))
        obstacles = []
        for b in tile['buildings']:
            p = Polygon(b['rings'][0]).buffer(0)
            hall = b['id'] in ('way/446087193', 'way/446087195')
            if not hall and not (b['kind'] == 'roof' and p.area > 24
                                 and p.intersection(platforms).area > p.area*.36):
                if not b.get('minh') and b['kind'] != 'roof':
                    obstacles.append(p)
                continue
            if not b.get('own'):
                continue
            bays = []
            for line, ux, uy in sections(p, min(11, p.length/5)):
                def support(fraction):
                    # Move the foot inboard of the tactile strip, or omit it
                    # if a stair opening occupies the full reach of the brace.
                    for step in (0, .35, -.35, .7, -.7, 1.05, -1.05, 1.4, -1.4, 1.75, -1.75, 2.1, -2.1, 2.45, -2.45):
                        f = round(fraction + step/line.length, 5)
                        if 0 <= f <= 1 and posts.covers(line.interpolate(f, normalized=True)):
                            return f
                    return None
                bays.append([*coords(line), [support(f) for f in ([0, 1] if hall else [.5])]])
            if len(bays) > 1 and sum(any(f is not None for f in bay[2]) for bay in bays) >= len(bays)/2:
                roofs[b['id']] = dict(hall=hall, bays=bays)
                replaced.append(p)
        blocked = union_all(obstacles)
        data['seats'] = []
        for rings in data['tops']:
            p = Polygon(rings[0], rings[1:]).buffer(0)
            if p.area < 80:
                continue
            for line, ux, uy in sections(p, 34):
                c = line.centroid
                seat = LineString([(c.x-ux,c.y-uy), (c.x+ux,c.y+uy)]).buffer(.4)
                if safe.covers(seat) and not blocked.intersects(seat):
                    data['seats'].append([round(c.x,2),round(c.y,2),round(math.atan2(uy,ux),4)])
    # IPR supplies a second set of walls, split differently from OSM.
    # An IPR footprint can include both an open train shed and an
    # adjoining station building. Preserve the latter in both meshes.
    cover = union_all(replaced).buffer(1.75, join_style='mitre')
    cleared = []
    def rings(p):
        return [coords(r)[:-1] for r in [p.exterior, *p.interiors]]
    for key, data in tiles.items():
        tile = json.loads((path/f'{key}.json').read_text(encoding='utf-8'))
        for solid in tile.get('solid', []):
            p = Polygon(solid[0], solid[1:]).buffer(0)
            match = cover.intersection(p)
            if match.area < max(4, p.area*.5) or p.intersection(platforms).area < 4:
                continue
            # Keep the whole width of narrow roof pieces, including
            # eaves beyond the platform. The hall is a compound footprint.
            cut = match if p.area > 2000 else p
            keep = [rings(piece) for piece in parts(p.difference(cut), 'Polygon') if piece.area > 1]
            cleared.append(cut)
            data.setdefault('sheds', []).append(dict(at=solid[0][0], count=len(solid[0]), keep=keep))
    # Collision polygons are clipped per tile. The corresponding painted
    # triangles can span a whole station from a single owner tile.
    masks = list(parts(union_all(cleared).buffer(.55).simplify(.05), 'Polygon'))
    for key, data in tiles.items():
        tile = json.loads((path/f'{key}.json').read_text(encoding='utf-8'))
        bounds = box(*tile['box'])
        local = [rings(p) for p in masks if p.intersects(bounds)]
        # A long wall triangle can be centred over the gap left for
        # a staircase between two collision fragments of the same roof.
        for b in tile['buildings']:
            if b['id'] not in roofs or b.get('noIpr') or roofs[b['id']]['hall']:
                continue
            roof = Polygon(b['rings'][0]).buffer(0)
            pieces = [p for p in masks if p.intersection(roof).area > 5 and p.area < 2000]
            if pieces and roof.length > 100:
                local.append(rings(union_all(pieces).convex_hull.buffer(.3)))
        if local:
            data['masks'] = local
    return roofs


def buffers(index, features, project):
    """Match mapped stops to real degree-one ends, never to a clip or a switch."""
    ends = {}
    for rail in index['rails']:
        points = rail['pts']
        if rail['kind'] != 'rail' or len(points) < 2:
            continue
        for p, q in [(points[0], points[1]), (points[-1], points[-2])]:
            ends.setdefault(tuple(p), []).append(q)
    tips = [Point(p) for p, neighbors in ends.items() if len(neighbors) == 1]
    if not tips:
        return {}
    tree = STRtree(tips)
    stops = {}
    ox, oy = index['origin']
    for f in features:
        if f['properties'].get('railway') != 'buffer_stop':
            continue
        node = transform(project, shape(f['geometry']))
        tip = tips[tree.nearest(node)]
        if tip.distance(node) > 2:
            continue
        x, y = tip.coords[0]
        u, v = ends[x, y][0]
        i, j = math.floor((x+ox)/index['tile']), math.floor((y+oy)/index['tile'])
        stops.setdefault(f'{i}_{j}', set()).add((x, y, round(math.atan2(v-y, u-x), 5)))
    return {k: sorted(v) for k, v in stops.items()}


def build(index, features):
    project = Transformer.from_crs(4326, local_crs(index), always_xy=True).transform
    tracks = STRtree([LineString(r['pts']) for r in index['rails'] if r['kind'] == 'rail' and len(r['pts']) > 1])
    footprints, axes_only = [], []
    transfers = set()
    for feature in features:
        tags = feature['properties']
        if tags.get('railway') in ('turntable', 'traverser'):
            # Tracks terminate at the rim but continue over a moving bridge.
            geom = transform(project, shape(feature['geometry']))
            transfers.add(tuple(round(v, 2) for v in geom.bounds))
            continue
        if (tags.get('railway') != 'platform' or tags.get('tunnel', 'no') != 'no'
                or any(tags.get(k) == 'yes' for k in ('tram', 'subway', 'light_rail'))
                or tags.get('public_transport') == 'no' or tags.get('train') == 'no'
                or tags.get('bridge', 'no') != 'no' or tags.get('layer', '0') != '0'):
            continue
        geom = transform(project, shape(feature['geometry']))
        if not len(tracks.query(geom, predicate='dwithin', distance=4)):
            continue
        if geom.geom_type == 'LineString' and not geom.is_ring and geom.length > 20:
            axes_only.append(geom)
        for polygon in parts(geom, 'Polygon'):
            footprints.append(polygon.buffer(0))
    # A platform mapped only as a linear way still needs a walking
    # surface. Ignore duplicate outlines and keep the track clearance below.
    mapped = union_all(footprints)
    for line in axes_only:
        if mapped.distance(line) > 1:
            footprints.append(line.buffer(1.6, cap_style='flat'))
    tile = index['tile']
    ox, oy = index['origin']
    tiles = {}
    for platform in parts(union_all(footprints), 'Polygon'):
        nearby = tracks.query(platform, predicate='dwithin', distance=4)
        if not len(nearby):
            continue
        axes = tracks.geometries.take(nearby)
        # Keep the loading gauge clear even where the aerial trace and DI disagree.
        slab = platform.difference(union_all([a.buffer(1.68) for a in axes])).simplify(.035)
        for p in parts(slab, 'Polygon'):
            if p.area < 12:
                continue
            # Mark only boarding edges. Neither the ramp ends nor the back of a
            # side platform should acquire a warning stripe along the whole perimeter.
            warning = p.buffer(-.48, join_style='mitre').boundary.intersection(
                union_all([a.buffer(3.05) for a in axes])).simplify(.03)
            x0, y0, x1, y1 = p.bounds
            for i in range(max(0, math.floor((x0+ox)/tile)), min(index['cols'], math.floor((x1+ox)/tile)+1)):
                for j in range(max(0, math.floor((y0+oy)/tile)), min(index['rows'], math.floor((y1+oy)/tile)+1)):
                    bounds = box(i*tile-ox, j*tile-oy, (i+1)*tile-ox, (j+1)*tile-oy)
                    cut = p.intersection(bounds)
                    if cut.area < .01:
                        continue
                    data = tiles.setdefault(f'{i}_{j}', dict(tops=[], edges=[], warning=[]))
                    for piece in parts(cut, 'Polygon'):
                        data['tops'].append([coords(r)[:-1] for r in [piece.exterior, *piece.interiors]])
                    for key, line in [('edges', p.boundary), ('warning', warning)]:
                        data[key].extend(coords(s) for s in parts(line.intersection(bounds), 'LineString') if s.length > .01)
    return dict(origin=index['origin'], tile=tile, tiles=tiles, stops=buffers(index, features, project), transfers=sorted(transfers))


if __name__ == '__main__':
    data = build(json.loads((ROOT/'public/data/praha_now/index.json').read_text(encoding='utf-8')),
                 extract(ROOT/'pipeline/.cache/osm/praha.osm.pbf'))
    data['roofs'] = fittings(data['tiles'], ROOT/'public/data/praha_now/tiles')
    target = ROOT/'src/map/railPlatforms.json'
    target.write_text(json.dumps(data, separators=(',', ':')) + '\n', encoding='utf-8')
    print(len(data['tiles']), 'platform tiles,', target.stat().st_size, 'bytes')
