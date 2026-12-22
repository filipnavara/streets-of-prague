"""Fit the surveyed transport network in a separate scene.mjs --map overlay."""

import argparse
import json
import subprocess
from collections import Counter, defaultdict
from itertools import islice
from pathlib import Path
from tempfile import TemporaryDirectory

import ipr_lidar
import numpy as np
import shapely as s
from pyproj import Transformer
from road_height_sources import DATA, LIDAR, Map, mesh_raster
from scipy.ndimage import map_coordinates
from scipy.sparse import coo_matrix
from scipy.sparse.linalg import spsolve
from shapely import LineString, box
from terrain_access import fit_rail_beds, fit_rails
from terrain_bridge_paths import bridge_paths, request_paths, sample_spans
from terrain_path_pads import fit_pads, request_pads
from terrain_bridge_stairs import bridge_stairs
from terrain_covered_roads import covered_profiles, lower_samples
from terrain_covered_walks import crossings as walk_crossings, fit_walks
from terrain_network import solve_network
from terrain_pedestrian_tunnels import fit_canopies, fit_landings, open_links, short_passage
from terrain_quays import fit_quays, fit_underpasses, join_stair_walls, shore_lines
from terrain_quay_bridges import join_quay_bridges
from terrain_quay_stairs import join_quay_sides, join_quay_turns, quay_railings
from terrain_rail_clearance import clear_railway, crossing_roofs
from terrain_shores import fit_shores, request_shores
from terrain_stair_grades import mesh_grades
from terrain_stair_landings import mesh_samples
from terrain_stairs import fit_steps
from terrain_survey import RAILINGS, survey_lines
from terrain_terrace_joins import fit_joins, joints
from terrain_crossings import by_tile, fit_surfaces, layer_spans
from terrain_edges import join_slabs, kerb_halo, kerb_joins, polygons
from terrain_passages import garage_ramps, passages, stair_entrances, tram_links

MAX_CROSSFALL = 0.035
OUTER_TRACK = 0.8
KERB_REACH = 0.63  # RoadGrade extends support from the fitted track to the kerb.


def survey_tracks(edge):
    line = edge.get('axis')
    if line is None:
        line = LineString(edge['pts'])
    n = max(2, int(np.ceil(line.length / 2)))
    distance = np.linspace(0, line.length, n + 1)
    p = s.get_coordinates(s.line_interpolate_point(line, distance))
    tangent = np.gradient(p, axis=0)
    tangent /= np.maximum(1e-8, np.linalg.norm(tangent, axis=1)[:, None])
    right = tangent[:, ::-1] * [1, -1]
    offsets = edge['width'] / 2 * OUTER_TRACK * np.array([-1, -0.5, 0, 0.5, 1])
    xy = p[:, None] + right[:, None] * offsets[None, :, None]
    return distance, p, offsets, xy.reshape(-1, 2).T


def fork_crossfall(arms, banks):
    """Constrain the transverse gradient at a nearly parallel bridge fork.

    The three longitudinal grades alone barely constrain the crossfall.
    Use a bank measured on both broad arms, in their outward frames.
    """
    if len(arms) != 3 or len(banks) != 3:
        return
    turn, i, j = sorted(range(3), key=lambda k: banks[k][3])
    if banks[turn][3] == banks[i][3] or banks[i][1] == banks[j][1]:
        return
    a, b = arms[i][1], arms[j][1]
    if a @ b > -.95 or abs(arms[turn][1] @ a) < .9:
        return
    left, right = banks[i][2], banks[j][2]
    bank = (left - right) / 2
    if left * right >= 0 or abs(left + right) > .015 or abs(bank) < .01:
        return
    axis = (a - b) / np.linalg.norm(a - b)
    return axis[::-1] * [1, -1], bank


