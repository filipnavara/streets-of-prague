"""Resolve road levels and construct complete ribbons before tile clipping."""

from collections import defaultdict

import numpy as np
import shapely as s
from shapely.ops import substring
from terrain_edges import (
    deck_partition,
    fit_axes,
    lines,
    markings,
    polygons,
    ramp_wall,
    rings,
    trim_overlaps,
)


def layer_spans(edge, axis):
    breaks = edge.get('levels') or [(0, edge.get('level', 0))]
    return [
        (max(0, d), min(end, axis.length), level)
        for (d, level), (end, _) in zip(breaks, [*breaks[1:], (axis.length, 0)])
        if d < axis.length
    ]


def layers_at(spans, d, overlap):
    return {level for start, end, level in spans if start - overlap <= d <= end + overlap}


def distribute(tile, planes):
    """Include the full support of each kernel on both sides of a tile cut."""
    x0, y0, x1, y1 = tile['box']
    for p in planes:
        pad = p[1] + 3
        if (
            min(p[2], p[6]) <= x1 + pad
            and max(p[2], p[6]) >= x0 - pad
            and min(p[3], p[7]) <= y1 + pad
            and max(p[3], p[7]) >= y0 - pad
        ):
            yield p


def chains(roads):
    """Follow compatible lanes across graph edges, keeping forks separate."""
    incoming, outgoing = defaultdict(list), defaultdict(list)
    for e in roads:
        incoming[e['v']].append(e)
        outgoing[e['u']].append(e)
    after = {}
    for node in incoming.keys() & outgoing.keys():
        candidates = []
        for a in incoming[node]:
            for b in outgoing[node]:
                if a['u'] == b['v'] or a['lanes'] != b['lanes'] or abs(a['width'] - b['width']) > 0.5:
                    continue
                p = np.array(a['pts'][-1])
                if np.linalg.norm(p - b['pts'][0]) > 0.02:
                    continue
                u = p - a['axis'].interpolate(-min(8, a['axis'].length)).coords[0]
                v = b['axis'].interpolate(8).coords[0] - p
                score = u @ v / max(0.001, np.linalg.norm(u) * np.linalg.norm(v))
                if score > 0.75:
                    candidates.append((score, a['id'], b['id']))
        used = set()
        for _, a, b in sorted(candidates, reverse=True):
            if a not in after and b not in used:
                after[a] = b
                used.add(b)
    todo = {e['id']: e for e in roads}
    starts = set(todo) - set(after.values())
    for key in [*sorted(starts), *sorted(todo)]:
        path = []
        while key in todo:
            path.append(todo.pop(key))
            key = after.get(key)
        if path:
            yield path


def road_planes(roads, region):
    # A skew slab edge can cross the two wheel tracks at different stations.
    # Extend matching sections on either side, but never fit the valley below.
    nodes = defaultdict(set)
    for edge in roads:
        for node, span in zip(('u', 'v'), (edge['spans'][0], edge['spans'][-1])):
            nodes[edge[node]].add(span[2])
    boundary = region.boundary
    for e in roads:
        axis, spans = e['axis'], e['spans']
        overlap = max(6, e['width'] * 0.75)
        points = s.points([p[2:4] for p in e['parts']] + [e['parts'][-1][6:8]])
        fade = np.clip((s.distance(points, boundary) * np.where(s.covers(region, points), 1, -1) + 28) / 24, 0, 1)
        for i, p in enumerate(e['parts']):
            if not (fade[i] or fade[i + 1]):
                continue
            d = axis.length * (i + 0.5) / len(e['parts'])
            levels = layers_at(spans, d, overlap)
            if d <= overlap:
                levels |= nodes[e['u']]
            if axis.length - d <= overlap:
                levels |= nodes[e['v']]
            if e.get('oneway') and (e['lanes'] or 0) >= 2:
                p[1] = max(p[1], min(e['width'] / 2 + 3, max(e.get('kerb') or (0, 0))))
            if e['hw'].endswith('_link'):
                p[1] = max(p[1], min(5, max(e.get('kerb') or (0, 0))))
            p[10:12] = np.round(p[10:12] * fade[i : i + 2], 3).tolist()
            # Shared landing strips include adjoining footbridge cells.
            for key, dist in [('u', d), ('v', axis.length - d)]:
                if dist < 35:
                    levels |= nodes[e[key]] - {0}
            for level in sorted(levels):
                q = [level, *p[1:]]
                if level == 0 and not any(a <= d <= b and z == 0 for a, b, z in spans):
                    # Distinguish a projected abutment from a tunnel roof.
                    q.extend([10.0, False, True])
                elif level == 0 and 'forkWeights' in e and e['forkWeights'][i] < 1:
                    q.extend([None, False, False, round(float(e['forkWeights'][i]), 5)])
                yield q


