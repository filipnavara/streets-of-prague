"""Bounded survey readers for fitting a connected city.

The photo mesh covers roofs and tree crowns as well as streets. Index
only pieces which reach a probe the fitter can actually use. Neither
the game tile nor the cache block is a fitting boundary.
"""

import hashlib
from collections import Counter, defaultdict
from functools import lru_cache
from pathlib import Path
from tempfile import NamedTemporaryFile

import dmr5g
from dtm_heights import LINES, _inside, _tables
from dtm_stairs import TO_WGS
import ipr_lidar
import numpy as np
import photomesh as ph
import shapely as s
from pyproj import Transformer
from road_height_sources import LIDAR, MESH_LEVEL, PIXEL
from scipy.ndimage import map_coordinates
from scipy.spatial import cKDTree

RAILINGS = {'010000019902': 'railing'}


def survey_lines(m, features, codes, reach, region=None, *, raised=None):
    """Surveyed ground traces near the given geometry. Keep the 3-D components separate."""
    lines = defaultdict(list)
    if not features:
        return lines
    near = s.STRtree(features)
    to_local = Transformer.from_crs(4326, m.local, always_xy=True)

    def krovak(x, y):
        return TO_WGS.transform(*to_local.transform(x, y, direction='INVERSE'), direction='INVERSE')

    if region is None:
        region = s.box(*s.total_bounds(features)).buffer(reach)
    bounds = s.transform(region.envelope.buffer(15), krovak, interleaved=False).bounds
    for package in sorted(LINES.glob('*.zip')):
        rows = []
        for code, level, blob in _tables(package, codes):
            if level and (level < 0 or raised is None):
                continue
            geometry = _inside(blob, bounds)
            if geometry is not None:
                rows.extend((raised if level else codes[code], part) for part in s.get_parts(geometry)
                            if part.geom_type == 'LineString' and part.has_z and part.length > .01)
        if not rows:
            continue
        geoms = [g for _, g in rows]
        xyz = s.get_coordinates(geoms, include_z=True)
        xy = to_local.transform(*TO_WGS.transform(*xyz[:, :2].T))
        local = s.set_coordinates(geoms, np.column_stack([*xy, xyz[:, 2]]))
        for i in np.unique(near.query(local, predicate='dwithin', distance=reach)[0]):
            lines[rows[i][0]].append(local[i])
    return lines


def ground_sampler(m, cached_only=False, *, dmr_gaps=True):
    """Match the ground source used to build the map outside IPR's 1 m scan."""
    lidar, _ = ipr_lidar.sampler(LIDAR, m.local)
    project = dmr5g._projection(m.local)
    block, step = dmr5g.BLOCK, dmr5g.RES

    @lru_cache(maxsize=24)
    def read(i, j):
        name = f'ground-{block}-{step:g}-{i}-{j}'
        if cached_only and not dmr5g.raster_path(name).exists():
            raise FileNotFoundError(f'Missing DMR 5G block {name}')
        bounds = (i*block-step, j*block-step, (i+1)*block+step, (j+1)*block+step)
        return dmr5g.raster(name, bounds)

    def sample(x, y):
        z = lidar(x, y)
        missing = np.flatnonzero(~np.isfinite(z))
        if not len(missing):
            return z
        if not dmr_gaps:
            # Maps built before DMR gap filling extrapolated the edge of
            # the city survey. A road on the real terrain there may be
            # tens of metres above or below the mesh it must join.
            z.flat[missing] = m.heights(np.asarray(x).ravel()[missing], np.asarray(y).ravel()[missing])
            return z
        u, v = project(np.asarray(x).ravel()[missing], np.asarray(y).ravel()[missing])
        a, b = np.floor(u / block).astype(int), np.floor(v / block).astype(int)
        for i, j in set(zip(a.tolist(), b.tolist())):
            sel = (a == i) & (b == j)
            z.flat[missing[sel]] = dmr5g._sample(*read(i, j), u[sel], v[sel])
        return z

    return sample