def solve(edges, lidar, *, shoulders=False, condensed=False):
    """Fit height and crossfall to five scan tracks. One unknown per shared node."""
    runs, sections = [], []
    observations, penalties = [], []
    degree = Counter(e[k] for e in edges for k in ('u', 'v'))
    nodes = {key:i for i,key in enumerate(degree)}
    count = len(nodes)
    ends = defaultdict(list)
    widest = defaultdict(float)
    for edge in edges:
        for node in (edge['u'], edge['v']):
            widest[node] = max(widest[node], edge['width'])
    for edge in edges:
        if edge['bridge'] or edge.get('level') or edge.get('levels'):
            raise ValueError(f"Only single-level ground edges supported: {edge['id']}")
        distance, p, offsets, xy = survey_tracks(edge)
        n = len(distance) - 1
        half = edge['width'] / 2
        scan = edge.get('sample', lidar)(*xy).reshape(n + 1, -1)
        ids = [nodes[edge['u']], *range(count, count+n-1), nodes[edge['v']]]
        count += n-1
        ds = distance[1]
        weight = np.ones(n + 1)
        for key, i, j in [(edge['u'], 0, 1), (edge['v'], n, n - 1)]:
            if degree[key] == 1:
                weight = np.minimum(weight, np.abs(distance - distance[i]) / 15)
            else:
                ends[key].append((ids[j], (p[j] - p[i]) / ds, ds))
        # Extend only the fitted plane. Sample the original lane width.
        half -= KERB_REACH
        if shoulders:
            half += min(2.45, 0.22 * edge['width'])
        if shoulders and not edge.get('oneway'):
            # A narrow turning lane shares the through carriageway at
            # each end. Let its own crossfall take over outside the lanes.
            for i, key in [(0, 'u'), (-1, 'v')]:
                if widest[edge[key]] >= 2 * edge['width']:
                    t = np.clip((abs(distance - distance[i]) - 5) / 6, 0, 1)
                    weight *= t * t * (3 - 2 * t)
        runs.append((p, half, ids, weight))
        if condensed:
            sections.append((scan, offsets, ds, ids))
            continue
        for i, a in enumerate(ids):
            for offset, z in zip(offsets, scan[i]):
                if np.isfinite(z):
                    observations.append(({2 * a: 1, 2 * a + 1: offset}, z))
            # A node with several incident directions has no unique lateral axis.
            penalties.append(({2 * a + 1: 100 if i in (0, n) else 4}, 0))
            if i:
                b = ids[i - 1]
                penalties.append(({2 * a + 1: 15, 2 * b + 1: -15}, 0))
            if 0 < i < n:
                k = 100 / ds**2
                penalties.append(({2 * ids[i - 1]: k, 2 * a: -2 * k, 2 * ids[i + 1]: k}, 0))
    # Continue grade along the through road, without forcing a turn to share it.
    for key, arms in ends.items():
        for i, (a, u, da) in enumerate(arms):
            for b, v, db in arms[:i]:
                if u @ v < -0.8:
                    penalties.append(({2 * a: 50 / da, 2 * b: 50 / db, 2 * nodes[key]: -50 / da - 50 / db}, 0))
    if condensed:
        x = solve_network(sections, penalties, count)
        sections.clear()
    else:
        if not observations:
            raise ValueError("No survey samples")
        rows = observations + penalties
        r, c, data = zip(*((i, j, v) for i, (row, _) in enumerate(rows) for j, v in row.items()))
        A = coo_matrix((data, (r, c)), shape=(len(rows), count * 2)).tocsr()
        y = np.array([z for _, z in rows])
        w = np.ones(len(rows))
        for _ in range(8):
            normal = A.T @ A.multiply(w[:, None])
            x = spsolve(normal, A.T @ (w * y))
            residual = np.abs((A @ x - y)[: len(observations)])
            w[: len(observations)] = 0.10 / np.maximum(0.10, residual)
        if not np.isfinite(x).all():
            raise ValueError('Unconstrained network')
    # A two-arm approach and deck may be digitised in opposite directions.
    # Their shared node is pinned towards zero crossfall in the solve. Where
    # both sides bank the same way, carry that bank through the level change.
    # Use outward tangents so reversing either graph edge preserves the fit.
    banks = defaultdict(list)
    for edge, (_, _, ids, _) in zip(edges, runs):
        spans = edge.get('spans')
        if not spans or len(ids) < 7:
            continue
        for key, direction, span in [('u', 1, spans[0]), ('v', -1, spans[-1])]:
            node = edge[key]
            if degree[node] in (2, 3):
                away = ids[::direction]
                slope = direction * x[2 * away[3] + 1]
                banks[node].append((away[1], span[2], np.clip(slope, -.035, .035), edge['width']))
    continuous = {}
    for key, sides in banks.items():
        if degree[key] != 2 or len(sides) != 2 or sides[0][1] == sides[1][1]:
            continue
        (_, a, _), (_, b, _) = ends[key]
        if a @ b >= -0.8 or sides[0][2] * sides[1][2] >= 0:
            continue
        for i, (adjacent, _, slope, _) in enumerate(sides):
            continuous[nodes[key], adjacent] = (slope - sides[1 - i][2]) / 2
    # The arms of a junction share a height but have different lateral
    # axes. Recover a common gradient and project it onto each arm,
    # easing back to surveyed crossfall.
    gradients = {}
    for key, arms in ends.items():
        if len(arms) < 3:
            continue
        node = nodes[key]
        directions = [u for _, u, _ in arms]
        grades = [(x[2 * a] - x[2 * node]) / ds for a, _, ds in arms]
        bank = fork_crossfall(arms, banks.get(key, ()))
        if bank is not None:
            directions.append(bank[0])
            grades.append(bank[1])
        gradient, _, rank, _ = np.linalg.lstsq(directions, grades, rcond=0.1)
        if rank == 2:
            gradients[node] = gradient
    for p, half, ids, weight in runs:
        cross = x[2 * np.array(ids) + 1].copy()
        for i, j in [(0, 1), (-1, -2)]:
            bank = continuous.get((ids[i], ids[j]))
            if bank is not None:
                outward = cross[::1 if i == 0 else -1]
                outward[:3] = np.linspace(bank if i == 0 else -bank, outward[3], 4)[:3]
                continue
            if ids[i] not in gradients:
                continue
            tangent = (p[j] - p[i]) * (1 if i == 0 else -1)
            right = tangent[::-1] * [1, -1] / max(1e-8, np.linalg.norm(tangent))
            slope = np.clip(gradients[ids[i]] @ right, -MAX_CROSSFALL, MAX_CROSSFALL)
            t = np.minimum(1, np.abs(np.arange(len(p)) - (0 if i == 0 else len(p) - 1)) / min(4, (len(p) - 1) / 2))
            cross += (slope - cross) * (1 - t * t * (3 - 2 * t))

        stations = np.column_stack((
            p.round(3), (x[2 * np.asarray(ids)] * 100).round(2),
            (np.clip(cross, -MAX_CROSSFALL, MAX_CROSSFALL) * 1000).round(2),
        )).tolist()
        votes = (weight * 100).round(2).tolist()
        for i, (a, b) in enumerate(zip(stations, stations[1:])):
            yield [0, half, *a, *b, votes[i], votes[i + 1]]


def windows(m, regions, cache, cached_only):
    """Rasterise each survey window once. The cache is optional and outside map data."""
    transform = Transformer.from_crs('EPSG:4326', m.local, always_xy=True)
    survey = []
    for lat, lon, radius in sorted(set(map(tuple, regions))):
        if not (0 < radius <= 1000):
            raise ValueError('Use local survey windows of at most 1 km radius')
        x, y = transform.transform(lon, lat)
        r = radius + 45
        path = cache / f'{lat}_{lon}_{r}.npz' if cache else None
        if path and path.is_file():
            with np.load(path) as data:
                a, b, z = (data[k] for k in ('x', 'y', 'z'))
        else:
            a, b, z, *_ = mesh_raster(m, (x - r, y - r, x + r, y + r), cached_only=cached_only)
            if path:
                path.parent.mkdir(exist_ok=True, parents=True)
                # A partial offline raster must never hide later downloads.
                if not cached_only:
                    np.savez(path, x=a, y=b, z=z)
        print('photo', lat, lon, round(np.isfinite(z).mean(), 3), flush=True)
        survey.append((s.Point(x, y).buffer(radius), a, b, np.nan_to_num(z, nan=-9999)))

    def sample(x, y):
        out = np.full(x.shape, np.nan)
        for _, a, b, z in survey:
            i, j = (x - a) * 4, (y - b) * 4
            active = (i >= 0) & (i < z.shape[1] - 1) & (j >= 0) & (j < z.shape[0] - 1)
            if active.any():
                out[active] = map_coordinates(z, [j[active], i[active]], order=1)
        return np.where(out > 0, out, np.nan)

    return s.union_all([window for window, *_ in survey]), sample


def nearby(m, region):
    for poly in s.get_parts(region):
        x, y, u, v = poly.bounds
        i, j = m.tile_of(x, y)
        k, l = m.tile_of(u, v)
        for col in range(i, k + 1):
            for row in range(j, l + 1):
                tile = m.tile(col, row)
                if tile and poly.intersects(box(*tile['box'])):
                    yield (col, row), tile


