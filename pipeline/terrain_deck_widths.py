"""Use surveyed kerbs across bridge decks and their approaches."""

from collections import defaultdict

import numpy as np
import shapely as s
from shapely.ops import substring
from terrain_edges import polygons, rings


LANDING = 35.0  # Length of the shared ground and deck profiles at a bridge end.


def ground_ends(roads):
    return {e[k] for e in roads for k, span in [('u', e['spans'][0]), ('v', e['spans'][-1])] if not span[2]}


def divided_span(edge):
    spans = edge['spans']
    return (edge.get('oneway', False) and (edge.get('lanes') or 0) >= 2
            and len(spans) == 1 and spans[0][2] > 0)


def abutment_line(decks, tip, forward, half, height):
    """Fit one straight abutment through the metre cells of the IPR bridge survey."""
    from structures import deck_at

    side = forward[::-1] * [1, -1]
    across = np.linspace(.5 - half, half - .5, 15)
    stations = np.arange(-9., 18., .25)
    xy = tip + across[:, None, None] * side + stations[None, :, None] * forward
    top = [deck_at(decks, *p, height, 1, 1) for p in xy.reshape(-1, 2)]
    hits = np.isfinite(top).reshape(xy.shape[:2])
    # Each track must go from a metre of deck to a metre of open ground
    # without crossing a gap, a second span or an isolated support.
    crosses = np.diff(hits).sum(axis=1)
    valid = hits[:, :4].all(axis=1) & ~hits[:, -4:].any(axis=1) & (crosses == 1)
    if valid.sum() < .75 * len(across):
        return
    ends = stations[hits[valid].sum(axis=1)] - .125
    offset, slope = np.polynomial.polynomial.polyfit(across[valid], ends, 1)
    if np.max(abs(offset + slope * across[valid] - ends)) > .85:
        return
    result = offset + slope * np.array([-half, half])
    if result.min() >= -8 and 1 <= result.max() <= LANDING / 2:
        return result


def join_abutment(edge, pieces, existing, patch, anchor):
    """Commit a complete joint across tile boundaries or leave all slabs intact."""
    areas = [p for p in s.get_parts(patch) if p.area > .0001]
    if len(areas) != 1 or areas[0].area < 1:
        return
    patch, = areas
    # Level numbers repeat. Never join separate structures with the fill.
    touching = [p for p in s.get_parts(existing) if p.distance(patch) <= .01]
    if len(touching) != 1 or not touching[0].covers(s.Point(anchor)):
        return
    changes = {}
    area = 0
    for tile, slab in pieces:
        fill = patch.intersection(s.box(*tile['box']))
        if fill.area < .0001:
            continue
        key = tile['i'], tile['j']
        old = polygons(slab['polys'])
        joined = old.union(fill)
        if key in changes or not joined.is_valid:
            return
        outline = rings(joined, precision=None)
        if joined.difference(polygons(outline)).area > .0001:
            return
        changes[key] = slab, outline, fill
        area += fill.area
    if abs(area - patch.area) > .0001:
        return
    patches = edge.setdefault('deckFill', {})
    for key, (slab, outline, fill) in changes.items():
        slab['polys'] = outline
        patches[key] = patches[key].union(fill) if key in patches else fill