def measured_beds(roads):
    """Undivided bridge corridors with a surveyed kerb outside both lane edges."""
    beds = defaultdict(list)
    for edge in roads:
        # A divided road can have a large kerb distance across its median.
        # Only use a measured pair on an undivided road.
        if edge.get('oneway') or not edge.get('kerb'):
            continue
        right, left = edge['kerb']
        if min(right, left) <= edge['width'] / 2:
            continue
        for a, b, level in edge['spans']:
            if level <= 0 or b <= a:
                continue
            axis = substring(edge['axis'], a, b)
            beds[level].append(axis.buffer(left, single_sided=True).union(axis.buffer(-right, single_sided=True)))
    return {z: s.union_all(items) for z, items in beds.items()}


def measured_infill(area, bridge, bed):
    """Recover gaps between a central road strip and separate footway strips."""
    # Require both surveyed kerbs and an independent physical bridge
    # boundary. Do not span the void between unrelated structures.
    fill = bridge.intersection(bed)
    connected = [g for g in s.get_parts(fill) if g.area and g.intersection(area).area > 0]
    road = s.union_all(connected)
    return road if road.difference(area).area >= 1 else s.Polygon()


def landing_strips(chain, width, slabs):
    """Continue each raised road along its own approaches to the physical joint."""
    runs = []
    for edge in chain:
        for a, b, level in edge['spans']:
            line = substring(edge['axis'], a, b)
            if line.length:
                runs.append((level, line))
    for i, (level, line) in enumerate(runs):
        if level <= 0:
            continue
        core = line.buffer(width / 2)
        yield level, core
        # A skew abutment can precede the graph node, even in the next
        # tile. Limit the overlap to the connected piece of this slab.
        for j in (i - 1, i + 1):
            if j < 0 or j >= len(runs) or runs[j][0] != 0:
                continue
            approach = runs[j][1]
            apron = approach.buffer(width / 2, cap_style="flat")
            for piece in s.get_parts(slabs[level].intersection(apron)):
                if piece.area and piece.intersects(core) and piece.difference(core).area > 0.0001:
                    yield level, piece


