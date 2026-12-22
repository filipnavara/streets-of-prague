"""Crossings supported by paired survey returns and pedestrian connectivity."""

import gzip
import json
from collections import defaultdict
from itertools import pairwise

import numpy as np
import shapely as s
from road_height_sources import DATA, read
from shapely.ops import substring
from terrain_edges import polygons, rings


def candidates(walk, roads, lidar, photo):
    """Require a low path, an elevated road, an access flight and two exits."""
    junctions = defaultdict(list)
    for way in walk.values():
        for key, pts in [('u', way['pts']), ('v', way['pts'][::-1])]:
            junctions[way[key]].append((way, pts))
    tree = s.STRtree([e['axis'] for e in roads])
    for way in walk.values():
        if way['hw'] != 'footway' or way.get('level') or way.get('bridge'):
            continue
        axis = s.LineString(way['pts'])
        if not 6 < axis.length < 45:
            continue
        links = [[(e, p) for e, p in junctions[way[k]] if e != way] for k in ('u', 'v')]
        if any(len(side) != 1 for side in links):
            continue
        ends = [side[0] for side in links]
        if not any(e['hw'] == 'steps' for e, _ in ends):
            continue
        if not any(
            roads[i]['width'] >= 7 and all(z == 0 for _, _, z in roads[i]['spans'])
            for i in tree.query(axis, predicate='crosses')
        ):
            continue
        d = np.linspace(0, axis.length, 24)
        xy = s.get_coordinates(s.line_interpolate_point(axis, d))
        low = lidar(*xy.T)
        gap = photo(*xy.T) - low
        if np.count_nonzero((gap > 2.3) & (gap < 6)) < 0.8 * len(d):
            continue
        grade = np.polynomial.Polynomial.fit(d, low, 1)
        if not np.max(abs(low - grade(d))) < 0.25:
            continue
        yield way, axis, grade, ends


def deck_grids(m, tiles, roads):
    """Populate missing lattice cells under surveyed deck extensions."""
    updates = {}
    for edge in roads:
        if 'extension' not in edge and 'deckFill' not in edge:
            continue
        axis = edge['axis']
        a, b, level = next(span for span in edge['spans'] if span[2] > 0)
        deck = substring(axis, a, b)
        parts = edge['parts']
        heights = np.array([p[4] for p in parts] + [parts[-1][8]])
        half = edge['width'] / 2 + .5
        patches = edge.get('deckFill', {})
        for i, j in sorted(set(edge.get('extension', ())) | patches.keys()):
            tile = tiles[i, j]
            name = f'{i}_{j}'
            if name not in updates:
                raw = read(DATA / 'tiles' / f'{name}.levels.bin')
                updates[name] = np.frombuffer(raw, '<u2').copy().reshape(-1, m.n, m.n)
            idx = next(k for k, st in enumerate(tile['structures']) if st['level'] == level)
            grid = updates[name][idx]
            y, x = np.indices(grid.shape)
            points = s.points(tile['box'][0] + x * m.step, tile['box'][1] + y * m.step)
            # Only the new footprint and its interpolation neighbours need
            # samples. A parallel ramp may share the same level number.
            if (i, j) in patches:
                mask = (grid == 0) & s.dwithin(points, patches[i, j], 2 * m.step)
            else:
                mask = (grid == 0) & (s.distance(points, deck) < half + 2 * m.step)
            distance = s.line_locate_point(axis, points[mask])
            grid[mask] = np.rint(np.interp(distance, np.linspace(0, axis.length, len(heights)), heights) - 10000)
    return updates


