from pathlib import Path; from edlib import ed
ed(Path("pipeline/terrain3/ground.py"), ('''        # (Lines lie up to PLAN beside where the corners have them: the ends say nothing.)
        u = (to[k] - rest[i]) / d[:, None] * np.minimum(PLAN, d / 2)[:, None]
        way = shapely.linestrings(np.stack([rest[i] + u, to[k] - u], 1))
        free = shapely.covers(self.regions[r].buffer(PLAN), way)
        if self.walls is not None and not self.walls.is_empty:
            free &= ~shapely.crosses(self.walls, way)
''', '''        way = shapely.linestrings(np.stack([rest[i], to[k]], 1))
        free = shapely.covers(self.regions[r].buffer(PLAN), way)
        if self.walls is not None and not self.walls.is_empty:
            if self._sides is None:
                self._sides = shapely.STRtree([s for l in shapely.get_parts(self.walls) for c in [shapely.get_coordinates(l)] for s in shapely.linestrings(np.stack([c[:-1], c[1:]], 1))])
            # (Lines lie up to PLAN beside where the corners have them: a corner that near a wall is on it.)
            a, s = self._sides.query(way, predicate="crosses")
            side = self._sides.geometries[s]
            free[a[np.minimum(shapely.distance(side, shapely.points(rest[i[a]])), shapely.distance(side, shapely.points(to[k[a]]))) > PLAN]] = False
'''), ("    one, grid, walls = False, np.zeros(2), None  # (a solve kept from before it had them)\n", "    one, grid, walls, _sides = False, np.zeros(2), None, None  # (a solve kept from before it had them)\n"))