def surfaces(tiles, roads, graph):
    beds = measured_beds(roads)
    outlines = defaultdict(list)
    for tile in tiles.values():
        for slab in tile.get('structures', []):
            if slab['level'] > 0:
                outlines[slab['level']].extend(slab['polys'])
    slabs = defaultdict(s.Polygon, {z: polygons(items) for z, items in outlines.items()})
    # Clip only after the stripe phase has been established on the whole chain.
    by_level = defaultdict(list)
    mouths = {}
    degree = defaultdict(int)
    for edge in graph.values():
        for key in ('u', 'v'):
            degree[edge[key]] += 1
            if edge.get('tunnel') and edge.get('lanes'):
                mouths[edge[key]] = edge
    for chain in chains(roads):
        axes = {}
        if chain[0]['oneway'] and (chain[0]['lanes'] or 0) >= 3:
            axes = fit_axes(
                [t for t in tiles.values() if any(e['axis'].intersects(s.box(*t['box'])) for e in chain)],
                chain,
                chain[0]['width'],
            )
            for t in tiles.values():
                for e in t['drive']:
                    if e['id'] in axes:
                        e['fittedAxis'] = axes[e['id']]
        if not any(z > 0 for e in chain for _, _, z in e['spans']):
            continue
        axis = s.LineString([chain[0]['pts'][0], *(p for e in chain for p in axes.get(e['id'], e)['pts'][1:])])
        width = chain[0]['width']
        strips = defaultdict(list)
        for level, strip in landing_strips(chain, width, slabs):
            strips[level].append(strip)
        paint = s.MultiLineString([])
        if chain[0]['oneway'] and (chain[0]['lanes'] or 0) >= 2:
            start, end = chain[0]['u'], chain[-1]['v']
            tunnel = mouths.get(end) or mouths.get(start)
            # Leave room for turn arrows and stop bars at street junctions.
            if not tunnel:
                lo = (
                    min(3 * width, chain[0]['axis'].length * 0.5)
                    if degree[start] > 2 and not chain[0].get('level')
                    else 0
                )
                hi = (
                    min(3 * width, chain[-1]['axis'].length * 0.5)
                    if degree[end] > 2 and not chain[-1].get('level')
                    else 0
                )
                if lo + hi < axis.length:
                    axis = substring(axis, lo, axis.length - hi)
            guides = markings(axis, width, int(chain[0]['lanes']), tunnel=tunnel, entering=end in mouths)
            paint = s.MultiLineString([g for g in guides if g.length])
        for level, parts in strips.items():
            if level > 0:
                by_level[level].append((s.union_all(parts), paint, chain))
    # Restore missing road at surveyed kerb notches. Keep minor streets at
    # their mapped widths and include the shoulder at flared slip lanes.
    strips, local, lanes = [], [], []
    for edge in roads:
        if edge.get('surface') not in (None, 'asphalt', 'paved', 'concrete'):
            continue
        width = edge['width']
        if not edge['oneway']:
            # Repair narrow voids, leaving the surveyed pavement intact.
            width = max(2, width - 1)
        if edge['hw'].endswith('_link'):
            width = max(width, min(9, sum(edge.get('kerb', []) or [])))
        for start, end, z in edge['spans']:
            if z == 0:
                segment = substring(edge['axis'], start, end)
                if edge['oneway'] and (edge['lanes'] or 0) >= 2:
                    # At a merge the incoming through lanes are often
                    # off-centre in a much wider surveyed road.
                    half = width / 2
                    r, l = edge.get('kerb') or [half, half]
                    for sign, value in ((1, l), (-1, r)):
                        reach = np.clip(value, half + 0.45, half + 3)
                        strips.append(segment.buffer(sign * reach, single_sided=True))
                else:
                    # A routing width can include parked cars and footways. Repair
                    # holes inside the measured kerbs, independently on each side.
                    half = width / 2
                    if not edge['lanes']:
                        half = min(half, 3.0)
                    right, left = edge.get('kerb') or (half, half)
                    # Preserve a single travel lane where the pavement layer
                    # crosses the mapped centre. Keep its edges inside both
                    # measured kerbs, even where routing includes parking.
                    core = min(1.45, half, right or half, left or half)
                    # A split one-way axis can follow the edge of a tram
                    # reservation or parking bay rather than the median.
                    if not edge['oneway']:
                        lanes.append(segment.buffer(core, cap_style='flat'))
                    for sign, reach in ((1, left), (-1, right)):
                        # A ramp can flare outside a narrow kerb estimate.
                        # Fill unclassified ground up to its routing width,
                        # still respecting surveyed pavements on both sides.
                        extent = half if edge['hw'].endswith('_link') else min(half, reach or half)
                        local.append(segment.buffer(sign * extent, single_sided=True))
    lane_area = s.union_all(lanes)
    local_area = s.union_all(local)
    road_area = s.union_all(strips)
    for tile in tiles.values():
        bounds = s.box(*tile['box'])
        ground = polygons(tile['roads'].get('road', []))
        raised = polygons([p for st in tile.get('structures', []) if st['level'] > 0 for p in st['polys']])
        # Keep distinct road materials, parking and paths through the
        # whole repair. Only a through lane can displace mapped paving.
        protected = polygons(
            [p for key in ('sett', 'trambed', 'parking', 'path') for p in tile['roads'].get(key, [])]
        )
        paving = polygons([p for key in ('pavement', 'pavement_asphalt') for p in tile['roads'].get(key, [])])
        repair = local_area.intersection(bounds).difference(paving)
        repair = repair.union(lane_area.intersection(bounds)).difference(protected)
        added = road_area.intersection(bounds).union(repair).difference(raised).difference(ground)
        if not added.is_empty:
            ground = ground.union(added)
            tile['roads']['road'] = rings(ground)
            for key in ('pavement', 'pavement_asphalt'):
                if tile['roads'].get(key):
                    tile['roads'][key] = rings(polygons(tile['roads'][key]).difference(added))
        # Do this after fitting ground axes and repairing ground polygons.
        # An upper carriageway must not move the lanes of the street below.
        bridge = polygons(tile['roads'].get('bridge', []))
        replaced, stripes = set(), []
        for slab in tile.get('structures', []):
            area = polygons(slab['polys'])
            matches = [(r, p, c) for r, p, c in by_level.get(slab['level'], []) if r.intersects(area)]
            if not matches:
                continue
            surface = slab.setdefault('deckSurface', {})
            bed = beds.get(slab['level'])
            if bed is not None and len(slab['polys']) > 1 and not bridge.is_empty:
                missing = measured_infill(area, bridge, bed)
                if not missing.is_empty:
                    area = area.union(missing)
                    slab['polys'] = rings(area)
                    surface['road'] = rings(polygons(surface.get('road', [])).union(missing))
            pieces = [g for g in s.get_parts(area) if any(g.intersects(r) for r, _, _ in matches)]
            deck = area if surface.get('road') else s.union_all(pieces)
            deck_partition(surface, deck, [r for r, _, _ in matches])
            paint = []
            for ribbon, marks, chain in matches:
                if marks.is_empty:
                    continue
                paint.extend(lines(marks.intersection(deck)))
                stripes.extend(lines(marks.intersection(bounds).difference(deck).intersection(ground)))
                replaced.update((e['u'], e['v']) for e in chain)
            if paint:
                surface['paint'] = paint
        if replaced:
            tile['corridorPaint'] = {'replaced': sorted(replaced), 'lines': stripes}