def passages(m, tiles, roads, lidar, photo, folder):
    walk = {w['id']: w for t in tiles.values() for w in t['walk']}
    updates = deck_grids(m, tiles, roads)
    for way, axis, grade, ends in candidates(walk, roads, lidar, photo):
        ramp = []
        planes = []
        for (link, pts), d in zip(ends, (0, axis.length)):
            tip, outer = np.array(pts[:2])
            delta = outer - tip
            if np.linalg.norm(delta) < 0.1:
                break
            extra = outer + delta / np.linalg.norm(delta)
            z = grade(d)
            top = float(lidar(*outer[:, None])[0]) if link['hw'] == 'steps' else z
            ramp.append([[*extra, top], [*outer, top], [*tip, z]])
            planes.append([0, 0.9, *extra, top * 100, 0, *outer, top * 100, 0, 100, 100, 4.5])
        if len(ramp) != 2:
            continue
        ramp = ramp[0] + ramp[1][::-1]
        width = way['width'] + 0.7
        bore = s.LineString([p[:2] for p in ramp[1:-1]]).buffer(width / 2, cap_style='flat')
        touched = [t for t in tiles.values() if s.box(*t['box']).intersects(bore)]
        if any(
            polygons(st['polys']).distance(bore) < 2 * m.step
            for t in touched
            for st in t.get('structures', [])
            if st['level'] == -1
        ):
            continue
        for t in touched:
            for w in t['walk']:
                if w['id'] == way['id']:
                    w.update(level=-1, tunnel=True)
            name = f"{t['i']}_{t['j']}"
            structures = t.setdefault('structures', [])
            if name not in updates:
                updates[name] = (
                    np.frombuffer(read(DATA / 'tiles' / f'{name}.levels.bin'), '<u2').copy().reshape(-1, m.n, m.n)
                    if structures
                    else np.zeros((0, m.n, m.n), dtype='<u2')
                )
            lower = next((st for st in structures if st['level'] == -1), None)
            if lower is None:
                lower = {'level': -1, 'kind': 'tunnel', 'polys': []}
                structures.append(lower)
                updates[name] = np.concatenate((updates[name], np.zeros((1, m.n, m.n), dtype='<u2')))
            lower.setdefault('ramps', []).append({'w': width + 0.3, 'pts': ramp})
            lower['polys'].extend(rings(bore.intersection(s.box(*t['box']))))
            grid = updates[name][structures.index(lower)]
            y, x = np.indices(grid.shape)
            points = s.points(t['box'][0] + x * m.step, t['box'][1] + y * m.step)
            mask = s.distance(points, bore) < 2 * m.step
            grid[mask] = np.rint((grade(s.line_locate_point(axis, points[mask])) - 100) * 100)
        yield from planes
    if updates:
        index = json.loads((DATA / 'index.json').read_text())
        names = index['terrain']['structures']
        for name, grid in updates.items():
            (folder / f'{name}.levels.bin.gz').write_bytes(gzip.compress(grid.tobytes(), mtime=0))
            if name not in names:
                names.append(name)
        (folder.parent / 'index.json').write_text(json.dumps(index, separators=(',', ':')))


def tunnel_floor(m, tiles, level, x, y):
    """Sample the owning tile and bore of each station along a tunnel."""
    from scipy.ndimage import map_coordinates

    result = np.full(len(x), np.nan)
    groups = defaultdict(list)
    levels = np.broadcast_to(level, (len(x),))
    for k, point in enumerate(zip(x, y)):
        groups[m.tile_of(*point), levels[k]].append(k)
    for ((i, j), bore), at in groups.items():
        tile = tiles.get((i, j))
        if not tile:
            continue
        idx = next((k for k, st in enumerate(tile.get('structures', [])) if st['level'] == bore), None)
        if idx is None:
            continue
        grid = np.frombuffer(read(DATA / 'tiles' / f'{i}_{j}.levels.bin'), '<u2').reshape(-1, m.n, m.n)[idx]
        uv = np.column_stack((x[at], y[at])) - tile['box'][:2]
        result[at] = map_coordinates(
            np.where(grid, grid / 100 + 100, np.nan), uv.T[::-1] / m.step, order=1, cval=np.nan
        )
    return result


def stair_entrances(m, tiles):
    """Match the foot of a ground flight to an explicit pedestrian tunnel.

    A buffered bore can start a little before or after the final tread.
    Follow the existing floor beyond that overlap, leaving the plaza (or
    street) overhead on its own level. Do not reshape vehicle tunnels.
    """
    walk = {w['id']:w for t in tiles.values() for w in t.get('walk', [])}
    nodes = {w[k] for w in walk.values() if w['hw'] == 'steps' and not w.get('level')
             for k in ('u', 'v')}
    mouths = []
    for w in walk.values():
        if not (w.get('tunnel') and (w.get('level') or 0) < 0 and w['hw'] in ('footway', 'pedestrian', 'path')):
            continue
        for key, pts in [('u', w['pts']), ('v', w['pts'][::-1])]:
            if w[key] in nodes and len(pts) >= 2:
                mouths.append((w, s.LineString(pts)))
    index = s.STRtree([s.Point(line.coords[0]) for _, line in mouths])

    def join(end, distances):
        if end.side or end.width < 1:
            return
        origin, axis = end.origin, end.axis
        nearby = index.query(s.Point(origin), predicate='dwithin', distance=end.width/2+.5)
        if len(nearby) != 1:
            return
        way, line = mouths[nearby[0]]
        level = way['level']
        delta = np.array(line.coords[0])-origin
        distance = min(5., .5*line.length)
        if distance < 3 or abs(delta @ axis) > 1:
            return
        along = np.array(line.interpolate(distance).coords[0])-origin
        if along @ axis < .85*distance or abs(along @ (axis[::-1]*[-1, 1])) > way['width']/2:
            return
        # The ground returns to a separate upper floor. Keep the
        # horizontal blend on the landing side of that discontinuity.
        cover = np.flatnonzero(end.ground[:, 1]-end.height > 2.4)
        if not len(cover) or not .9 < distances[cover[0]] < distance:
            return
        reach = min(distances[cover[0]]-.1, end.hard-.05, end.approach[0]+end.margin)
        if reach < .7:
            return
        path = s.LineString([origin, origin+distance*axis])
        touched = [t for t in tiles.values() if path.distance(s.box(*t['box'])) < way['width']]
        floors = [st for t in touched for st in t.get('structures', [])
                  if st['level'] == level and st['kind'] == 'tunnel' and
                  polygons(st['polys']).intersects(path)]
        if not floors or any(st.get('ramps') for st in floors):
            return
        if any(s.LineString(r['pts']).distance(path) < way['width']+r['width']/2
               for t in touched for r in t.get('drive', []) if r.get('level') == level):
            return
        stations = origin+np.array([.5, distance])[:, None]*axis
        if not s.union_all([polygons(st['polys']) for st in floors]).covers(s.LineString(stations)):
            return
        first, last = tunnel_floor(m, tiles, level, *stations.T)
        if not (abs(first-end.height) <= 1.2 and abs(last-end.height) < .48*(distance-.5)):
            return
        run, top = end.fit['profile'][1]
        point = lambda d, h: [*(origin+axis*d), h]
        ramp = dict(w=max(way['width'], end.width)+1., feather=.5, pts=[
            point(-run, top), point(0, end.height), point(.5, end.height), point(distance, last)])
        for floor in floors:
            floor.setdefault('ramps', []).append(ramp)
        end.approach[:] = [.5, end.height]
        return .5, reach

    return join


