"""The terrain build (ipr_terrain.py's main) for a few tiles round a place only: to try a
rule or a hand-drawn wall in half a minute, not the 17–55 minutes of a `praha` build. It
never touches the map in public/data or the build's caches.

    cd pipeline
    uv run python ../.agents/skills/terrain-steps/window.py praha <lat> <lon> --npz out.npz
    uv run python ../.agents/skills/terrain-steps/window.py praha <lat> <lon> --data /tmp/try/data --set SCAN_OFF=1.0

--npz: x, y (the lattice points' local metres), h and label (rows from the south), and
bare (the terrain model before the survey). window_diff.py compares two of them.
--data: a map folder the offline checks can read (`--data` of check-road-flatness.mjs,
check-bridge-decks.mjs and check-step-edges.mjs) with `--near <lat>,<lon>,120`: no
further, or the checks walk streets across the window's edge, where this build meets the
built map's tiles in a seam that counts as a step. Compare two such folders, both built
here; not one with the built map.
--set NAME=value: a constant of dtm_heights.py, structures.py, ipr_terrain.py or
step_lines.py for this run.
--walls: another terrain_walls.json.
--step 2: the window on a 2 m lattice (ipr_terrain.py --step). Its map folder has its
own index and no ring of the built map's tiles, so only the window's own tiles can be
checked; compare it with a 4 m window built the same way, not with the built map.
--step-lines-scan: the step lines read the LiDAR beside each step (a trial).
--wall-walk: each side of a wall from where the LiDAR flattens out past it (a trial).

The tiles at the window's rim lack what reaches in from outside (walls, feathering, a
bridge's far end), so only the middle counts: with --tiles 2, the three by three tiles
round the place's own. Against the built map the middle differs by 0.2–0.6 m at a
handful of points a tile (9 November 2026, Pankrác).
"""
import argparse
import gzip
import json
import math
import pickle
import sys
import time
from pathlib import Path

import numpy as np
import shapely
from pyproj import Transformer
from shapely.geometry import LineString, Polygon, box
from shapely.ops import unary_union

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "pipeline"))
import dtm_heights  # noqa: E402
import ipr_lidar  # noqa: E402
import ipr_terrain  # noqa: E402
import layers  # noqa: E402
import step_lines  # noqa: E402
import structures  # noqa: E402
import rail_grade  # noqa: E402
import rail_tunnels  # noqa: E402
from ipr_buildings import krovak_to_local, sheet, sheet_name  # noqa: E402
from osm_area import AREAS, OUT  # noqa: E402

KEPT = ROOT / "pipeline" / ".cache" / "window"