def support_abutments(m, tiles, roads, ground, photo):
    """Add missing corners where a skew deck extends past a square road cut."""
    from structures import bridge_shapefile, ipr_decks

    if photo is None or ground is None or not hasattr(m, 'local') or not bridge_shapefile().is_file():
        return
    at_grade = ground_ends(roads)
    blocks = list(tiles.values())
    boxes = s.STRtree([s.box(*t['box']) for t in blocks])
    decks = None
    for edge in roads:
        if not divided_span(edge) or 'extension' in edge:
            continue
        level = edge['spans'][0][2]
        half = edge['width'] / 2
        for key, sign in [('u', 1), ('v', -1)]:
            if edge[key] not in at_grade:
                continue
            part = edge['parts'][0 if sign > 0 else -1]
            a, b = np.array(part[2:4]), np.array(part[6:8])
            length = np.linalg.norm(a - b)
            if length < .1:
                continue
            tip = a if sign > 0 else b
            z = part[4 if sign > 0 else 8] / 100
            forward = sign * (a - b) / length
            side = forward[::-1] * [1, -1]
            across = half * np.array([-.91, -.75, -.4, 0, .4, .75, .91])
            stations = np.array([-1., .5, 1.5, 5., 6., 8.])
            xy = tip + stations[:, None, None] * forward + across[None, :, None] * side
            low = ground(*xy.reshape(-1, 2).T).reshape(xy.shape[:2]) - z
            gap = (low[1:3] < -2.5).all(axis=0) & (abs(low[3:]) < 1).any(axis=0)
            if not gap.any():
                continue
            # A wheel must run off the existing slab over lower ground,
            # while the mapped bridge continues on the same line.
            near = s.box(*(tip - half - 18), *(tip + half + 18))
            close = [blocks[i] for i in sorted(boxes.query(near))]
            pieces = [(t, v) for t in close for v in t.get('structures', []) if v['level'] == level]
            mapped = polygons([p for t in close for p in t['roads'].get('bridge', [])])
            existing = polygons([p for _, slab in pieces for p in slab['polys']])
            gap &= s.intersects_xy(existing, *xy[0].T) & ~s.intersects_xy(existing, *xy[2].T)
            gap &= s.intersects_xy(mapped, *xy[1].T) & s.intersects_xy(mapped, *xy[2].T)
            if not gap.any():
                continue
            if decks is None:
                decks = ipr_decks(m.local)
            ends = abutment_line(decks, tip, forward, half, z)
            if ends is None:
                continue
            reach = np.interp(across, [-half, half], ends)
            if not (gap & (reach >= 1)).any():
                continue
            # Independently check the photographic surface across the patch.
            # Allow the occasional high return but never a drop to the floor below.
            run = reach[:, None, None] * np.linspace(0, 1, 12)[None, :, None] * forward
            probe = tip + (across[:, None, None] * side + run)[reach > 0]
            check = photo(*probe.reshape(-1, 2).T).reshape(probe.shape[:2]) - z
            if (abs(check) < .55).mean(axis=1).min() < .9 or not (check > -.65).all():
                continue
            width = half * side
            start = tip - 9 * forward
            outline = s.Polygon([start - width, start + width, tip + width + ends[1] * forward,
                                 tip - width + ends[0] * forward])
            front, back = tip + 18 * forward, tip - .3 * forward
            strip = s.Polygon([back - width, back + width, front + width, front - width])
            patch = outline.intersection(strip).difference(existing)
            join_abutment(edge, pieces, existing, patch, tip - forward)

def shifted_lane(edge):
    """Where the near kerb displaces the running lanes from the mapped axis."""
    kerbs = edge.get('kerb')
    if not (edge.get('oneway') and (edge.get('lanes') or 0) >= 2 and kerbs and min(kerbs) > 0):
        return
    # A kerb pair spanning an extra lane can be the two outside edges
    # of a fork. It cannot locate this carriageway on its own.
    if abs(sum(kerbs) - edge['width']) >= edge['width'] / edge['lanes']:
        return
    half = edge['width'] / 2
    side = int(kerbs[1] > kerbs[0])
    # Carry the nominal carriageway from the near kerb. A flare at the
    # far kerb cannot add a lane, nor can a narrowing widen the road.
    outer = min(kerbs[side], edge['width'] - kerbs[1 - side], half + 3)
    if outer > half:
        return side, half - .25, outer - .25


def landing_lanes(edge, nodes, limits, ground, photo):
    """Check that the outer lane really continues over a low scan return."""
    if limits is None or photo is None:
        return {}
    ends = [key for key in ('u', 'v') if any(z > 0 for z in nodes[edge[key]])]
    lane = shifted_lane(edge)
    if not ends or not lane:
        return {}
    side, inner, outer = lane
    length = edge['axis'].length
    parts = np.asarray(edge['parts'])
    station = (np.arange(len(parts)) + .5) * length / len(parts)
    landing = np.zeros(len(parts), dtype=bool)
    for end in ends:
        landing |= (station if end == 'u' else length - station) < LANDING
    use = landing & (limits[:, side] < outer)
    if not use.any():
        return {}
    a, b = parts[use, 2:4], parts[use, 6:8]
    axis = b-a
    normal = axis[:, ::-1] * [1, -1] / np.maximum(1e-8, np.linalg.norm(axis, axis=1)[:, None])
    offsets = np.linspace(inner, outer, 7) * (1 if side == 0 else -1)
    xy = ((a+b)/2)[:, None] + normal[:, None] * offsets[None, :, None]
    z = (parts[use, 4]+parts[use, 8])/200
    cross = (parts[use, 5]+parts[use, 9])/2000
    grade = z[:, None] + cross[:, None]*offsets
    bare = ground(*xy.reshape(-1, 2).T).reshape(grade.shape) - grade
    top = photo(*xy.reshape(-1, 2).T).reshape(grade.shape) - grade
    # Never reach through a bank, an open gap or a single high return.
    # Require the actual top of the carriageway across the offset, with
    # the same support at an adjoining station.
    valid = np.zeros(len(parts), dtype=bool)
    valid[use] = (bare < .6).all(axis=1) & (bare < -.9).any(axis=1) & (abs(top) < .45).all(axis=1)
    supported = valid & (np.r_[False, valid[:-1]] | np.r_[valid[1:], False])
    return {i: [side, round(outer, 2)] for i in np.flatnonzero(supported)}


