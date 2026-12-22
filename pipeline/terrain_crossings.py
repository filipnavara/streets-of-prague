"""Resolve road levels and construct complete ribbons before tile clipping."""

from collections import defaultdict

import numpy as np
import shapely as s
from shapely.ops import substring
from terrain_deck_widths import (
    LANDING, approach_gaps, approach_lane, deck_carriageways, landing_aprons, landing_lanes,
    support_abutments, support_decks,
    walking_margins,
)
from terrain_edges import (
    RAMP_TRIM,
    deck_partition,
    fit_axes,
    follows_outer_face,
    join_ramp_wall,
    lines,
    markings,
    outer_banks,
    polygons,
    ramp_wall,
    rings,
    sloped_bank,
    trim_overlaps,
    widening,
)
from terrain_refuges import crossing_legs, surveyed_refuges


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


def by_tile(tiles, planes, *, batch=32000):
    """Same inclusive footprint as distribute(), in the original vote order.

    A grade belongs to every intersecting tile, including the neighbours
    of a road whose centre line sits just outside their bounds.
    """
    keys = list(tiles)
    index = s.STRtree([s.box(*tiles[k]['box']) for k in keys])
    groups = defaultdict(list)
    for start in range(0, len(planes), batch):
        rows = planes[start:start + batch]
        a = np.asarray([p[1:8] for p in rows])
        pad, x, y, u, v = a[:, 0] + 3, a[:, 1], a[:, 2], a[:, 5], a[:, 6]
        bounds = s.box(np.minimum(x, u) - pad, np.minimum(y, v) - pad,
                       np.maximum(x, u) + pad, np.maximum(y, v) + pad)
        i, j = index.query(bounds)
        for plane, tile in zip(i.tolist(), j.tolist()):
            groups[keys[tile]].append(rows[plane])
    return groups


def surface_area(shape):
    """Keep polygonal coverage when an overlay leaves a line or point."""
    if shape.geom_type in ('Polygon', 'MultiPolygon'):
        return shape
    parts = [surface_area(part) for part in s.get_parts(shape) if part.area > 0]
    return s.union_all(parts) if parts else s.Polygon()


def clipped_union(pieces):
    """Union only the ribbons which can affect a particular tile."""
    index = s.STRtree(pieces)

    def inside(bounds):
        ids = index.query(bounds, predicate='intersects')
        # A neighbouring shoulder can just touch the tile. Its boundary
        # owns no asphalt, and mixing it into a bend breaks GEOS overlays
        # both when the cap survives and when parking removes it entirely.
        return surface_area(s.union_all(index.geometries.take(ids)).intersection(bounds))

    return inside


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


def shoulder_limits(edge, ground):
    """Find separate levels beside a road from transverse ground profiles.

    The farther kerb of an asymmetric carriageway may lie on the open
    side, with a sheer wall just beyond the opposite wheel track. Record
    where each side leaves the fitted plane. The renderer can retain the
    sharp edge of the TIN there, even when it falls between scan pixels.
    """
    from scipy.ndimage import minimum_filter1d

    parts = np.asarray(edge['parts'])
    a, b = parts[:, 2:4], parts[:, 6:8]
    tangent = b - a
    normal = tangent[:, ::-1] * [1, -1] / np.maximum(1e-8, np.linalg.norm(tangent, axis=1)[:, None])
    middle = (a+b)/2
    z = (parts[:, 4]+parts[:, 8])/200
    cross = (parts[:, 5]+parts[:, 9])/2000
    half = edge['width']/2
    # Protect the surveyed tyre lines. A correction inside the lane can
    # legitimately be several metres, e.g. a bad return under a bridge.
    kerbs = np.array(edge.get('kerb') or (half, half))
    # Measure outwards from just inside the physical kerb. A fixed
    # fraction of the width would cut into the tyres on wide roads.
    wheels = np.maximum(1., np.minimum(half, np.where(kerbs > 0, kerbs, half)) - .25)
    reach = parts[:, 1]+2.3
    offsets = np.linspace(wheels, np.broadcast_to(reach[:, None], (len(a), 2)), 8, axis=-1)
    offsets *= np.array([1., -1.])[None, :, None]
    probes = middle[:, None, None] + normal[:, None, None] * offsets[..., None]
    obs = ground(*probes.reshape(-1, 2).T).reshape(offsets.shape)
    residual = obs - z[:, None, None] - cross[:, None, None]*offsets
    # Two returns on the same side of the plane and a neighbouring
    # section. A lone bollard or a ditch must not cut a notch in a lane.
    above, below = residual > .9, residual < -.9
    split = (above[:, :, 1:] & above[:, :, :-1]) | (below[:, :, 1:] & below[:, :, :-1])
    present = split.any(axis=2)
    if not present.any():
        return None
    adjacent = np.zeros_like(present)
    adjacent[1:] |= present[:-1]
    adjacent[:-1] |= present[1:]
    first = np.maximum(0, split.argmax(axis=2) - 1)
    distance = np.take_along_axis(abs(offsets), first[..., None], axis=2)[..., 0]
    # Adjacent grade kernels overlap. Stop them reaching back through
    # the end of the break, but leave the other side unconstrained.
    return minimum_filter1d(np.where(present & adjacent, distance, np.inf), 7, axis=0)