def roof_shoulders(plane, ground):
    """Keep the back of a fitted roof from cutting into a rising hillside.

    The last section extrapolates the exposed roof into the hill. Only
    release a side when the bare earth rises above the projection along
    the section and continues at that height across the outer shoulder.
    """
    a = np.array(plane[2:4])
    v = np.subtract(plane[6:8], a)
    normal = v[::-1] * [1, -1] / np.linalg.norm(v)
    t = np.linspace(.15, .8, 6)
    axis = a + t[:, None] * v
    top = (plane[4] + t * (plane[8] - plane[4])) / 100
    offsets = plane[1] + np.arange(-2, 3, .5)
    sides = np.array([1., -1.])[:, None, None] * offsets[None, :, None] * normal
    probes = axis[:, None, None] + sides
    heights = ground(*probes.reshape(-1, 2).T).reshape(probes.shape[:-1])
    raised = (heights > top[:, None, None] + 1.5).sum(axis=0) >= 5
    limits = []
    for side in raised:
        start = np.flatnonzero(~side).max(initial=-1) + 1
        limits.append(float(offsets[start]) if start <= len(side) - 3 else None)
    if any(v is not None for v in limits):
        plane.extend([False, False, 1, limits])


def roof_surface(cap, plane, ground, photo):
    """Keep the surveyed surface above the round end of an incoming road.

    A broad road can extend well behind the headwall. Only continue its
    upper surface to the face if the roof and both shoulders are visible
    and level across the full width in two independent surveys.
    """
    start = np.asarray(cap['start'], dtype=float)
    span = np.subtract(cap['end'], start)
    length = np.linalg.norm(span)
    if not 7 <= length <= 14:
        return None
    axis = span / length
    # Allow for the wider approach and its shoulder blend. Keep these
    # probes inside the reserved 16 m photo window around the entrance.
    half = cap['half'] + 4
    slope = (plane[8] - plane[4]) / (100 * np.linalg.norm(np.subtract(plane[6:8], plane[2:4])))
    if abs(slope) > .14 or np.hypot(11, half) > 16:
        return None
    top = plane[8] / 100
    height = top - slope * length
    along = np.arange(.25, length - 3 + .01, .25)
    cross = np.linspace(-half, half, 1 + int(np.ceil(8 * half)))
    line = start + along[:, None] * axis
    sites = line[:, None] + cross[None, :, None] * (axis[::-1] * [1, -1])
    x, y = sites.reshape(-1, 2).T
    z = height + slope * along[:, None]
    bare = ground(x, y).reshape(len(along), -1)
    seen = photo(x, y).reshape(bare.shape)
    clear = (abs(bare - z) < .55) & (abs(seen - z) < .55)
    # Never span a real opening or an adjoining, staggered entrance.
    if (clear.mean() < .9 or clear.mean(axis=1).min() < .8
            or np.any((bare < z - 1.6) & (abs(bare - seen) < .5))):
        return None
    # A retaining wall can finish on a flat upper footway on one side,
    # while the other side is still an open cutting. Only soften the
    # outside corner when the upper surface continues past the mouth.
    feather = 1.5
    lengths = np.arange(-1., 1.01, .25)
    offsets = np.arange(half-2*feather, half+.01, .25)
    flank = (axis[::-1] * [1, -1]) * np.array([1., -1.])[:, None]
    sites = (start + lengths[None, :, None, None]*axis +
             offsets[None, None, :, None]*flank[:, None, None, :])
    x, y = sites.reshape(-1, 2).T
    z = height + slope * lengths[None, :, None]
    supported = ((abs(ground(x, y).reshape(sites.shape[:3])-z) < .55) &
                 (abs(photo(x, y).reshape(sites.shape[:3])-z) < .55))
    flush = (supported.mean(axis=(1, 2)) >= .9) & (supported.mean(axis=2).min(axis=1) >= .75)
    return dict(w=2 * half, pts=[[*cap['start'], height], [*cap['end'], top]],
                feather=feather, headwall=True, flushSides=flush.tolist())


