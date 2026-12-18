"""Experimental ground-road network. Write only a sparse scene.mjs --map overlay."""

import argparse
import json
from collections import Counter, defaultdict
from itertools import islice
from pathlib import Path

import ipr_lidar
import numpy as np
import shapely as s
from pyproj import Transformer
from road_height_sources import DATA, LIDAR, Map, mesh_raster
from scipy.ndimage import map_coordinates
from scipy.sparse import coo_matrix
from scipy.sparse.linalg import spsolve
from shapely import LineString, box
from terrain_crossings import distribute, fit_surfaces, layer_spans
from terrain_edges import join_slabs, kerb_halo, kerb_joins, polygons
from terrain_passages import garage_ramps, passages, tram_links

MAX_CROSSFALL = 0.035
OUTER_TRACK = 0.8
KERB_REACH = 0.63  # RoadGrade extends support from the fitted track to the kerb.


def solve(edges, lidar, *, shoulders=False):
    """Fit height and crossfall to five scan tracks. One unknown per shared node."""
    nodes, runs = {}, []
    observations, penalties = [], []
    degree = Counter(e[k] for e in edges for k in ('u', 'v'))
    ends = defaultdict(list)
    widest = defaultdict(float)
    for edge in edges:
        for node in (edge['u'], edge['v']):
            widest[node] = max(widest[node], edge['width'])
    for edge in edges:
        if edge['bridge'] or edge.get('level') or edge.get('levels'):
            raise ValueError(f"Only single-level ground edges supported: {edge['id']}")
        line = LineString(edge['pts'])
        n = max(2, int(np.ceil(line.length / 2)))
        distance = np.linspace(0, line.length, n + 1)
        p = np.array([line.interpolate(s).coords[0] for s in distance])
        tangent = np.gradient(p, axis=0)
        tangent /= np.maximum(1e-8, np.linalg.norm(tangent, axis=1)[:, None])
        right = tangent[:, ::-1] * [1, -1]
        half = edge['width'] / 2
        offsets = half * OUTER_TRACK * np.array([-1, -0.5, 0, 0.5, 1])
        xy = p[:, None] + right[:, None] * offsets[None, :, None]
        scan = edge.get('sample', lidar)(*xy.reshape(-1, 2).T).reshape(n + 1, -1)
        ids = [
            nodes.setdefault(key, len(nodes))
            for key in [edge['u'], *((edge['id'], i) for i in range(1, n)), edge['v']]
        ]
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
    if not observations:
        raise ValueError("No survey samples")
    rows = observations + penalties
    r, c, data = zip(*((i, j, v) for i, (row, _) in enumerate(rows) for j, v in row.items()))
    A = coo_matrix((data, (r, c)), shape=(len(rows), len(nodes) * 2)).tocsr()
    y = np.array([z for _, z in rows])
    w = np.ones(len(rows))
    for _ in range(8):
        normal = A.T @ A.multiply(w[:, None])
        x = spsolve(normal, A.T @ (w * y))
        residual = np.abs((A @ x - y)[: len(observations)])
        w[: len(observations)] = 0.10 / np.maximum(0.10, residual)
    if not np.isfinite(x).all():
        raise ValueError('Unconstrained network')
    # The arms of a junction share a height but have different lateral
    # axes. Recover a common gradient from the incident longitudinal grades
    # and project it onto each arm, easing back to surveyed crossfall.
    gradients = {}
    for key, arms in ends.items():
        if len(arms) < 3:
            continue
        node = nodes[key]
        directions = np.array([u for _, u, _ in arms])
        grades = [(x[2 * a] - x[2 * node]) / ds for a, _, ds in arms]
        gradient, _, rank, _ = np.linalg.lstsq(directions, grades, rcond=0.1)
        if rank == 2:
            gradients[node] = gradient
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
            if degree[node] == 2:
                away = ids[::direction]
                slope = direction * x[2 * away[3] + 1]
                banks[node].append((away[1], span[2], np.clip(slope, -.035, .035)))
    continuous = {}
    for key, sides in banks.items():
        if len(sides) != 2 or sides[0][1] == sides[1][1]:
            continue
        (_, a, _), (_, b, _) = ends[key]
        if a @ b >= -0.8 or sides[0][2] * sides[1][2] >= 0:
            continue
        for i, (adjacent, _, slope) in enumerate(sides):
            continuous[nodes[key], adjacent] = (slope - sides[1 - i][2]) / 2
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

        def station(i, ids=ids, p=p, cross=cross):
            z, slope = x[2 * ids[i]], cross[i]
            return [*p[i].round(3), round(z * 100, 2), round(np.clip(slope, -MAX_CROSSFALL, MAX_CROSSFALL) * 1000, 2)]

        for i in range(len(p) - 1):
            yield [0, half, *station(i), *station(i + 1), *np.round(weight[i : i + 2] * 100, 2)]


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
        if edge['hw'] in ('service', 'track', 'living_street') or edge['width'] < 2:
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


def measurements(m, edge, lidar, photo, nodes, masks):
    def sample(x, y):
        bare = lidar(x, y)
        d = s.line_locate_point(edge['axis'], s.points(x, y))
        above = np.zeros(len(x), bool)
        for a, b, level in edge['spans']:
            if level > 0:
                above |= (d >= a) & (d <= b)
        floor = m.heights(x, y)
        floor[above] = m.heights(x[above], y[above], top=True)
        z = photo(x, y)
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
        seen = np.isfinite(z) & ~covered
        prefer = seen & (above | ramp)
        normal = consensus(bare, z, floor, above, covered)
        return np.where(prefer, z, normal)

    return sample