def ramp_shoulder(edge, sign, half, lip, ground, photo):
    """Confirm an upper carriageway across the shoulder at a retaining wall."""
    parts = np.asarray(edge['parts'])
    a, b = parts[:, 2:4], parts[:, 6:8]
    middle = (a+b)/2
    axis = b-a
    n = axis[:, ::-1] * [-sign, sign] / np.maximum(1e-8, np.linalg.norm(axis, axis=1)[:, None])
    near = s.distance(s.points(middle + (half+1)*n), lip) < 1.5
    result = np.zeros(len(a))
    if not near.any():
        return result
    wheel = max(1, edge['width']/2 - .25)
    tracks = np.linspace(wheel, half, 5)
    xy = middle[near, None] + n[near, None] * tracks[None, :, None]
    z = (parts[near, 4]+parts[near, 8])/200
    cross = (parts[near, 5]+parts[near, 9])/2000
    grade = z[:, None] - sign*cross[:, None]*tracks
    bare = ground(*xy.reshape(-1, 2).T).reshape(grade.shape)
    top = photo(*xy.reshape(-1, 2).T).reshape(grade.shape)
    agrees = (np.abs(bare-grade) < .45) | (np.abs(top-grade) < .45)
    # A barrier can hide the outermost asphalt. Confirm the inner tracks
    # and at least three pavement samples. A low return ends the section
    # even if the height agrees again on the other side of a gap.
    barrier = (top-grade >= -.45) & (top-grade <= 1.25)
    observed = np.logical_and.accumulate((agrees | barrier) & (bare < grade + .6), axis=1)
    valid = agrees[:, :2].all(axis=1) & ((agrees & observed).sum(axis=1) >= 3)
    result[near] = np.where(valid, np.max(tracks*observed, axis=1), 0.)
    # Require support in a neighbouring section along the road too.
    return np.minimum(result, np.maximum(np.r_[0., result[:-1]], np.r_[result[1:], 0.]))