def distribute_cap(tiles, cap, surface=None):
    """Cut the full opening, including the part across a tile boundary."""
    axis = s.LineString([cap['start'], cap['end']])
    footprint = axis.buffer(cap['half'], cap_style='square')
    cover = (s.LineString([p[:2] for p in surface['pts']]).buffer(surface['w'] / 2 + .05, cap_style='flat')
             if surface else None)
    for tile in tiles.values():
        # A pavement can cross a seam outside the tile containing the bore.
        if cover is not None and cover.intersects(s.box(*tile['box'])):
            tile.setdefault('tunnelRoofs', []).append(surface)
        if not any(st['level'] in (cap['level'], *cap.get('continuations', []), cap.get('deck'))
                   for st in tile.get('structures', [])):
            continue
        if footprint.intersects(s.box(*tile['box'])):
            tile.setdefault('tunnelCaps', []).append(cap)


def bore_path(tunnel, graph, entering):
    """Trace one bore even if a separate grid was needed near the mouth.

    Negative levels label non-overlapping grids, not connected roads.
    Change grids only at a unique, aligned continuation of the same width.
    """
    a, b = ('u', 'v') if entering else ('v', 'u')
    pts = tunnel['pts'] if entering else tunnel['pts'][::-1]
    spans = [(0., tunnel['level'])]
    end = tunnel[b]
    seen = {tunnel[a]}
    while (length := s.LineString(pts).length) < 80 and end not in seen:
        seen.add(end)
        onward = [e for e in graph.values() if e[a] == end and e.get('level', 0) < 0]
        if len(onward) != 1:
            break
        edge, = onward
        more = edge['pts'] if entering else edge['pts'][::-1]
        if edge['level'] != spans[-1][1]:
            if (not edge.get('tunnel') or not edge.get('oneway') or edge.get('levels')
                    or abs(edge['width'] - tunnel['width']) > .5 or np.linalg.norm(np.subtract(more[0], pts[-1])) > .1):
                break
            u, v = np.subtract(pts[-1], pts[-2]), np.subtract(more[1], more[0])
            if u @ v <= .9 * np.linalg.norm(u) * np.linalg.norm(v):
                break
            spans.append((length, edge['level']))
        pts = pts + more[1:]
        end = edge[b]
    return pts, spans


def straight_opening(path, start, end):
    """End the straight lining where the bore turns away from the headwall."""
    # The roof above a parking access can continue beyond a right-angle
    # turn. Extending the lining that far draws its wall across the exit
    # and makes the opening depend on a floor sample outside the bore.
    direction = np.subtract(end, start)
    length = np.linalg.norm(direction)
    if length < .1:
        return end
    direction = direction / length
    for a, b in pairwise(path.coords):
        along = np.subtract(a, start) @ direction
        if along >= length:
            break
        delta = np.subtract(b, a)
        if along > .1 and delta @ direction < .9 * np.linalg.norm(delta):
            return list(a)
    return end


