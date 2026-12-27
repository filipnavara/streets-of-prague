"""mutants.py: my own breaks of walls.py; run in a copy's folder by the module's own tests, each in its own process"""
import subprocess, sys, os, shutil
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
C = Path(__file__).resolve().parents[1]; src = (C / "d20026251/pipeline/terrain3/walls.py").read_text(encoding="utf-8")
M = {
 "none": ("", ""),
 "spacing 2 m (the retune undone)": ("SPACING = 1.0", "SPACING = 2.0"),
 "start needs no step over EVEN for TOLD only": ("strip & (np.abs(self.step) <= EVEN * wide)", "strip & (np.abs(self.step) < EVEN * wide * .5)"),
 "side box 2 m along": ("ALONG = 4.0", "ALONG = 2.0"),
 "FEW 1": ("FEW = 3 ", "FEW = 1 "),
 "smear not asked": ("(lidar.range < SMEAR)", "(lidar.range < 99.)"),
 "buildings not a cover": ("cover = [over, *(outline(a) for a in data[\"areas\"] if a[\"kind\"] == \"building\")]", "cover = [over]"),
 "ends' records to the nearest metre only": ("np.round(xy * 100)", "np.round(xy)"),
 "level not asked of lines": ("if l[\"level\"] == 0 and l[\"kind\"] in LINES", "if l[\"kind\"] in LINES"),
 "level not asked of areas": ("if a[\"level\"] == 0 and a[\"kind\"] in KINDS", "if a[\"kind\"] in KINDS"),
 "kind not asked of lines": ("and l[\"kind\"] in LINES and", "and"),
 "areas' outlines not cut": ("            lines += [shapely.get_coordinates(g)", "            [shapely.get_coordinates(g)"),
 "run by straight distance none (RUN 19)": ("RUN = 20.0", "RUN = 19.0"),
 "strip ends at the first line crossed": ("np.maximum.at(wide, i, d + OFF)", "pass"),
 "strip CLEAR not taken off": ("np.maximum(end - CLEAR, 0.0)", "end"),
 "both strips together may be over ACROSS": ("~(wide <= ACROSS)", "~(wide <= 99)"),
 "covered by any of it": (".mean(1) > 0.5", ".mean(1) > 0.0"),
 "covered only if all": (".mean(1) > 0.5", ".mean(1) > 0.99"),
 "HIGH on the other side": ("low = np.where(self.step > 0, 1, 0)", "low = np.where(self.step > 0, 0, 1)"),
 "gentle run-through": ("(self.kind == TOLD) & ~self.gentle", "(self.kind == TOLD)"),
 "reads no farther than ACROSS": ("return past + ACROSS + np.hypot(NEAR, ALONG) + 1.5", "return past + ACROSS"),
 "net only of the window": ("net = pieces(data, far)", "net = pieces(data, win)"),
 "half way at unknown -> whole way": ("np.where(know & ~on, big[a] - s, 1.0), ga)", "np.where(know & ~on, big[a] - s, 1.0), ga + gb)"),
 "back part dropped": ("np.maximum.at(back, (b, hb), np.clip(end - ga, 0.0, gb))", "pass"),
 "alone end dropped": ("out = np.where(alone & self.wall[:, None]", "out = np.where(alone & False & self.wall[:, None]"),
 "stations past the window kept": ("i = (p[:, 0] >= win[0]) & (p[:, 0] <= win[2]) & (p[:, 1] >= win[1]) & (p[:, 1] <= win[3])", "i = np.ones(len(p), bool)"),
 "own-line OFF 0": ("OFF = 0.05 ", "OFF = 0.0 "),
 "GO inclusive swap start>=go": ("first = np.flatnonzero(big[hot] > start)", "first = np.flatnonzero(big[hot] > go)"),
 "plane weight 0.15 -> 1.5": ("/ 0.15) ** 2)", "/ 1.5) ** 2)"),
 "near points when few are clear: never": ("ok = clear | (np.bincount(a[clear], minlength=len(at)) < FEW)[a]", "ok = clear"),
 "on a line: read": ("ok = off > 0.7 * CLEAR", "ok = off > -1"),
 "round to 10 cm": ("for p in lines]), 2) + 0.0", "for p in lines]), 1) + 0.0"),
 "swap forgets y": ("(s[:, 0] > s[:, 2]) | (s[:, 0] == s[:, 2]) & (s[:, 1] > s[:, 3])", "(s[:, 0] > s[:, 2])"),
 "a building of another level no cover": ("if a[\"kind\"] == \"building\")]", "if a[\"kind\"] == \"building\" and a[\"level\"] == 0)]"),
 "THE REPAIR undone: nodes by a hidden cell that took a stand-in": ("~np.isfinite(z) | lidar.stand, 1", "~np.isfinite(z), 1"),
 "only what is carried, not holes themselves": ("~np.isfinite(z) | lidar.stand, 1", "lidar.stand, 1"),
 "nodes beside a hole read": ("& ~gap[j0:j1 + 1, i0:i1 + 1]", ""),
}
def go(kv):
    n, (a, b) = kv; assert n == "none" or src.count(a) == 1, (n, src.count(a)); d = C / "mut" / str(list(M).index(n)); (d / "terrain3").mkdir(parents=True, exist_ok=True)
    for f in (C / "d20026251/pipeline/terrain3").glob("*.py"): shutil.copy(f, d / "terrain3")
    (d / "terrain3/walls.py").write_text(src.replace(a, b) if a else src, encoding="utf-8"); shutil.copy(C / "d20026251/pipeline/test_terrain3_walls.py", d)
    r = subprocess.run([sys.executable, "-B", "-m", "unittest", "test_terrain3_walls"], cwd=d, capture_output=True, text=True, env=dict(os.environ, PYTHONPATH=str(d) + os.pathsep + str(C / "d20026251/pipeline"))); shutil.rmtree(d)
    f = [l.split()[1] for l in r.stderr.splitlines() if l.startswith(("FAIL:", "ERROR:"))]; return n, r.returncode, f
if __name__ == "__main__":
    with ThreadPoolExecutor(int(sys.argv[1])) as ex:
        for n, c, f in ex.map(go, M.items()): print(f"{'caught' if c else 'NOT CAUGHT':11s} {n:52s} {len(f)} {f[:2]}", flush=True)