def road_planes(roads, region, ground=None, shoulders=None, photo=None):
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
        wide = e.get('oneway') and (e['lanes'] or 0) >= 2
        link = e['hw'].endswith('_link')
        if wide or link:
            limit = max(e['width']/2 + 3 if wide else 0, 5 if link else 0)
            width = min(limit, max(e.get('kerb') or (0, 0)))
            for p in e['parts']:
                p[1] = max(p[1], width)
        limits = shoulder_limits(e, ground) if ground and not any(z for _, _, z in spans) else None
        lanes = landing_lanes(e, nodes, limits, ground, photo)
        for i, p in enumerate(e['parts']):
            if not (fade[i] or fade[i + 1]):
                continue
            d = axis.length * (i + 0.5) / len(e['parts'])
            covered = any(a <= d <= b for a, b in e.get('underpasses', ()))
            levels = layers_at(spans, d, overlap)
            if d <= overlap:
                levels |= nodes[e['u']]
            if axis.length - d <= overlap:
                levels |= nodes[e['v']]
            p[10:12] = np.round(p[10:12] * fade[i : i + 2], 3).tolist()
            # Shared landing strips include adjoining footbridge cells.
            for key, dist in [('u', d), ('v', axis.length - d)]:
                if dist < LANDING:
                    levels |= nodes[e[key]] - {0}
            for level in sorted(levels):
                q = [level, *p[1:]]
                projected = not any(a <= d <= b and z == level for a, b, z in spans)
                if level > 0 and projected:
                    # The street leaving a bridge may pass *below* another
                    # deck with the same level number. Let the slab itself
                    # confirm the height of this extended landing.
                    q.append(5.)
                elif level == 0 and projected:
                    # Distinguish a projected abutment from a tunnel roof.
                    q.extend([10.0, False, True])
                elif level == 0 and 'forkWeights' in e and e['forkWeights'][i] < 1:
                    q.extend([None, False, False, round(float(e['forkWeights'][i]), 5)])
                interval = e.get('raisedJunction')
                raised = interval and interval[0] <= d <= interval[1] and not projected
                if level > 0 and not projected and 'deckReach' in e:
                    # Only the deck uses this width. Leave the projected
                    # approach and the ground surface beneath it alone.
                    reach = e['deckReach'][i]
                    q[1] = max(q[1], round(float(max(reach)), 2))
                    if len(q) == 12:
                        q.extend([None, False, False, 1])
                    q.append(np.round(reach, 2).tolist())
                if level == 0 and (covered or raised):
                    # Here the scan returned a different floor. Use the
                    # through road's own kerbs. At a raised junction the
                    # outside kerb may be on the far side of the junction.
                    half = e['width'] / 2
                    kerbs = [k if k > 0 else half for k in e.get('kerb') or (half, half)]
                    if raised:
                        kerbs = [min(half, k) for k in kerbs]
                    q[1] = max(q[1], max(kerbs))
                    if len(q) == 12:
                        q.extend([None, False, False, 1])
                    q.extend([kerbs, True])
                elif level == 0 and limits is not None and np.isfinite(limits[i]).any():
                    if len(q) == 12:
                        q.extend([None, False, False, 1])
                    q.append([round(float(x), 2) if np.isfinite(x) else None for x in limits[i]])
                if shoulders and level == 0 and not projected and len(q) > 16:
                    for side, confirmed in shoulders.get(e['id'], ()):
                        if q[16][side] is not None and q[16][side] < confirmed[i]:
                            q[16][side] = round(float(confirmed[i]), 2)
                if level == 0 and len(q) == 17:
                    # Keep the original shoulder limit for the road below.
                    lane = approach_lane(lanes.get(i), e.get('aprons', {}).get(i), q[16])
                    if lane:
                        if 'rampDeck' in e and None not in q[16]:
                            q[1] = max(q[1], *lane[1:])
                        q.extend([False, lane])
                # Short bridge-to-bore links end underneath the bank. Use
                # the regular portal reach on the street only. The projected
                # slab has its own vertical gate and may share both kerbs.
                if e.get('boreLink') and level == 0 and not projected:
                    if len(q) == 12:
                        q.append(4.5)
                    else:
                        q[12] = 4.5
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


def approach_stripes(marks, bounds, deck, ground):
    """Keep paint only where a ground carriageway continues off the deck."""
    remaining = marks.intersection(bounds).difference(deck)
    if remaining.is_empty or ground.is_empty:
        return []
    ground = surface_area(ground)
    return lines(remaining.intersection(ground)) if not ground.is_empty else []


def ground_turns(roads, degree):
    """Outward tangents at unbranched joints in the ground carriageway."""
    ends = defaultdict(list)
    for edge in roads:
        for key, i, j in (('u', 0, 1), ('v', -1, -2)):
            if degree[edge[key]] != 2 or edge['spans'][i][2] != 0:
                continue
            p = edge['pts'][i]
            tangent = np.subtract(edge['pts'][j], p)
            length = np.linalg.norm(tangent)
            if length:
                ends[edge[key]].append((tuple(p), tangent / length))
    turns = {}
    for pair in ends.values():
        if len(pair) == 2:
            (p, u), (q, v) = pair
            if p == q and u @ v < -.75:
                turns[p] = (u, v)
    return turns