def reconcile(tiles, graph):
    """Collapse a duplicate route slab only when wholly on a wider surveyed span."""
    for tile in tiles.values():
        bridges = [a for a in tile.get('structures', []) if a['level'] > 0]
        for slab in bridges:
            for other in bridges:
                if slab['level'] >= other['level']:
                    continue
                area = polygons(other['polys'])
                for poly in slab['polys'][:]:
                    footprint = polygons([poly])
                    if footprint.area < 0.1 or footprint.intersection(area).area < 0.9 * footprint.area:
                        continue
                    matches = [
                        e
                        for e in graph.values()
                        if e.get('level') == slab['level']
                        and area.buffer(0.5).covers(e['axis'])
                        and e['axis'].intersects(footprint)
                    ]
                    for e in matches:
                        e['level'] = other['level']
                        e['spans'] = layer_spans(e, e['axis'])
                        for target in tiles.values():
                            for group in ('drive', 'walk'):
                                for w in target[group]:
                                    if w['id'] == e['id']:
                                        w['level'] = e['level']
                    if matches:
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



def separate_banks(roads):
    """Stop extended shoulders at the kerbs between distinct hillside streets."""
    ground = [e for e in roads if all(z == 0 for _, _, z in e['spans'])]
    if not ground:
        return
    owners, parts = zip(*((i, p) for i, e in enumerate(ground) for p in e['parts']))
    data = np.asarray(parts)
    a, b = data[:, 2:4], data[:, 6:8]
    mid = (a + b) / 2
    tangent = b - a
    tangent /= np.maximum(1e-8, np.linalg.norm(tangent, axis=1)[:, None])
    half = np.array([ground[i]['width'] / 2 for i in owners])
    heights = (data[:, 4] + data[:, 8]) / 200
    # Pair stations across the street within half a two-metre step.
    # Check whether a shoulder reaches the other road's outer sample track.
    points = s.points(mid)
    i, j = s.STRtree(points).query(points, predicate='dwithin', distance=data[:, 1] + KERB_REACH + half.max())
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
    overlaps = defaultdict(set)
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


def network(m, graph, lidar, photo, tiles):
    """Joined least squares system across the whole window, including deck cuts."""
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
    inputs = [
        dict(e, bridge=False, levels=None, level=0, sample=measurements(m, e, lidar, photo, nodes, masks))
        for e in roads
    ]
    if not inputs:
        raise ValueError('No surface roads in selection')
    fitted = solve(inputs, lidar, shoulders=True)
    for edge in roads:
        n = max(2, int(np.ceil(edge['axis'].length / 2)))
        edge['parts'] = list(islice(fitted, n))
    taper_forks(roads)
    separate_banks(roads)
    return roads


def build(out, regions, cache=None, cached_only=False):
    if (out / DATA.name).resolve() == DATA.resolve() or DATA.resolve() in out.resolve().parents:
        raise ValueError('Choose a separate overlay directory outside the source map')
    if (out / DATA.name / 'tiles').exists() and any((out / DATA.name / 'tiles').iterdir()):
        raise ValueError('Choose an empty overlay directory to avoid mixing map versions')
    m = Map()
    lidar, _ = ipr_lidar.sampler(LIDAR, m.local)
    region, photo = windows(m, regions, cache, cached_only)
    tiles = dict(nearby(m, region.buffer(45)))
    graph = discover(tiles, region.buffer(15))
    reconcile(tiles, graph)
    roads = network(m, graph, lidar, photo, tiles)
    print('surface edges', len(roads), 'tiles', len(tiles), flush=True)
    for (i, j), tile in tiles.items():
        for key in ((i + 1, j), (i, j + 1)):
            if key in tiles:
                join_slabs(tile, tiles[key])
    planes = fit_surfaces(m, tiles, roads, graph, region, lidar, photo)
    folder = out / DATA.name / 'tiles'
    folder.mkdir(parents=True, exist_ok=True)
    tram_links(m, tiles, lidar)
    planes.extend(garage_ramps(tiles, region, photo))
    planes.extend(passages(m, tiles, roads, lidar, photo, folder))
    for (i, j), tile in tiles.items():
        tile['kerbHalo'] = kerb_halo(m, tile)
        tile['kerbJoins'] = kerb_joins(m, tile, tiles)
        local = list(distribute(tile, planes))
        tile['roadGrades'] = [p for p in local if not p[0]]
        # Existing hand-surveyed profiles remain the base in the fade zone.
        tile.setdefault('magistrala', []).extend(p for p in local if p[0])
        path = folder / f'{i}_{j}.json'
        path.write_text(json.dumps(tile, separators=(',', ':'), allow_nan=False))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('out', type=Path)
    parser.add_argument('--regions', type=Path, help='JSON object of [latitude, longitude, radius in metres]')
    parser.add_argument('--near', type=float, nargs=3, action='append', metavar=('LAT', 'LON', 'METRES'))
    parser.add_argument('--cache', type=Path, help='Optional local photo raster cache')
    parser.add_argument('--cached-only', action='store_true', help='Use locally available IPR mesh pieces only')
    args = parser.parse_args()
    regions = args.near or []
    if args.regions:
        regions.extend(json.loads(args.regions.read_text()).values())
    if not regions:
        parser.error('Specify --regions or --near')
    build(args.out, regions, args.cache, args.cached_only)
