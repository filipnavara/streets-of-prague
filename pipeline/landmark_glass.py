"""Identify the atlas tiles used for window panes, including shared historic atlases."""

import re

# These names identify the panes themselves. Never select tiles by colour: the
# same blue-grey is also used for zinc, slate roofs and stone in deep shade.
PANES = re.compile(
    r"(?:[\w-]+-)?(?:glass|pane|sash|leaded|window)(?:-?\d+)?"
    r"|(?:arch|cross|ribbon|shop|sky|concert|campus)\d+"
    r"|glazing|casement|fanlight|clerestory|ironlight|quarries|gate-quarries"
    r"|rooflight|skylight|lowerWindow|tyn-tracery|grisaille"
)
# A few builders use 'sash' for the wood or metal frame, or a name local to
# that building for a particular kind of glazing.
FRAMES = {"kbely-hangar-vi", "stresovice-vozovna", "vinohradska-trznice"}
LOCAL = {
    "congress-centre": {"lobby"},
    "zlaty-andel": {"angel"},
    "old-town-mikulas": {"nicholas-drum"},
    "mala-strana-nicholas": {"drum-bay"},
    "municipal-house": {"mh-salon", "mh-cafe", "mh-service"},
    "national-technical-library": {f"lobby{i}" for i in range(4)},
    "veletrzni-palac": {f"lobby{i}" for i in range(8)},
    "vinohradska-vodarenska-vez": {"workshop"},
    "zbraslavsky-zamek": {"cloister", "hall", "oculus"},
}


def glass_rects(name, atlas):
    """Inclusive bounds in the same unsigned 16-bit UV grid as Building.save."""
    result = []
    for key in atlas.tiles:
        if key in {"lamp-glass", "arcade-sign-glass", "choir-window"} or (key == "sash" and name in FRAMES):
            continue
        if PANES.fullmatch(key) or key in LOCAL.get(name, ()):
            lo = atlas.uv(key, (0, 0))
            hi = atlas.uv(key, (1, 1))
            result.append([round(float(v) * 65535) for v in (*lo, *hi)])
    return result