def apron_grid(parts, offsets):
    """Cross sections at the quarter, middle and three-quarter stations."""
    a, b = parts[:, 2:6], parts[:, 6:10]
    v = b[:, :2] - a[:, :2]
    right = v[:, ::-1] * [1, -1] / np.maximum(.01, np.linalg.norm(v, axis=1)[:, None])
    frame = (a[:, None] + np.array([.25, .5, .75])[None, :, None] * (b-a)[:, None]).reshape(-1, 4)
    xy = frame[:, None, :2] + np.repeat(right, 3, axis=0)[:, None, :] * offsets[None, :, None]
    grade = frame[:, 2:3]/100 + frame[:, 3:4]/1000*offsets
    return xy, grade


def ramp_apron(edge, on_road, photo):
    """Follow both asphalt edges on the supported part of a raised ramp."""
    start, stop, _ = edge['rampDeck']
    parts = np.asarray(edge['parts'])
    station = (np.arange(len(parts))+.5)*edge['axis'].length/len(parts)
    use = np.flatnonzero((station >= start) & (station <= stop))
    if len(use) < 2:
        return
    offsets = np.arange(0., edge['width']/2 + 2.001, .25)
    spans = []
    for sign in (1, -1):
        xy, grade = apron_grid(parts[use], offsets*sign)
        top = photo(*xy.reshape(-1, 2).T).reshape(grade.shape) - grade
        # A low barrier can interrupt the elevated return. Never span
        # a drop, an open median or a mapped pavement to the next lane.
        valid = (top > -.4) & (top < 1.) & on_road(xy)
        clear = valid.reshape(len(use), 3, -1).all(axis=1)
        width = (np.logical_and.accumulate(clear, axis=1)*offsets).max(axis=1)
        spans.append(np.minimum(width, np.maximum(np.r_[0., width[:-1]], np.r_[width[1:], 0.])))
    for i, right, left in zip(use, *spans):
        edge.setdefault('aprons', {})[i] = (0, float(right), float(left))


def approach_lane(lane, apron, limits):
    """Merge a displaced lane and any flare without shortening either."""
    if not apron:
        return lane
    side, *pair = apron
    reaches = dict([lane] if lane else [])
    for direction, reach in zip((side, 1-side), pair):
        if limits[direction] is not None and limits[direction] < reach:
            reaches[direction] = max(reaches.get(direction, 0), reach)
    if reaches:
        return [min(reaches), *[reaches[k] for k in sorted(reaches)]]


def landing_aprons(m, tiles, roads, ground, photo):
    """Check the original surveyed asphalt before infilling road polygons.

    At skew abutments a near kerb can flare over the final two sections.
    A bridge survey can support a longer run on both sides of a ramp.
    """
    decks = {e[k] for e in roads for k, span in [('u', e['spans'][0]), ('v', e['spans'][-1])] if span[2] > 0}
    streets = {}

    def on_road(xy):
        keys = {m.tile_of(*p) for p in xy.reshape(-1, 2)}
        if not keys <= tiles.keys():
            return False
        for key in keys:
            if key not in streets:
                layers = tiles[key]['roads']
                paving = polygons([p for k in ('pavement', 'pavement_asphalt') for p in layers.get(k, [])])
                streets[key] = polygons(layers.get('road', [])).difference(paving)
        patch = s.union_all([streets[k] for k in sorted(keys)])
        return s.contains_xy(patch, *xy.reshape(-1, 2).T).reshape(xy.shape[:2])

    for edge in roads:
        if 'rampDeck' in edge:
            if not any(z for _, _, z in edge['spans']):
                ramp_apron(edge, on_road, photo)
            continue
        lane = shifted_lane(edge)
        if not lane or any(z for _, _, z in edge['spans']) or len(edge['parts']) < 4:
            continue
        side = 1 - lane[0]
        kerb, half = edge['kerb'][side], edge['width']/2
        if not 1.5 < kerb <= half:
            continue
        outer = min(max(edge['kerb']), kerb + 2, half + 3)
        offsets = np.arange(kerb - .25, outer + .001, .25)
        if len(offsets) < 4:
            continue
        for key, step in [('u', 1), ('v', -1)]:
            if edge[key] not in decks:
                continue
            indices = range(len(edge['parts']))[::step][:2]
            parts = np.array([edge['parts'][j] for j in indices])
            xy, grade = apron_grid(parts, (1-2*side)*offsets)
            lower = ground(*xy.reshape(-1, 2).T).reshape(grade.shape) - grade
            if not np.all(lower[:, 0] < -.9):
                continue
            top = photo(*xy.reshape(-1, 2).T).reshape(grade.shape) - grade
            keep = ((abs(top) < .4) & (lower < .6) & on_road(xy)).all(axis=0)
            run = np.logical_and.accumulate(keep).sum()
            if run >= 4:
                for j in indices:
                    edge.setdefault('aprons', {})[j] = (side, round(float(offsets[run-1]), 2))