def survey_piece(area, key, to_krovak, x0, y0, x1, y1):
    """The survey within 200 m of a box, as dtm_heights.survey gives it for the area.
    Read straight from the area's cache as the last build left it: survey()'s cache key
    takes in the function of that name, so calling it with another in its place would
    miss the cache, read every package again and write the cache under a key no build has."""
    kept = KEPT / f"survey-{area}-{key}.pkl"
    whole = dtm_heights.CACHE / "heights" / f"{area}.pkl"
    if kept.exists() and kept.stat().st_mtime > whole.stat().st_mtime:
        return pickle.loads(kept.read_bytes())
    got = pickle.loads(whole.read_bytes())
    kx, ky = to_krovak.transform([x0 - 200, x0 - 200, x1 + 200, x1 + 200], [y0 - 200, y1 + 200, y0 - 200, y1 + 200])
    k = box(min(kx), min(ky), max(kx), max(ky))
    a0, b0, a1, b1 = k.bounds
    near = lambda c: c[:, 0].max() >= a0 and c[:, 0].min() <= a1 and c[:, 1].max() >= b0 and c[:, 1].min() <= b1  # noqa: E731
    piece = ([p for p in got["polys"] if p.intersects(k)], [c for c in got["lines"] if near(c)], [c for c in got["walls"] if near(c)])
    KEPT.mkdir(parents=True, exist_ok=True)
    kept.write_bytes(pickle.dumps(piece, protocol=5))
    return piece


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("area")
    ap.add_argument("lat", type=float)
    ap.add_argument("lon", type=float)
    ap.add_argument("--npz", type=Path)
    ap.add_argument("--data", type=Path, help="a map folder for the offline checks (see above)")
    ap.add_argument("--no-dmr-gaps", action="store_true", help="use the legacy extrapolated terrain outside IPR coverage")
    ap.add_argument("--tiles", type=int, default=2, help="tiles either side of the place's own")
    ap.add_argument("--no-rail-grade", action="store_true")
    ap.add_argument("--set", action="append", default=[], metavar="NAME=value")
    ap.add_argument("--walls", type=Path, help="another terrain_walls.json to try")
    for name in ("cuttings", "level", "feather", "sunk-kerbs", "scan-levels", "scan-streets", "bridges", "ipr-bridges"):
        ap.add_argument(f"--no-{name}", action="store_true")
    ap.add_argument("--survey-scan", action="store_true", help="the survey checked against IPR's 2023 LiDAR, as ipr_terrain.py --survey-scan")
    ap.add_argument("--step", type=float, default=ipr_terrain.STEP, help="the lattice's step, roughly (as ipr_terrain.py --step); not 4 m: the window's map has no ring of built tiles")
    ap.add_argument("--step-lines-scan", action="store_true", help="the step lines read the LiDAR beside each step, as ipr_terrain.py --step-lines-scan")
    ap.add_argument("--scan-deck-ends", action="store_true", help="a car street's deck end the terrain sank goes to the scans, as ipr_terrain.py --scan-deck-ends")
    ap.add_argument("--wall-walk", action="store_true", help="each side of a wall from where the LiDAR flattens out past it (step_lines.walk_reader)")
    args = ap.parse_args()
    if args.data and args.data.resolve() == OUT.resolve():
        ap.error("--data is the built map's own folder")
    for pair in args.set:
        name, value = pair.split("=")
        module = next((m for m in (dtm_heights, structures, ipr_terrain, step_lines) if hasattr(m, name)), None)
        if module is None:
            ap.error(f"no constant {name}")
        setattr(module, name, type(getattr(module, name))(float(value)))
    started = time.perf_counter()
    area = args.area
    meta = layers.read_meta(area)
    w, s, e, n = AREAS[area]
    T = meta["tile"]
    ox, oy = meta["origin"]
    local = f"+proj=tmerc +lat_0={(s + n) / 2} +lon_0={(w + e) / 2} +k=1 +x_0=0 +y_0=0 +ellps=WGS84 +units=m"
    N, step = ipr_terrain.grid_step(T, args.step)
    gx0, gy0 = -ox, -oy
    px, py = Transformer.from_crs("EPSG:4326", local, always_xy=True).transform(args.lon, args.lat)
    ti, tj = int((px + ox) // T), int((py + oy) // T)
    wanted = {(i, j) for i in range(ti - args.tiles, ti + args.tiles + 1) for j in range(tj - args.tiles, tj + args.tiles + 1)}
    C = meta["chunk_tiles"]
    chunks = sorted({(i // C, j // C) for i, j in wanted})

    # As ipr_terrain.main from here on, for the window's tiles.
    tiles, boxes, outlines, roads, ways, water, by_water, driven = {}, {}, [], [], [], [], [], []
    raised = []  # (the bridges' outlines over others: structures.layered_outlines)
    weirs, streets, street_edges, tile_water, kerbs = [], {}, {}, {}, {}
    channels = {}
    ground_edges = {}
    tram_rails = []
    tile_rails = {}  # (each tile's tracks with OSM's bridge tags, and its roads: for deckRails)
    tram_bridges = []  # (the trams OSM tags as on a bridge: structures.track_pads)
    rail_lines = []  # (a railway bridge's ends are where its track comes off it: structures.own_profile)
    deck_tracks = []  # (the tracks OSM tags as on a bridge, railway and tram: structures._deck_axis)
    ground_rails = {}  # (each tile's rails as the ground layer has them, before the assembly's changes)
    for ci, cj in chunks:
        parts = {layer: layers.read_chunk(area, layer, ci, cj)["tiles"] for layer in layers.CHUNKED}
        for i, j in layers.chunk_tiles(meta, ci, cj):
            if (i, j) not in wanted:
                continue
            t = {}
            for layer in layers.CHUNKED:
                t.update(parts[layer].get(f"{i}_{j}") or layers.EMPTY[layer])
            if not (t["buildings"] or t["areas"] or t["roads"] or t["walk"]):
                continue
            tiles[(i, j)] = np.full((N + 1, N + 1), np.nan, dtype=np.float32)
            boxes[(i, j)] = box(*layers.tile_box(meta, i, j))
            if t["areas"].get("channel"):
                channels[(i, j)] = t["areas"]["channel"]
            tile_water[(i, j)] = t["areas"].get("water", [])
            tile_rails[(i, j)] = (t.get("rails") or [], t["roads"])
            water += [Polygon(r[0], r[1:]).buffer(0) for r in t["areas"].get("water", [])]
            weirs += t.get("weirs") or []
            ground_rails[(i, j)] = t.get("rails") or []
            tram_rails += [LineString(r["pts"]) for r in t.get("rails") or [] if r.get("kind") == "tram" and len(r["pts"]) > 1]
            tram_bridges += [LineString(r["pts"]) for r in t.get("rails") or [] if r.get("kind") == "tram" and r.get("bridge") and len(r["pts"]) > 1]
            rail_lines += [LineString(r["pts"]) for r in t.get("rails") or [] if r.get("kind") == "rail" and len(r["pts"]) > 1]
            deck_tracks += [LineString(r["pts"]) for r in t.get("rails") or [] if r.get("bridge") and len(r["pts"]) > 1]
            for ed in t.get("drive") or []:
                if not ed.get("bridge") and len(ed["pts"]) > 1 and ed["id"] not in streets:
                    half = min(ed["width"] / 2, *(ed.get("kerb") or [ed["width"] / 2]))
                    streets[ed["id"]] = (LineString(ed["pts"]), half)
                    kerbs[ed["id"]] = tuple(ed.get("kerb") or (ed["width"] / 2, ed["width"] / 2))
                    street_edges[ed["id"]] = ed
            for ed in (t.get("drive") or []) + (t.get("walk") or []):
                if not ed.get("bridge") and len(ed["pts"]) > 1:
                    ground_edges.setdefault(ed["id"], ed)
            if t["areas"].get("water"):
                for kind in ("road", "sett", "path", "dirt"):
                    here = [Polygon(r[0], r[1:]).buffer(0) for r in t["roads"].get(kind, [])]
                    by_water += here
                    if kind in ("road", "sett"):
                        driven += here
            here = t["areas"].get("bridge", [])
            outlines += [Polygon(r[0], r[1:]).buffer(0.05) for r in here]
            if here or t["roads"].get("bridge"):
                for kind in ("road", "sett", "path", "dirt"):
                    roads += [Polygon(r[0], r[1:]) for r in t["roads"].get(kind, [])]
    x0, y0 = min(i for i, _ in tiles) * T - ox, min(j for _, j in tiles) * T - oy
    x1, y1 = (max(i for i, _ in tiles) + 1) * T - ox, (max(j for _, j in tiles) + 1) * T - oy
    window = box(x0 - 100, y0 - 100, x1 + 100, y1 + 100)
    seen = set()
    for ci, cj in sorted({(a + da, b + db) for a, b in chunks for da in (-1, 0, 1) for db in (-1, 0, 1)}):
        if not layers.chunk_path(area, "streets", ci, cj).exists():
            continue
        chunk = layers.read_chunk(area, "streets", ci, cj)
        raised += chunk.get("raised", [])
        for way in chunk.get("structures", []):
            key = json.dumps(way, sort_keys=True)
            if key not in seen and len(way["pts"]) > 1 and LineString(way["pts"]).intersects(window):
                seen.add(key)
                ways.append(way)

    # The railway's tunnels round the window (rail_tunnels.py), as ipr_terrain.
    # (Whole tunnels: a tunnel way's far portal may be on another way, out of the window.)
    every, rail_bridges = rail_tunnels.load(local, AREAS[area], bridges=True)
    kept_nodes = {n for way in every if LineString(way["pts"]).intersects(window) for n in way["nodes"]}
    grown = True
    while grown:
        more = {n for way in every if kept_nodes & set(way["nodes"]) for n in way["nodes"]} - kept_nodes
        kept_nodes |= more
        grown = bool(more)
    rail_ways = [way for way in every if kept_nodes & set(way["nodes"])]

    # The terrain model's sheets over the window.
    to_krovak = Transformer.from_crs(local, "EPSG:5514", always_xy=True)
    corners = [sheet(*to_krovak.transform(x, y)) for x in (x0, x1) for y in (y0, y1)]
    names = [name for X in range(min(c[0] for c in corners), max(c[0] for c in corners) + 1)
             for Y in range(min(c[1] for c in corners), max(c[1] for c in corners) + 1) if (name := sheet_name(X, Y))]
    items = ipr_terrain.catalogue()
    for suffix in names:
        name = f"TER_{suffix}"
        path = ipr_terrain.download(name, items)
        if not path:  # (past the edge of IPR's model)
            continue
        _, (gi0, gj0, sub, _, _, _) = ipr_terrain.read_sheet((name, str(path), local, gx0, gy0, step))
        gi1, gj1 = gi0 + sub.shape[1] - 1, gj0 + sub.shape[0] - 1
        for (i, j), arr in tiles.items():
            ci, cj = i * N, j * N
            a0, a1 = max(ci, gi0), min(ci + N, gi1)
            b0, b1 = max(cj, gj0), min(cj + N, gj1)
            if a0 > a1 or b0 > b1:
                continue
            part = sub[b0 - gj0:b1 - gj0 + 1, a0 - gi0:a1 - gi0 + 1]
            view = arr[b0 - cj:b1 - cj + 1, a0 - ci:a1 - ci + 1]
            ok = ~np.isnan(part)
            view[ok] = part[ok]
    if not args.no_dmr_gaps:
        count, _ = ipr_terrain.dmr5g.fill_missing(tiles, local, gx0, gy0, step)
        print(f"  DMR 5G filled {count:,} missing heights")
    unknown = {k: np.isnan(arr) for k, arr in tiles.items() if np.isnan(arr).any()}
    ipr_terrain.fill_gaps(tiles, N, T, step)
    bare = {k: arr.copy() for k, arr in tiles.items()}
    dropped, cut_bridges = structures.cuttings(ways, street_edges, ipr_terrain.sampler(tiles, N, T, step, gx0, gy0), None, tram_rails)
    if dropped:
        ways = [way for way in ways if way["id"] not in dropped] + cut_bridges
    if not args.no_ipr_bridges:
        ways += structures.ipr_bridges(ways, street_edges, ipr_terrain.sampler(tiles, N, T, step, gx0, gy0), structures.ipr_decks(local), tram_rails,
                                       [ed for ed in ground_edges.values() if ed["id"] not in street_edges],
                                       ipr_lidar.sampler(ipr_lidar.CACHE, local)[0] if args.survey_scan else None)

    if rail_ways:  # (as ipr_terrain)
        longer = rail_tunnels.extend(rail_ways, rail_lines, ipr_terrain.sampler(tiles, N, T, step, gx0, gy0), rail_bridges)
        print(f"  {len(rail_ways)} railway tunnel ways, {sum(len(w.get('carried_out', {})) for w in rail_ways)} ends carried out to the cutting's floor, {longer:.0f} m")
    piece = survey_piece(area, f"{ti}_{tj}-{args.tiles}", to_krovak, x0, y0, x1, y1)
    dtm_heights.survey = lambda area_, bbox: piece
    drawn = ipr_terrain.drawn_walls(local)
    if args.walls:
        to_local = Transformer.from_crs("EPSG:4326", local, always_xy=True)
        drawn = [LineString(zip(*to_local.transform(*zip(*wall["line"])))) for wall in json.loads(args.walls.read_text())]
    bridge_lines = [(LineString(way["pts"]), way["w"]) for way in ways if way["kind"] == "bridge" and len(way["pts"]) > 1]
    surveyed = dtm_heights.apply(
        area, AREAS[area], krovak_to_local(local), tiles, N, step, gx0, gy0, unary_union(water) if water else None, boxes, by_water,
        [(LineString(way["pts"]), way["w"]) for way in ways + rail_ways if way["kind"] == "tunnel" and len(way["pts"]) > 1], ipr_terrain.kept_places(local), driven,
        list(streets.values()), args.no_feather, True, False, weirs=weirs, unknown=unknown, valley_smooth=True,
        bridges=[dtm_heights.deck_shape(way) for way in ways if way["kind"] == "bridge" and len(way["pts"]) > 1] + list(outlines),
        bridge_ends=dtm_heights.bridge_ends([line for line, _ in bridge_lines]),
        bridge_ways=[] if args.no_cuttings else bridge_lines,
        drawn=drawn, floors=ipr_terrain.drawn_floors(local), level_across=not args.no_level,
        cuts=[dtm_heights.cut_shape(way) for way in ways if way.get("cut")], sharp=False,
        scan=ipr_lidar.range_sampler(ipr_lidar.CACHE)[0] if args.survey_scan else None, sunk_kerbs=not args.no_sunk_kerbs, scan_levels=not args.no_scan_levels,
        street_sides=list(kerbs.values()), scan_streets=not args.no_scan_streets,
        portals=dtm_heights.tunnel_portals(structures.merge_ways(ways)) + dtm_heights.tunnel_portals(rail_ways),
            rail_tracks=rail_lines, rail_decks=rail_bridges)
    labels, terraces, ids, soft = surveyed.pop("labels"), surveyed.pop("terraces"), surveyed.pop("terrace_ids"), surveyed.pop("soft_edges")
    faces = surveyed.pop("faces")
    print(f"  survey: {surveyed}")
    if rail_lines and not args.no_rail_grade:
        print(f"  railway formation: {rail_grade.formation(tiles, N, step, gx0, gy0, rail_lines, labels, rail_bridges, outlines, rail_ways, list(streets.values()))}")
    tram_levels = []
    found, steep, way_levels, rail_levels = {}, {}, [], []
    bridge_pieces, plazas = [], []
    if not args.no_bridges:
        scans = ipr_terrain.elevation_scans(local, ipr_lidar.CACHE) if args.survey_scan else None
        track_scan = ipr_terrain.agreed_scans(local, scans=scans) if scans else None  # (as ipr_terrain)
        found = structures.build(ways, structures.layered_outlines(outlines, raised), roads,
                                 ipr_terrain.sampler(tiles, N, T, step, gx0, gy0, labels), local, tiles, N, T, step, gx0, gy0, boxes,
                                 way_levels=way_levels, ramps_out=steep, streets=[line for line, _ in streets.values()],
                                 floors=ipr_terrain.drawn_floors(local), faces=faces, tracks=rail_lines, tracks_out=rail_levels, trams=tram_rails, pieces_out=bridge_pieces,
                                 tops=structures.terrace_polygons(terraces),
                                 scan=ipr_terrain.agreed_scans(local, scans=scans) if args.scan_deck_ends else None, scans=scans,
                                 track_scan=track_scan, rail_tunnels=rail_ways, deck_tracks=deck_tracks,
                                 tram_tunnels=rail_tunnels.load(local, AREAS[area], kind="tram"), tram_tracks_out=tram_levels, ground_edges=ground_edges.values())
        plazas = [p for p in bridge_pieces if p.plaza_lanes is not None]
        ring = lambda r: np.round(shapely.get_coordinates(r)[:-1], 2).tolist()  # noqa: E731
        surface_streets = structures.pad_streets(streets, street_edges, bridge_pieces)
        street_pads = structures.pads(ways, surface_streets, ground=ipr_terrain.sampler(tiles, N, T, step, gx0, gy0, labels))
        merged_tracks = shapely.line_merge(unary_union(tram_rails)) if tram_rails else None  # (trams only, as ipr_terrain)
        track_lines = [g for g in getattr(merged_tracks, "geoms", [merged_tracks]) if g is not None and g.geom_type == "LineString"]
        on_tracks = structures.track_pads(bridge_pieces, track_lines, ipr_terrain.sampler(tiles, N, T, step, gx0, gy0, labels), list(streets.values()),
                                               structures.terrace_tree(terraces), unary_union(tram_bridges), track_scan)
        on_tracks = structures.off_streets(on_tracks, street_pads)
        print(f"  {len(on_tracks)} tracks' ends brought to their decks over a notch in the ground")
        # (Together, where they meet at a deck's end at about one height: structures.joined_pads.)
        for n_pad, (pad, height) in enumerate(structures.joined_pads(on_tracks + street_pads, gap=structures.PAD_GAP, streets=surface_streets,
                                                                   ground=ipr_terrain.sampler(tiles, N, T, step, gx0, gy0, labels))):
            bx0, by0, bx1, by1 = pad.bounds
            for i in range(math.floor((bx0 - gx0) / T), math.floor((bx1 - gx0) / T) + 1):
                for j in range(math.floor((by0 - gy0) / T), math.floor((by1 - gy0) / T) + 1):
                    arr = tiles.get((i, j))
                    if arr is None:
                        continue
                    here = [q for q in shapely.get_parts(pad.intersection(boxes[(i, j)])) if q.geom_type == "Polygon" and q.area > 0.5]
                    listed = terraces.setdefault((i, j), [])
                    label = max([t["label"] for t in listed] + [1]) + 1
                    if not here or label > 255:
                        continue
                    listed.append({"label": label, "h": round(height, 2), "polys": [[ring(q.exterior), *(ring(r) for r in q.interiors)] for q in here]})
                    xs, ys = np.meshgrid(gx0 + i * T + np.arange(N + 1) * step, gy0 + j * T + np.arange(N + 1) * step)
                    on = shapely.contains_xy(pad, xs, ys)
                    arr[on] = height
                    labels.setdefault((i, j), np.zeros((N + 1, N + 1), dtype=np.uint8))[on] = label
                    ids.setdefault((i, j), {})[label] = -1 - n_pad
        ipr_terrain.pull_to_bridges(tiles, labels, found, N)
        if args.survey_scan:
            scan_at = ipr_lidar.sampler(ipr_lidar.CACHE, local)[0]
            lattice_at = ipr_terrain.sampler(tiles, N, T, step, gx0, gy0, labels)
            aloft = lambda xs, ys: lattice_at(xs, ys) - scan_at(xs, ys) > ipr_terrain.DECK_DEPTH
            keep, ends = ipr_terrain.deck_ends(ways, ground_edges.values(), aloft, way_levels)
            opened = ipr_terrain.under_decks(tiles, labels, terraces, found, scan_at, N, T, step, gx0, gy0, keep, ends, plazas)
            print(f"  ground lowered to the LiDAR's under bridges at {opened} points")

    if args.npz:
        i0, j0 = min(i for i, _ in tiles), min(j for _, j in tiles)
        ni, nj = max(i for i, _ in tiles) - i0 + 1, max(j for _, j in tiles) - j0 + 1
        h = np.full((nj * N + 1, ni * N + 1), np.nan, dtype=np.float32)
        lab = np.zeros(h.shape, dtype=np.uint8)
        raw = h.copy()
        for (i, j), arr in tiles.items():
            a, b = (i - i0) * N, (j - j0) * N
            h[b:b + N + 1, a:a + N + 1] = arr
            raw[b:b + N + 1, a:a + N + 1] = bare[(i, j)]
            if (i, j) in labels:
                lab[b:b + N + 1, a:a + N + 1] = labels[(i, j)]
        np.savez(args.npz, x=gx0 + (i0 * N + np.arange(h.shape[1])) * step, y=gy0 + (j0 * N + np.arange(h.shape[0])) * step, h=h, label=lab, bare=raw)
    if args.data:
        # (Not a tunnel's carriageway, as in ipr_terrain: for the step lines' `driven`.)
        write_map(args.data / f"{area}_now", OUT / f"{area}_now", tiles, labels, terraces, found, steep, tile_water, channels, boxes,
                  {k: s for k, s in streets.items() if not street_edges[k].get("tunnel")},
                  N, T, step, gx0, gy0, ti, tj, args.tiles,
                  [LineString(way["pts"]).buffer(way["w"] / 2, cap_style="flat" if way.get("ipr") else "round") for way in ways if way["kind"] == "bridge" and len(way["pts"]) > 1],
                  ipr_lidar.sampler(ipr_lidar.CACHE, local)[0] if args.step_lines_scan or args.wall_walk else None,
                  args.wall_walk, ids, soft,
                  ipr_lidar.sampler(ipr_lidar.CACHE, local)[0] if step_lines.STRAIGHT_CROWN else None,
                  way_levels, tile_rails, rail_levels, ground_rails, plazas, tram_levels,
                  {k for k, e in ground_edges.items() if e.get("tunnel")})
    print(f"{len(tiles)} tiles round {ti}_{tj} in {time.perf_counter() - started:.0f} s")


def write_map(out, built, tiles, labels, terraces, found, steep, tile_water, channels, boxes, streets, N, T, step, gx0, gy0, ti, tj, reach, decks=(), scan_at=None, wall_walk=False, ids=None, soft=None, crown_at=None,
              way_levels=(), tile_rails=None, rail_levels=None, ground_rails=None, plazas=(), tram_levels=(), mapped_tunnels=()):
    """A map folder for the offline checks: the window's tiles as built here (their
    heights and labels, bridge and tunnel levels, terraces and step lines, as
    ipr_terrain.main and layers.assemble write them), and a ring of tiles round them and
    the index linked from the built map."""
    (out / "tiles").mkdir(parents=True, exist_ok=True)
    for old in (out / "tiles").iterdir():
        old.unlink()
    inner = set(tiles)
    plain = np.zeros((N + 1, N + 1), dtype=np.uint8)
    index = json.loads((built / "index.json").read_text())
    own_grid = index["terrain"]["n"] != N + 1  # (another lattice: its own index, no ring of the built map's tiles)
    if own_grid:
        index["terrain"] = {**index["terrain"], "n": N + 1, "step": step}
        (out / "index.json").write_text(json.dumps(index))
    own = step_lines.lattice_reader(tiles, labels, N, T, step, gx0, gy0, ids)
    if scan_at is not None:
        own = step_lines.walk_reader(own, scan_at, decks) if wall_walk else step_lines.scan_reader(own, scan_at, decks)
    driven = step_lines.crossing(list(streets.values()), decks)
    # A tile with a deck cuttings() gave a tram track: its deckRails as layers.assemble
    # makes them, from these levels (the built map's know nothing of the deck; the rest
    # of the tile's are then not settled, see OnLevels.rails).
    tram_cuts = [LineString(w["pts"]) for w in way_levels if w.get("cut") and w.get("hw") == "tram"]
    # (And the streets on IPR's bridges the map has on the ground, structures.ipr_bridges:
    # their levels as layers.assemble gives them, which the built map's can't know.)
    ipr_ways = [LineString(w["pts"]) for w in way_levels if w.get("ipr")]
    level_tiles = {f"{i}_{j}": [{"level": lv, "kind": kind, "polys": polys} for lv, kind, _, polys in got]
                   for (i, j), got in found.items()}
    on_levels = structures.OnLevels(list(way_levels), level_tiles) if way_levels else None
    tunnels = layers.tunnel_shapes({"tiles": level_tiles})
    lines_at = {}
    for key in tiles:
        if terraces.get(key) or key in channels:
            own.home = key
            got = step_lines.for_tile(boxes[key].bounds, tile_water.get(key, []), terraces.get(key, []), own, driven, (soft or {}).get(key), channels.get(key))
            if got:
                lines_at[key] = got
    own.home = None
    if step_lines.STRAIGHT_TOPS:
        lattice = (tiles, labels, N, T, step, gx0, gy0) if step_lines.STRAIGHT_FILL else None
        walls, metres, raised = step_lines.straight_tops(lines_at, ids or {}, {k: boxes[k].bounds for k in lines_at}, lattice, driven, crown_at)
        print(f"  straight tops: {walls} stretches of wall, {metres:.0f} m moved, {raised} lattice points raised")
    # (The bridges' tracks laid again on the decks built here, as the assembly does, without
    # settling them: a deck carried on past its outline takes its tracks with it.)
    rail_on = structures.OnLevels([], {f"{i}_{j}": [{"level": lv, "kind": kind, "polys": polys} for lv, kind, _, polys in found[(i, j)]]
                                         for (i, j) in found}, rail_levels or [])
    for i in range(ti - reach - 1, ti + reach + 2):
        for j in range(tj - reach - 1, tj + reach + 2):
            k = f"{i}_{j}"
            if (i, j) not in inner:
                if own_grid:
                    continue
                for p in (built / "tiles").glob(f"{k}.*"):
                    if not p.name.startswith(f"{k}.ipr"):
                        (out / "tiles" / p.name).symlink_to(p)
                continue
            arr = tiles[(i, j)]
            raw = np.clip(np.round((arr - 100) / 0.1), 0, 65535).astype("<u2").tobytes() + labels.get((i, j), plain).astype(np.uint8).tobytes()
            (out / "tiles" / f"{k}.height.bin.gz").write_bytes(gzip.compress(raw, 1))
            t = json.loads((built / "tiles" / f"{k}.json").read_text())
            if (i, j) in channels:
                t["areas"]["water"] = tile_water[(i, j)]
            was = [(lv["level"], lv["kind"]) for lv in t.get("structures", [])]
            for key in ("structures", "terraces", "stepLines"):
                t.pop(key, None)
            if (i, j) in found:
                fine = lambda a: np.clip(np.round((np.nan_to_num(a, nan=100.0) - 100) * 100), 0, 65535).astype("<u2").tobytes()  # noqa: E731
                (out / "tiles" / f"{k}.levels.bin.gz").write_bytes(gzip.compress(b"".join(fine(h) for _, _, h, _ in found[(i, j)]), 1))
                t["structures"] = [{"level": lv, "kind": kind, "polys": polys, **({"ramps": steep[(i, j)][lv]} if steep.get((i, j), {}).get(lv) else {})}
                                   for lv, kind, _, polys in found[(i, j)]]
                structures.plaza_surfaces(t["structures"], plazas, boxes[(i, j)])
            # Assembly stripped the tunnel flag from ways the previous build
            # deemed shallow. Recover it from the source for newly kept bores.
            for e in (t.get("drive") or []) + (t.get("walk") or []):
                if e["id"] in mapped_tunnels and layers.in_tunnel(tunnels, e["pts"]):
                    e["tunnel"] = True
            # The built map still has tunnel flags at streets newly open on the ground.
            for p in plazas:
                for e in (t.get("drive") or []) + (t.get("walk") or []):
                    if e.get("tunnel") and len(e["pts"]) > 1 and p.shape.covers(LineString(e["pts"])):
                        for field in ("level", "levels", "tunnel"):
                            e.pop(field, None)
            # A different tunnel grouping can change the floor of a path
            # even if the tile still lists the same set of levels.
            if on_levels is not None:
                for e in (t.get("drive") or []) + (t.get("walk") or []):
                    if (e.get("tunnel") or e.get("hw") == "steps") and not e.get("levels"):
                        level = on_levels.edge(e)
                        if level is not None:
                            e["level"] = level
            if [(lv["level"], lv["kind"]) for lv in t.get("structures", [])] != was:
                print(f"  note: tile {k} has different structures ({was} before); rechecked tunnel edges only")
            # (Every tile with a copy of a street that runs onto one: a long edge is in each
            # tile it crosses, and the ribbons read whichever copy comes first.)
            under_ipr = None
            if on_levels is not None and ipr_ways and any(len(e["pts"]) > 1 and LineString(e["pts"]).distance(c) < 5
                                                          for edges in (t.get("drive") or [], t.get("walk") or []) for e in edges for c in ipr_ways):
                moved = 0
                for edges in (t.get("drive") or [], t.get("walk") or []):
                    for e in edges:
                        cut = on_levels.over_cutting(e)
                        if cut:
                            e.pop("level", None)
                            e.pop("levels", None)
                            e.pop("overCutting", None)
                            if len(cut) > 1:
                                e["levels"] = cut
                                if not on_levels.over_ipr(e):
                                    e["overCutting"] = True
                            else:
                                e["level"] = cut[0][1]
                            moved += 1
                print(f"  tile {k}: {moved} streets onto this build's decks on IPR's bridges")
                if t.get("structures"):
                    under_ipr = structures.ipr_deck_surfaces(t["structures"], t.get("roads"), way_levels, t.get("areas"))
            if on_levels is not None and tile_rails and (i, j) in tile_rails and any(boxes[(i, j)].intersects(c) for c in tram_cuts):
                rails, roads = tile_rails[(i, j)]
                t["deckRails"] = on_levels.rails(k, rails, roads)
                print(f"  tile {k}: deckRails from this build's levels (a tram's deck over a cutting)")
            if rail_levels is not None:
                # (The railway tunnels' tracks as built here, layers.tunnel_tracks; the bridges' stay the built map's.)
                t["rails"] = list((ground_rails or {}).get((i, j), [r for r in t.get("rails", []) if not r.get("tunnel")]))
                below, down = layers.tunnel_tracks(rail_levels, boxes[(i, j)])
                t["rails"] += down
                if "deckRails" in t:
                    t["deckRails"] = [r for r in t["deckRails"] if r["level"] > 0]
                layers.add_tram_tunnels(t, tram_levels, boxes[(i, j)])
                ground = list((ground_rails or {}).get((i, j), []))
                t["bridgeTracks"] = rail_on.rails(k, ground, kind="rail") + below
            if under_ipr:  # (as layers.assemble: once the streets and trams have their levels, where the ground is under the deck)
                bx, by = boxes[(i, j)].bounds[:2]
                decks_here = {lv: h for lv, kind, h, _ in found.get((i, j), []) if kind == "bridge"}

                def lattice(a, x, y):
                    u = min(a.shape[1] - 1.001, max(0.0, (x - bx) / step))
                    v = min(a.shape[0] - 1.001, max(0.0, (y - by) / step))
                    c, r = int(u), int(v)
                    fu, fv = u - c, v - r
                    return float((a[r, c] * (1 - fu) + a[r, c + 1] * fu) * (1 - fv) + (a[r + 1, c] * (1 - fu) + a[r + 1, c + 1] * fu) * fv)

                def over(level, x, y):
                    h = decks_here.get(level)
                    return math.nan if h is None else lattice(h, x, y) - lattice(arr, x, y)
                structures.ipr_clear_under(t, under_ipr, over)
            if terraces.get((i, j)):
                t["terraces"] = terraces[(i, j)]
            if lines_at.get((i, j)):
                t["stepLines"] = lines_at[(i, j)]
            (out / "tiles" / f"{k}.json").write_text(layers.dumps(t))
    # The game loads a tile's level heights only where the index lists it as having
    # levels: a tile that has them here and not in the built map gets its own index
    # (a tram's deck over a footway's cutting had none, and the trams sank to the floor).
    listed = set(index["terrain"].get("structures") or [])
    here = {f"{i}_{j}" for (i, j) in inner if found.get((i, j))}
    gone = {f"{i}_{j}" for (i, j) in inner} - here
    if not own_grid and (here - listed or gone & listed):
        index["terrain"] = {**index["terrain"], "structures": sorted((listed - gone) | here)}
        if (out / "index.json").is_symlink() or (out / "index.json").exists():
            (out / "index.json").unlink()  # (a link to the built map's: not written through)
        (out / "index.json").write_text(json.dumps(index))
        print(f"  own index: levels listed for {sorted(here - listed)}, none for {sorted(gone & listed)}")
    elif not own_grid and (out / "index.json").exists() and not (out / "index.json").is_symlink():
        (out / "index.json").unlink()  # (an earlier run's own index: the built map's again)
    for name in ("index.json", "road-profile.json"):
        if (built / name).exists() and not (out / name).exists():
            (out / name).symlink_to(built / name)


if __name__ == "__main__":
    sys.exit(main())
