"""Terrain V3 proof: transport geometry first, then structures, then ground.

    sources.py    raw survey records of a window, with their provenance
    corridors.py  routes, their support along the way and how they pass each other
    fit.py        the coupled height profiles, or a certificate that there are none
    solid.py      the open space each route needs, and everything solid as its boundary
    ground.py     the land left over
    build.py      a window from sources to the game's file
    oracle.py     the independent check; imports nothing from the modules above

Nothing here reads a height V2 made. See docs/terrain-v3-review.md.
"""