def measured_span(edge):
    if (not edge.get('deck') or edge.get('oneway') or not edge.get('kerb')
            or edge.get('surface') not in (None, 'asphalt', 'concrete', 'paved')):
        return False
    # The routing width can omit cycle lanes and shoulders. Require
    # evidence on both sides, independent of a flare at just one end.
    if min(edge['kerb']) <= edge['width'] / 2:
        return False
    spans = edge['spans']
    return len(spans) == 1 and spans[0][2] > 0


def section(edge, xy):
    start, end = np.asarray(edge['deck'], dtype=float)
    axis = end[:2] - start[:2]
    length2 = axis @ axis
    if length2 < 1:
        return
    tangent = np.gradient(xy, axis=0)
    norm = np.linalg.norm(tangent, axis=1)
    if norm.min() < 1e-6:
        return
    right = tangent[:, ::-1] * [1, -1] / norm[:, None]
    fraction = np.clip((xy - start[:2]) @ axis / length2, 0, 1)
    widths = start[2:] + fraction[:, None] * (end[2:] - start[2:])
    return right, widths


def reserve(edge, centres, request, landings=(), at_grade=()):
    if at_grade and divided_span(edge):
        for key, (x, y) in [('u', centres[0]), ('v', centres[-1])]:
            if edge[key] in at_grade:
                request.rectangle((x, y, x, y), LANDING / 2 + edge['width'] / 2 + 1)
    # The solver can shift the usable shoulder out to the far kerb
    # on either approach. Reserve the full transverse scan at the ends.
    lane = shifted_lane(edge)
    if lane and landings and not any(z for _, _, z in edge['spans']):
        points = np.asarray(centres)
        for key, tip in [('u', points[0]), ('v', points[-1])]:
            if edge[key] in landings:
                for x, y in points[np.linalg.norm(points-tip, axis=1) < LANDING + 2]:
                    request.rectangle((x, y, x, y), max(lane[2] + 2, edge['width']/2 + 3))
    if measured_span(edge):
        radius = max(max(p[2:]) for p in edge['deck']) + 4
        for x, y in centres:
            request.rectangle((x, y, x, y), radius)


def support_fractions(xy, right, widths, height, photo):
    # The outer controls sit just inside the kerbs. A raised vehicle
    # or a crossing above a short part of the span can occlude them.
    offsets = np.stack([.65 * widths, widths - .45, widths + .5, widths + 1.5], axis=2)
    offsets *= np.array([1., -1.])[None, :, None]
    sites = xy[:, None, None] + right[:, None, None] * offsets[..., None]
    top = photo(*sites.reshape(-1, 2).T).reshape(offsets.shape)
    delta = top - height[:, None, None]
    support = (np.abs(delta) < .55).mean(axis=0)
    # A short obstruction above the deck is common. A continuous view of
    # a lower floor through an alleged lane is evidence against that width.
    stations = np.r_[0, np.cumsum(np.linalg.norm(np.diff(xy, axis=0), axis=1))]
    for r, k in zip(*np.where((delta < -1.5).any(axis=0))):
        falling = delta[:, r, k] < -1.5
        starts, = np.nonzero(falling & ~np.r_[False, falling[:-1]])
        ends, = np.nonzero(falling & ~np.r_[falling[1:], False])
        if np.any(stations[ends] - stations[starts] >= 4):
            support[r, k] = 0
    return support


