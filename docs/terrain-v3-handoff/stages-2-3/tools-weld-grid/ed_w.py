"""makes patch W (the weld alone, with the decision kept where it was) from S.patch's tree"""
import re, subprocess
from pathlib import Path
P = Path("pipeline/terrain3")
def ed(f, *subs):
    b = f.read_bytes(); crlf = b"\r\n" in b; t = b.decode().replace("\r\n", "\n")
    for a, c in subs:
        assert t.count(a) == 1, (f, t.count(a), a[:80]); t = t.replace(a, c)
    f.write_bytes((t.replace("\n", "\r\n") if crlf else t).encode())
subprocess.run(["git", "checkout", "--", str(P / "ground.py")], check=True)
ed(P / "evidence.py", ("""    `shell` makes. `weld`: no slivers: cells under `solid.WELD` wide go to the cell beside them,
    and each piece of land is one surface to its rim (`ground.Land`, `one`).\"\"\"
""", """    `shell` makes. `weld`: no slivers: cells under `solid.WELD` wide go to the cell beside
    them.\"\"\"
"""))
ed(P / "fill.py", (", one=w.weld)", ")"),
 ("    made = cells(w.lines, out, WELD if w.weld else 0.0, whose=surfaces)\n", "    made = made_of = cells(w.lines, out)\n    if w.weld:\n        made, made_of = welded(made, WELD, surfaces)\n"),
 ("    centre = [g.representative_point() for g in made]\n", "    # (A cell that takes in a sliver is decided where it was without: `made_of`.)\n    centre = [g.representative_point() for g in made_of]\n"),
 ("import CRUST, HAIR, LANES, WELD, cells, compile_", "import CRUST, HAIR, LANES, WELD, cells, compile_, welded"),
 ("            base, crust = lie(w, s, xy, int(patch[k])), CRUST if", "            middle = np.unique(np.round(shapely.get_coordinates(made_of[k]), 4), axis=0).mean(0) if made_of[k] is not made[k] else None\n            base, crust = lie(w, s, xy, int(patch[k]), middle), CRUST if"))
ed(P / "plan.py", ('def lie(w, s, xy, face):\n    """A street\'s surface in a patch. Its own height and lean hold for its lanes; paving\n    further out lies as the ground there does."""\n', 'def lie(w, s, xy, face, middle=None):\n    """A street\'s surface in a patch. Its own height and lean hold for its lanes; paving\n    further out lies as the ground there does. `middle`: where the cell is, if not in the middle\n    of the points."""\n'),
 ("    middle = xy.mean(0)\n    far, there = ahead", "    middle = xy.mean(0) if middle is None else middle\n    far, there = ahead"))
b = (P / "solid.py").read_bytes().decode().replace("\r\n", "\n"); i = b.index("def cells(lines"); j = b.index("class Build:")
h = subprocess.run(["git", "show", "HEAD:pipeline/terrain3/solid.py"], capture_output=True).stdout.decode().replace("\r\n", "\n")
b = b[:i] + h[h.index("def cells(lines"):h.index("class Build:")] + b[j:]
(P / "solid.py").write_bytes(b.replace("\n", "\r\n").encode())
ed(P / "solid.py", ('''    """The cells with every sliver (a cell nowhere as wide as `weld`) made part of the cell it has
    the longest border with, of those in the same surfaces if there are any (`whose`: what each
    of some points lies in: a track's last centimetre is not given to the land a metre below it);
    slivers side by side go together. Every other corner stays, so
    cells beside each other still share their corners. (A step on one side of a sliver stands on
    its other side then, under `weld` m away. A sliver with no neighbour stays.)"""
''', '''    """The cells with every sliver (a cell nowhere as wide as `weld`) made part of the cell it has
    the longest border with, of those in the same surfaces if there are any (`whose`: what each
    of some points lies in: a track's last centimetre is not given to the land a metre below it);
    and beside them the same cells without what they took in, for what is decided of a cell by
    its middle: a centimetre more is no reason to be another street's. Slivers side by side go
    together. Every other corner stays, so cells beside each other still share their corners. (A
    step on one side of a sliver stands on its other side then, under `weld` m away. A sliver
    with no neighbour stays.)"""
'''), ("        return cells_\n    slim", "        return cells_, cells_\n    slim"),
 ("    return [g for k, g in enumerate(out) if k not in gone]\n", "    left = [k for k in range(len(out)) if k not in gone]\n    return [out[k] for k in left], [cells_[k] for k in left]\n"))