def discover(tiles, region):
    """Collapse reverse graph copies and tile replicas. Keep parallel carriageways."""
    graph = {}
    seen = set()
    edges = {e['id']: e for t in tiles.values() for e in t['drive']}
    for key, edge in sorted(edges.items()):
        if edge['hw'] in ('service', 'track') or edge['width'] < 2:
            continue
        axis = LineString(edge['pts'])
        if axis.length < 0.1 or not region.intersects(axis):
            continue
        signature = (frozenset((edge['u'], edge['v'])), axis.normalize().wkb)
        if signature in seen:
            continue
        seen.add(signature)
        graph[key] = dict(edge, axis=axis, spans=layer_spans(edge, axis))
    return graph


def consensus(bare, photo, floor, elevated, covered):
    """Never use a rooftop for a buried road or the valley floor for a bridge."""
    # The lattice disambiguates coarse layers. Prefer the actual scan for height.
    visible = np.isfinite(photo) & (abs(photo - floor) < 2.5)
    upper = np.where(visible, photo, floor)
    ground = np.where(visible & (abs(bare - floor) > 0.65), photo, bare)
    return np.where(covered, bare, np.where(elevated, upper, ground))


def continuous_grade(z, good, step):
    """Keep the first unbroken run of agreeing wheel tracks.

    An isolated *high* return between matching neighbours can be a
    crossbar. A hole, a low return or a longer obstruction stops the fit.
    """
    h, valid = z.copy(), good.copy()
    limit = .12*step + .10
    high = ((h[1:-1] > np.maximum(h[:-2], h[2:]) + limit) &
            (abs(h[:-2] - h[2:]) < 2*limit) & valid[:-2] & valid[2:])
    i = np.flatnonzero(high) + 1
    h[i] = (h[i-1] + h[i+1]) / 2
    valid[i] = True
    valid[1:] &= np.abs(np.diff(h)) <= limit
    return h, np.logical_and.accumulate(valid)


def deck_approach(m, lidar, d, xy, z, good, sign):
    """Find the last surveyed deck before a lattice descends too early.

    Start at the junction and follow a continuous, raised carriageway
    inland along the bridge. A sign gantry can hide one cross section.
    Never bridge a missing end, a low return or a sustained obstruction.
    """
    order = np.arange(len(d))[::sign]
    take = order[abs(d[order] - d[order[0]]) <= 45]
    if len(take) < 5 or not good[take[0]]:
        return
    p = xy[take]
    h, valid = continuous_grade(z[take], good[take], d[1])
    raised = h - lidar(*p.T) > 1.5
    supported = np.logical_and.accumulate(valid & raised)
    if not supported[0]:
        return
    match = supported & (abs(m.heights(*p.T, top=True) - h) < 1.25)
    anchors = np.flatnonzero(match[:-2] & match[1:-1] & match[2:])
    if not len(anchors):
        return
    stop = anchors[0]+3
    return d[take[:stop]][::sign], h[:stop][::sign]


def deck_return(lidar, d, xy, z, good, sign, height):
    """Continue a confirmed high link to its measured return to ground."""
    order = np.arange(len(d))[::sign]
    take = order[abs(d[order] - d[order[0]]) <= 65]
    if len(take) < 5 or not good[take[0]] or abs(z[take[0]] - height) > .3:
        return
    h, valid = continuous_grade(z[take], good[take], d[1])
    gap = h - lidar(*xy[take].T)
    if gap[0] < 1.5:
        return
    # A crossing road may approach the same height from below. Require
    # the ramp itself to descend and settle onto the bare ground.
    landed = valid & (abs(gap) < .15) & (height - h > 1.)
    ends = np.flatnonzero(landed[:-2] & landed[1:-1] & landed[2:])
    if not len(ends) or np.any(gap[:ends[0]] < -.35):
        return
    stop = ends[0] + 3
    return d[take[:stop]][::sign], h[:stop][::sign]


def raised_junctions(m, roads, nodes, lidar, photo, *, planning=False):
    """Trace a visible raised carriageway through short junction links.

    A ground graph edge can still be on a high abutment. A high return
    alone is ambiguous (trees, roof, overpass). Follow only a continuous
    five-track grade from a separately confirmed, connected upper deck.
    """
    from heapq import heappop, heappush

    incident = defaultdict(list)
    for edge in roads:
        if edge['axis'].length <= 65 and not edge.get('underpasses'):
            incident[edge['u']].append((edge, 1))
            incident[edge['v']].append((edge, -1))
    # Bound both the survey and the walk along the network. A previously
    # visited point at a fork may be closer via a different approach.
    starts = {u for u in nodes if nodes[u] and any(
        all(level == 0 for _, _, level in e['spans']) for e, _ in incident[u])}
    if not starts:
        return {}
    ends = set(starts)
    for u in starts:
        for edge, sign in incident[u]:
            if all(level > 0 for _, _, level in edge['spans']):
                ends.add(edge['v' if sign == 1 else 'u'])
    samples = {}

    def surface(edge):
        if edge['id'] not in samples:
            d, xy, _, pts = survey_tracks(edge)
            heights = photo(*pts).reshape(len(d), -1)
            z = np.median(heights, axis=1)
            good = (abs(heights-z[:, None]) < .25).sum(axis=1) >= 3
            samples[edge['id']] = d, xy, z, good
        return samples[edge['id']]

    heap, best, approaches = [], {}, {}
    for edge in roads:
        for side, sign, span in [('u', 1, edge['spans'][0]), ('v', -1, edge['spans'][-1])]:
            u = edge[side]
            if span[2] <= 0 or u not in ends:
                continue
            if planning:
                # The ordinary deck query already reserves its five tracks.
                heappush(heap, (0., u, 0.))
                continue
            d, xy, z, good = surface(edge)
            sel = slice(None, None, sign)
            points, h = xy[sel][:4], z[sel][:4]
            if not good[sel][:len(h)].all() or np.max(abs(np.diff(h))) > .12*d[1] + .10:
                continue
            agrees = abs(m.heights(*points.T, top=True) - h) < 1.25
            if np.count_nonzero(agrees & (h - lidar(*points.T) > 1.5)) >= 2:
                heappush(heap, (0., u, h[0]))
            elif (edge['hw'].endswith('_link') and all(level > 0 for _, _, level in edge['spans'])
                  and any(e['hw'].endswith('_link') and not any(l for _, _, l in e['spans'])
                          for e, _ in incident[u])):
                profile = deck_approach(m, lidar, d, xy, z, good, sign)
                if profile is not None:
                    approaches[u] = edge['id'], profile
                    heappush(heap, (0., u, h[0]))

    raised = {}
    while heap:
        distance, u, height = heappop(heap)
        if distance >= best.get(u, np.inf):
            continue
        best[u] = distance
        for edge, sign in incident[u]:
            length = distance + edge['axis'].length
            if length > 65 or edge['id'] in raised:
                continue
            d, xy, z, good = surface(edge)
            v = edge['v' if sign == 1 else 'u']
            if not planning:
                if (not good.all() or abs(z[::sign][0] - height) > .3 or
                        np.max(abs(np.diff(z))) > .12*d[1] + .10):
                    continue
                gap = z - lidar(*xy.T)
                if np.min(gap) < -.45 or np.median(gap) < 1.5:
                    continue
                heappush(heap, (length, v, z[::sign][-1]))
            else:
                heappush(heap, (length, v, 0.))
            raised[edge['id']] = d, z
    for u, (key, profile) in approaches.items():
        # A high return over a bridge end alone is ambiguous. Require
        # corroboration along the adjoining, otherwise ground-level link.
        if any(e['id'] in raised and e['hw'].endswith('_link') and not any(l for _, _, l in e['spans'])
               for e, _ in incident[u]):
            raised[key] = profile
    if not raised:
        return raised
    # A descending ramp can be split again before it meets the ground.
    # Follow one unbranched link only. Do not start a second graph walk
    # or transfer the upper scan across a fork or a covered road.
    links = {u: [] for u in best}
    for edge in roads:
        for key, sign in [('u', 1), ('v', -1)]:
            if edge[key] in links:
                links[edge[key]].append((edge, sign))
    returns = {}
    for pair in links.values():
        if len(pair) != 2 or any(
                not e['hw'].endswith('_link') or e.get('underpasses') or any(l for _, _, l in e['spans'])
                for e, _ in pair):
            continue
        (prior, direction), (edge, sign) = sorted(pair, key=lambda p: p[0]['id'] not in raised)
        if planning:
            # Either link can prove to be the descent. Reserve the full
            # width of the wider slab, including its half-metre apron.
            width = max(prior['width'], edge['width'])
            for road, _ in pair:
                _, xy, _, _ = survey_tracks(road)
                for a, b in zip(xy, xy[1:]):
                    photo.rectangle((*np.minimum(a, b), *np.maximum(a, b)), width/2 + 1.5)
            continue
        if prior['id'] not in raised or edge['id'] in raised:
            continue
        height = raised[prior['id']][1][::direction][0]
        profile = deck_return(lidar, *surface(edge), sign, height)
        if profile is not None:
            returns[edge['id']] = profile
    return raised | returns


