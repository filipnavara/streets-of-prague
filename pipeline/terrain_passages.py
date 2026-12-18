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


def passages(m, tiles, roads, lidar, photo, folder):
    walk = {w['id']: w for t in tiles.values() for w in t['walk']}
    updates = {}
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


def portals(m, tiles, roads, graph, region, photo):
    """Trace inwards from a surface-to-tunnel node to a supported floor."""
    from scipy.ndimage import map_coordinates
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
            if idx is None or s.LineString(pts).length < 80 or not tile.get('terraces'):
                continue
            grid = np.frombuffer(read(DATA / 'tiles' / f'{i}_{j}.levels.bin'), '<u2').reshape(-1, m.n, m.n)[idx]

            def floor(x, y, tile=tile, grid=grid):
                uv = np.column_stack((x, y)) - tile['box'][:2]
                return map_coordinates(
                    np.where(grid, grid / 100 + 100, np.nan), uv.T[::-1] / m.step, order=1, cval=np.nan
                )

            grade = main['parts'][-1 if entering else 0]
            try:
                planes = list(
                    portal_planes(
                        grade, entering, s.LineString(pts), floor, width=tunnel['width'], slip=len(incoming) > 1
                    )
                )
                roof = list(portal_roof(pts, photo))
                start = portal_face(tile, pts)
            except ValueError as exc:
                print('Unsupported portal', tunnel['id'], exc)
                continue
            tile.setdefault('tunnelCaps', []).append(
                {'level': level, 'start': start, 'end': roof[1][6:8], 'half': tunnel['width'] / 2 + 0.65}
            )
            for e in incoming:
                e['parts'][-1 if entering else 0][11 if entering else 10] = 100
            for p in planes:
                if p[0]:
                    p[0] = level
                yield p
            yield from roof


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