def deck_link(m, tiles, roads, link, tunnel, entering):
    """Continue an elevated approach across a short, ground-tagged joint.

    A pair of bridge and tunnel nodes a few metres apart has neither the
    space to taper to ground nor necessarily 72 m of independent bore
    before a merge. Require both the adjoining deck and a matching floor.
    """
    from scipy.interpolate import CubicHermiteSpline

    a, b = ('u', 'v') if entering else ('v', 'u')
    order = 1 if entering else -1
    length, width = link['axis'].length, tunnel['width']
    if (not .1 <= length <= 3 or not link.get('oneway') or any(z for _, _, z in link['spans'])
            or abs(width - link['width']) > .5 or tunnel.get('levels')):
        return
    approaches = [e for e in roads if e[b] == link[a]]
    if len(approaches) != 1:
        return
    bridge, = approaches
    deck = bridge['spans'][-1 if entering else 0][2]
    if deck <= 0 or abs(bridge['width'] - width) > .5:
        return
    path = s.LineString(tunnel['pts'][::order])
    start, tip = np.array(link['pts'][::order])[[0, -1]]
    forward = (tip - start) / length
    approach = bridge['pts'][::order]
    last = np.subtract(approach[-1], approach[-2])
    if (path.length < 30 or np.linalg.norm(tip - path.coords[0]) > .05
            or np.linalg.norm(start - approach[-1]) > .05 or forward @ last < .95 * np.linalg.norm(last)):
        return
    stations = np.arange(2, 31)
    points = s.get_coordinates(s.line_interpolate_point(path, stations))
    if np.min(np.diff(points, axis=0) @ forward) < .95:
        return

    # Match the tangent on the short joint to the receiving bore, clear
    # of the headwall and before the floor blends with the merging lane.
    parts = link['parts'][::order]
    lo, hi = (4, 8) if entering else (8, 4)
    z = parts[-1][hi] / 100
    slope = (z - parts[0][lo] / 100) / length
    level = tunnel['level']
    floor = tunnel_floor(m, tiles, level, *points.T)
    if not np.isfinite(floor).all() or abs(floor[0] - z) > 1:
        return
    interior = (stations >= 18) & (stations < 28)
    k, offset = np.polyfit(stations[interior], floor[interior], 1)
    target = offset + 22 * k
    if (max(abs(slope), abs(k), abs((target - z) / 22)) > .1
            or np.max(np.abs(floor[interior] - (offset + stations[interior] * k))) > .15):
        return
    transition = CubicHermiteSpline([0, 22], [z, target], [slope, k])

    def point(d):
        if d <= 0:
            return [*(tip + forward * d), z + slope * d]
        return [*path.interpolate(d).coords[0], float(transition(d)) if d < 22 else offset + k*d]

    # The short link was a dead end for the surface solver. Keep its
    # full plane and cover just this joint in the ground height sampler.
    for part in parts:
        part[10:12] = [100, 100]
    link['boreLink'] = True
    # Keep the first two-metre bore station and its immediate shoulder
    # on the landing. Otherwise the mesh can drape the parapet into a lane.
    landing = dict(pts=[point(d) for d in (-length-.7, 0, 2.4)], w=width+.48)
    mask = s.LineString(landing['pts']).buffer(landing['w']/2, cap_style='flat')
    for tile in tiles.values():
        if mask.intersects(s.box(*tile['box'])):
            tile.setdefault('tunnelLandings', []).append(landing)
    planes = []
    for d in range(-2, 31, 2):
        x, y, h = point(d)
        p = [round(x, 3), round(y, 3), round(h * 100, 2), 0]
        u = max(0, (d - 22) / 8)
        weight = round(100 * (1 - u*u*(3 - 2*u)), 3)
        if d > -2:
            planes.append([level, width/2 + .4, *prev, *p, w, weight, 10])
        prev, w = p, weight
    end = point(12)
    return dict(level=level, start=tip.tolist(), end=end[:2], half=width/2 + .45,
                deck=deck, floor=[z, end[2]]), planes


def shared_opening(caps):
    """Converging lanes can have distinct floor grids but one headwall."""
    if len(caps) != 2:
        return caps
    left, right = caps
    delta = np.array([np.subtract(c['end'], c['start']) for c in caps])
    lengths = np.linalg.norm(delta, axis=1)
    if (delta[0] @ delta[1] < .95 * lengths.prod()
            or np.max(np.abs(np.subtract(left['floor'], right['floor']))) > .4):
        return caps
    axis = delta.sum(axis=0)
    axis /= np.linalg.norm(axis)
    normal = axis[::-1] * [1, -1]
    starts = np.array([c['start'] for c in caps])
    along, across = starts @ axis, starts @ normal
    widths = np.array([c['half'] for c in caps])
    if np.ptp(along) > 1 or not -1.5 < np.ptp(across) - widths.sum() < .05:
        return caps
    lo, hi = min(across - widths), max(across + widths)
    start = min(along)*axis + (lo+hi)/2*normal
    cap = dict(left, start=start.tolist(), end=(start+min(lengths)*axis).tolist(), half=(hi-lo)/2,
               floor=np.mean([c['floor'] for c in caps], axis=0).tolist(), merged=True)
    extra = [right[k] for k in ('level', 'deck') if right[k] != left[k]]
    if extra:
        cap['continuations'] = extra
    return [cap]


def common_floor(links):
    """Share both approach grades across a single converging roadway.

    Two lanes meeting at one tunnel node can have separate height grids.
    In their overlap the level tracker can select either grid. Blend the
    same two sets of planes on both, only for a verified common opening
    with matching heights throughout the graded section.
    """
    caps = shared_opening([cap for cap, _ in links])
    if len(links) != 2 or len(caps) != 1:
        return caps, []
    (a, left), (b, right) = links
    if a['level'] == b['level'] or len(left) != len(right):
        return caps, []
    if any(abs(p[i] - q[i]) > 40 for p, q in zip(left, right) for i in (4, 8)):
        return caps, []
    return caps, [[a['level'], *p[1:]] for p in right] + [[b['level'], *p[1:]] for p in left]