def ramp_surveys(m, roads, nodes, lidar, photo):
    """Trace a bridge's surveyed top onto the start of a long approach.

    Both ground grids can already be at the foot of the wall. Require
    three connected sections on the same rising deck, corroborated by
    the bridge model, before accepting the upper photographic surface.
    """
    from structures import bridge_shapefile, deck_at, ipr_decks
    from terrain_deck_widths import LANDING

    if not hasattr(m, 'local') or not bridge_shapefile().is_file():
        return {}
    decks = None
    profiles = {}
    for edge in roads:
        if (not edge.get('oneway') or not edge['hw'].endswith('_link')
                or any(z for _, _, z in edge['spans']) or edge.get('underpasses')):
            continue
        ends = [(sign, level) for k, sign in [('u', 1), ('v', -1)] for level in nodes[edge[k]]]
        if len(ends) != 1:
            continue
        (sign, level), = ends
        d, xy, _, pts = survey_tracks(edge)
        order = np.arange(len(d))[::sign]
        use = order[abs(d[order] - d[order[0]]) <= LANDING]
        if len(use) < 4:
            continue
        tracks = pts.T.reshape(len(d), 5, 2)[use]
        h = photo(*tracks.reshape(-1, 2).T).reshape(-1, 5)
        z = np.median(h, axis=1)
        good = (abs(h - z[:, None]) < .25).sum(axis=1) >= 3
        height, valid = continuous_grade(z, good, d[1])
        valid &= height - lidar(*xy[use].T) > 1.5
        if not valid[:4].all():
            continue
        if decks is None:
            decks = ipr_decks(m.local)
        roof = [deck_at(decks, *p, value, 1, 1) for p, value in zip(xy[use], height)]
        count = np.logical_and.accumulate(valid & np.isfinite(roof)).sum()
        if count >= 4:
            run = d[use[:count]][::sign]
            profiles[edge['id']] = run, height[:count][::sign]
            edge['rampDeck'] = (run[0], run[-1], level)
    return profiles


def measurements(m, edge, lidar, photo, nodes, masks, lower=(), raised=None):
    def sample(x, y):
        bare = lidar(x, y)
        d = s.line_locate_point(edge['axis'], s.points(x, y))
        above = np.zeros(len(x), bool)
        for a, b, level in edge['spans']:
            if level > 0:
                above |= (d >= a) & (d <= b)
        floor = terrain = m.heights(x, y)
        if above.any():
            floor = terrain.copy()
            floor[above] = m.heights(x[above], y[above], top=True)
        # Keep the elevated survey on a bridge approach even where the
        # ground lattice has already dropped to the street below.
        ramp = np.zeros(len(x), bool)
        for key, dist in [('u', d), ('v', edge['axis'].length - d)]:
            if nodes[edge[key]]:
                ramp |= dist < 65
        for a, b, level in edge['spans']:
            if level > 0:
                ramp |= (d >= a - 40) & (d <= b + 40)
        covered = s.contains_xy(masks, x, y) & ~above
        # On an ordinary ground road the photo cannot enter consensus
        # when both ground sources already agree. Avoid loading the upper
        # surface (which may well be a canopy) for those queries.
        use = ~covered & (above | ramp | (abs(bare - floor) > .65))
        z = np.full(x.shape, np.nan)
        if use.any():
            z[use] = photo(x[use], y[use])
        seen = np.isfinite(z) & ~covered
        # A tree crown or roof can hide the entire span of a short
        # bridge. Do not lift an approach above both ground sources on
        # that return alone. The higher of the two sources can still
        # support a genuine elevated deck or an already rising ramp.
        # A photo survey can also predate the bridge. A return on the
        # lower carriageway is not evidence that the deck falls to it.
        below = above & (z < floor - 2.5) & (np.abs(z - terrain) < 1.25)
        prefer = seen & (above | ramp) & ~below & (z <= np.fmax(floor, bare) + 2.5)
        normal = consensus(bare, z, floor, above, covered)
        heights = np.where(prefer, z, normal)
        if raised is not None:
            # The junction may be inside the footprint of its own deck.
            # Keep its crossfall where the individual track is reliable.
            centre = np.interp(d, *raised, left=np.nan, right=np.nan)
            heights = np.where(~np.isfinite(centre) | (abs(heights - centre) < .35), heights, centre)
        return lower_samples(d, heights, lower)

    return sample


