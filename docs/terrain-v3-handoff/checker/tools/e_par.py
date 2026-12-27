from ed import Ed
R="../repo/pipeline/"
e=Ed(R+"terrain3_compare/parity.py")
e.sub('''    python -m terrain3_compare.parity SIDES [--edges 59_62/60_62,...] [--band M] [--json OUT] [--markdown OUT]
''','''    python -m terrain3_compare.parity SIDES [--edges 59_62/60_62,...] [--band M] [--least LINE,ROUTE] [--json OUT] [--markdown OUT]
''')
e.sub('''judge in the band is a difference: a band wider than its walls reach cannot read as exact.
"""''','''judge in the band is a difference: a band wider than its walls reach cannot read as exact. Nor can an edge on
which a tile has both verdicts for one line, or one where hardly anything was judged (--least: metres of
surveyed line, and of route, that both tiles must have looked at; 0,0 where there is none to look at).
"""''')
e.sub('''OVER = (0.005, 0.01, 0.05)  # m
''','''OVER = (0.005, 0.01, 0.05)  # m
LEAST = (1.0, 1.0)  # m of surveyed line, and of route, that both tiles judged beside an edge, or it says nothing
''')
e.sub('''    longest = lambda g: max(''','''    # (One line, both verdicts, in one tile: what it decided there nobody can say, and either tile agrees with it.)
    torn = []
    for q in (A, B):
        yes, no = (shapely.union_all([g for (w, _), g in q.items() if w == wall]) for wall in (True, False))
        torn.append([g for g in shapely.get_parts(yes.intersection(no.buffer(SAME_PLACE))) if g.geom_type == "LineString" and g.length > 2 * SAME_PLACE + 1e-6])
    longest = lambda g: max(''')
e.sub('''    return {"band m": float(band), "line m": m(shapely.union_all(list(A.values()))), "wall m"''','''    return {"band m": float(band), "line m": m(shapely.union_all(list(A.values()))), "least line m": min(m(shapely.union_all(list(q.values()))) for q in (A, B)),
            "both verdicts m": [round(float(sum(g.length for g in q)), 2) for q in torn],
            "both verdicts at": [[np.round(g.interpolate(0.5, normalized=True).coords[0], 1).tolist() for g in q] for q in torn], "wall m"''')
e.sub('''def exact(r):
    """Whether an edge has no difference in a decision, nothing that one tile alone decided, and no
    height over 5 mm apart."""
    return not (''','''def looked_at(r, least=LEAST):
    """Whether both tiles judged at least so much surveyed line and route beside the edge that their
    agreeing says something."""
    return r["walls"]["least line m"] >= least[0] and r["transport"]["routed in both m"] >= least[1]


def exact(r, least=LEAST):
    """Whether an edge has no difference in a decision, nothing that one tile alone decided, no line with
    both verdicts in one tile, and no height over 5 mm apart; and `looked_at` it."""
    return looked_at(r, least) and not any(r["walls"]["both verdicts m"]) and not (''')
e.sub('''    return {"route m": m(len(both)),''','''    return {"route m": m(len(both)), "routed in both m": m(len(on)),''')
e.sub('''             for n, k, lone in (("wall or no wall", "verdict m", False), ("line judged by one tile only", "in one tile only m", True)))]
''','''             for n, k, lone in (("wall or no wall", "verdict m", False), ("line judged by one tile only", "in one tile only m", True))),
           row("(a) line with both verdicts in one tile", " and ".join(map(g, w["both verdicts m"])), f"{w['least line m']:g} m of line in the tile with less", "; ".join(str(q) for q in sum(w["both verdicts at"], [])[:3]) or "-")]
''')
e.sub('''    ap.add_argument("--json", type=Path)
''','''    ap.add_argument("--least", default=LEAST, metavar="LINE,ROUTE", type=lambda v: tuple(float(x) for x in v.split(",")), help="m of surveyed line and of route that both tiles must have judged for an edge to read as exact (1,1)")
    ap.add_argument("--json", type=Path)
''')
e.sub('''in one tile only {w['in one tile only m']:g}) | floors''','''in one tile only {w['in one tile only m']:g}; both verdicts in one tile {' and '.join(f'{v:g}' for v in w['both verdicts m'])}) | floors''')
e.sub('''(" | exact" if exact(r) else ""), flush=True)''','''(" | exact" if exact(r, a.least) else f" | nothing differs, but too little was judged to say so: {w['least line m']:g} m of line, {t['routed in both m']:g} m of route" if exact(r, (0, 0)) else ""), flush=True)''')
e.save()