def headwall_profile(cap, ground, photo):
    """Measure the bank held above a deck-to-tunnel entrance.

    The short link still carries traffic at ground level. Lifting that
    grid to the crest would put the hill across the approach. Instead
    give the exterior shell heights relative to its graded floor.
    """
    start = np.asarray(cap['start'])
    span = np.subtract(cap['end'], start)
    length = np.linalg.norm(span)
    if length < 7 or cap['half'] > 11:
        return
    axis = span / length
    # Compare the exposed lane to the top of the cut. A crossing road,
    # an open median or an isolated canopy cannot substantiate the bank.
    d = np.arange(1., 7.)
    offsets = np.linspace(-cap['half'], cap['half'], 29)
    face = start + offsets[:, None] * axis[::-1]*[1, -1]
    lane = photo(*(face-axis).T)
    sites = face[None] + d[:, None, None]*axis
    x, y = sites.reshape(-1, 2).T
    roof = ground(x, y).reshape(sites.shape[:2])
    visible = photo(x, y).reshape(roof.shape)
    entry, end = cap['floor']
    rise = roof - (entry + (end-entry)*d[:, None]/length)
    profile = np.median(rise, axis=1)
    if ((abs(lane-entry) < .6).mean() < .8 or not (rise > 5.5).all()
            or np.ptp(rise, axis=1).max() > 1.5 or profile[-1] - profile[0] < 1.
            or not (np.diff(profile) >= -.15).all()
            or not (abs(visible - roof) < 2.5).all()
            or not (abs(visible[[0, -1]] - roof[[0, -1]]) < 1.).all()):
        return
    return np.maximum.accumulate(profile).round(3).tolist()


def portals(m, tiles, roads, graph, region, photo, ground=None):
    """Trace inwards from a surface-to-tunnel node to a supported floor."""
    from terrain_edges import PORTAL_BLEND_END, portal_face, portal_planes, portal_roof

    joints = defaultdict(list)
    for tunnel in graph.values():
        level = tunnel.get('level', 0)
        if level >= 0 or not tunnel.get('tunnel') or not tunnel['oneway']:
            continue
        for entering in (True, False):
            a, b = ('u', 'v') if entering else ('v', 'u')
            node = tunnel[a]
            incoming = [e for e in roads if e[b] == node]
            if not incoming:
                continue
            main = max(incoming, key=lambda e: e['width'])
            if not region.covers(s.Point(tunnel['pts'][0 if entering else -1])):
                continue
            if main['axis'].length < main['width']:
                joint = len(incoming) == 1 and deck_link(m, tiles, roads, main, tunnel, entering)
                if joint:
                    cap, planes = joint
                    joints[entering, tunnel[b]].append((cap, planes))
                    yield from planes
                continue
            pts, spans = bore_path(tunnel, graph, entering)
            path = s.LineString(pts)
            i, j = m.tile_of(*pts[0])
            tile = tiles[i, j]
            idx = next((k for k, st in enumerate(tile.get('structures', [])) if st['level'] == level), None)
            if idx is None or path.length < PORTAL_BLEND_END:
                continue

            def floor(x, y):
                if len(spans) == 1:
                    return tunnel_floor(m, tiles, level, x, y)
                d = s.line_locate_point(path, s.points(x, y))
                starts, ids = zip(*spans)
                levels = np.array(ids)[np.searchsorted(starts, d, side='right') - 1]
                return tunnel_floor(m, tiles, levels, x, y)

            grade = main['parts'][-1 if entering else 0]
            landing = main['spans'][-1 if entering else 0][2]
            try:
                planes = list(
                    portal_planes(
                        grade, entering, path, floor, width=tunnel['width'], slip=len(incoming) > 1
                    )
                )
                # A tunnel can open straight onto a flyover. Its receiving
                # plane belongs to that deck, never to the street below.
                if not landing:
                    roof = list(portal_roof(pts, photo, width=tunnel['width']))
                    start = portal_face(tile, pts)
            except ValueError as exc:
                print('Unsupported portal', tunnel['id'], exc)
                continue
            if landing:
                # The hillside still crosses the bore above an elevated
                # exit. Cut only the opening above its floor, leaving
                # the lower road and the surveyed hillside intact.
                start = pts[0]
                cap_end = list(path.interpolate(14).coords[0])
            else:
                cap_end = roof[1][6:8]
                if ground is not None:
                    roof_shoulders(roof[-1], ground)
                yield from roof
            cap_end = straight_opening(path, start, cap_end)
            cap = dict(level=level, start=start, end=cap_end, half=tunnel['width'] / 2 + 0.65)
            if landing:
                # The bridge's outside lane and the tunnel centreline
                # can lie in different tiles. Share the opening with both.
                cap['deck'] = landing
            distance = path.project(s.Point(cap_end))
            # Share the road's centre elevations with the lining and the
            # exposed apron. The outside corners of the opening can be
            # beyond the valid floor grid, especially at a change of level.
            stations = [(path.project(s.Point(p[6:8])), p[8]/100) for p in planes if p[0] < 0]
            cap['floor'] = np.interp([path.project(s.Point(start)), distance], *zip(*stations)).tolist()
            onward = sorted({grid for d, grid in spans if d < distance and grid != level})
            if onward:
                cap['continuations'] = onward
            # A bend stops the straight lining. The survey above it still
            # spans the full roof, including the street behind the turn.
            surface = None
            if not landing and ground is not None:
                surface = roof_surface(dict(cap, end=roof[1][6:8]), roof[1], ground, photo)
            distribute_cap(tiles, cap, surface)
            for e in incoming:
                # The surface solver normally fades a dead end over 15 m.
                # This is now a through road. Restore the whole approach,
                # not just its final vertex, on the receiving level.
                step = -1 if entering else 1
                for part in e['parts'][::step]:
                    if np.linalg.norm(np.subtract(part[6:8] if entering else part[2:4], pts[0])) > 15:
                        break
                    part[10:12] = [100, 100]
            for p in planes:
                if p[0]:
                    p[0] = level
                    if len(spans) > 1:
                        # Share the grade at a grid joint. Keep the rest of
                        # the fit off unrelated sections of the other grid.
                        start = path.project(s.Point(p[2:4]))
                        stop = path.project(s.Point(p[6:8]))
                        for (a0, grid), (b0, _) in zip(spans, [*spans[1:], (path.length, 0)]):
                            if a0 <= stop + 1 and b0 >= start - 1:
                                yield [grid, *p[1:]]
                        continue
                else:
                    p[0] = landing
                    # Allow for the lattice interpolating up the headwall.
                    # Keep the surface plane out of the surveyed roof.
                    p[12] = 10 if landing else 4.5
                yield p
    for links in joints.values():
        caps, shared = common_floor(links)
        yield from shared
        for cap in caps:
            if ground is not None and photo is not None:
                crest = headwall_profile(cap, ground, photo)
                if crest:
                    cap['crest'] = crest
            distribute_cap(tiles, cap)