def cap_gaps(parts, turns):
    """Close two flat ends meeting at a bend, from kerb to kerb.

    Both exposed sides must start at the shared axis vertex, be normal
    to their own road (coordinates are stored to centimetres), and lie
    behind the other road's end. An arbitrary indentation doesn't qualify.
    """
    def cap(ring, i, step, along):
        # Unioning the lane core and the two shoulders can split the
        # same straight cap at several intermediate vertices.
        vertices = []
        for offset in range(1, len(ring)):
            q = ring[(i + step * offset) % len(ring)]
            if abs(np.subtract(q, ring[i]) @ along) >= .01:
                break
            vertices.append(q)
        return vertices

    for part in parts:
        for ring in part:
            for i, p in enumerate(ring):
                directions = turns.get(tuple(p))
                if directions is None:
                    continue
                u, v = directions
                for step in (1, -1):
                    a = cap(ring, i, step, u)
                    b = cap(ring, i, -step, v)
                    if not a or not b:
                        continue
                    dx, dy = np.subtract(a[-1], p), np.subtract(b[-1], p)
                    if dx @ v < 0 and dy @ u < 0 and dx @ dy > 0:
                        # Follow every existing vertex back to the tip.
                        # A shortcut can leave a thin slit and two kerbs.
                        gap = s.Polygon([*reversed(a), p, *b])
                        if gap.is_valid:
                            yield gap
                        break


def close_bends(ground, gaps, *masks):
    """Return a repaired road, or None if the bend needs no more asphalt."""
    # Coincident kerbs can leave a line alongside the polygons after
    # subtracting an existing road. Both sides of a fixed-precision
    # union must be polygonal, even if a previous cut removed the line.
    ground = surface_area(ground)
    fill = s.union_all(gaps)
    for mask in (*masks, ground):
        if fill.is_empty:
            return None
        fill = fill.difference(mask)
    if fill.area <= .0001:
        return None
    # Snap at the output precision while joining the polygons. Rounding
    # separate rings later can leave two coincident kerbs or collapse
    # the final sliver of a hole.
    return s.union(ground, surface_area(fill), grid_size=.0001)


def road_rings(shape):
    # Round shared vertices together. Rounding each coordinate independently
    # can leave self-intersections and tiny holes collapsed onto a kerb.
    return rings(s.set_precision(shape, .0001))