def reconcile(tiles, graph):
    """Match duplicate route slabs to a wider surveyed deck across tile cuts.

    The upper outline is clipped to each tile, while a road can continue
    for hundreds of metres. Never delete a part because just one of the
    roads on it fits wholly into that tile. Test the complete edge against
    the joined outline and update both directions, including walking copies.
    """
    deck = defaultdict(list)
    candidates = defaultdict(list)
    for tile in tiles.values():
        bridges = [(a, polygons(a['polys'])) for a in tile.get('structures', []) if a['level'] > 0]
        for slab, _ in bridges:
            lower = slab['level']
            for other, area in bridges:
                if lower >= other['level']:
                    continue
                for poly in slab['polys']:
                    foot = polygons([poly])
                    if foot.area >= .1 and foot.intersection(area).area >= .9 * foot.area:
                        candidates[lower, other['level']].append((slab, poly, foot))
        for slab, area in bridges:
            deck[slab['level']].append(area)
    if not candidates:
        return

    def signature(e, axis):
        return frozenset((e['u'], e['v'])), axis.normalize().wkb

    copies = defaultdict(list)
    for tile in tiles.values():
        for group in ('drive', 'walk'):
            for way in tile.get(group, ()):
                if way.get('level', 0) > 0 and len(way['pts']) > 1:
                    copies[signature(way, LineString(way['pts']))].append(way)

    surfaces = {level: s.STRtree(areas) for level, areas in deck.items()}
    for (lower, upper), parts in sorted(candidates.items()):
        tree = surfaces[upper]
        footprints = s.STRtree([p[2] for p in parts])
        taken, keep = set(), set()
        for edge in graph.values():
            if edge.get('level') != lower or edge.get('levels'):
                continue
            axis = edge['axis']
            candidates_at = footprints.query(axis, predicate='intersects')
            # A transverse deck can touch the duplicate at just a node.
            touched = [i for i in candidates_at if axis.intersection(footprints.geometries[i]).length > .05]
            if not len(touched):
                continue
            pieces = tree.query(axis, predicate='dwithin', distance=.5)
            if not s.union_all(tree.geometries[pieces]).buffer(.5).covers(axis):
                keep.update(touched)
                continue
            taken.update(touched)
            edge['level'] = upper
            edge['spans'] = layer_spans(edge, axis)
            for copy in copies[signature(edge, axis)]:
                if copy.get('level') == lower:
                    copy['level'] = upper
        for index in sorted(taken-keep):
            slab, poly, _ = parts[index]
            if poly in slab['polys']:
                slab['polys'].remove(poly)


def taper_forks(roads):
    """Let the wider arm carry a narrow branch through their shared apron."""
    junctions = defaultdict(list)
    for road in roads:
        kerb = road.get('kerb')
        if not kerb or min(kerb) <= 0 or any(z for _, _, z in road['spans']):
            continue
        for key, step in [('u', 1), ('v', -1)]:
            junctions[road[key]].append((road, step))
    for arms in junctions.values():
        for road, step in arms:
            # Nominal class widths can describe a two-lane road where
            # only one lane fits. The normal width taper misses these.
            width = sum(road['kerb'])
            if road.get('oneway') or width > road['width'] / 2:
                continue
            parts = road['parts']
            points = np.array([p[2:4] for p in parts] + [parts[-1][6:8]])[::step]
            for other, direction in arms:
                if sum(other['kerb']) <= width or other['width'] >= 2 * road['width']:
                    continue
                axis = other['axis']
                a, b = list(axis.coords)[::direction][:2]
                if (points[1] - points[0]) @ np.subtract(b, a) <= 0:
                    continue
                # Fade by actual separation, so a shallow fork takes longer.
                # Stop once the arms separate, even if they meet again later.
                separation = np.maximum.accumulate(s.distance(s.points(points), axis))
                # Weight by the fraction of nominal area supported by
                # the measured width. Keep full ground coverage even where
                # the branch has a low vote in the overlap.
                span = road['width'] + other['width']
                t = np.clip((separation - other['width'] / 2) / span, 0, 1)
                if separation[-1] < other['width'] / 2 + road['width']:
                    continue  # Short connector without an independent section.
                t = (t[:-1] + t[1:]) / 2
                ratio = (width / road['width']) ** 2
                vote = ratio + (1 - ratio) * t * t * (3 - 2 * t)
                road['forkWeights'] = np.minimum(road.get('forkWeights', 1), vote[::step])



def separate_banks(roads, *, batch=16000):
    """Stop extended shoulders at the kerbs between distinct hillside streets."""
    ground = [e for e in roads if all(z == 0 for _, _, z in e['spans'])]
    if not ground:
        return
    owners = np.repeat(np.arange(len(ground)), [len(e['parts']) for e in ground])
    data = np.concatenate([np.asarray(e['parts']) for e in ground])
    a, b = data[:, 2:4], data[:, 6:8]
    mid = (a + b) / 2
    tangent = b - a
    tangent /= np.maximum(1e-8, np.linalg.norm(tangent, axis=1)[:, None])
    half = np.array([e['width'] / 2 for e in ground])[owners]
    heights = (data[:, 4] + data[:, 8]) / 200
    # Pair stations across the street within half a two-metre step.
    # Check whether a shoulder reaches the other road's outer sample track.
    points = s.points(mid)
    index = s.STRtree(points)
    reach = data[:, 1] + KERB_REACH + half.max()
    overlaps = defaultdict(set)
    # Keep one index for all streets. Only the potentially large table
    # of candidate pairs is temporary, never the evidence of a shared bank.
    for start in range(0, len(points), batch):
        run = slice(start, start + batch)
        i, j = index.query(points[run], predicate='dwithin', distance=reach[run])
        i += start
        delta = mid[j] - mid[i]
        distance = np.linalg.norm(delta, axis=1)
        adjacent = (
            (distance > half[i] + half[j])
            & (distance < data[i, 1] + KERB_REACH + OUTER_TRACK * half[j])
            & (np.abs((delta * tangent[i]).sum(axis=1)) <= 1)
            & (np.abs((delta * tangent[j]).sum(axis=1)) <= 1)
            # Even the steepest permitted crossfall cannot connect these planes.
            & (np.abs(heights[i] - heights[j]) > MAX_CROSSFALL * distance)
        )
        for u, v in zip(i[adjacent], j[adjacent]):
            road, other = ground[owners[u]], ground[owners[v]]
            if {road['u'], road['v']}.isdisjoint((other['u'], other['v'])):
                overlaps[owners[u], owners[v]].add(u)
    # A single close station can be a bend. Limit the optional extension
    # uniformly along the edge to avoid a sawtooth bank.
    for index in {a for (a, _), hits in overlaps.items() if any(u + 1 in hits for u in hits)}:
        road = ground[index]
        # Retain the greater measured kerb distance so the normal bank
        # transition starts outside the wheel tracks.
        support = max(road['width'] / 2, max(road.get('kerb') or (0, 0)))
        for part in road['parts']:
            part[1] = min(part[1], support)


