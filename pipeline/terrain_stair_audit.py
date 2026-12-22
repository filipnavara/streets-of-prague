"""Freeze outdoor walking probes from an earlier survey overlay, before refitting."""

import argparse
import json
from collections import defaultdict
from pathlib import Path

import ipr_lidar
import numpy as np
import shapely as s
from pyproj import Transformer
from road_height_sources import LIDAR, Map
from scipy.ndimage import gaussian_filter1d
from terrain_edges import polygons
from terrain_v2 import survey_blocks


def route(flight):
    """Follow the centres of consecutive survey strips, independent of stairFits."""
    treads = flight['t']
    if len(treads) < 2:
        return
    rings = [s.Polygon(np.reshape(t[1:], (-1, 2))) for t in treads]
    centres = s.get_coordinates(s.centroid(rings))
    if len(centres) != len(rings):
        return
    # Use the measured perimeter for the ends. Narrow diagonal slices at
    # corners can put the first/last centroid up against the bordering wall.
    shape = s.union_all(s.buffer(rings, .015))
    span = centres[-1] - centres[0]
    if np.linalg.norm(span) < .25:
        return
    axis = span / np.linalg.norm(span)
    with np.errstate(divide='ignore', invalid='ignore'):
        envelope = s.oriented_envelope(shape)
    rect = s.get_coordinates(envelope)
    if len(rect) < 4:
        return
    axes = np.diff(rect[:3], axis=0)
    sizes = np.linalg.norm(axes, axis=1)
    if sizes.min() < .1:
        return
    axes /= sizes[:, None]
    # Inspect the width spanned by the actual tread polygons, independent
    # of the fitter. A clipped first or last tread can make the centroid
    # vector cross a flight instead of going up it.
    spans = np.array([np.ptp(s.get_coordinates(r) @ axes.T, axis=0) for r in rings])
    cover = np.median(spans/sizes, axis=0)
    up = int(np.argmin(cover))
    if cover[up] < .6 and cover[1-up] > .85 and abs(axes[up] @ axis) > .01:
        axis = axes[up] * np.sign(axes[up] @ axis)
    v = axes[np.argmax(abs(axes @ axis))]
    if abs(v @ axis) > .9 and shape.area > .86*envelope.area:
        axis = v * np.sign(v @ axis)
    normal = axis[::-1]*[-1, 1]
    origin = np.mean(centres, axis=0)
    along = (s.get_coordinates(shape)-origin) @ axis
    length = np.ptp(along)
    if not .65 < length < 40:
        return
    n = int(np.ceil(length/.2))
    stations = np.linspace(along.min()+.08, along.max()-.08, n+1)
    cuts = origin + stations[:, None]*axis
    transects = s.linestrings(np.stack([cuts-normal*30, cuts+normal*30], axis=1))
    sections = s.intersection(transects, shape)
    widths = s.length(sections)
    use = widths > max(.7, np.median(widths)*.65)
    if np.mean(use) < .68 or not use.any():
        return
    if np.any(~use[np.flatnonzero(use)[0]:np.flatnonzero(use)[-1]]):
        return
    coords = s.get_coordinates(s.centroid(sections[use]))
    if len(coords) < 3:
        return
    path = cuts[use] + gaussian_filter1d((coords-origin) @ normal, 1.5)[:, None]*normal
    if not shape.covers(s.LineString(path)):
        return
    widths = widths[use]
    line = np.vstack([path[0]-axis*.85, path, path[-1]+axis*.85])
    offsets = np.minimum(.55, widths*.25)
    cross = path[:, None] + normal * offsets[:, None, None] * np.array([-1, 0, 1])[None, :, None]
    low, high = treads[0][0], treads[-1][0]
    low -= (high-low)/(len(treads)-1)
    return line, cross, widths, low, high


def candidates(folder, region, lidar, outliers=None):
    for file in sorted(folder.glob('*.json')):
        tile = json.loads(file.read_text())
        if not tile.get('flights'):
            continue
        old = {r['index'] for r in tile.get('stairFits', [])}
        water = polygons(tile['areas'].get('water', []))
        buildings = polygons(tile.get('solid', []))
        roads = polygons(tile['roads'].get('road', []))
        steps = [s.LineString(w['pts']) for w in tile.get('walk', []) if w['hw']=='steps']
        barriers = s.union_all([water, buildings, roads])
        for i, flight in enumerate(tile['flights']):
            key = file.stem, i
            if outliers is not None and key not in outliers:
                continue
            data = route(flight)
            if data is None:
                continue
            line, cross, widths, low, high = data
            axis = s.LineString(line)
            if outliers is None and (not region.covers(axis) or axis.distance(barriers) < .32):
                continue
            scan = lidar(*cross.reshape(-1, 2).T).reshape(-1, 3)
            z = np.median(scan, axis=1)
            if not np.isfinite(z).all():
                continue
            err = np.mean(abs(z - np.linspace(low, high, len(z))))
            if outliers is None and (z[-1]-z[0] < .1 or err > .7):
                continue
            width = np.median(widths)
            if outliers is not None:
                kind = 'landing outlier'
            elif i in old:
                kind = 'control'
            elif s.box(*tile['box']).boundary.distance(axis) < width/2+2:
                kind = 'tile edge'
            elif len(flight['t']) <= 5:
                kind = 'short'
            elif np.ptp(widths) > width*.25 or width > 6 or width < 1:
                kind = 'width'
            elif not steps:
                kind = 'unmapped tile'
            elif not any(path.buffer(width*.55).covers(s.LineString(line[1:-1])) for path in steps):
                kind = 'path mismatch'
            else:
                kind = 'other'
            yield dict(tile=file.stem, index=i, kind=kind, line=line, cross=cross,
                       low=round(low, 3), high=high, width=round(width, 2),
                       lidar=z.round(3).tolist(), treadCount=len(flight['t']))