def surfaces(tiles, roads, graph, photo=None, *, lookup=None):
    beds = measured_beds(roads)
    carriageways = deck_carriageways(roads, photo)
    support_decks(tiles, roads)
    outlines = defaultdict(list)
    for tile in tiles.values():
        for slab in tile.get('structures', []):
            if slab['level'] > 0:
                outlines[slab['level']].extend(slab['polys'])
    slabs = defaultdict(s.Polygon, {z: polygons(items) for z, items in outlines.items()})
    walking_margins(tiles, roads, slabs)
    # Clip only after the stripe phase has been established on the whole chain.
    by_level = defaultdict(list)
    mouths = {}
    degree = defaultdict(int)
    for edge in graph.values():
        for key in ('u', 'v'):
            degree[edge[key]] += 1
            if edge.get('tunnel') and edge.get('lanes'):
                mouths[edge[key]] = edge
    blocks = list(tiles.values())
    boxes = s.STRtree([s.box(*t['box']) for t in blocks])
    copies = defaultdict(list)
    for tile in blocks:
        for e in tile.get('drive', []):
            copies[e['id']].append(e)
    for chain in chains(roads):
        axes = {}
        if chain[0]['oneway'] and (chain[0]['lanes'] or 0) >= 3:
            _, hits = boxes.query([e['axis'] for e in chain], predicate='intersects')
            axes = fit_axes([blocks[i] for i in np.unique(hits)], chain, chain[0]['width'])
            for key, fit in axes.items():
                for e in copies[key]:
                    e['fittedAxis'] = fit
        if not any(z > 0 for e in chain for _, _, z in e['spans']):
            continue
        axis = s.LineString([chain[0]['pts'][0], *(p for e in chain for p in axes.get(e['id'], e)['pts'][1:])])
        width = chain[0]['width']
        strips = defaultdict(list)
        for level, strip in landing_strips(chain, width, slabs):
            strips[level].append(strip)
        paint = s.MultiLineString([])
        for end, key in [(chain[-1], 'v'), (chain[0], 'u')]:
            flare = end.get('widening')
            if not flare or end[key] != flare[0]:
                continue
            transition = widening(axis if key == 'v' else axis.reverse(), width, *flare[1:])
            if transition:
                bed, guides = transition
                strips[end['level']].append(bed)
                paint = s.MultiLineString(guides)
            break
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
    local.extend(approach_gaps(roads, graph, blocks, boxes))
    paved = [e for e in roads if e.get('surface') in (None, 'asphalt', 'paved', 'concrete')]
    turns = ground_turns(paved, degree)
    for edge in paved:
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
    lane_area = clipped_union(lanes)
    local_area = clipped_union(local)
    road_area = clipped_union(strips)
    ribbons = {level: s.STRtree([r for r, _, _ in rows]) for level, rows in by_level.items()}
    refuges = surveyed_refuges(tiles, lookup)
    for cell, tile in tiles.items():
        bounds = s.box(*tile['box'])
        ground = polygons(tile['roads'].get('road', []))
        raised = polygons([p for st in tile.get('structures', []) if st['level'] > 0 for p in st['polys']])
        # Keep distinct road materials, parking and paths through the
        # whole repair. Only a through lane can displace mapped paving.
        protected = polygons(
            [p for key in ('sett', 'trambed', 'parking', 'path') for p in tile['roads'].get(key, [])]
        )
        paving = polygons([p for key in ('pavement', 'pavement_asphalt') for p in tile['roads'].get(key, [])])
        repair = local_area(bounds).difference(paving)
        repair = repair.union(lane_area(bounds)).difference(protected)
        added = road_area(bounds).union(repair).difference(raised).difference(ground)
        if cell in refuges:
            added = added.difference(refuges[cell])
        added = surface_area(added)
        # A survey can already contain flat ends. A new lane strip can
        # also introduce them or shorten one side of an existing gap.
        gaps = list(cap_gaps(tile['roads'].get('road', []), turns))
        changed = not added.is_empty
        if changed:
            ground = ground.union(added)
            if turns:
                gaps.extend(cap_gaps(rings(ground, precision=None), turns))
            for key in ('pavement', 'pavement_asphalt'):
                if tile['roads'].get(key):
                    tile['roads'][key] = road_rings(polygons(tile['roads'][key]).difference(added))
        if gaps:
            keep = polygons(tile['roads'].get('bridge', []) + tile.get('areas', {}).get('parking', []))
            if cell in refuges:
                keep = keep.union(refuges[cell])
            filled = close_bends(ground, gaps, keep, paving, protected, raised)
            if filled is not None:
                ground = filled
                changed = True
        if changed:
            tile['roads']['road'] = road_rings(ground)
        # Do this after fitting ground axes and repairing ground polygons.
        # An upper carriageway must not move the lanes of the street below.
        bridge = polygons(tile['roads'].get('bridge', []))
        replaced, stripes = set(), []
        for slab in tile.get('structures', []):
            level = slab['level']
            if level not in ribbons:
                continue
            area = polygons(slab['polys'])
            matches = [by_level[level][i] for i in sorted(ribbons[level].query(area, predicate='intersects'))]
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
            strips = [r for r, _, _ in matches]
            # Surveyed asphalt is independent of repairing a missing slab.
            # Otherwise a continuous bridge narrows at the first tile where
            # there is no hole to fill. Keep the deck footprint unchanged.
            if level in carriageways and not bridge.is_empty:
                paved = carriageways[level].intersection(bridge)
                if paved.area:
                    protected = polygons(surface.get('ballast', []) + surface.get('grass', []))
                    strips.append(paved.difference(protected))
            deck_partition(surface, deck, strips)
            paint = []
            for ribbon, marks, chain in matches:
                if marks.is_empty:
                    continue
                paint.extend(lines(marks.intersection(deck)))
                stripes.extend(approach_stripes(marks, bounds, deck, ground))
                replaced.update((e['u'], e['v']) for e in chain)
            if paint:
                surface['paint'] = paint
        if replaced:
            tile['corridorPaint'] = {'replaced': sorted(replaced), 'lines': stripes}

    crossing_legs(tiles, refuges)