def tram_links(m, tiles, lidar, photo):
    """Reconnect exposed tram ends to a bore inside one tile or across a seam."""
    from functools import cache

    from terrain_edges import tram_cutting, tram_underpass
    from terrain_tram_passages import link_single_bore

    @cache
    def services():
        return json.loads(read(DATA / 'lines.json'))['lines']

    link_single_bore(m, tiles, lidar, photo, tunnel_floor, services)
    ends = {}
    for key, t in tiles.items():
        for k, slab in enumerate(t.get('structures', [])):
            if slab['level'] != -1 or len(slab['polys']) != 1 or t.get('deckRails'):
                continue
            area = polygons(slab['polys'])
            rails = [
                s.LineString(r['pts'])
                for r in t['rails']
                if r['kind'] == 'tram' and not r.get('tunnel') and area.distance(s.LineString(r['pts'])) < 18
            ]
            if len(rails) == 2:
                ends[key] = area, k, rails
    for (i, j), (a, _, _) in ends.items():
        for other in ((i + 1, j), (i, j + 1)):
            if other not in ends:
                continue
            b, idx, tracks = ends[other]
            if a.distance(b) > 0.5:
                continue
            u, v = other
            grid = np.frombuffer(read(DATA / 'tiles' / f'{u}_{v}.levels.bin'), '<u2').reshape(-1, m.n, m.n)[idx]
            if not (grid > 0).any():
                continue
            invert = 100 + float(grid[grid > 0].min()) / 100
            first, second = tiles[i, j], tiles[other]
            for t in (first, second):
                t.setdefault('deckRails', [])
            try:
                tram_underpass(first, second, services(), lidar, invert)
            except ValueError as exc:
                print('Unsupported rail connection', exc)
                continue
            for key, tile in [((i, j), first), (other, second)]:
                area, _, tracks = ends[key]
                tips = [
                    min((line.coords[0], line.coords[-1]), key=lambda p: area.distance(s.Point(p)))
                    for line in tracks
                ]
                crossing = s.LineString(tips)
                onward = [
                    max((line.coords[0], line.coords[-1]), key=lambda p: area.distance(s.Point(p)))
                    for line in tracks
                ]
                for neighbour in tiles.values():
                    if neighbour is tile:
                        continue
                    connections = {
                        tuple(p)
                        for r in neighbour['rails']
                        if r['kind'] == 'tram'
                        for p in (r['pts'][0], r['pts'][-1])
                    }
                    if all(p in connections for p in onward):
                        tram_cutting(tile, neighbour, crossing, lidar)
                        break


