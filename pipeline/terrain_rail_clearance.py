"""Reconcile the building survey with newer elevated railway alignments."""

import struct
from collections import defaultdict

import numpy as np
import shapely as s
from road_height_sources import PIXEL, read
from terrain_edges import polygons, rings
from terrain_survey import rasterise


def neighbours(key):
    i, j = key
    for x in range(i - 1, i + 2):
        for y in range(j - 1, j + 2):
            yield x, y


def crossing_roofs(tiles, region, folder, reference):
    """Find complete roof groups over an elevated centreline.

    The binary contains triangles, not building IDs. Group their connected
    projections so a track through one end of a shed cannot cut it in half.
    Keep the whole group if even one footprint is still on the current map.
    """
    if reference is None:
        return
    tracks = defaultdict(list)
    for key, tile in tiles.items():
        spans = [t['pts'] for t in tile.get('bridgeTracks', []) if t['level'] > 0 and len(t['pts']) > 1]
        if spans:
            for owner in neighbours(key):
                tracks[owner].extend(spans)
    for owner, spans in tracks.items():
        tile = tiles.get(owner)
        if not tile or not tile.get('ipr'):
            continue
        # ipr_buildings packs centimetres relative to the owning tile's
        # corner and the city's elevation reference, in x, height, y order.
        i, j = owner
        raw = read(folder / f'{i}_{j}.ipr.bin')
        count, = struct.unpack_from('<I', raw)
        vertices = np.frombuffer(raw, '<i2', count * 9, 8).reshape(-1, 3, 3)
        xyz = vertices[:, :, [0, 2, 1]] * .01 + [*tile['box'][:2], reference]
        projected = s.polygons(xyz[:, :, :2])
        roofs = projected[s.area(projected) > 0]
        axis = s.MultiLineString(spans)
        s.prepare(axis)
        if not s.intersects(axis, roofs).any():
            continue
        mapped = polygons([b['rings'] for k in neighbours(owner) for b in tiles.get(k, {}).get('buildings', [])])
        for plan in s.get_parts(s.union_all(roofs, grid_size=.01)):
            if not axis.intersection(plan).length or not region.covers(plan) or mapped.intersection(plan).area:
                continue
            # Include vertical faces on the outline. Their centroids must
            # pass the same mask as the roof in the building worker.
            mask = plan.buffer(.1, join_style='mitre')
            faces = xyz[s.intersects_xy(mask, *xyz[:, :, :2].mean(axis=1).T)]
            if len(faces) and s.intersects_xy(mask, faces[:, :, 0], faces[:, :, 1]).all():
                yield owner, plan, faces


def cleared_site(plan, faces, photo):
    """Require a measured open site, not a canopy or a building below the bridge."""
    x, y, u, v = plan.bounds
    top = np.full((int((v-y)/PIXEL)+1, int((u-x)/PIXEL)+1), -np.inf)
    rasterise(top, faces, x, y)
    j, i = np.nonzero(np.isfinite(top))
    xs, ys = x + i * PIXEL, y + j * PIXEL
    # Stay off the walls, where a small registration error hits the street.
    inside = s.intersects_xy(plan.buffer(-.6), xs, ys)
    if inside.sum() * PIXEL**2 < 1:
        return False
    observed = photo(xs[inside], ys[inside])
    model = top[j[inside], i[inside]]
    # Missing samples count against removal. Most of the roof must be
    # absent and the new surface must reach the foot of the old walls.
    return np.mean(observed < model - 2) >= .9 and np.nanmedian(observed) < faces[:, :, 2].min() + 1


def clear_railway(tiles, candidates, photo):
    """Hide superseded meshes at the owner and remove their collision shadows."""
    cuts = defaultdict(list)
    count = 0
    for owner, plan, faces in candidates:
        if not cleared_site(plan, faces, photo):
            continue
        # The solid footprints are simplified to 5 cm, then rounded to cm.
        mask = plan.buffer(.1, join_style='mitre')
        tiles[owner].setdefault('railClearance', []).extend(rings(mask))
        for key in neighbours(owner):
            tile = tiles.get(key)
            if tile and tile.get('solid') and mask.intersects(s.box(*tile['box']).buffer(2)):
                cuts[key].append(mask)
        count += 1
    for key, masks in cuts.items():
        solids = polygons(tiles[key]['solid'])
        tiles[key]['solid'] = rings(solids.difference(s.union_all(masks)))
    return count
