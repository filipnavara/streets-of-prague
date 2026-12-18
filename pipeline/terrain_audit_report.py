"""Pair measurements, classify threshold violations and generate an offline photo review."""

import argparse
import json
from html import escape
from pathlib import Path

import numpy as np
from PIL import Image
from shapely import LineString, Point


def read(path):
    return json.loads(path.read_text())


def measurements(folder):
    result = {}
    for batch in sorted(folder.glob('P*.json')):
        for row in read(batch):
            key = row['id']
            if key in result or 'error' in row or not (folder / f'{key}.jpg').exists():
                raise ValueError(f'Check {batch} at {key} {row.get("error", "")}')
            result[key] = row
    return result


def classify(route, row):
    s, d = row['scan'], row['drive']
    surface = [k for k, limit in [('rise', 0.06), ('kink', 0.025), ('cross', 0.025)] if s[k] >= limit]
    ride = []
    outside = []
    axis = LineString(np.array(route['line']) * [111320, 71500])
    for key, limit in [('lift', 0.06), ('kink', 0.06), ('bend', 0.01)]:
        if d[key] is None:
            raise ValueError(f'Missing {key} at {route["id"]}')
        if d[key] >= limit:
            ride.append(key)
            pos = Point(np.array(d[key + 'At']) * [111320, 71500])
            # Peak coordinates are rounded to six decimals for lift and five otherwise.
            if pos.distance(axis) > route['half'] + (0.08 if key == 'lift' else 0.7):
                outside.append(key)
    if not d['arrived']:
        ride.append('unfinished')
    if d['strayed'] >= 3.5:
        ride.append('deviation')
    if bool(surface) == s['pass'] or bool(ride) == d['pass']:
        raise ValueError('Scenario thresholds have changed')
    peak = {}
    if s.get('at'):
        pos = Point(np.array(s['at']) * [111320, 71500])
        peak = {'offset': axis.distance(pos), 'station': axis.project(pos)}
    return {
        'longitudinalPeak': peak,
        'scan': surface,
        'drive': ride,
        'outside': outside,
        'clean': not (surface or ride),
    }


def reference(cache, root, key, region):
    lat, lon, r = region
    with np.load(cache / f'{lat}_{lon}_{r + 45}.npz') as data:
        i, j = np.gradient(data['z'])
    relief = np.nan_to_num(165 - 330 * i - 230 * j).clip(0, 255).astype('uint8')[::-1]
    Image.fromarray(relief).save(root / f'{key}.png')


def panel(label, folder, key, row, flags):
    s, d = row['scan'], row['drive']

    def issues(keys):
        return ', '.join(keys) or 'pass'

    return f"""<section><h3>{label} &nbsp; · &nbsp; Scan {issues(flags['scan'])} &nbsp; · &nbsp; Drive {issues(flags['drive'])}</h3>
    <a href="{folder}/{key}.jpg"><img alt="{label} overhead and eye level" src="{folder}/{key}.jpg"></a>
    Rise {100 * s['rise']:.2f} · Along {100 * s['kink']:.2f} · Across {100 * s['cross']:.2f} cm
    &nbsp; | &nbsp; Lift {100 * d['lift']:.2f} · Ride kink {100 * d['kink']:.2f} cm · Bend {d['bend']:.4f}/m
    · Deviation {d['strayed']} m</section>"""


def pavement_coverage(routes, previous, current):
    """Measure newly asphalted pavement against the same source polygons."""
    from pyproj import Transformer
    from terrain_v2 import DATA, Map, nearby, polygons

    m = Map()
    projection = Transformer.from_crs('EPSG:4326', m.local, always_xy=True)

    def geometry(tiles, keys):
        return polygons([p for t in tiles for key in keys for p in t['roads'].get(key, [])])

    result = {}
    for route in routes:
        axis = LineString([projection.transform(lon, lat) for lat, lon in route['line']])
        corridor = axis.buffer(route['half'] + 3, cap_style='flat')
        tiles = dict(nearby(m, corridor))
        pavement = geometry(tiles.values(), ['pavement', 'pavement_asphalt']).intersection(corridor)
        surveyed = pavement.difference(geometry(tiles.values(), ['road']))
        area = {'pavement': surveyed.area}
        for label, root in [('previous', previous), ('revised', current)]:
            parts = [read(root / 'overlay' / DATA.name / 'tiles' / f'{i}_{j}.json') for i, j in tiles]
            area[label] = surveyed.intersection(geometry(parts, ['road'])).area
        result[route['id']] = area
    return result


