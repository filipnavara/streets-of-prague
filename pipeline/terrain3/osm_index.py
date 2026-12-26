"""OSM's ways for `sources.osm_ways`, read once from an extract into an index, each window then
cut from it in Python: the same ways, in the same order, with the same tags, nodes and points
as `osmium extract -s complete_ways -b` and `osmium cat` give (every kept way with a node in the
box, inclusive, on osmium's 1e-7 degree grid; all its nodes).

The index reads the extract through the same OPL reader and tag filter as osmium's path
(`sources._opl`, `sources._kept`): one definition, so a change to the reader changes both.

The index is .cache/terrain3/osm/<extract's name>.index.pkl. It holds the extract's size, mtime
and sha256, and a hash of the reading code (`code`: `sources.osm_ways`, `_osmium_ways`, `_opl`,
`_kept` and `INDOORS`, and this file's bytes as they are on disk: a checkout with CRLF line
ends refuses an index built from one with LF, and the other way round, until it is rebuilt).
`sources.osm_ways` reads an extract through its index
where there is one, and refuses (`Stale`) where the extract or that code has changed since it
was built: it is never rebuilt behind anyone's back. Without an index, `sources.osm_ways` runs
osmium as before.

    python -m terrain3.osm_index build [PBF]   # PBF: .cache/osm/praha.osm.pbf; about 15 s, 93 MB
    python -m terrain3.osm_index check [PBF] [--tiles N]   # osmium against the index on N tiles' boxes and the map's
"""
import argparse
import hashlib
import json
import pickle
import re
import subprocess
import sys
import time
from pathlib import Path

import numpy as np

from . import sources as S

FOLDER = S.OUT / "osm"
FORMAT = 1


class Stale(Exception):
    """The index was built from another extract, or by other code. Rebuild it (`build`)."""


def path_of(pbf):
    return FOLDER / f"{Path(pbf).name}.index.pkl"


def identity(pbf):
    """The extract's size, mtime and sha256."""
    pbf = Path(pbf)
    st = pbf.stat()
    h = hashlib.sha256()
    with pbf.open("rb") as f:
        while part := f.read(1 << 22):
            h.update(part)
    return {"name": pbf.name, "size": st.st_size, "mtime_ns": st.st_mtime_ns, "sha256": h.hexdigest()}


def code():
    """A hash of what decides which ways are kept and how they are read."""
    import inspect
    h = hashlib.sha256()
    h.update(inspect.getsource(S.osm_ways).encode())
    h.update(inspect.getsource(S._osmium_ways).encode())
    h.update(inspect.getsource(S._opl).encode())
    h.update(inspect.getsource(S._kept).encode())
    h.update(repr(S.INDOORS).encode())
    h.update(Path(__file__).read_bytes())
    h.update(str(FORMAT).encode())
    return h.hexdigest()


def build(pbf, out=None, log=print):
    """Read the whole extract (`osmium cat`, OPL, read by `sources._opl` as osmium's path reads
    a box) and write its index of the ways `osm_ways` keeps, with their nodes' locations."""
    pbf = Path(pbf)
    out = Path(out) if out else path_of(pbf)
    t = time.time()
    who = identity(pbf)
    proc = subprocess.Popen([S.OSMIUM, "cat", str(pbf), "-f", "opl"], stdout=subprocess.PIPE, encoding="utf-8", bufsize=1 << 20)
    node_id, node_xs, node_ys, ways = [], [], [], []
    for kind, i, a, b in S._opl(proc.stdout):
        if kind == "n":
            node_id.append(int(i))
            node_xs.append(a)
            node_ys.append(b)
        else:
            ways.append((i, a, b))
    proc.stdout.close()
    if proc.wait() != 0:
        raise RuntimeError(f"osmium cat {pbf} failed")
    ids = np.array(node_id, np.int64)
    xy = np.column_stack([np.array(node_xs, float), np.array(node_ys, float)]).reshape(-1, 2)
    order = np.argsort(ids, kind="stable")
    ids, xy = ids[order], xy[order]
    # Per kept way, its nodes' rows (-1: no location in the extract), and only those nodes kept.
    flat = np.array([int(n) for _, _, nodes in ways for n in nodes], np.int64)
    owner = np.repeat(np.arange(len(ways)), [len(nodes) for _, _, nodes in ways]).astype(np.int64)
    pos = np.searchsorted(ids, flat)
    pos[pos >= len(ids)] = 0
    rows = np.where((ids[pos] == flat) if len(ids) else np.zeros(len(flat), bool), pos, -1)
    used = np.unique(rows[rows >= 0])
    rows = np.where(rows >= 0, np.searchsorted(used, np.maximum(rows, 0)), -1)
    ids, xy = ids[used], xy[used]
    blob = {"format": FORMAT, "pbf": who, "code": code(), "ways": ways, "xy": xy, "fixed": np.round(xy * 1e7).astype(np.int64), "rows": rows, "owner": owner,
            "start": np.r_[0, np.cumsum(np.bincount(owner, minlength=len(ways)))].astype(np.int64)}
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.with_suffix(".part")
    tmp.write_bytes(pickle.dumps(blob, protocol=5))
    tmp.replace(out)
    log(f"osm index {out}: {len(ways)} ways, {len(ids)} nodes, {out.stat().st_size / 1e6:.1f} MB, {time.time() - t:.1f} s")
    return out


_loaded = {}


