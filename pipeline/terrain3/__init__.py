"""Terrain V3 proof: transport geometry first, then structures, then ground.

    sources.py    raw survey records of a window, with their provenance
    corridors.py  routes, their support along the way and how they pass each other
    fit.py        the coupled height profiles, or a certificate that there are none
    solid.py      the open space each route needs, and everything solid as its boundary
    ground.py     the land left over
    evidence.py   a window's first stage: its routes and what is known of them; `Work`
    plan.py       ... which are one surface, what each has in plan, their heights
    fill.py       ... the land between them, and the mesh
    build.py      the stages in order (`solve_window`), from sources to the game's file
    oracle.py     the independent check; imports nothing from the modules above

Nothing here reads a height V2 made. See docs/terrain-v3-review.md.
"""