def fit_surfaces(m, tiles, roads, graph, region, lidar, photo):
    surfaces(tiles, roads, graph)
    from terrain_passages import portals

    planes = list(portals(m, tiles, roads, graph, region, photo))
    planes.extend(road_planes(roads, region))
    walls = []
    beds = [e['axis'].buffer(e['width'] / 2 + 0.45) for e in roads]
    tree = s.STRtree(beds)
    for edge in roads:
        if not edge['hw'].endswith('_link') or any(z for _, _, z in edge['spans']):
            continue
        for sign in (-1, 1):
            kerb = edge.get('kerb') or (0, 0)
            half = max(edge['width'] / 2, min(5, kerb[int(sign > 0)]))
            offset = sign * (half + 1.0)

            for run in ramp_wall(edge['parts'], lidar, axis=edge['axis'], offset=offset):
                line = s.LineString([(p['x'], p['y']) for p in run])
                if not region.covers(line):
                    continue
                # A wall belongs to the outer bank only. Its lip and lower
                # foot must both clear every neighbouring carriageway.
                if len(tree.query(line, predicate='intersects')):
                    continue
                walls.append(run)
    for tile in tiles.values():
        x0, y0, x1, y1 = tile['box']
        tile['corridorWalls'] = [w for w in walls if all(x0 < p['x'] < x1 and y0 < p['y'] < y1 for p in w)]
        trim_overlaps(tile)
    return planes
