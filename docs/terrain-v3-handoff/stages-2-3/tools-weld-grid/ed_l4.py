from pathlib import Path; from edlib import ed
ed(Path("pipeline/terrain3/ground.py"), ('''        if self.walls is not None and not self.walls.is_empty:
            if self._sides is None:
                self._sides = shapely.STRtree([s for l in shapely.get_parts(self.walls) for c in [shapely.get_coordinates(l)] for s in shapely.linestrings(np.stack([c[:-1], c[1:]], 1))])
            # (Lines lie up to PLAN beside where the corners have them: a corner that near a wall is on it.)
            a, s = self._sides.query(way, predicate="crosses")
            side = self._sides.geometries[s]
            free[a''', '''        if sides is not None:
            # (Lines lie up to PLAN beside where the corners have them: a corner that near a wall is on it.)
            a, s = sides.query(way, predicate="crosses")
            side = sides.geometries[s]
            free[a'''), ("    one, grid, walls, _sides = False, np.zeros(2), None, None  # (a solve kept from before it had them)\n", "    one, grid, walls = False, np.zeros(2), None  # (a solve kept from before it had them)\n"),
 ("            for r, moved in met.items():\n                self._carry(r, moved)\n\n    def _carry(self, r, moved):", "            ends = [shapely.get_coordinates(l) for l in shapely.get_parts(self.walls)] if self.walls is not None else []\n            sides = shapely.STRtree([s for c in ends for s in shapely.linestrings(np.stack([c[:-1], c[1:]], 1))]) if ends else None\n            for r, moved in met.items():\n                self._carry(r, moved, sides)\n\n    def _carry(self, r, moved, sides):"),
 ("along with one across a wall, or across what is not the piece's.\"\"\"", "along with one across a wall (`sides`: their straight pieces), or across what is not the piece's.\"\"\""))
ed(Path("pipeline/test_terrain3_rim.py"), ("Polygon(), NONE, walls=shapely.LineString([(39.9, 29.95), (39.9, 30.05)]), one=True)\n", "Polygon(), NONE, one=True)\n"), ("{(39.95, 30.0): 0.1, (39.85, 30.15): 0.04})", "{(39.95, 30.0): 0.1, (39.85, 30.15): 0.04}, shapely.STRtree([shapely.LineString([(39.9, 29.95), (39.9, 30.05)])]))"))
