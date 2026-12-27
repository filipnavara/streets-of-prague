"""mutate.py [N/M]: every new behaviour of the three patches changed in turn in a scratch tree (code/M<N>); which of the new tests fail. The builder's 16, the check's 24 and those of the repair."""
import subprocess, sys
from pathlib import Path
K = Path(__file__).resolve().parents[1]; lane, lanes = map(int, sys.argv[1].split("/")); P = K / "code" / f"M{lane}" / "pipeline"; X = P / "terrain3"
M = [
 ("weld bound 5 cm", "solid.py", "WELD = 0.02 ", "WELD = 0.05 "),
 ("weld bound 1 cm *", "solid.py", "WELD = 0.02 ", "WELD = 0.0101 "),
 ("prefilter misses slivers", "solid.py", "<= weld / 2 * shapely.length(a)", "<= weld / 8 * shapely.length(a)"),
 ("a sliver may join two whole cells", "solid.py", "if a != b and not (whole(a) and whole(b)):", "if a != b:"),
 ("shortest border first", "solid.py", "sorted((kin.get(i) != kin.get(k), -m, i, k)", "sorted((kin.get(i) != kin.get(k), m, i, k)"),
 ("sliver dropped, not joined", "solid.py", "            out[keep] = g\n", "            pass\n"),
 ("two parts kept as one *", "solid.py", 'if g.geom_type == "Polygon":', "if True:"),
 ("own surface first", "fill.py", "welded(made, WELD, surfaces)", "welded(made, WELD)"),
 ("weld off", "fill.py", "    if w.weld:\n", "    if False:\n"),
 ("cells decided by their new shape: middle +", "fill.py", "if made_of[k] is not made[k] else None", "if False else None"),
 ("cells decided by their new shape: patch +", "fill.py", "for g in made_of]", "for g in made]"),
 ("lie does not take the middle +", "plan.py", "xy.mean(0) if middle is None else middle", "xy.mean(0)"),
 ("switch weld ignored", "evidence.py", "bool(weld)", "True"),
 ("switch one ignored +", "evidence.py", "bool(one)", "True"),
 ("Result does not say weld", "evidence.py", "self.r.grid = self.weld, self.one", "self.r.grid = False, self.one"),
 ("Result does not say one +", "evidence.py", "self.r.grid = self.weld, self.one", "self.r.grid = self.weld, False"),
 ("Result's grid", "evidence.py", "self.weld, self.one, self.grid ", "self.weld, self.one, (0.0, 0.0) "),
 ("land read as before", "fill.py", "one=w.one)", "one=False)"),
 ("one off in Land.at", "ground.py", "if self.one and (c < 0).any():", "if False:"),
 ("sides of a corner not told apart", "ground.py", "of = list(range(8))", "of = [0] * 8"),
 ("a corner by the nearest four", "ground.py", "told.get(s, rest)", "rest if len(told) != 1 else told[s] * 0 + float(np.mean(z))"),
 ("cornerwise nodes count as beside", "ground.py", "for k in range(0, 8, 2) if of[k] == s", "for k in range(0, 8) if of[k] == s"),
 ("only nodes beside, never cornerwise *", "ground.py", " or [ring[k] for k in range(1, 8, 2) if of[k] == s and ring[k] is not None]", ""),
 ("highest node, not the mean *", "ground.py", "told[s] = float(np.mean(z[k]))", "told[s] = float(np.max(z[k]))"),
 ("nearest nodes looked for off the grid *", "ground.py", "np.array(q, float) + self.grid", "np.array(q, float)"),
 ("no carry in meet", "ground.py", "                self._carry(r, moved, sides)\n", "                pass\n"),
 ("carry does not fade", "ground.py", "by[b] * (1 - c / CARRY)", "by[b]"),
 ("carry the wrong way", "ground.py", "met.setdefault(r, {})[p] = float(np.mean(z)) - v", "met.setdefault(r, {})[p] = v - float(np.mean(z))"),
 ("carry reaches 0.4 m *", "ground.py", "CARRY = 0.2 ", "CARRY = 0.4 "),
 ("equal corners not held", "ground.py", "elif len(who) > 1 and max(z) == min(z):", "elif False:"),
 ("carry goes through walls +", "ground.py", "        if sides is not None:\n", "        if False:\n"),
 ("carry goes out of the piece +", "ground.py", "free = shapely.covers(self.regions[r].buffer(PLAN), way)", "free = np.ones(len(way), bool)"),
 ("a corner on a wall counts as behind it +", "ground.py", "shapely.points(to[k[a]]))) > PLAN", "shapely.points(to[k[a]]))) > -1"),
 ("carry by the furthest +", "ground.py", "np.lexsort((k, d))", "np.lexsort((k, -d))"),
 ("NaN spreads +", "ground.py", "for r, v in who if np.isfinite(v)]", "for r, v in who]"),
 ("no snap to a grid line *", "ground.py", "        if self.grid.any():\n", "        if False:\n"),
 ("land's nodes", "fill.py", "grid=w.grid, one", "one"),
 ("land's grid from the wrong corner *", "ground.py", "np.floor(y0 - self.grid[1])", "np.floor(y0 - self.grid[0])"),
 ("plan's lines", "fill.py", "cells(w.lines, out, w.grid)", "cells(w.lines, out)"),
 ("plan's y lines at x's phase", "solid.py", "* GRID + at[1], y1, GRID)", "* GRID + at[0], y1, GRID)"),
 ("faces' samples", "faces.py", "gx, gy = lidar.x0 % 1, lidar.y0 % 1", "gx, gy = 0, 0"),
 ("platform's samples", "afoot.py", "gx, gy = lidar.x0 % 1, lidar.y0 % 1", "gx, gy = 0, 0"),
 ("tile_grid's sign", "spikes/records.py", "(shift - o) % 2.5", "(shift + o) % 2.5"),
 ("read_box's samples", "spikes/records.py", "gx, gy = gx + grid[0] % 1, gy + grid[1] % 1", "pass"),
 ("a record does not say its grid", "spikes/records.py", '**({} if grid is None else {"grid": tuple(map(float, grid))})', "**{}"),
 ("restrict's lidar", "build.py", 'if "grid" in data:', "if False:"),
 ("restrict stops a sample short", "build.py", "+ int(y1 - y0) + 2, i:i + int(x1 - x0) + 2]", "+ int(y1 - y0) + 1, i:i + int(x1 - x0) + 1]"),
 ("restrict starts a sample late", "build.py", 'out["lidar"] = {"x0": d["x0"] + i, ', 'out["lidar"] = {"x0": d["x0"] + i + 1, '),
 ("grid check off", "evidence.py", 'if "grid" in data and any(', "if False and any("),
 ("grid check lenient", "evidence.py", "> 1e-6 for k, g", "> 0.3 for k, g"),
]
ONLY = sys.argv[2:]
M = [m for m in M if not ONLY or any(o in m[0] for o in ONLY)]
for n, (name, f, a, b) in enumerate(M):
    if n % lanes != lane: continue
    p = X / f; was = p.read_bytes(); t = was.decode().replace("\r\n", "\n")
    if t.count(a) != 1: print(name, "-> NOT APPLIED", t.count(a), flush=True); continue
    try:
        p.write_bytes(t.replace(a, b).encode())
        r = subprocess.run([sys.executable, "-m", "unittest", "test_terrain3_slivers", "test_terrain3_grid", "test_terrain3_rim"], cwd=P, capture_output=True, text=True).stderr
        print(name, "->", [l.split()[1] for l in r.splitlines() if l.startswith(("FAIL:", "ERROR:"))] or "SURVIVES", flush=True)
    finally: p.write_bytes(was)
