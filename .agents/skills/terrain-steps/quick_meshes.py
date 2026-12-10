"""quick_meshes.py: a change to how the ground and the roads are meshed, tried on the tiles that matter instead of
the whole city. Minutes, where the full mesh build of praha takes over an hour.

A built map (--from) is cloned (APFS clones: seconds, next to no disk), together with the tin work folder its meshes
were made from (--tin: the targets, surfaces and refusals). Only the tiles round the given places are meshed again,
with the pipeline of --code; every other tile keeps the built map's mesh. Then the whole city's road and deck checks
and the road gate, against the built map itself (so only what the change did shows) and against --baseline if given.

The places: the blocked places of a road gate's result (--gate, its blockingItems), coordinates (--at), or tiles
(--tiles), each with --ring tiles round it (1: its 3 x 3).

    # what would the gate say about tfix12's 62 blocked places with held patches switched off?
    python3 .agents/skills/terrain-steps/quick_meshes.py --code /scratch/src-nohold \\
        --from <build>/public/data --tin <build>/pipeline/.cache/tin/praha \\
        --gate stages/tfix12/gate-vs-tfix7.json --baseline stages/tfix7/baseline.json --out /scratch/qm/nohold

Run it with the same code as the map was built with first: it must give the built map's numbers back exactly, or the
test isn't telling you about the change. It can't see a place outside the tiles it meshed (a change that helps here
can hurt elsewhere), and it doesn't build terrain or targets: for a change to ipr_terrain.py, structures.py or
tin-target.mjs, build the terrain and targets of the same tiles first (window.py, tin-target.mjs --tiles). Before a
change goes in, one full build.
"""
import argparse, json, math, os, shutil, subprocess, sys, time
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]


