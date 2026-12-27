"""run.py WHICH JOBS V1,V2.. [tiles]: each kept tile judged by each variant. Reports in X/runs/V/WHICH/reports. Finished ones are kept."""
import json, sys, time
from concurrent.futures import ProcessPoolExecutor
import kit
def one(j):
    which, key, vs = j; t0 = time.time()
    vs = [v for v in vs if not (kit.X / f"runs/{v}/{which}/reports/{key}.json").exists()]
    if not vs: return key, "kept"
    u, data, out, kept = kit.tile(which, key); t1 = time.time(); said = []
    if data is None:
        for v in vs: (kit.X / f"runs/{v}/{which}/reports/{key}.json").write_text(json.dumps({"unit": key, "stratum": u[2], "status": "refused", "cls": kept.get("cls"), "why": kept["error"]}), encoding="utf-8")
        return key, "refused"
    r = kept["r"]; m = kit.Mesh(r.mesh.t, r.mesh.owner)
    for v in vs:
        rep = kit.judge(v, u, data, out, r, m, kept["extra"]); (kit.X / f"runs/{v}/{which}/reports/{key}.json").write_text(json.dumps(rep, ensure_ascii=False), encoding="utf-8")
        said.append((v, rep["status"], rep.get("clusters", rep.get("where"))))
    return key, round(t1 - t0, 1), round(time.time() - t1, 1), said
if __name__ == "__main__":
    which, jobs, vs = sys.argv[1], int(sys.argv[2]), sys.argv[3].split(","); assert jobs <= 10
    keys = sys.argv[4].split(",") if len(sys.argv) > 4 else kit.NINE if which == "nine" else sorted(p.stem for p in kit.MESH[which].glob("*_*.pkl"))
    for v in vs: (kit.X / f"runs/{v}/{which}/reports").mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    with ProcessPoolExecutor(jobs) as ex:
        for r in ex.map(one, [(which, k, vs) for k in keys]): print(*r, flush=True)
    print("wall", round(time.time() - t0))