# Four-metre cells bound the number of neighbour queries on the I3S tree.
# The heights themselves still use a quarter-metre raster.
CELL = 4
BLOCK = 128


class Requests:
    """Collect probe footprints without allocating a dense city raster."""

    def __init__(self):
        self.cells = set()

    def __call__(self, x, y):
        a, b = np.floor(x / CELL).astype(int), np.floor(y / CELL).astype(int)
        self.cells.update(zip(a.ravel().tolist(), b.ravel().tolist()))
        return np.full(x.shape, np.nan)

    def rectangle(self, bounds, reach):
        x, y, u, v = bounds
        self.cells.update((i, j) for i in range(int((x-reach)//CELL), int((u+reach)//CELL)+1)
                          for j in range(int((y-reach)//CELL), int((v+reach)//CELL)+1))

    def references(self, m, cached_only):
        """Refine only the bounding spheres that can contain query points."""
        if not self.cells:
            return []
        xy = (np.array(list(self.cells)) + .5) * CELL
        forward = Transformer.from_crs(m.local, 3857, always_xy=True)
        queries = cKDTree(np.column_stack(forward.transform(*xy.T)))
        # Prague to Web Mercator scales horizontal distances by < 1.6.
        # Cover the half diagonal of one request cell and all four
        # adjacent pixel centres used in bilinear interpolation.
        margin = 1.6 * np.sqrt(2) * (CELL/2 + PIXEL)
        todo, selected = [dict(id='root')], []
        while todo:
            if cached_only:
                paths = (ph.NODES / f"nodes_{ref['id']}" for ref in todo)
                for path in paths:
                    if not path.is_file():
                        raise FileNotFoundError(f'Incomplete city photo mesh: {path}')
            else:
                ph.fetch_all([f"nodes/{ref['id']}" for ref in todo])
            children = {}
            for ref in todo:
                node = ph.node(ref['id'])
                if node.get('error', {}).get('code') == 404:
                    selected.append(ref)
                    continue
                group = node.get('children', [])
                if not group:
                    if node.get('geometryData'):
                        selected.append(node)
                    continue
                for c in group:
                    children[c['id']] = dict(id=c['id'], mbs=c['mbs'], level=node['level']+1)
            if not children:
                break
            spheres = np.asarray([c['mbs'] for c in children.values()])
            gaps = queries.query(spheres[:, :2])[0] - spheres[:, 3]
            todo = [v for v, delta in zip(children.values(), gaps) if delta <= margin]
            # At the finest level, the parent's reference already contains
            # the origin used to decode the triangles. No leaf index needed.
            if todo and todo[0]['level'] == MESH_LEVEL:
                selected.extend(todo)
                break
        return selected

    def pieces(self, m, cached_only):
        selected = self.references(m, cached_only)
        if not cached_only:
            ph.fetch_all([f"nodes/{n['id']}/geometries/0" for n in selected])
        for node in selected:
            path = ph.NODES / f"nodes_{node['id']}_geometries_0"
            if not path.is_file():
                raise FileNotFoundError(f'Incomplete city photo mesh: {path}')
        return selected


def rasterise(top, points, x0, y0):
    """Highest triangle at each pixel centre. Batch the variable-size
    bounding boxes instead of looping over the triangles in Python."""
    tri = points.reshape(-1, 3, 3)
    height, width = top.shape
    x, y, z = tri.transpose(2, 1, 0)
    i = np.maximum(0, np.ceil((x.min(0) - x0)/PIXEL).astype(int))
    j = np.maximum(0, np.ceil((y.min(0) - y0)/PIXEL).astype(int))
    w = np.minimum(width-1, np.floor((x.max(0)-x0)/PIXEL).astype(int)) - i + 1
    h = np.minimum(height-1, np.floor((y.max(0)-y0)/PIXEL).astype(int)) - j + 1
    ax, bx, cx = x
    ay, by, cy = y
    det = (by-cy)*(ax-cx) + (cx-bx)*(ay-cy)
    count = np.where((w > 0) & (h > 0) & (abs(det) > 1e-12), w*h, 0)
    stop = np.cumsum(count)
    if not len(stop):
        return
    for start in range(0, stop[-1], 200000):
        pos = np.arange(start, min(start+200000, stop[-1]))
        k = np.searchsorted(stop, pos, side='right')
        row, col = np.divmod(pos - stop[k] + count[k], w[k])
        u, v = i[k]+col, j[k]+row
        dx, dy = u*PIXEL+x0-cx[k], v*PIXEL+y0-cy[k]
        a = ((by[k]-cy[k])*dx + (cx[k]-bx[k])*dy) / det[k]
        b = ((cy[k]-ay[k])*dx + (ax[k]-cx[k])*dy) / det[k]
        c = 1 - a - b
        valid = (a >= -1e-6) & (b >= -1e-6) & (c >= -1e-6)
        heights = a*z[0, k] + b*z[1, k] + c*z[2, k]
        np.maximum.at(top, (v[valid], u[valid]), heights[valid])


class PhotoSurvey:
    """A fixed global pixel grid, with a one-pixel overlap at every cut."""

    def __init__(self, m, pieces, cache):
        self.pieces = pieces
        self.back = Transformer.from_crs(3857, m.local, always_xy=True)
        self.forward = Transformer.from_crs(m.local, 3857, always_xy=True)
        self.stats = Counter()
        self.cache = Path(cache)
        self.cache.mkdir(parents=True, exist_ok=True)
        if pieces:
            x, y, _, r = np.array([n['mbs'] for n in pieces]).T
            self.index = s.STRtree(s.box(x-r, y-r, x+r, y+r))
        else:
            self.index = s.STRtree([])
        self.block = lru_cache(maxsize=256)(self._block)

    def _block(self, i, j):
        x, y = BLOCK*i, BLOCK*j
        bounds = self.forward.transform_bounds(x, y, x+BLOCK, y+BLOCK)
        ids = sorted(self.index.query(s.box(*bounds)))
        if not ids:
            return None
        # A window with fewer requested tracks cannot mask future probes.
        key = ','.join(str(self.pieces[k]['id']) for k in ids)
        fingerprint = hashlib.sha256(f'{ph.MESH}|{self.back.target_crs}|{BLOCK}|{PIXEL}|{key}'.encode())
        path = self.cache / f'{i}_{j}_{fingerprint.hexdigest()[:20]}.npz'
        if path.is_file():
            with np.load(path) as src:
                return src['z']
        size = int(BLOCK/PIXEL)+1
        z = np.full((size, size), -np.inf)
        for k in ids:
            p, _ = ph.triangles(self.pieces[k])
            p[:, 0], p[:, 1] = self.back.transform(p[:, 0], p[:, 1])
            rasterise(z, p, x, y)
        z[~np.isfinite(z)] = -9999
        with NamedTemporaryFile(dir=self.cache, delete=False) as tmp:
            np.savez_compressed(tmp, z=z)
        Path(tmp.name).replace(path)
        return z

    def __call__(self, x, y):
        x, y = np.asarray(x), np.asarray(y)
        out = np.full(x.shape, np.nan)
        a, b = np.floor(x/BLOCK).astype(int), np.floor(y/BLOCK).astype(int)
        for i, j in set(zip(a.ravel().tolist(), b.ravel().tolist())):
            grid = self.block(i, j)
            if grid is None:
                continue
            sel = (a == i) & (b == j)
            u, v = (x[sel]-i*BLOCK) / PIXEL, (y[sel]-j*BLOCK) / PIXEL
            values = map_coordinates(grid, [v, u], order=1)
            out[sel] = np.where(values > 0, values, np.nan)
        self.stats['probes'] += out.size
        self.stats['measured'] += np.count_nonzero(np.isfinite(out))
        return out