def tile_of(index, lat, lon):
    bw, bs, be, bn = index["bbox_wgs84"]
    la0, lo0 = (bs + bn) / 2, (bw + be) / 2
    r = math.pi / 180
    m_lat = 111132.92 - 559.82 * math.cos(2 * la0 * r)
    m_lon = 111412.84 * math.cos(lat * r) - 93.5 * math.cos(3 * lat * r)
    ox, oy = index["origin"]
    return int(((lon - lo0) * m_lon + ox) // index["tile"]), int(((lat - la0) * m_lat + oy) // index["tile"])


def run(cmd, log, cwd, check=False):
    with open(log, "w") as f:
        p = subprocess.run(cmd, cwd=cwd, stdout=f, stderr=subprocess.STDOUT)
    if check and p.returncode not in (0, 3):  # (tin_tiles: 3 is "tiles at odds", a report and not a failure)
        sys.exit(f"{cmd[1] if len(cmd) > 1 else cmd[0]} failed ({p.returncode}): see {log}")
    return p.returncode


def checks(data, out, area):
    """The whole city's road and deck checks of one map (a minute), side by side; their gate baseline."""
    out.mkdir(parents=True, exist_ok=True)
    road = subprocess.Popen(["node", "scripts/check-road-flatness.mjs", area, "--data", str(data), "--save", str(out / "road.json"),
                             "--worst", "1", "--scan", "off", "--places", "scripts/road-places.json"],
                            cwd=REPO, stdout=open(out / "road.txt", "w"), stderr=subprocess.STDOUT)
    decks = subprocess.Popen(["node", "scripts/check-bridge-decks.mjs", area, "--data", str(data), "--save", str(out / "bridges.json"),
                              "--worst", "1"], cwd=REPO, stdout=open(out / "bridges.txt", "w"), stderr=subprocess.STDOUT)
    road.wait(); decks.wait()
    run(["node", "scripts/road-gate.mjs", area, "--road", str(out / "road.json"), "--bridges", str(out / "bridges.json"),
         "--baseline", "off", "--write-baseline", str(out / "baseline.json")], out / "baseline.log", REPO)


def gate(out, baseline, name, area):
    run(["node", "scripts/road-gate.mjs", area, "--road", str(out / "road.json"), "--bridges", str(out / "bridges.json"),
         "--baseline", str(baseline), "--md", str(out / f"gate-vs-{name}.md"), "--save", str(out / f"gate-vs-{name}.json"),
         "--warn", "--list", "80"], out / f"gate-vs-{name}.log", REPO)
    g = json.loads((out / f"gate-vs-{name}.json").read_text())
    return g


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--code", type=Path, default=REPO, help="the checkout whose pipeline/ makes the meshes (default this one)")
    ap.add_argument("--from", dest="src", type=Path, required=True, help="the built map's data folder (holding <area>_now)")
    ap.add_argument("--tin", type=Path, required=True, help="the tin work folder the built map's meshes came from")
    ap.add_argument("--out", type=Path, required=True, help="a new folder, not under public/ (the dev server would read it)")
    ap.add_argument("--area", default="praha")
    ap.add_argument("--gate", type=Path, action="append", default=[], help="a road-gate.mjs --save result: its blocked places")
    ap.add_argument("--at", action="append", default=[], help="lat,lon")
    ap.add_argument("--tiles", help="i_j,…")
    ap.add_argument("--ring", type=int, default=1, help="tiles round each place meshed again (default 1)")
    ap.add_argument("--baseline", type=Path, help="a road-gate baseline to judge against as well (as --write-baseline writes it)")
    ap.add_argument("--jobs", type=int, default=max(1, (os.cpu_count() or 2) - 1))
    a = ap.parse_args()

    out = a.out.resolve()
    if "public" in out.parts:
        sys.exit("--out under public/: the dev server would start reading it (51,000 files stalled it once)")
    if out.exists():
        sys.exit(f"{out} exists: give a new folder")
    index = json.loads((a.src / f"{a.area}_now" / "index.json").read_text())
    places = []
    for g in a.gate:
        places += [tuple(b["f"]["at"]) for b in json.loads(g.read_text())["blockingItems"] if "f" in b]
    places += [tuple(map(float, s.split(","))) for s in a.at]
    own = {tile_of(index, lat, lon) for lat, lon in places}
    own |= {tuple(map(int, k.split("_"))) for k in (a.tiles.split(",") if a.tiles else [])}
    if not own:
        sys.exit("no places: give --gate, --at or --tiles")
    have = {p.name[:-5] for p in (a.src / f"{a.area}_now" / "tiles").glob("*_*.json")}
    keys = sorted({f"{i + di}_{j + dj}" for i, j in own for di in range(-a.ring, a.ring + 1)
                   for dj in range(-a.ring, a.ring + 1)} & have, key=lambda k: tuple(map(int, k.split("_"))))
    print(f"{len(places)} places in {len(own)} tiles; {len(keys)} tiles to mesh again (of {len(have)})", flush=True)

    t0 = time.time()
    out.mkdir(parents=True)
    data = out / "data"
    clone = ["cp", "-c", "-R"] if sys.platform == "darwin" else ["cp", "-R", "--reflink=auto"]
    subprocess.run(clone + [str(a.src), str(data)], check=True)
    subprocess.run(clone + [str(a.tin), str(data / f"tin-{a.area}")], check=True)  # (tin_tiles' own work folder there)
    print(f"cloned in {time.time() - t0:.0f} s", flush=True)

    start = out / "start"
    t1 = time.time()
    checks(a.src, start, a.area)  # (the built map as it is: what the change is judged against)
    py = a.code / "pipeline" / ".venv" / "bin" / "python"
    cmd = ([str(py)] if py.exists() else ["uv", "run", "python"]) + [
        "tin_tiles.py", a.area, "--data", str(data), "--tiles", ",".join(keys), "--keep-target", "--road-model",
        "--road-refused", "--jobs", str(a.jobs)]
    run(cmd, out / "build.log", a.code / "pipeline", check=True)
    print(f"meshed in {time.time() - t1:.0f} s", flush=True)

    new = out / "new"
    checks(data, new, a.area)
    rows = [("the built map", gate(new, start / "baseline.json", "start", a.area))]
    if a.baseline:
        rows.append((a.baseline.parent.name or str(a.baseline), gate(new, a.baseline, "baseline", a.area)))
    for name, g in rows:
        print(f"against {name}: {g['carPlaces']} places over a limit on car streets, {g['blocking']} blocked")
    for g in a.gate:
        before = {(b["f"]["id"], b["f"]["measure"]) for b in json.loads(g.read_text())["blockingItems"] if "f" in b}
        after = {(b["f"]["id"], b["f"]["measure"]) for b in rows[-1][1]["blockingItems"] if "f" in b}
        print(f"{g}: of its {len(before)} blocked places {len(before & after)} still blocked, {len(after - before)} blocked anew")
    print(f"done in {time.time() - t0:.0f} s: {out}/new/gate-vs-*.md")


if __name__ == "__main__":
    main()
