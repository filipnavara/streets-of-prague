"""Carry foot and cycle bridge axes through tile assembly, independent of walk routing."""
from collections import Counter

import shapely
from shapely.geometry import LineString

PATHS = {"cycleway", "footway", "path", "pedestrian", "steps"}


class PathBridges:
    def __init__(self, ways):
        bridges = [w for w in ways if w["kind"] == "bridge" and w["level"] > 0 and len(w["pts"]) > 1]
        # A way boundary on the same deck is not an entrance. Include intermediate
        # nodes too, where a ramp or a branch joins the through route.
        uses = Counter((w["level"], tuple(p)) for w in bridges for p in w["pts"])
        self.paths, lines = [], []
        for w in bridges:
            if w.get("hw") not in PATHS or w.get("cut"):
                continue
            pts = w["pts"]
            ends = [i for i in (0, len(pts) - 1) if uses[w["level"], tuple(pts[i])] == 1]
            self.paths.append(dict(id=w["id"], level=w["level"], hw=w["hw"], pts=pts, ends=ends))
            lines.append(LineString(pts))
        self.tree = shapely.STRtree(lines)

    def attach(self, tile):
        levels = {s["level"] for s in tile.get("structures", []) if s["kind"] == "bridge"}
        if not levels:
            return
        hits = self.tree.query(shapely.box(*tile["box"]), predicate="intersects")
        paths = [self.paths[i] for i in sorted(hits) if self.paths[i]["level"] in levels]
        if paths:
            tile["pathBridges"] = paths
