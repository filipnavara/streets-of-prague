from pathlib import Path; from edlib import ed; P = Path("pipeline/terrain3")
S = P.parent.parent  # git
src = Path(r"$S/seams/next/s3-check/code/S/pipeline/terrain3/ground.py").read_text(encoding="utf-8").replace("\r\n", "\n")
corner = src[src.index("    def corner(self, p, q, cell):"):src.index("    def at(self, region, xy):")]
ed(P / "ground.py",
 ("LAND_TURNS = 8\n", "LAND_TURNS = 8\nRING = [(1, 0), (1, 1), (0, 1), (-1, 1), (-1, 0), (-1, -1), (0, -1), (1, -1)]  # round a corner of the grid\nCARRY = 0.2   # m: a corner this near one that two pieces of land met at goes some of the way with it (`Land.meet`, where `one`)\nPLAN = 0.01   # m: corners lie this near where the lines have them (`solid.SNAP`)\n"),
 ("    grid = np.zeros(2)  # (a solve kept from before it had one)\n", "    one, grid, walls = False, np.zeros(2), None  # (a solve kept from before it had them)\n"),
 ("benches=None, grid=(0.0, 0.0)):", "benches=None, grid=(0.0, 0.0), one=False):"),
 ("its nodes are (i, j) + `grid`.\"\"\"\n        self.grid = np.asarray(grid, float)\n", "its nodes are (i, j) + `grid`. `one`: each piece is\n        read as one continuous surface up to its rim (`at`), and stays one where two pieces meet\n        (`meet`): corners a centimetre apart are never decimetres apart in height, unless a wall\n        is between them.\"\"\"\n        self.grid, self.one, self.walls = np.asarray(grid, float), one, walls\n"),
 ('''        for p, who in at.items():
            z = [v for _, v in who]
            if len(who) > 1 and 0 < max(z) - min(z) < MEET:
                for r, _ in who:
                    self.known[r][p] = float(np.mean(z))
''', '''        met = {}  # {piece: {corner: how far it moved there}}
        for p, who in at.items():
            if self.one:
                # (A piece that has no height there says nothing of the others'.)
                who = [(r, v) for r, v in who if np.isfinite(v)]
            z = [v for _, v in who]
            if len(who) > 1 and 0 < max(z) - min(z) < MEET:
                for r, v in who:
                    self.known[r][p] = float(np.mean(z))
                    met.setdefault(r, {})[p] = float(np.mean(z)) - v
            elif len(who) > 1 and max(z) == min(z):
                for r, _ in who:
                    met.setdefault(r, {})[p] = 0.0
        if self.one:
            for r, moved in met.items():
                self._carry(r, moved)

    def _carry(self, r, moved):
        """What a piece moved by at a corner where it met another (`moved`), its corners near that
        go along with, less the farther they are: or the whole of it would be a cliff over the few
        centimetres to the next corner. A corner where two pieces are one stays so; and none goes
        along with one across a wall, or across what is not the piece's."""
        rest = np.array([p for p in self.known[r] if p not in moved]).reshape(-1, 2)
        if not len(rest) or not any(moved.values()):
            return
        to, by = np.array(list(moved)), np.array(list(moved.values()))
        i, k = (np.array(v, int) for v in zip(*((i, k) for i, ks in enumerate(cKDTree(to).query_ball_point(rest, CARRY)) for k in ks))) if len(to) else ((), ())
        if not len(i):
            return
        d = np.hypot(*(rest[i] - to[k]).T)
        # (Lines lie up to PLAN beside where the corners have them: the ends say nothing.)
        u = (to[k] - rest[i]) / d[:, None] * np.minimum(PLAN, d / 2)[:, None]
        way = shapely.linestrings(np.stack([rest[i] + u, to[k] - u], 1))
        free = shapely.covers(self.regions[r].buffer(PLAN), way)
        if self.walls is not None and not self.walls.is_empty:
            free &= ~shapely.crosses(self.walls, way)
        i, k, d = i[free], k[free], d[free]
        order = np.lexsort((k, d))
        first = order[np.unique(i[order], return_index=True)[1]]  # (each goes with the nearest)
        for a, b, c in zip(i[first], k[first], d[first]):
            self.known[r][tuple(rest[a].tolist())] += float(by[b] * (1 - c / CARRY))
'''),
 ("    def at(self, region, xy):\n", corner.replace("query(np.array(q, float),", "query(np.array(q, float) + self.grid,") + "    def at(self, region, xy):\n"),
 ("        u, v = t.T\n        out = (np.column", '''        u, v = t.T
        if self.one and (c < 0).any():
            h = np.where(c < 0, np.nan, p["z"][c])
            for i, k in np.argwhere(c < 0).tolist():
                h[i, k] = self.corner(p, (int(f[i, 0]) + (k & 1), int(f[i, 1]) + (k >> 1)), (1 - 2 * (k & 1), 1 - 2 * (k >> 1)))
            return (np.column_stack([(1 - u) * (1 - v), u * (1 - v), (1 - u) * v, u * v]) * h).sum(1)
        out = (np.column'''))
ed(P / "fill.py", ("grid=w.grid)\n", "grid=w.grid, one=w.one)\n"))
ed(P / "build.py", ("past=PAST, weld=False):", "past=PAST, weld=False, one=False):"), ("`weld`: no slivers\n    (`Work`); off, nothing changes.\"\"\"", "`weld`: no slivers;\n    `one`: each piece of land one surface to its rim (`Work`); off, nothing changes.\"\"\""), ("Work(data, output, past, fixed, weld)", "Work(data, output, past, fixed, weld, one)"))
ed(P / "evidence.py", ("cells under `solid.WELD` wide go to the cell beside\n    them.\"\"\"", "cells under `solid.WELD` wide go to the cell beside\n    them. `one`: each piece of land is read as one surface to its rim (`ground.Land`).\"\"\""), ("fixed=None, weld=False):", "fixed=None, weld=False, one=False):"), ("self.weld = data, past, fixed, bool(weld)", "self.weld, self.one = data, past, fixed, bool(weld), bool(one)"),
 ("self.r.weld, self.r.grid = self.weld, self.grid ", "self.r.weld, self.r.one, self.r.grid = self.weld, self.one, self.grid "))
