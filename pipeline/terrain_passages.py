"""Crossings supported by paired survey returns and pedestrian connectivity."""

import gzip
import json
from collections import defaultdict

import numpy as np
import shapely as s
from road_height_sources import DATA, read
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
        if 'extension' not in edge:
            continue
        axis = edge['axis']
        parts = edge['parts']
        heights = np.array([p[4] for p in parts] + [parts[-1][8]])
        for i, j in edge['extension']:
            tile = tiles[i, j]
            name = f'{i}_{j}'
            if name not in updates:
                raw = read(DATA / 'tiles' / f'{name}.levels.bin')
                updates[name] = np.frombuffer(raw, '<u2').copy().reshape(-1, m.n, m.n)
            idx = next(k for k, st in enumerate(tile['structures']) if st['level'] == edge['level'])
            grid = updates[name][idx]
            y, x = np.indices(grid.shape)
            points = s.points(tile['box'][0] + x * m.step, tile['box'][1] + y * m.step)
            mask = (grid == 0) & (s.distance(points, axis) < edge['width'] / 2 + 0.5 + 2 * m.step)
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
    """Sample each station in its owning tile, looking up the layer by level."""
    from scipy.ndimage import map_coordinates

    result = np.full(len(x), np.nan)
    groups = defaultdict(list)
    for k, point in enumerate(zip(x, y)):
        groups[m.tile_of(*point)].append(k)
    for (i, j), at in groups.items():
        tile = tiles.get((i, j))
        if not tile:
            continue
        idx = next((k for k, st in enumerate(tile.get('structures', [])) if st['level'] == level), None)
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
    cover = axis.buffer(surface['w'] / 2 + .05, cap_style='flat') if surface else None
    for tile in tiles.values():
        # A pavement can cross a seam outside the tile containing the bore.
        if cover is not None and cover.intersects(s.box(*tile['box'])):
            tile.setdefault('tunnelRoofs', []).append(surface)
        if not any(st['level'] == cap['level'] for st in tile.get('structures', [])):
            continue
        if footprint.intersects(s.box(*tile['box'])):
            tile.setdefault('tunnelCaps', []).append(cap)


def portals(m, tiles, roads, graph, region, photo, ground=None):
    """Trace inwards from a surface-to-tunnel node to a supported floor."""
    from terrain_edges import portal_face, portal_planes, portal_roof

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
            if main['axis'].length < main['width']:
                continue
            pts = tunnel['pts'] if entering else tunnel['pts'][::-1]
            if not region.covers(s.Point(pts[0])):
                continue
            end = tunnel[b]
            seen = {node}
            while s.LineString(pts).length < 80 and end not in seen:
                seen.add(end)
                onward = [e for e in graph.values() if e[a] == end and e.get('level') == level]
                if len(onward) != 1:
                    break
                (edge,) = onward
                pts = pts + (edge['pts'][1:] if entering else edge['pts'][-2::-1])
                end = edge[b]
            i, j = m.tile_of(*pts[0])
            tile = tiles[i, j]
            idx = next((k for k, st in enumerate(tile.get('structures', [])) if st['level'] == level), None)
            if idx is None or s.LineString(pts).length < 80:
                continue

            def floor(x, y):
                return tunnel_floor(m, tiles, level, x, y)

            grade = main['parts'][-1 if entering else 0]
            landing = main['spans'][-1 if entering else 0][2]
            try:
                planes = list(
                    portal_planes(
                        grade, entering, s.LineString(pts), floor, width=tunnel['width'], slip=len(incoming) > 1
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
                cap_end = list(s.LineString(pts).interpolate(14).coords[0])
            else:
                cap_end = roof[1][6:8]
                if ground is not None:
                    roof_shoulders(roof[-1], ground)
                yield from roof
            cap = dict(level=level, start=start, end=cap_end, half=tunnel['width'] / 2 + 0.65)
            surface = roof_surface(cap, roof[1], ground, photo) if not landing and ground is not None else None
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
                    # A dedicated bore grid already separates the roof.
                    # Its first cells can be metres below the receiving deck.
                    if landing:
                        p[12] = 10
                else:
                    p[0] = landing
                    # Allow for the lattice interpolating up the headwall.
                    # Keep the surface plane out of the surveyed roof.
                    p[12] = 10 if landing else 4.5
                yield p


def tram_links(m, tiles, lidar):
    """Match paired rail ends to a single tunnel across adjacent tiles."""
    from terrain_edges import tram_cutting, tram_underpass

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
            services = json.loads(read(DATA / 'lines.json'))['lines']
            try:
                tram_underpass(first, second, services, lidar, invert)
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
                    t.setdefault('terraces', []).append({'label': slot['label'], 'polys': slot['polys']})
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