def paired_cuts(origin, forward, width, photo):
    """Recognise two opposing longitudinal ramps between level apron strips."""
    from scipy.ndimage import label

    right = forward[::-1] * [1, -1]
    d = np.arange(-90.0, 61.0)

    def strip(u):
        xy = origin + d[:, None, None] * forward + (u + np.linspace(-1, 1, 7))[None, :, None] * right
        h = photo(*xy.reshape(-1, 2).T).reshape(len(d), -1)
        return np.median(h, axis=1)

    base = strip(0)
    for sign in (-1, 1):
        separation = width + 1
        other = strip(sign * separation)
        sides = np.r_[strip(-sign * width), strip(sign * (width + separation))]
        sides = sides[np.isfinite(sides)]
        if len(sides) < len(d) or np.quantile(sides, 0.65) - np.quantile(sides, 0.25) > 0.65:
            continue
        apron = float(np.median(sides))
        slots = []
        for h, direction, centre in [(base, -1, 0), (other, 1, sign * separation)]:
            groups, n = label((apron - h > 0.25) & (apron - h < 7))
            if not n:
                break
            idx = max((np.flatnonzero(groups == k) for k in range(1, n + 1)), key=len)
            if len(idx) < 20:
                break
            bottom = d[idx[0 if direction > 0 else -1]]
            if centre == 0 and abs(bottom) > width:
                break
            # Trim the occluded deep end and the rounded crest before
            # estimating the tangent of the exposed middle.
            trim = int(width)
            idx = idx[trim:-trim]
            slope, intercept = np.polyfit(d[idx], h[idx] - apron, 1)
            if (
                not 0.035 < direction * slope < 0.15
                or np.median(abs(h[idx] - apron - intercept - slope * d[idx])) > 0.18
            ):
                break
            # Include the shallow transition over the last lane width.
            mouth = round(-intercept / slope) + direction * width
            deep = bottom - direction * width / 2
            start, end = sorted([deep, mouth])
            left, right_edge = centre - width / 2, centre + width / 2
            offsets = d[idx] - mouth
            slope = float(offsets @ (h[idx] - apron) / (offsets @ offsets))
            slots.append(
                {'start': start, 'end': end, 'left': left, 'right': right_edge, 'mouth': mouth, 'slope': slope}
            )
        if len(slots) == 2 and max(c['start'] for c in slots) < min(c['end'] for c in slots):
            return apron, slots


def garage_ramps(tiles, region, photo):
    """Only carve open service ramps supported by both survey transects."""
    from terrain_edges import rings

    for t in tiles.values():
        for w in t['walk']:
            if w.get('level', 0) >= 0 or w['hw'] != 'service' or 'roadCut' in t:
                continue
            tip, end = np.array(w['pts'][:2])
            length = np.linalg.norm(end - tip)
            if length < 5 or not region.contains(s.Point(tip)):
                continue
            forward = (end - tip) / length
            right = forward[::-1] * [1, -1]
            pair = paired_cuts(tip, forward, w['width'], photo)
            if not pair:
                continue
            apron, slots = pair
            bounds = s.box(*t['box'])
            label = max((v['label'] for v in t.get('terraces', [])), default=1)
            for k, slot in enumerate(slots):
                a, b = slot['start'], slot['end']
                l, r = slot['left'], slot['right']
                shape = s.Polygon([tip + d * forward + u * right for d, u in [(a, l), (a, r), (b, r), (b, l)]])
                if not bounds.contains(shape):
                    break
                slot.update(label=label + k + 1, polys=rings(shape))
            else:
                t['roadCut'] = {
                    'origin': tip.tolist(),
                    'forward': forward.tolist(),
                    'apron': apron,
                    'slots': slots,
                }
                for slot in slots:
                    t.setdefault('terraces', []).append({
                        'label': slot['label'], 'polys': slot['polys'], 'surveyedCut': True,
                    })
                    shape = polygons(slot['polys'])
                    for key in ('road', 'pavement', 'pavement_asphalt'):
                        surface = polygons(t['roads'].get(key, []))
                        t['roads'][key] = rings(
                            surface.union(shape) if key == 'road' else surface.difference(shape)
                        )
                slope = slots[0]['slope']
                z = apron - slots[0]['mouth'] * slope

                def point(d, tip=tip, forward=forward, z=z, slope=slope):
                    return [*(tip + d * forward), 100 * (z + d * slope), 0]

                for a, b, weight in [(-1, 4, 100), (4, 16, 0)]:
                    yield [w['level'], w['width'] / 2, *point(a), *point(b), 100, weight, 4]
