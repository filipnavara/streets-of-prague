"""run.py solve|judge OUT [--only a,b] [--weld] [--grid T|T2|none] [--jobs 3]: the tuning tiles, each solved alone at 90 m of records.

OUT/<census|regions>/mesh/<i>_<j>.pkl and OUT/<set>/reports/<i>_<j>.json, as the runner's cache.py keeps them. OUT/<set>/mesh/stamp.json has the
code, the inputs' product and the switches; a folder solved otherwise is refused, and every kept solve says its switches and the switches are
checked again when it is judged. The judge always reads the map-metre records, whatever the solve was given (one ruler)."""
import argparse, json, pickle, sys, time, traceback, types
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path
import numpy as np
import cache as C
from terrain3 import sources as S, verdict as V
from terrain3.spikes import census as CEN, records as R

TILES = json.loads((Path(__file__).resolve().parents[2] / "tiles.json").read_text(encoding="utf-8"))
SETS = {"census": "300", "regions": "regions"}


def units(only=None):
    want = set(TILES["tuning"])
    for s, w in SETS.items():
        for u in C.units(w):
            if u[1] in want and (not only or u[1] in only):
                yield s, u


def one(job):
    s, u, chosen, sw, verdict, dst, stamp = job
    from terrain3.build import restrict, solve_window
    from terrain3_compare import area
    t0, key = time.perf_counter(), u[1]
    try:
        tile, m = u[3]
        box = [int(np.floor(tile[0] - m)), int(np.floor(tile[1] - m)), int(np.ceil(tile[2] + m)), int(np.ceil(tile[3] + m))]
        read = {"grid": sw["grid"]} if sw["grid"] else {}
        data = restrict(R.read_box(box, chosen=chosen, **read), box)
        V.attach(data, verdict, box)
        r = solve_window(data, [tile], log=lambda *a: None, **{k: True for k in ("weld", "one") if sw[k]})
        extra = {"mesh sha": area.digest(r), "switches": sw, "code": stamp}
        slim, dropped = types.SimpleNamespace(), []
        for k, v in vars(r).items():
            try:
                pickle.dumps(v)
                setattr(slim, k, v)
            except Exception:
                dropped.append(k)
        extra["dropped"] = dropped
        blob, st = pickle.dumps({"r": slim, "extra": extra}), "ok"
    except Exception as e:
        blob, st = pickle.dumps({"error": f"{type(e).__name__}: {e}", "cls": type(e).__name__, "where": traceback.format_exc()[-1500:]}), f"REFUSED {type(e).__name__}: {e}"[:200]
    f = Path(dst) / f"{key}.tmp"
    f.write_bytes(blob)
    f.replace(f.with_suffix(".pkl"))
    return s, key, st, round(time.perf_counter() - t0, 1)


def report(job):
    s, u, verdict, mesh, chosen, dst, sw = job
    kept = pickle.loads((Path(mesh) / f"{u[1]}.pkl").read_bytes())
    if "extra" in kept and kept["extra"]["switches"] != sw:
        raise SystemExit(f"{u[1]}: solved with {kept['extra']['switches']}, not {sw}")
    del kept
    key, rep = C._judge_one(u, verdict, mesh, None, chosen)
    rep = {k: v for k, v in rep.items() if k not in ("ms", "dropped", "window", "code", "switches")}
    (Path(dst) / f"{key}.json").write_text(json.dumps({"unit": key, **rep}, ensure_ascii=False), encoding="utf-8")
    return s, key, rep["status"], rep.get("clusters")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("what", choices=["solve", "judge"])
    ap.add_argument("out", type=Path)
    ap.add_argument("--only")
    ap.add_argument("--weld", action="store_true")
    ap.add_argument("--one", action="store_true")
    ap.add_argument("--grid", choices=["none", "T", "T2"], default="none")
    ap.add_argument("--jobs", type=int, default=10)
    a = ap.parse_args()
    assert a.jobs <= 10
    grid = None
    if a.grid != "none":
        ix = json.loads((CEN.MAP / "index.json").read_text(encoding="utf-8"))
        grid = R.tile_grid(ix, 1.25 if a.grid == "T2" else 0.0)
    sw = {"weld": a.weld, "one": a.one, "grid": None if grid is None else list(grid)}
    from terrain3 import osm_index
    osm_index.find(S.CACHE / "osm" / "praha.osm.pbf")
    verdict = V.VERDICT / f"store-{V.store_key()[0]}"
    assert (verdict / "meta.json").exists(), verdict
    stamp = {"code": C.code_stamp(), **sw, "verdict": verdict.name}
    for s in SETS:
        (a.out / s / "mesh").mkdir(parents=True, exist_ok=True), (a.out / s / "reports").mkdir(exist_ok=True)
        f = a.out / s / "mesh" / "stamp.json"
        if f.exists() and json.loads(f.read_text()) != stamp:
            sys.exit(f"{f} was solved otherwise: {f.read_text()} now {stamp}")
        f.write_text(json.dumps(stamp))
    only = set(a.only.split(",")) if a.only else None
    t0 = time.time()
    with ProcessPoolExecutor(a.jobs) as ex:
        futs = []
        for s, u in units(only):
            mesh, dst = a.out / s / "mesh", a.out / s / "reports"
            if a.what == "solve":
                if not (mesh / f"{u[1]}.pkl").exists():
                    futs.append(ex.submit(one, (s, u, R.picked(C.pick_of(u)), sw, str(verdict), str(mesh), stamp["code"])))
            else:
                futs.append(ex.submit(report, (s, u, str(verdict), str(mesh), R.picked(C.pick_of(u)), str(dst), sw)))
        print(len(futs), "to", a.what, stamp, flush=True)
        for n, fu in enumerate(as_completed(futs), 1):
            print(n, *fu.result(), time.strftime("%H:%M:%S"), flush=True)
    print("wall", round(time.time() - t0), "s", flush=True)


if __name__ == "__main__":
    main()
