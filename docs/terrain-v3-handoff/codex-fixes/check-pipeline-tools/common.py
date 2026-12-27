import sys, json, pickle
from pathlib import Path
W = Path("B:/streets-of-prague/.claude/worktrees/terrain-v3-street-faults-a1af8c")
SC = Path("$S")
C = SC / "codex/check-pipe"
SOLVES = SC / "seams/next/u1-gate/runs/U/regions/mesh"
TILES = "52_54 52_57 53_55 54_56 54_58 55_54 55_58 58_60 58_64 59_61 59_62 60_62 61_62 61_63".split()
tuning = set(json.loads((SC / "seams/next/tiles.json").read_text())["tuning"])
assert set(TILES) <= tuning, set(TILES) - tuning
def setup(tree):
    sys.path.insert(0, str(C / tree / "pipeline"))
    from terrain3 import sources as S, osm_index as X
    import ipr_lidar
    from terrain3.spikes import records as R
    S.CACHE = Path("B:/streets-of-prague/pipeline/.cache")
    X.FOLDER = SC / "seams/next/u1-gate/code/P/pipeline/.cache/terrain3/osm"
    ipr_lidar.CACHE = S.CACHE / "ipr_lidar" / "2023"
    R.STORE = W / "pipeline/.cache/terrain3/store"
    return R
def index(): return json.loads((C / "new/public/data/praha_now/index.json").read_text())
def kept(k): return pickle.loads((SOLVES / f"{k}.pkl").read_bytes())
def data(k): return pickle.loads((C / "data" / f"{k}.pkl").read_bytes())