def surveyed_pair(route, runs, survey):
    """Apply one survey and the original limits to each map's actually sampled level."""
    from terrain_kerbs import diagnosis, evaluate

    pair = []
    coordinates = None
    for row in runs:
        if len(row['grid']) != row['scan']['samples'] or any(p[2] is None for p in row['grid']):
            raise ValueError(f"Incomplete grid at {route['id']}")
        grid = np.array(row['grid']).reshape(-1, int(4 * route['half'] + 1), 4)
        if coordinates is not None and not np.array_equal(coordinates, grid[..., :2]):
            raise ValueError(f"Different scan coordinates at {route['id']}")
        coordinates = grid[..., :2]
        result = evaluate(grid, route['level'], survey, row['scan'])
        result['diagnosis'] = diagnosis(result) if result['samples'] else 'No coverage'
        pair.append(result)
    after = pair[1]
    after.update(
        id=route['id'], name=route['name'], half=route['half'], scan=runs[1]['scan'], drive=runs[1]['drive'],
        phases=[{k: stage[k] for k in ('diagnosis', 'counts', 'samples', 'metrics')} for stage in pair],
        phaseNames=['Default map', 'Terrain V2'],
    )
    return after


def report(root, cache, previous=None, survey=None):
    routes = read(root / 'routes.json')
    regions = read(root / 'regions.json')
    notes = read(root / 'review.json') if (root / 'review.json').exists() else {}
    baseline = 'Control'
    coverage = {}
    if previous:
        if routes != read(previous / 'routes.json'):
            raise ValueError('Different routes in previous audit')
        baseline = 'Previous V2'
        coverage = pavement_coverage(routes, previous, root)
    control, fitted = [measurements(root / folder) for folder in ('control', 'fitted')]
    if set(control) != set(fitted) or set(control) != set(regions) or set(control) != {r['id'] for r in routes}:
        raise ValueError('Incomplete pairs')
    if previous and control != measurements(previous / 'fitted'):
        raise ValueError('Use the previous fitted batch as the control')
    widths = root / 'fitted' / 'widths.json'
    if widths.exists():
        for row in read(widths):
            full = fitted[row['id']]
            if row['scan']['pass'] != full['scan']['pass']:
                raise ValueError(f"Different full scan on repeat at {row['id']}")
            full['strips'] = row['strips']
    kerbs = []
    results = []
    pages = []
    links = []
    for route in routes:
        key = route['id']
        a, b = control[key], fitted[key]
        if not np.allclose(a['start'], b['start'], rtol=0, atol=0.01):
            raise ValueError(f'Inconsistent starting pose at {key}')
        for first, second in zip(a['views'], b['views'], strict=True):
            for field in ('x', 'y', 'heading'):
                if abs(first['cam'][field] - second['cam'][field]) > 0.01:
                    raise ValueError(f'Inconsistent camera {field} at {key}')
        reference(cache, root, key, regions[key])
        before, after = classify(route, a), classify(route, b)
        survey_link = ''
        if survey is not None:
            result = surveyed_pair(route, [a, b], survey)
            kerbs.append(result)
            original = result['phases'][0]
            survey_link = (
                f'<a href="kerbs.html#{key}">Surveyed road · {original["diagnosis"]} → {result["diagnosis"]}</a>'
                f'<br>Samples on road · {original["samples"]} → {result["samples"]} of {result["total"]}'
            )
        results.append(
            {
                'route': route,
                'control': a,
                'fitted': b,
                'before': before,
                'after': after,
                'pavementArea': coverage.get(key),
                'note': notes.get(key, ''),
            }
        )
        name = escape(route['name'])
        links.append(f'<option value="{key}">{key} · {name} · {route["kind"]}</option>')
        peak = after['longitudinalPeak']
        location = (
            f"V2 along-road peak at {peak['station']:.1f} m, {peak['offset']:.1f} m from centre" if peak else ''
        )
        strips = b.get('strips', [])
        first_failure = next((sample['half'] for sample in strips if not sample['pass']), None)
        width = f'First failing V2 strip ±{first_failure} m' if first_failure else ''
        rough = next((sample['half'] for sample in strips if max(sample['kink'], sample['cross']) >= 0.025), None)
        if rough:
            width += f" · First change in rise ≥2.5 cm at ±{rough} m"
        paving = ''
        if key in coverage:
            area = coverage[key]
            paving = (
                f"Mapped pavement covered by new asphalt<br>{area['previous']:.1f} → {area['revised']:.1f} m² "
                f"of {area['pavement']:.1f} m²"
            )
        pages.append(f"""<article id="{key}" hidden><main>
        {panel(baseline, 'control', key, a, before)}{panel('Terrain V2', 'fitted', key, b, after)}</main>
        <aside><h2>{key} · {name}</h2>{route['kind']} · ±{route['half']} m scan
        <p>{', '.join(map(str, route['line'][14]))}</p>
        <a href="{key}.png"><img alt="Photo mesh relief" src="{key}.png"></a>
        IPR Praha · 260 m square · north up
        <p>{escape(notes.get(key, ''))}</p>
        <p>{survey_link}</p><p>{paving}</p><p>{location}</p><p>{width}</p><p>V2 ride peaks outside strip &nbsp; {', '.join(after['outside']) or 'none confirmed'}</p>
        <a href="results.json">Raw measurements</a></aside></article>""")
    (root / 'results.json').write_text(json.dumps(results, ensure_ascii=False, indent=2))
    if kerbs:
        data = json.dumps(kerbs, ensure_ascii=False, allow_nan=False)
        (root / 'kerbs.json').write_text(data)
        template = Path(__file__).with_name('terrain_kerbs.html').read_text()
        (root / 'kerbs.html').write_text(template.replace('/*RESULTS*/', data.replace('<', r'\u003c')))
    summary = []
    for label, field in [(baseline, 'before'), ('V2', 'after')]:
        flags = [r[field] for r in results]
        summary.append(
            f"{label} passes · {sum(not f['drive'] for f in flags)} drives · "
            f"{sum(not f['scan'] for f in flags)} scans · {sum(f['clean'] for f in flags)} both"
        )
    (root / 'index.html').write_text(
        """<!doctype html><meta charset="utf-8"><title>Prague · Terrain V2 audit</title>
<style>body{background:#121c23;color:#eef6fa;font:14px/1.5 system-ui;margin:1.5vw}
header{display:flex;align-items:center;gap:12px;flex-wrap:wrap}select,button{padding:7px;font:inherit}
article:not([hidden]){display:grid;grid-template-columns:3fr 1fr;gap:2vw}img{display:block;width:100%;margin:8px 0}
h3,a{color:#8edbc9}h3{margin:12px 0 0}aside{color:#c6d3dc}main{font-variant-numeric:tabular-nums}
@media(max-width:850px){article:not([hidden]){display:block}aside img{max-width:380px}}</style>
<header><strong>PRAGUE &nbsp; / &nbsp; TERRAIN V2</strong><button onclick="step(-1)">←</button>
<select id="site" onchange="location.hash=this.value">"""
        + ''.join(links)
        + """</select>
<button onclick="step(1)">→</button>Open any image at full size</header><p>"""
        + " &nbsp; / &nbsp; ".join(summary)
        + """</p>"""
        + ''.join(pages)
        + """
<script>
const menu=document.querySelector('select');
function step(d){location.hash=menu.options[(menu.selectedIndex+d+menu.length)%menu.length].value}
function show(){menu.value=location.hash.slice(1);if(menu.selectedIndex<0)menu.selectedIndex=0;
document.querySelectorAll('article').forEach(el=>el.hidden=el.id!==menu.value);scrollTo(0,0)}
onhashchange=show;show()
</script>"""
    )


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('out', type=Path)
    parser.add_argument('--cache', type=Path, required=True)
    parser.add_argument('--previous', type=Path, help='Prior audit whose fitted folder was copied to control')
    parser.add_argument('--survey', action='store_true', help='Compare two --grid runs against the DTM road surface')
    args = parser.parse_args()
    survey = None
    if args.survey:
        from terrain_kerbs import Survey

        survey = Survey()
    report(args.out, args.cache, args.previous, survey)