def raised_continuation(edge, ground, photo):
    """Check that the entire link continues above the bare terrain on both tracks."""
    parts = edge['parts']
    if len(parts) < 5:
        return False
    xy = np.array([p[2:4] for p in parts] + [parts[-1][6:8]])
    z = np.array([p[4] for p in parts] + [parts[-1][8]]) / 100
    gap = z - ground(*xy.T)
    if not (np.min(gap) > 1.5 and np.median(gap) > 3):
        return False
    tangent = np.gradient(xy, axis=0)
    normal = tangent[:, ::-1] * [1, -1] / np.linalg.norm(tangent, axis=1)[:, None]
    tracks = xy[:, None] + normal[:, None] * np.array([-1, 1])[None, :, None]
    scan = photo(*tracks.reshape(-1, 2).T).reshape(-1, 2)
    return np.mean(np.all(abs(scan - z[:, None]) < 0.8, axis=1)) >= 0.7


def supported_width(axis, z, width, ground, photo):
    """Measure the common structural width while the ramp is still raised.

    A lane can split midway down a wide slab. Check for a continuous
    cross-section at deck or parapet height, keeping some room beyond
    the driving lanes. Do not count the adjacent road at the landing.
    """
    stations = np.arange(0., axis.length, 1.)
    if len(stations) < 5:
        return
    xy = s.get_coordinates(s.line_interpolate_point(axis, stations))
    normal = np.gradient(xy, axis=0)[:, ::-1] * [1, -1]
    normal /= np.maximum(.001, np.linalg.norm(normal, axis=1)[:, None])
    h = np.interp(stations, *z)
    high = h - ground(*xy.T) > 1.5
    if high.sum() < 5:
        return
    offsets = np.arange(width/2+.5, 0, -.25)[::-1]
    distance = offsets[None, :, None] * np.array([-1., 1.])
    tracks = xy[high,None,None] + normal[high,None,None] * distance[...,None]
    gaps = photo(*tracks.reshape(-1, 2).T).reshape(high.sum(), -1, 2) - h[high,None,None]
    supported = np.mean((gaps >= -.4) & (gaps <= 1.3), axis=0) >= .8
    held = np.logical_and.accumulate(supported.all(axis=1))
    if held.any() and offsets[held][-1] >= width/2+.15:
        return float(offsets[held][-1])


def lap_deck(strip, axis, half, slabs):
    """Join the two side faces through a skew or unequal first section."""
    a = np.array(axis.coords[0])
    v = np.array(axis.interpolate(1).coords[0]) - a
    n = v[::-1] * [1, -1]
    # Only bridge the corner of the original end and the beginning of
    # the surveyed extension. Exclude other slabs of the same level.
    window = s.Polygon([a + along*v + across*(half+1.25)*n
                        for along, across in [(-1., 1), (-1., -1), (6., -1), (6., 1)]])
    ends = [part for slab in slabs for part in s.get_parts(polygons(slab['polys']).intersection(window))
            if part.area and part.distance(s.Point(a)) < .02]
    if not ends:
        return strip
    wedge = s.union_all([*ends, window.intersection(strip)]).convex_hull
    return strip.union(wedge)