def road_inputs(m, graph, lidar, photo, tiles, *, planning=False):
    roads = [e for e in graph.values() if all(level >= 0 for _, _, level in e['spans']) and not e.get('tunnel')]
    nodes = defaultdict(set)
    for e in roads:
        for key, (_, _, z) in zip(('u', 'v'), (e['spans'][0], e['spans'][-1])):
            if z > 0:
                nodes[e[key]].add(z)
    masks = polygons(
        [p for t in tiles.values() for slab in t.get('structures', []) if slab['level'] > 0 for p in slab['polys']]
    )
    s.prepare(masks)
    lower = {} if planning or masks.is_empty else covered_profiles(m, graph, masks, lidar)
    for key, profiles in lower.items():
        graph[key]['underpasses'] = [(d[0], d[-1]) for d, _ in profiles]
    upper = raised_junctions(m, roads, nodes, lidar, photo, planning=planning)
    if not planning:
        for key, (d, _) in upper.items():
            graph[key]['raisedJunction'] = (d[0], d[-1])
        # Long approaches have a separately measured end. Keep their
        # lower floor and shoulder limits outside that small section.
        remaining = (e for e in roads if e['id'] not in upper)
        upper.update(ramp_surveys(m, remaining, nodes, lidar, photo))
    inputs = [
        dict(e, bridge=False, levels=None, level=0,
             sample=measurements(m, e, lidar, photo, nodes, masks, lower.get(e['id'], ()), upper.get(e['id'])))
        for e in roads
    ]
    if not inputs:
        raise ValueError('No surface roads in selection')
    return roads, inputs


def network(m, graph, lidar, photo, tiles, *, condensed=False):
    """Joined least squares system across the whole window, including deck cuts."""
    roads, inputs = road_inputs(m, graph, lidar, photo, tiles)
    fitted = solve(inputs, lidar, shoulders=True, condensed=condensed)
    for edge in roads:
        n = max(2, int(np.ceil(edge['axis'].length / 2)))
        edge['parts'] = list(islice(fitted, n))
    taper_forks(roads)
    separate_banks(roads)
    return roads


def photo_requests(m, tiles, graph, region, lidar):
    """Run the same survey queries before downloading the upper surface.

    The solve can move the landing of a flight or a ramp. Reserve their
    full possible approach lengths as well as the actual road samples.
    """
    from terrain_deck_widths import ground_ends, reserve as reserve_deck
    from terrain_passages import candidates
    from terrain_stair_landings import REACH
    from terrain_survey import Requests
    from terrain_tram_passages import request_cuttings

    request = Requests()
    request_cuttings(tiles, request)
    roads, inputs = road_inputs(m, graph, lidar, request, tiles, planning=True)
    at_grade = ground_ends(roads)
    landings = {e[key] for e in roads for key, span in [('u', e['spans'][0]), ('v', e['spans'][-1])] if span[2] > 0}
    for edge in inputs:
        _, centres, _, xy = survey_tracks(edge)
        edge['sample'](*xy)
        reserve_deck(edge, centres, request, landings, at_grade)
        if edge['hw'].endswith('_link'):
            # raised_continuation tests two additional tracks at ±1 m.
            request(*xy)
            # A wall can sit a metre outside the kerb. Reserve the
            # transverse profile through the lower bank and between stations.
            radius = max(5, edge['width'] / 2) + 5
            for x, y in centres:
                request.rectangle((x, y, x, y), radius)
    for edge in graph.values():
        if edge.get('tunnel'):
            for tip in (edge['pts'][0], edge['pts'][-1]):
                request.rectangle((*tip, *tip), 16)
    walk = {w['id']:w for t in tiles.values() for w in t['walk']}
    list(candidates(walk, roads, lidar, request))
    for _, _, line, arms, _ in open_links(walk):
        request.rectangle(line.bounds, 1)
        if short_passage(arms):
            for arm in arms:
                request.rectangle(arm.bounds, 1)
    for _, _, line, a, b in walk_crossings(tiles, walk):
        for end in (a, b):
            request.rectangle(line.interpolate(end).bounds, 7)
    list(garage_ramps(tiles, region, request))
    request_shores(tiles, request)
    for _, _, xy, *_ in joints(tiles):
        request.rectangle((*xy, *xy), 9)
    for way in walk.values():
        if way['hw'] == 'steps' and len(way['pts']) > 1 and not (way.get('tunnel') or way.get('level')):
            axis = LineString(way['pts'])
            if axis.length <= 50:
                request.rectangle(axis.bounds, 4)
    for tile in tiles.values():
        request_paths(tile, request)
        request_pads(tile, request)
        for flight in tile.get('flights', []):
            points = np.vstack([np.reshape(q[1:], (-1, 2)) for q in flight['t']])
            request.rectangle((*points.min(axis=0), *points.max(axis=0)), REACH + 2)
        for track in tile.get('rails', []):
            if track['kind'] == 'rail':
                # The clipped formation can acquire new ends. Include
                # both rails on either side of every possible station.
                path = s.segmentize(s.LineString(track['pts']), 2)
                xy = s.get_coordinates(path)
                for dx in (-2, 0, 2):
                    for dy in (-2, 0, 2):
                        request(*(xy + [dx, dy]).T)
    return request


