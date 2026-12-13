"""The heights a built map's tiles hold, read as the game reads them: the ground from each
tile's lattice (`height.bin`, with its labels) and a bridge's or a tunnel's level from
`levels.bin`. For the passes over a tile's tracks that need to know how high things are
(rail_reach.py, and the levels of a tram's track, structures.OnLevels.rails)."""
import math
from pathlib import Path

import numpy as np

import tin_record


class TileHeights:
    def __init__(self, meta, terrain, tiles_dir):
        self.meta, self.tiles_dir = meta, Path(tiles_dir)
        index = terrain.get("index", {})
        self.n, self.step, self.unit = index.get("n", 63), index.get("step", 4.0), terrain.get("unit", 0.1)
        self.structures = terrain.get("tiles", {})
        self._ground, self._levels = {}, {}

    def key(self, x, y):
        T, (x0, y0, _, _) = self.meta["tile"], self.meta["box"]
        return f"{math.floor((x - x0) / T)}_{math.floor((y - y0) / T)}"

    def box(self, k):
        i, j = map(int, k.split("_"))
        T, (x0, y0, x1, y1) = self.meta["tile"], self.meta["box"]
        return (x0 + i * T, y0 + j * T, min(x1, x0 + (i + 1) * T), min(y1, y0 + (j + 1) * T))

    def _bilinear(self, hm, k, x, y, labels=None):
        """Bilinear on the lattice. With `labels` (the ground's: plain ground, water, a
        terrace), from the corners with the nearest corner's label alone, as the game reads a
        step in the ground (src/terrain.ts, heightSampler): across a cutting's wall the
        average put the track's ground metres up the wall, and the track was carried there."""
        bx, by = self.box(k)[:2]
        u = min(self.n - 1.001, max(0.0, (x - bx) / self.step))
        v = min(self.n - 1.001, max(0.0, (y - by) / self.step))
        i, j = int(u), int(v)
        fu, fv = u - i, v - j
        c = hm[j:j + 2, i:i + 2]
        w = np.array([[(1 - fu) * (1 - fv), fu * (1 - fv)], [(1 - fu) * fv, fu * fv]])
        if labels is not None:
            lab = labels[j:j + 2, i:i + 2]
            if (lab != lab[0, 0]).any():
                near = lab[round(fv), round(fu)]
                w = np.where(lab == near, w, 0.0)
        w = np.where(np.isnan(c), 0.0, w)
        total = w.sum()
        if total <= 0:
            return float(np.nanmean(c)) if not np.isnan(c).all() else math.nan
        return float((np.nan_to_num(c) * w).sum() / total)

    def ground(self, x, y):
        """The ground's height (m a.s.l.) from the tile's lattice."""
        k = self.key(x, y)
        if k not in self._ground:
            raw = tin_record.heights(self.tiles_dir, k)
            nn = self.n * self.n
            if raw is None:
                self._ground[k] = None
            else:
                hm = np.frombuffer(raw[:nn * 2], dtype="<u2").astype(float).reshape(self.n, self.n) * self.unit + 100
                labels = np.frombuffer(raw[nn * 2:nn * 3], dtype="u1").reshape(self.n, self.n) if len(raw) >= nn * 3 else None
                self._ground[k] = (hm, labels)
        got = self._ground[k]
        return math.nan if got is None else self._bilinear(got[0], k, x, y, got[1])

    def level_height(self, k, level, x, y):
        if k not in self._levels:
            raw = tin_record.level_heights(self.tiles_dir, k)
            count, nn = len(self.structures.get(k, [])), self.n * self.n
            hs = [] if raw is None else np.frombuffer(raw[:count * nn * 2], dtype="<u2").astype(float).reshape(-1, self.n, self.n)
            self._levels[k] = [np.where(h > 0, h / 100 + 100, np.nan) for h in hs]
        for n, s in enumerate(self.structures.get(k, [])):
            # (A bridge's level above 0, a tunnel's below: a railway tunnel's floor, rail_reach.)
            if s["kind"] == ("bridge" if level > 0 else "tunnel") and s["level"] == level and n < len(self._levels[k]):
                h = self._bilinear(self._levels[k][n], k, x, y)
                if not math.isnan(h):
                    return h
        return None