def profile(edge, photo):
    """Test both sides against the through grade, then look for flat pavements."""
    parts = edge['parts']
    xy = np.array([p[2:4] for p in parts] + [parts[-1][6:8]])
    frame = section(edge, xy)
    if frame is None:
        return
    right, widths = frame
    height = np.array([p[4] for p in parts] + [parts[-1][8]]) / 100
    support = support_fractions(xy, right, widths, height, photo)
    # A junction can flare on just one bank. On an unsupported side try
    # only the width common to both approaches, with the same evidence test.
    narrow = support[:, :2].min(axis=1) < .8
    if narrow.any():
        widths[:, narrow] = np.asarray(edge['kerb'])[narrow]
        support = support_fractions(xy, right, widths, height, photo)
        if support[:, :2].min() < .8:
            return
    # A wider plane can smooth existing pavement. Never use these
    # outside probes to extend the physical bridge or its asphalt.
    apron = np.cumprod(support[:, 2:] >= .8, axis=1) @ [.5, 1.]
    return .5 * (widths[:-1] + widths[1:]) + apron, narrow


def deck_carriageways(roads, photo=None):
    """Interpolate the two surveyed kerb pairs before cutting the deck into tiles."""
    beds = defaultdict(list)
    for edge in roads:
        if not measured_span(edge):
            continue
        if photo is not None:
            measured = profile(edge, photo)
            if measured is None:
                continue
            reach, narrow = measured
        for a, b, level in edge['spans']:
            if b <= a:
                continue
            xy = s.get_coordinates(substring(edge['axis'], a, b))
            frame = section(edge, xy)
            if frame is None:
                continue
            right, widths = frame
            if photo is not None:
                widths[:, narrow] = np.asarray(edge['kerb'])[narrow]
            kerb = xy + right * widths[:, :1]
            opposite = xy - right * widths[:, 1:]
            road = s.Polygon(np.vstack([kerb, opposite[::-1]]))
            if not road.is_valid or road.area <= 0:
                continue
            beds[level].append(road)
            if photo is not None:
                edge['deckReach'] = reach
                edge['measuredDeck'] = road
    return {z: s.union_all(items) for z, items in beds.items()}


def support_decks(tiles, roads):
    """Restore a missing outer lane only on the same physical span as its core."""
    blocks = list(tiles.values())
    tree = s.STRtree([s.box(*t['box']) for t in blocks])
    for edge in roads:
        if 'measuredDeck' not in edge:
            continue
        level = edge['spans'][0][2]
        for j in sorted(tree.query(edge['measuredDeck'], predicate='intersects')):
            tile = blocks[j]
            slab = next((st for st in tile.get('structures', []) if st['level'] == level), None)
            if not slab or not tile['roads'].get('bridge'):
                continue
            area = polygons(slab['polys'])
            # Never span a void between neighbouring ramps. A surface
            # crossing below can have identical XY coordinates.
            if area.intersection(edge['axis']).length < 1:
                continue
            mapped = polygons(tile['roads']['bridge'])
            wanted = mapped.intersection(edge['measuredDeck'])
            parts = [p for p in s.get_parts(wanted) if p.area and p.intersection(edge['axis']).length > .5]
            patch = s.union_all(parts).difference(area)
            if patch.area < 1:
                continue
            joined = area.union(patch)
            if joined.is_valid and area.difference(joined).area < 1e-6:
                slab['polys'] = rings(joined, precision=None)
                edge.setdefault('deckFill', {})[tile['i'], tile['j']] = patch


def notch_patch(asphalt, window, half):
    """Interpolate between the actual banks of each notch. A short
    widening outside the surveyed kerb is not part of the repair."""
    _, left, reach, right = window.bounds
    for cut in s.get_parts(window.difference(asphalt)):
        a, lo, b, hi = cut.bounds
        if (cut.area < .1 or a < .5 or b > reach - .5 or b - a > half
                or lo > half - .2 or hi < .2 - half):
            continue
        # If the void touches the edge, find the actual kerb just past
        # each corner. Keep the opposite kerb exactly as mapped.
        contacts = []
        for x in (a - .4, b + .4):
            cross = s.LineString([(x, left - .3), (x, right + .3)])
            centre = s.Point(x, 0)
            hit = next((p for p in s.get_parts(cross.intersection(asphalt)) if p.covers(centre)), None)
            if hit is None:
                break
            lower = hit.bounds[1] if lo <= left + .01 else lo
            upper = hit.bounds[3] if hi >= right - .01 else hi
            if upper <= lower:
                break
            contacts.append([(x, lower), (x, upper)])
        if len(contacts) == 2:
            yield s.Polygon(contacts[0] + contacts[1][::-1])