def extend_landing(tiles, prior, edge, node, region, ground, photo):
    """Carry a verified deck over a last partial link, up to road height."""
    a, b = edge['raisedJunction']
    length = edge['axis'].length
    forward = edge['u'] == node
    if (a if forward else length-b) > .01 or b-a >= length-.01:
        return
    line = substring(edge['axis'], a, b) if forward else substring(edge['axis'], b, a)
    first = prior['axis'] if prior['v'] == node else prior['axis'].reverse()
    if s.Point(first.coords[-1]).distance(s.Point(line.coords[0])) > .02:
        return
    axis = s.LineString([*first.coords[:-1], *line.coords])
    if not axis.is_simple or not region.covers(axis):
        return

    def profile(road, reverse):
        parts = road['parts']
        z = np.array([p[4] for p in parts] + [parts[-1][8]]) / 100
        return np.linspace(0, road['axis'].length, len(z)), z[::-1] if reverse else z

    s0, z0 = profile(prior, prior['v'] != node)
    s1, z1 = profile(edge, not forward)
    grade = np.r_[s0, first.length+s1[1:]], np.r_[z0, z1[1:]]
    half = supported_width(axis, grade, max(prior['width'], edge['width']), ground, photo)
    if half is None:
        return
    level = prior['level']
    strip = axis.buffer(half, cap_style='flat')
    strip = lap_deck(strip, axis, half, (st for key in prior['extension']
                                       for st in tiles[key]['structures'] if st['level'] == level))
    touched = []
    for key, tile in tiles.items():
        bounds = s.box(*tile['box'])
        part = strip.intersection(bounds)
        if not part.area:
            continue
        slab = next((st for st in tile['structures'] if st['level'] == level), None)
        if slab is None:
            return
        # A parallel carriageway can run all the way along the ramp.
        # Preserve its width. Reject a crossing on the low approach.
        for road in tile['drive']:
            if road.get('bridge') or road.get('tunnel') or road['id'] in (edge['id'], prior['id']):
                continue
            if line.distance(s.LineString(road['pts'])) < half + road['width']/2:
                return
        touched.append((slab, part, key, line.distance(bounds) <= half))
    if not touched:
        return
    for slab, part, _, _ in touched:
        slab['polys'] = rings(polygons(slab['polys']).union(part))
    spans = [(a, b, level)]
    if forward:
        spans.append((b, length, 0))
    else:
        spans.insert(0, (0, a, 0))
    levels = [(float(d), z) for d, _, z in spans]
    edge.update(bridge=True, spans=spans, levels=levels, extension=[key for _, _, key, tail in touched if tail])
    if (prior.get('lanes') == 1 and prior.get('oneway') and edge.get('oneway') and
            (edge.get('lanes') or 0) >= 2 and edge['width'] > prior['width']):
        prior['widening'] = node, edge['width'], np.subtract(line.coords[1], line.coords[0])
    for tile in tiles.values():
        for group in ('drive', 'walk'):
            for copy in tile.get(group, []):
                if copy['id'] == edge['id']:
                    copy.update(bridge=True, levels=levels)


def extend_decks(m, tiles, roads, region, photo):
    """Move a premature ramp landing to the end of a confirmed raised link."""
    ends = defaultdict(list)
    extended = {}
    for edge in roads:
        for key, span in zip(('u', 'v'), (edge['spans'][0], edge['spans'][-1])):
            ends[edge[key]].append(span[2])
    for edge in roads:
        if not edge['hw'].endswith('_link') or edge.get('levels') or edge.get('level'):
            continue
        levels = [z for key in ('u', 'v') for z in ends[edge[key]] if z > 0]
        if len(levels) != 1 or any(len(ends[edge[key]]) != 2 for key in ('u', 'v')):
            continue
        axis = edge['axis']
        if not region.covers(axis) or not raised_continuation(edge, m.heights, photo):
            continue
        level = levels[0]
        half = edge['width'] / 2
        # Overlap the existing slab at the seam. Never join separate
        # structures by matching a numeric level alone.
        strip = axis.buffer(half + 0.5, cap_style='flat')
        touched = []
        for tile in tiles.values():
            part = strip.intersection(s.box(*tile['box']))
            if not part.area:
                continue
            slab = next((st for st in tile.get('structures', []) if st['level'] == level), None)
            if slab is None:
                break
            touched.append((slab, part, (tile['i'], tile['j'])))
        else:
            join = s.Point(axis.coords[0 if level in ends[edge['u']] else -1])
            if not any(polygons(slab['polys']).covers(join) for slab, _, _ in touched):
                continue
            for slab, part, _ in touched:
                slab['polys'] = rings(polygons(slab['polys']).union(part))
            edge['extension'] = [key for _, _, key in touched]
            edge.update(bridge=True, level=level, spans=[(0, axis.length, level)])
            extended[edge['v' if level in ends[edge['u']] else 'u']] = edge
            for tile in tiles.values():
                for group in ('drive', 'walk'):
                    for copy in tile.get(group, []):
                        if copy['id'] == edge['id']:
                            copy.update(bridge=True, level=level)
    for edge in roads:
        if not edge.get('raisedJunction') or edge.get('level') or edge.get('levels'):
            continue
        for node in [edge['u'], edge['v']]:
            if node in extended and len(ends[node]) == 2:
                extend_landing(tiles, extended[node], edge, node, region, m.heights, photo)
                break


