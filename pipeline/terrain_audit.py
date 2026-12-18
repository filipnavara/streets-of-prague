"""Select Prague road tests from the original map before fitting either version."""

import argparse
import json
from collections import defaultdict
from pathlib import Path

import numpy as np
import shapely as s
from pyproj import Transformer
from road_height_sources import Map
from scipy.optimize import linear_sum_assignment

SCENARIOS = Path(__file__).resolve().parents[1] / 'scenarios'
GROUPS = ['bridge', 'junction', 'hill', 'curve', 'ordinary']
HALF = 42


def options(m, centre, excluded):
    edges = {}
    i, j = m.tile_of(*centre)
    for x in range(i - 4, i + 5):
        for y in range(j - 4, j + 5):
            tile = m.tile(x, y)
            if tile:
                edges.update((e['id'], e) for e in tile['drive'])
    m._tiles.clear()
    arms = defaultdict(set)
    outgoing = defaultdict(list)
    for e in edges.values():
        arms[e['u']].add(e['v'])
        arms[e['v']].add(e['u'])
        outgoing[e['u']].append(e)

    def valid(e):
        return (
            e['hw']
            in (
                'residential',
                'tertiary',
                'secondary',
                'primary',
                'trunk',
                'unclassified',
                'primary_link',
                'trunk_link',
                'secondary_link',
            )
            and e['width'] >= 3.5
            and not e.get('tunnel')
        )

    def segments():
        for key, e in sorted(edges.items()):
            if not valid(e) or e.get('level') or e.get('bridge'):
                continue
            axis = s.LineString(e['pts'])
            if axis.length < HALF or axis.intersects(excluded):
                continue
            if e.get('levels'):
                for (d, z), (b, _) in zip(e['levels'], [*e['levels'][1:], (axis.length, 0)]):
                    if z > 0 and HALF <= d <= axis.length - HALF and b - d >= 8:
                        yield 'bridge', e, axis, d, z, [key], e['width']
                continue
            for other in outgoing[e['v']]:
                if not valid(other) or other['v'] == e['u'] or other.get('levels'):
                    continue
                z = other.get('level', 0)
                if z < 0 or (not z and len(arms[e['v']]) < 3):
                    continue
                second = s.LineString(other['pts'])
                if second.length < HALF or second.intersects(excluded):
                    continue
                if s.Point(axis.coords[-1]).distance(s.Point(second.coords[0])) > 0.02:
                    continue
                line = s.LineString([*axis.coords, *list(second.coords)[1:]])
                yield (
                    'bridge' if z else 'junction',
                    e,
                    line,
                    axis.length,
                    z,
                    [key, other['id']],
                    min(e['width'], other['width']),
                )
            if axis.length >= 2 * HALF:
                yield None, e, axis, axis.length / 2, 0, [key], e['width']

    best = {}
    for group, e, axis, d, z, ids, width in segments():
        p = axis.interpolate(d)
        dist = np.linalg.norm(np.array(p.coords[0]) - centre)
        if dist > 1000:
            continue
        xy = s.get_coordinates(s.line_interpolate_point(axis, np.linspace(d - HALF, d + HALF, 29)))
        vectors = np.diff(xy, axis=0)
        angles = np.unwrap(np.arctan2(vectors[:, 1], vectors[:, 0]))
        turn = np.degrees(np.ptp(angles))
        if turn > 75 or max(abs(np.diff(angles))) > 0.55:
            continue
        start, end = m.heights(*xy[[0, -1]].T)
        incline = abs(end - start) / (2 * HALF)
        if not np.isfinite(incline):
            continue
        if not group:
            group = 'hill' if incline >= 0.04 else 'curve' if turn >= 20 else 'ordinary'
        score = dist + 100 * (not e.get('name'))
        if group not in best or score < best[group][0]:
            best[group] = (
                score,
                {
                    'name': e.get('name') or e['hw'],
                    'kind': group,
                    'edges': ids,
                    'grade': round(float(incline), 4),
                    'turn': round(float(turn), 1),
                    'level': z,
                    'half': max(1.0, np.floor(width - 1.5) / 2),
                    'xy': xy,
                },
            )
    return best


def select(out, exclude=()):
    m = Map()
    f = Transformer.from_crs('EPSG:4326', m.local, always_xy=True)
    prior = [
        s.Point(f.transform(lon, lat)).buffer(r + 80)
        for file in ('regions', 'holdouts')
        for lat, lon, r in json.loads((SCENARIOS / f'terrain-v2-{file}.json').read_text()).values()
    ]
    # Offset a repeat audit by part of a grid cell. Reject candidate edges
    # that enter the buffer around a previous fit window.
    for folder in exclude:
        for lat, lon, radius in json.loads((folder / 'regions.json').read_text()).values():
            prior.append(s.Point(f.transform(lon, lat)).buffer(radius + 250))
    excluded = s.union_all(prior)
    cells = [
        f.transform(lon - 0.010, lat + 0.006) if exclude else f.transform(lon, lat)
        for lat in np.linspace(50.032, 50.124, 5)
        for lon in np.linspace(14.326, 14.536, 6)
    ]
    choices = [options(m, c, excluded) for c in cells]
    groups = GROUPS * 6
    rows, cols = linear_sum_assignment([[c.get(g, (1e6,))[0] for g in groups] for c in choices])
    result = []
    for i, j in zip(rows, cols):
        key = groups[j]
        if key not in choices[i]:
            raise ValueError(f'No {key} for cell {i}. Available counts {list(map(len, choices))}')
        site = choices[i][key][1]
        xy = site.pop('xy')
        lon, lat = f.transform(*xy.T, direction='INVERSE')
        points = np.round(np.array([lat, lon]).T, 8).tolist()
        result.append(dict(id=f'P{i + 1:02}', **site, line=points))
    out.mkdir(exist_ok=True, parents=True)
    (out / 'routes.json').write_text(json.dumps(result, ensure_ascii=False, indent=2))
    (out / 'regions.json').write_text(json.dumps({r['id']: [*r['line'][14], 85] for r in result}, indent=2))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('out', type=Path)
    parser.add_argument('--exclude', type=Path, action='append', default=[], help='Earlier audit directory')
    args = parser.parse_args()
    select(args.out, args.exclude)