def approach_gaps(roads, graph, blocks, boxes):
    """Find short cuts into a through lane on an otherwise continuous bank.

    An invalid road outline split at an expansion joint can leave a
    triangular notch right across the carriageway. Fit between the two
    asphalt contacts, inside the kerbs common to the span and approach.
    The caller still excludes paving, paths and other mapped surfaces.
    """
    ends = {}
    for edge in roads:
        if 'measuredDeck' in edge:
            for key, sign in (('u', -1), ('v', 1)):
                if key in edge:
                    ends[edge[key]] = (edge, sign)
    if not ends:
        return
    branches = defaultdict(list)
    for edge in graph.values():
        for node in (edge['u'], edge['v']):
            if node in ends:
                branches[node].append(edge)
    for node, (span, sign) in ends.items():
        if len(branches[node]) != 2:
            continue
        edge = next((e for e in branches[node] if e['id'] != span['id']), None)
        if (not edge or not edge.get('kerb') or not all(edge['kerb'])
                or edge['hw'] != span['hw'] or edge.get('oneway')
                or edge.get('surface') not in (None, 'asphalt', 'paved', 'concrete')
                or len(edge['spans']) != 1 or edge['spans'][0][2]):
            continue
        direction = 1 if edge['u'] == node else -1
        origin, tip = np.asarray(edge['pts'][::direction][:2], dtype=float)
        delta = tip - origin
        length = np.linalg.norm(delta)
        if length < 5:
            continue
        along = delta / length
        back = np.asarray(span['axis'].coords[::-sign][1]) - origin
        if back @ along >= -.96 * np.linalg.norm(back):
            continue
        right, left = np.minimum(edge['kerb'][::direction], span['kerb'][::sign])
        half = edge['width'] / 2
        if min(right, left) < half:
            continue
        axes = np.column_stack((along, along[::-1] * [1, -1]))
        reach = min(length, 2 * edge['width'])
        window = s.box(0, -left + .15, reach, right - .15)
        footprint = s.transform(window, lambda p: p @ axes.T + origin)
        tiles = boxes.query(footprint, predicate='intersects')
        ground = polygons([p for i in tiles for p in blocks[i]['roads'].get('road', [])])
        asphalt = s.transform(ground, lambda p: (p - origin) @ axes)
        for patch in notch_patch(asphalt, window, half):
            yield s.transform(patch, lambda p: p @ axes.T + origin)


def walking_margins(tiles, roads, slabs):
    """Keep people beside the traffic on an undivided elevated street.

    The walking graph repeats the nominal traffic width, without the
    survey on the drive graph. Transfer only the common, supported
    shoulder on an exact match, including reverse and tiled copies.
    """
    available = {}
    for edge in roads:
        if 'measuredDeck' not in edge or 'u' not in edge or 'v' not in edge:
            continue
        width = min(edge['kerb'])
        if width < edge['width'] / 2 + 1.4:
            continue
        level = edge['spans'][0][2]
        # A clipped corner, interrupted survey or adjacent span can
        # make the nominal width unsafe, even with agreement at both ends.
        axis = edge['axis']
        # Leave room for a pedestrian and the rounding of independently
        # clipped survey lines at the two ends of the street.
        strip = axis.buffer(width - .2, cap_style='flat').buffer(-.1)
        slab = slabs.get(level)
        if strip.is_empty or slab is None or not edge['measuredDeck'].covers(strip):
            continue
        if not strip.difference(slab).is_empty:
            continue
        key = (level, frozenset((edge['u'], edge['v'])), axis.normalize().wkb)
        available[key] = width
    if not available:
        return
    for tile in tiles.values():
        for way in tile.get('walk', []):
            if (way.get('level', 0) <= 0 or way.get('levels') or not way.get('bridge')
                    or not way.get('width') or len(way.get('pts', [])) < 2):
                continue
            key = (way['level'], frozenset((way['u'], way['v'])), s.LineString(way['pts']).normalize().wkb)
            width = available.get(key, 0)
            if width >= way['width'] / 2 + 1.4:
                way['deckMargin'] = width