def select(rows, count, seed, separation, exclude=()):
    """Balance reasons for investigation, keep both small and substantial climbs."""
    groups = defaultdict(list)
    for row in rows:
        groups[row['kind']].append(row)
    rng = np.random.default_rng(seed)
    for group in groups.values():
        rng.shuffle(group)
    chosen = []
    taken = list(exclude)
    while len(chosen) < count:
        start = len(chosen)
        for group in sorted(groups.values(), key=len):
            while group:
                row = group.pop()
                mid = np.mean(row['line'], axis=0)
                if all(np.linalg.norm(mid - point) >= separation for point in taken):
                    chosen.append(row)
                    taken.append(mid)
                    break
            if len(chosen) == count:
                break
        if start == len(chosen):
            break
    return chosen


def reoriented(folder, ledger, lidar):
    """Probe the mapped step line, independent of the replacement fit.
    The original strip-centre route may run across the corrected steps."""
    for row in ledger:
        if not row['result'].startswith('reoriented '):
            continue
        tile = json.loads((folder/(row['tile']+'.json')).read_text())
        flight = tile['flights'][row['index']]
        hull = s.MultiPoint(np.vstack([np.reshape(q[1:], (-1, 2)) for q in flight['t']])).convex_hull
        segments = []
        for way in tile['walk']:
            if way['hw'] != 'steps' or any(way.get(k) for k in ('bridge', 'tunnel', 'level', 'levels')):
                continue
            for a, b in zip(way['pts'], way['pts'][1:]):
                segment = s.LineString([a, b]).intersection(hull)
                if segment.length > 1:
                    segments.append(segment)
        if not segments:
            raise ValueError(f"No mapped crossing for {row['tile']} flight {row['index']}")
        segment = max(segments, key=lambda line: line.length)
        a, b = np.array(segment.coords)
        direction = (b-a)/segment.length
        normal = direction[::-1]*[-1, 1]
        xy = np.linspace(a, b, int(np.ceil(segment.length/.2))+1)
        cross = xy[:, None] + np.array([-.45, 0, .45])[:, None]*normal
        z = np.median(lidar(*cross.reshape(-1, 2).T).reshape(-1, 3), axis=1)
        if z[-1] < z[0]:
            z, xy, cross, direction = z[::-1], xy[::-1], cross[::-1], -direction
        line = np.vstack([xy[0]-.85*direction, xy, xy[-1]+.85*direction])
        yield dict(tile=row['tile'], index=row['index'], kind='mapped crossing', line=line, cross=cross,
                   low=float(z[0]), high=float(z[-1]), lidar=z.round(3).tolist())


def connections(folder, ledger, lidar):
    """Replay two flights and the entire landing, worst original grade errors first."""
    def original(key):
        tile, i = key
        flight = json.loads((folder/(tile+'.json')).read_text())['flights'][i]
        return route(flight), len(flight['t'])

    links = [(row['gapError'], (row['tile'], row['index']), tuple(row['connects']))
             for row in ledger if 'connects' in row]
    for error, first, second in sorted(links, reverse=True):
        a, n = original(first)
        b, m = original(second)
        if a is None or b is None:
            continue
        pa, ca, wa, low, _ = a
        pb, cb, wb, _, high = b
        gap = pb[1]-pa[-2]
        length = np.linalg.norm(gap)
        if length < .5:
            continue
        # Both endpoints and the lateral clearance come from the original
        # surveyed cuts. No generated heights are used as expectations.
        between = np.linspace(pa[-2], pb[1], int(np.ceil(length/.2))+1)[1:-1]
        width = min(wa[-1], wb[0])
        normal = gap[::-1]*[-1, 1]/length
        cross = between[:, None] + normal*min(.55, width*.25)*np.array([-1, 0, 1])[None, :, None]
        cross = np.vstack((ca, cross, cb))
        heights = np.median(lidar(*cross.reshape(-1, 2).T).reshape(-1, 3), axis=1)
        if np.isfinite(heights).all():
            yield dict(tile=first[0], index=first[1], connects=second, kind='connected flights',
                       low=round(low, 3), high=high, width=round(float(width), 2), gapError=error,
                       line=np.vstack((pa[:-1], between, pb[1:])), cross=cross,
                       lidar=heights.round(3).tolist(), treadCount=n+m)