def share_bank_slopes(tiles):
    """Keep the wall in its owner tile, but sample both sides of its blend."""
    # A ramp face may lie entirely inside a tile even when its foot or
    # upper pavement extends past the cut. Preserve the full run because
    # the longitudinal taper is measured from the real ends of the wall.
    for (i, j), tile in tiles.items():
        for run in tile.get('corridorWalls', ()):
            if not run[0].get('graded'):
                continue
            line = s.LineString([(p['x'], p['y']) for p in run])
            # No second terrace outline, guard rail or collision strip
            # belongs to the adjoining tile.
            if line.distance(s.box(*tile['box']).boundary) >= RAMP_TRIM:
                continue
            for u in range(i - 1, i + 2):
                for v in range(j - 1, j + 2):
                    other = tiles.get((u, v))
                    if other is not None and other is not tile and line.distance(s.box(*other['box'])) < RAMP_TRIM:
                        other.setdefault('corridorHalo', []).append(run)


def fit_surfaces(m, tiles, roads, graph, region, lidar, photo):
    extend_decks(m, tiles, roads, region, photo)
    support_abutments(m, tiles, roads, lidar, photo)
    landing_aprons(m, tiles, roads, lidar, photo)
    surfaces(tiles, roads, graph, photo, lookup=m.tile)
    from terrain_passages import portals

    planes = list(portals(m, tiles, roads, graph, region, photo, lidar))
    walls = []
    slopes = []
    shoulders = defaultdict(list)
    beds = [e['axis'].buffer(e['width'] / 2 + 0.45) for e in roads]
    tree = s.STRtree(beds)
    for edge in roads:
        walls.extend(edge.get('underpassWalls', ()))
        if not edge['hw'].endswith('_link') or any(z for _, _, z in edge['spans']):
            continue
        slab = None
        if 'rampDeck' in edge:
            start, _, level = edge['rampDeck']
            tip = edge['axis'].coords[0 if start == 0 else -1]
            slab = polygons([p for t in tiles.values() if s.box(*t['box']).distance(s.Point(tip)) < 10
                             for st in t.get('structures', []) if st['level'] == level for p in st['polys']])
        for sign in (-1, 1):
            kerb = edge.get('kerb') or (0, 0)
            half = max(edge['width'] / 2, min(5, kerb[int(sign > 0)]))
            offset = sign * (half + 1.0)

            for run in ramp_wall(edge['parts'], lidar, axis=edge['axis'], offset=offset):
                if slab is not None:
                    join_ramp_wall(run, slab, tip)
                line = s.LineString([(p['x'], p['y']) for p in run])
                if not region.covers(line):
                    continue
                # A wall belongs to the outer bank only. Its lip and lower
                # foot must both clear every neighbouring carriageway.
                if len(tree.query(line, predicate='intersects')):
                    continue
                confirmed = ramp_shoulder(edge, sign, half, line, lidar, photo)
                shoulders[edge['id']].append((int(sign > 0), confirmed))
                slope = sloped_bank(run, lidar, photo)
                if slope:
                    slopes.append((line, slope))
                else:
                    walls.append(run)
    planes.extend(road_planes(roads, region, lidar, shoulders, photo))
    for tile in tiles.values():
        x0, y0, x1, y1 = tile['box']
        # A slope has no breakline or collision strip. Share the complete
        # cross sections, including the metre that blends back to terrain.
        box = s.box(*tile['box'])
        for line, slope in slopes:
            if line.distance(box) < 4:
                tile.setdefault('bankSlopes', []).append(slope)
        tile['corridorWalls'] = outer_banks([
            w for w in walls
            if all(x0 < p['x'] < x1 and y0 < p['y'] < y1 for p in w) and not follows_outer_face(w, tile)
        ])
    share_bank_slopes(tiles)
    for tile in tiles.values():
        trim_overlaps(tile)
    return planes
