"""mut.py: each rule of walls.py broken once, in memory; the unit tests must then fail."""
import sys, types, unittest, io, importlib
from pathlib import Path
T = Path(__file__).resolve().parents[1] / "d20026251/pipeline"; sys.path.insert(0, str(T))
import terrain3
src = (T / "terrain3/walls.py").read_text(encoding="utf-8")
M = {"none": ("GO = 0.35 ", "GO = 0.35 "), "start bar": ("START = STEP ", "START = 0.4 "), "end bar": ("GO = 0.35 ", "GO = 0.6 "), "no interpolated end": ("(ga + gb) * (big[a] - go) / np.where(know & ~on, big[a] - s, 1.0), ga)", "ga, ga)"), "run": ("RUN = 20.0", "RUN = 40.0"), "run not cut at RUN": ("np.where(on, ga + gb, end), RUN - d[a]))", "np.where(on, ga + gb, end), 99.0))"),
     "steepness": ("EVEN = 0.6 ", "EVEN = 0.0 "), "low side's line": ("] = HIGH", "] = TOLD"), "across": ("ACROSS = 12.0", "ACROSS = 20.0"), "no strips": ("            self.far[m, c], self.width[m, c] = self._across(m, o[m])\n", "            self.width[m, c] = np.nan\n"), "past other lines": ("ok[hid] = False", "ok[hid] = True"),
     "sides swap": ("np.where(ha != hb, 1.0, -1.0) * v[b]", "v[b]"), "runs on over a change of side": ("& (v[a] * then > 0)", ""), "cover read": ("ok = ~shapely.intersects_xy(self.cover, *q.T)", "ok = np.ones(len(q), bool)"), "holes read": ("& ~gap[j0:j1 + 1, i0:i1 + 1]", ""), "twice surveyed": ("return np.unique(s, axis=0)", "return s"), "direction": ("s[swap] = s[swap][:, [2, 3, 0, 1]]", "pass"),
     "edge of a cover": ("np.where(shut.any(1), EDGE, BLIND)", "BLIND"), "under cover": ("np.where(shut.all(1), UNDER,", "np.where(shut.all(1), EDGE,"), "decided to 50 m only": ("PAST = LAND + RUN + 2.0", "PAST = LAND"), "lack": ("0.0))\n        i0", "0.0) * 0)\n        i0"), "plane's slope": ("x[fit, :2].T) < 0.7", "x[fit, :2].T) < 0.0"), "robust weights": ("for _ in range(4):", "for _ in range(1):"), "clear of lines": ("clear = self.off[m] > CLEAR", "clear = self.off[m] > 0.5"), "across a vertex": ("if len(g) > 1:", "if False:"), "reads the window's rim": ("far = [win[0] - more, win[1] - more, win[2] + more, win[3] + more]", "far = list(win)")}
bad = []
for name, (a, b) in M.items():
    assert src.count(a) == 1, (name, src.count(a))
    m = types.ModuleType("terrain3.walls"); m.__package__ = "terrain3"; exec(compile(src.replace(a, b), "walls.py", "exec"), m.__dict__); sys.modules["terrain3.walls"] = m; terrain3.walls = m
    sys.modules.pop("test_terrain3_walls", None); t = importlib.import_module("test_terrain3_walls"); r = unittest.TextTestRunner(stream=io.StringIO()).run(unittest.defaultTestLoader.loadTestsFromModule(t)); f = [x[0].id().split(".")[-1] for x in r.failures + r.errors]; print(f"{name:30s} {len(f)} fail", f[:3])
    if (name == "none") != (not f): bad.append(name)
print("NOT CAUGHT:", bad)