def survey_blocks(m, bounds, size=500):
    """Cover a geographic rectangle with local square rasters, then fit one network."""
    west, south, east, north = bounds
    if not (west < east and south < north):
        raise ValueError('Expected west south east north')
    transform = Transformer.from_crs('EPSG:4326', m.local, always_xy=True)
    region = box(*transform.transform_bounds(*bounds))
    x0, y0, x1, y1 = region.bounds
    blocks = []
    for lo, hi in [(x0, x1), (y0, y1)]:
        n = int(np.ceil((hi - lo) / size))
        blocks.append((lo + hi) / 2 + size * (np.arange(n) - (n - 1) / 2))
    # windows() reads a square with 45 m of extra data on every side.
    # The circular selection masks are replaced by the full rectangle.
    centres = []
    for y in blocks[1]:
        for x in blocks[0]:
            lon, lat = transform.transform(x, y, direction='INVERSE')
            centres.append((round(lat, 9), round(lon, 9), size // 2))
    return region, centres


def build(out, regions, cache=None, cached_only=False, *, bounds=None, city=False):
    if (out / DATA.name).resolve() == DATA.resolve() or DATA.resolve() in out.resolve().parents:
        raise ValueError('Choose a separate overlay directory outside the source map')
    if (out / DATA.name / 'tiles').exists() and any((out / DATA.name / 'tiles').iterdir()):
        raise ValueError('Choose an empty overlay directory to avoid mixing map versions')
    m = Map()
    index = json.loads((DATA / 'index.json').read_text())
    if city:
        from terrain_survey import PhotoSurvey, ground_sampler

        if regions or bounds or cache is None:
            raise ValueError('Use --city with --cache and without a local region')
        region = box(-m.ox, -m.oy, index['cols'] * m.T - m.ox, index['rows'] * m.T - m.oy)
        tiles = {(i, j): m.tile(i, j) for i, j, *_ in sorted(index['tiles'])}
        if not tiles or not all(tiles.values()):
            raise ValueError('The source map is missing one or more listed tiles')
        dmr_gaps = 'ground_blocks' in index.get('terrainOptions', {})
        if not dmr_gaps:
            print('Outside the IPR scan, matching the original terrain lattice. '
                  'Rebuild the base terrain with DMR 5G for measured outskirts.', flush=True)
        lidar = ground_sampler(m, cached_only, dmr_gaps=dmr_gaps)
        print('city tiles', len(tiles), flush=True)
    elif bounds is not None:
        if regions:
            raise ValueError('Use either bounds or local windows')
        region, blocks = survey_blocks(m, bounds)
        _, photo = windows(m, blocks, cache, cached_only)
    else:
        region, photo = windows(m, regions, cache, cached_only)
    if not city:
        lidar, _ = ipr_lidar.sampler(LIDAR, m.local)
        tiles = dict(nearby(m, region.buffer(45)))
    graph = discover(tiles, region.buffer(15))
    reconcile(tiles, graph)
    roofs = list(crossing_roofs(tiles, region, DATA / 'tiles', index.get('iprRef')))
    if city:
        request = photo_requests(m, tiles, graph, region, lidar)
        for _, plan, _ in roofs:
            request.rectangle(plan.bounds, 1)
        print('photo cells', len(request.cells), flush=True)
        pieces = request.pieces(m, cached_only)
        print('mesh pieces', len(pieces), flush=True)
        photo = PhotoSurvey(m, pieces, cache)
        del request
    print('cleared railway sites', clear_railway(tiles, roofs, photo), 'of', len(roofs), flush=True)
    roads = network(m, graph, lidar, photo, tiles, condensed=True)
    print('surface edges', len(roads), 'tiles', len(tiles), flush=True)
    write_surfaces(m, tiles, roads, graph, region, lidar, photo, out)
    if city:
        print('photo samples', dict(photo.stats), flush=True)
        # A local window doesn't own the track ends beyond its boundary.
        # Only fit a network after the entire ground and all decks agree.
        if index.get('rails'):
            del graph, roads, tiles, m, lidar, photo
            write_rail_profile(out / DATA.name)


def write_rail_profile(folder):
    """Keep terminal stops and the connected grade tied to this overlay."""
    script = Path(__file__).resolve().parents[1] / 'scripts/check-rails.mjs'
    path = folder / 'index.json'
    index = json.loads((path if path.exists() else DATA / 'index.json').read_text())
    with TemporaryDirectory() as work:
        profile = Path(work) / 'profile.json'
        subprocess.run(['node', str(script), DATA.name.removesuffix('_now'), '--data', str(DATA.parent),
                        '--overlay', str(folder), '--rail-only', '--write-grades', str(profile)], check=True)
        fitted = json.loads(profile.read_text())
    if any(fitted[key] != index[key] for key in ('built', 'origin', 'tile')):
        raise ValueError('Rail profile belongs to a different source map')
    index['railProfile'] = fitted
    path.write_text(json.dumps(index, separators=(',', ':'), allow_nan=False))
    print('rail profile tiles', len(fitted['tiles']), 'stop tiles', len(fitted['stops']), flush=True)


def write_surfaces(m, tiles, roads, graph, region, lidar, photo, out):
    for (i, j), tile in tiles.items():
        for key in ((i + 1, j), (i, j + 1)):
            if key in tiles:
                join_slabs(tile, tiles[key])
    planes = fit_surfaces(m, tiles, roads, graph, region, lidar, photo)
    print('street grades', len(planes), flush=True)
    folder = out / DATA.name / 'tiles'
    folder.mkdir(parents=True, exist_ok=True)
    tram_links(m, tiles, lidar, photo)
    planes.extend(garage_ramps(tiles, region, photo))
    rail_grades = list(fit_rails(tiles, region, lidar, photo))
    print('rail grades', len(rail_grades), flush=True)
    planes.extend(passages(m, tiles, roads, lidar, photo, folder))
    shores = fit_shores(tiles, lidar, photo, folder)
    print('shore tiles', len(shores), 'heights', sum(shores.values()), flush=True)
    joins, adjusted = fit_joins(tiles, lidar, photo, folder)
    print('terrace joins', joins, 'heights', adjusted, flush=True)
    local_rails = by_tile(tiles, rail_grades)
    beds = fit_rail_beds(tiles, local_rails, lidar, folder)
    print('rail bed tiles', len(beds), 'heights', sum(beds.values()), flush=True)
    local_roads = by_tile(tiles, planes)
    for completed, ((i, j), tile) in enumerate(tiles.items(), 1):
        tile['kerbHalo'] = kerb_halo(m, tile)
        tile['kerbJoins'] = kerb_joins(m, tile, tiles)
        rails = local_rails.get((i, j))
        if rails:
            tile['railGradesV2'] = rails
        local = local_roads.get((i, j), [])
        tile['roadGrades'] = [p for p in local if not p[0]]
        # Existing hand-surveyed profiles remain the base in the fade zone.
        tile.setdefault('magistrala', []).extend(p for p in local if p[0])
        path = folder / f'{i}_{j}.json'
        path.write_text(json.dumps(tile, separators=(',', ':'), allow_nan=False))
        if completed % 1000 == 0:
            print('written tiles', completed, flush=True)

    waterfront = shore_lines(m, tiles, region)
    walls = fit_quays(m, tiles, region, lidar, photo, out, lines=waterfront)
    walks = fit_underpasses(tiles, region, lidar, out)
    walk = {w['id']: w for tile in tiles.values() for w in tile['walk']}
    covered = fit_walks(m, tiles, region, lidar, photo, out, walk=walk)
    links = list(open_links(walk))
    landings = fit_landings(m, tiles, region, lidar, photo, out, links=links)
    step_axes = [LineString(w['pts']) for w in walk.values() if w['hw'] == 'steps' and len(w['pts']) > 1
                 and not (w.get('level') or w.get('levels') or w.get('bridge') or w.get('tunnel'))]
    canopies = fit_canopies(m, tiles, region, lidar, photo, out, links)
    del walk
    for i, j in canopies.keys() | walls.keys() | walks.keys() | covered.keys() | landings.keys():
        (folder / f'{i}_{j}.json').write_text(json.dumps(tiles[i, j], separators=(',', ':'), allow_nan=False))
    (out / 'underpasses.json').write_text(json.dumps(list(walks.items()), allow_nan=False))
    (out / 'covered-walks.json').write_text(json.dumps(list(covered.items()), allow_nan=False))
    (out / 'covered-passages.json').write_text(json.dumps(list(canopies.items()), allow_nan=False))
    (out / 'tunnel-landings.json').write_text(json.dumps(list(landings.items()), allow_nan=False))
    print('quay walls', sum(map(len, walls.values())), 'underpasses', sum(map(len, walks.values())), flush=True)

    # Probe the exact surface produced by the road, rail and terrace fits.
    # This second pass touches only stair owners and their neighbours.
    mapped = []
    railings = s.STRtree(survey_lines(m, step_axes, RAILINGS, 2.5, region)['railing']) if photo is not None else None
    stairs = fit_steps(tiles, region, lidar, photo, ground=lambda ends: mesh_samples(out, DATA, ends),
                       measure_climbs=lambda paths: mesh_grades(out, DATA, paths),
                       entrance=stair_entrances(m, tiles), mapped=mapped, railings=railings)
    join_stair_walls(tiles, walls, region)
    join_quay_turns(tiles, walls, region, lidar, photo, railings)
    shore_rails = s.STRtree(waterfront['railing'])
    shore_edges = s.STRtree(waterfront['wall edge'])
    join_quay_sides(tiles, walls, region, lidar, photo, shore_rails, shore_edges)
    del waterfront
    (out / 'stairs.json').write_text(json.dumps(stairs, allow_nan=False))
    print('stairs', Counter(r['result'] for r in stairs), flush=True)
    (out / 'mapped-stairs.json').write_text(json.dumps(mapped, allow_nan=False))
    print('mapped-only stairs', Counter(r['result'] for r in mapped if not r['survey']), flush=True)
    for (i, j), tile in tiles.items():
        if (i, j) in walls or tile.get('flights') or tile.get('stairFits') or tile.get('stairHalo') or tile.get('pathMargins'):
            (folder / f'{i}_{j}.json').write_text(json.dumps(tile, separators=(',', ':'), allow_nan=False))

    # Read the completed stair heights before tying a short elevated
    # pavement to them. Never move the independent floor below the slab.
    paths = bridge_paths(tiles, region, lidar, photo, out)
    (out / 'bridge-paths.json').write_text(json.dumps(paths, allow_nan=False))
    print('bridge paths', len(paths), flush=True)
    for (i, j), tile in tiles.items():
        if tile.get('pathBridges') or any(st.get('ramps') for st in tile.get('structures', [])):
            (folder / f'{i}_{j}.json').write_text(json.dumps(tile, separators=(',', ':'), allow_nan=False))

    links = bridge_stairs(m, tiles, region, lidar, photo, out)
    (out / 'bridge-stairs.json').write_text(json.dumps(links, allow_nan=False))
    print('bridge stairs', len(links), flush=True)
    moved = join_quay_bridges(tiles, walls, shore_edges, region, lidar)
    quay_railings(tiles, walls, shore_rails)
    (out / 'quays.json').write_text(json.dumps(list(walls.items()), allow_nan=False))
    for key in {r['tile'] for r in links} | {f'{i}_{j}' for i, j in walls.keys() | moved}:
        tile = tiles[tuple(map(int, key.split('_')))]
        (folder / f'{key}.json').write_text(json.dumps(tile, separators=(',', ':'), allow_nan=False))

    # Audit the final collision surface, including stair and quay transitions.
    pads = fit_pads(tiles, region, lidar, photo, lambda queries: sample_spans(out, queries))
    (out / 'path-pads.json').write_text(json.dumps(pads, allow_nan=False))
    print('pedestrian bridge pads', len(pads), flush=True)
    for key in {r['tile'] for r in pads}:
        tile = tiles[tuple(map(int, key.split('_')))]
        (folder / f'{key}.json').write_text(json.dumps(tile, separators=(',', ':'), allow_nan=False))

    # Carried rail looks beyond a tile edge. Sample the neighbouring
    # surface after all edits, including approaches and supporting walls.
    if any(t.get('railReach') for t in tiles.values()):
        script = Path(__file__).resolve().parents[1] / 'scripts/fit-rail-reach.mjs'
        subprocess.run(['node', str(script), str(out), str(DATA)], check=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('out', type=Path)
    parser.add_argument('--regions', type=Path, help='JSON object of [latitude, longitude, radius in metres]')
    parser.add_argument('--bounds', type=float, nargs=4, metavar=('WEST', 'SOUTH', 'EAST', 'NORTH'))
    parser.add_argument('--near', type=float, nargs=3, action='append', metavar=('LAT', 'LON', 'METRES'))
    parser.add_argument('--city', action='store_true', help='Fit every listed Prague tile as a connected network')
    parser.add_argument('--cache', type=Path, help='Optional local photo raster cache')
    parser.add_argument('--cached-only', action='store_true', help='Use locally available IPR mesh pieces only')
    args = parser.parse_args()
    regions = args.near or []
    if args.regions:
        regions.extend(json.loads(args.regions.read_text()).values())
    if sum(map(bool, (regions, args.bounds, args.city))) != 1:
        parser.error('Choose --city, --bounds or local windows via --regions or --near')
    if args.city and not args.cache:
        parser.error('--city requires a directory for --cache')
    build(args.out, regions, args.cache, args.cached_only, bounds=args.bounds, city=args.city)