def extended(row, warning, lidar, entrance):
    """Keep the original centreline and keep walking through the entire approach.

    The outward ray can hit a real wall. Include such routes for inspection
    and report the collision separately from the height change.
    """
    reverse = warning['end'] == 'low'
    direction = -1 if reverse else 1
    line = row['line'][::direction]
    cross = row['cross'][::direction]
    axis = line[-1]-line[-2]
    axis /= np.linalg.norm(axis)
    reach = max(4. if entrance else 1., warning['reach']+.5)
    distances = np.linspace(0, reach, int(np.ceil(reach/.2))+1)[1:]
    extension = distances[:, None]*axis
    line = np.vstack([line[:-1], line[-2]+extension])[::direction]
    sections = np.vstack([cross, cross[-1]+extension[:-1, None, :]])[::direction]
    heights = np.median(lidar(*sections.reshape(-1,2).T).reshape(-1,3), axis=1)
    return dict(row, kind='extended approach', line=line, cross=sections, tunnelStart=entrance,
                lidar=heights.round(3).tolist(), end=warning['end'], peak=warning['peak'])


def write_routes(args):
    m = Map()
    region, _ = survey_blocks(m, args.bounds)
    lidar, _ = ipr_lidar.sampler(LIDAR, m.local)
    transform = Transformer.from_crs(m.local, 4326, always_xy=True)

    def lonlat(points):
        lon, lat = transform.transform(*points.reshape(-1, 2).T)
        return np.stack([lat, lon], axis=-1).reshape(points.shape).round(9).tolist()

    exclude = []
    for path in args.exclude:
        for row in json.loads(path.read_text()):
            lat, lon = np.mean(row['line'], axis=0)
            exclude.append(transform.transform(lon, lat, direction='INVERSE'))
    folder = args.overlay/'praha_now/tiles'
    if args.reoriented:
        chosen = list(reoriented(folder, json.loads(args.reoriented.read_text()), lidar))[:args.count]
    elif args.connected:
        ledger = json.loads(args.connected.read_text())
        chosen = list(connections(folder, ledger, lidar))[:args.count]
    elif args.outliers or args.transitions:
        # A diagnostic replay includes blocked ends. Never quietly discard
        # them using the clear-start filter for the random sample.
        path = args.outliers or args.transitions
        bad = json.loads(path.read_text())['landings']['transitions' if args.transitions else 'outliers']
        entrances = set()
        if args.transitions:
            ledger = json.loads((path.parent/'overlay/stairs.json').read_text())
            entrances = {(r['tile'],r['index']) for r in ledger if r.get('entrance')}
        outliers = {(r['key'],r['index']) for r in bad}
        rows = {(r['tile'],r['index']):r for r in candidates(folder, region, lidar, outliers)}
        chosen = []
        for r in sorted(bad, key=lambda x: -x['peak']):
            key = r['key'], r['index']
            row = rows.pop(key, None)
            if row:
                if args.transitions:
                    chosen.append(extended(row, r, lidar, key in entrances))
                else:
                    chosen.append(dict(row, end=r['end'], peak=r['peak']))
        if len(chosen) != len(outliers):
            print('No independent walking line for', len(outliers)-len(chosen), 'flights')
    else:
        chosen = select(candidates(folder, region, lidar), args.count, args.seed, args.separation, exclude)
    for i, row in enumerate(chosen):
        row['id'] = f'{args.prefix}{i+1:02}'
        row['line'] = lonlat(row['line'])
        row['cross'] = lonlat(row['cross'])
    args.output.write_text(json.dumps(chosen, allow_nan=False))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('overlay', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--bounds', type=float, nargs=4, required=True)
    parser.add_argument('--count', type=int, default=36)
    parser.add_argument('--seed', type=int, default=1)
    parser.add_argument('--separation', type=float, default=90)
    parser.add_argument('--exclude', type=Path, action='append', default=[],
                        help='Keep this far from previous route manifests too')
    parser.add_argument('--prefix', default='F')
    replay = parser.add_mutually_exclusive_group()
    replay.add_argument('--outliers', type=Path, help='Replay the landings flagged by check-terrain-access.mjs')
    replay.add_argument('--transitions', type=Path, help='Continue past the worst approach on each flagged flight')
    replay.add_argument('--reoriented', type=Path, help='Replay the mapped step crossings recorded in stairs.json')
    replay.add_argument('--connected', type=Path, help='Replay shared landings recorded in stairs.json')
    write_routes(parser.parse_args())