def find(pbf):
    """The extract's index, checked against the extract and the code; None where none is built.
    Raises `Stale` on any difference. Checked once per process: a loaded index is kept and not
    checked again, so an extract or code changed while a process runs is caught by the next
    process (runs read a fixed extract; rebuild the index between runs, never during one)."""
    f = path_of(pbf)
    key = str(Path(pbf).resolve())
    if key in _loaded:
        return _loaded[key]
    if not f.is_file():
        return None
    ix = pickle.loads(f.read_bytes())
    why = []
    if ix.get("format") != FORMAT:
        why.append(f"format {ix.get('format')}, not {FORMAT}")
    else:
        now = identity(pbf)
        why += [f"{k} {ix['pbf'].get(k)} now {now[k]}" for k in ("name", "size", "mtime_ns", "sha256") if ix["pbf"].get(k) != now[k]]
        if ix["code"] != code():
            why.append("the reading code (sources.osm_ways, _osmium_ways, _opl, _kept, INDOORS or osm_index.py) changed since it was built")
    if why:
        raise Stale(f"{f} does not belong to {pbf}: " + "; ".join(why) + f". Rebuild it: python -m terrain3.osm_index build {pbf}")
    # (The index is about 430,000 objects that live as long as the process: out of the
    # collector's way. `gc.freeze` moves every object alive at this moment into the permanent
    # generation, not only the index's: whatever the process holds then is never scanned or
    # collected by the cycle collector again. Freed by reference counting as ever, but a cycle
    # among them stays till the process ends. Once per process, when the index is first loaded.)
    import gc
    gc.collect()
    gc.freeze()
    _loaded[key] = ix
    return ix


def corner(v):
    """A box corner on osmium's 1e-7 degree grid, as `osmium extract -b` reads the decimal
    string `sources._osmium_ways` gives it (`str(v)`): libosmium reads the digits, not a double,
    and rounds half away from zero. (Checked against osmium 1.19.1, libosmium 2.23.1: 14.40100005
    is 144010001 and 14.401000049999999 is 144010000, though both are the double whose product
    with 1e7 is 144010000.5; -0.00000005 is -1.) In whole numbers, so no double rounds it again."""
    sign, whole, part, exp = re.fullmatch(r"([-+]?)(\d*)\.?(\d*)(?:[eE]([-+]?\d+))?", str(v)).groups()
    n, shift = int(whole + part or "0"), int(exp or 0) - len(part) + 7   # (v = n x 10^(shift - 7))
    if shift >= 0:
        k = n * 10 ** shift
    else:
        k, rest = divmod(n, 10 ** -shift)
        k += 2 * rest >= 10 ** -shift
    return -k if sign == "-" else k


def ways(ix, bbox):
    """As `sources.osm_ways(pbf, bbox)` on the extract `ix` was built from."""
    lo = np.array([corner(v) for v in bbox[:2]], np.int64)
    hi = np.array([corner(v) for v in bbox[2:]], np.int64)
    rows, owner, fixed = ix["rows"], ix["owner"], ix["fixed"]
    have = rows >= 0
    p = fixed[np.where(have, rows, 0)] if len(fixed) else np.zeros((len(rows), 2), np.int64)
    inside = have & (p[:, 0] >= lo[0]) & (p[:, 0] <= hi[0]) & (p[:, 1] >= lo[1]) & (p[:, 1] <= hi[1])
    out = []
    xy, start = ix["xy"], ix["start"]
    for k in np.unique(owner[inside]).tolist():
        i, t, n = ix["ways"][k]
        sel = rows[start[k]:start[k + 1]]
        out.append({"id": i, "tags": dict(t), "nodes": list(n), "pts": np.array([xy[r] for r in sel if r >= 0])})
    return out


def check(pbf, tiles=60, seed=0, log=print):
    """osmium against the index on the map's box and `tiles` random census tiles' boxes (90 m
    round): {boxes, different}."""
    from .spikes import census as CEN
    from .spikes import records as R
    if find(pbf) is None:
        raise FileNotFoundError(f"no index for {pbf}: python -m terrain3.osm_index build {pbf}")
    frame = S.Frame(R.BBOX)
    grid = json.loads((CEN.MAP / "index.json").read_text(encoding="utf-8"))
    keys = sorted({k for k, _, _ in CEN.tiles("census")})
    pick = np.random.default_rng(seed).choice(len(keys), min(tiles, len(keys)), replace=False)
    boxes = [tuple(R.BBOX)]
    for n in sorted(pick.tolist()):
        i, j = map(int, keys[n].split("_"))
        x0, y0, x1, y1 = R.tile_box(i, j, grid)
        lon, lat = frame.wgs.transform([x0 - 90, x0 - 90, x1 + 90, x1 + 90], [y0 - 90, y1 + 90, y0 - 90, y1 + 90], direction="INVERSE")
        boxes.append((min(lon), min(lat), max(lon), max(lat)))
    ix, bad, n_ways = find(pbf), 0, 0
    for bb in boxes:
        old, new = S._osmium_ways(pbf, bb), ways(ix, bb)
        n_ways += len(old)
        same = len(old) == len(new) and all(o["id"] == w["id"] and o["tags"] == w["tags"] and o["nodes"] == w["nodes"] and o["pts"].shape == w["pts"].shape and np.array_equal(o["pts"], w["pts"]) for o, w in zip(old, new))
        bad += not same
        if not same:
            log(f"DIFFERENT {bb}: osmium {len(old)} ways, index {len(new)}")
    out = {"boxes": len(boxes), "ways": n_ways, "different": bad}
    log(json.dumps(out))
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("what", choices=["build", "check"])
    ap.add_argument("pbf", nargs="?", default=str(S.CACHE / "osm" / "praha.osm.pbf"))
    ap.add_argument("--tiles", type=int, default=60)
    a = ap.parse_args()
    if a.what == "build":
        build(a.pbf)
    else:
        sys.exit(1 if check(a.pbf, a.tiles)["different"] else 0)


if __name__ == "__main__":
    main()
