import sys
exec(open(__file__.replace('r3.py','r1.py'),encoding='utf-8').read().split("s=open(B+'corridors.py'")[0])
ed('faces.py',('''        for _, a, b in sorted(join):
            merge(a, b)
''','''        for _, a, b in sorted(join):
            merge(a, b)

        def across(a, b):
            """Whether what is on a building and what is beside it, with only what nobody sees
            between them (the building's front, past the surface's edge), are at two heights
            where they are nearest: that is no way from one to the other."""
            a, b = find(a), find(b)
            if a == b or not (up[list(members[a])].any() or up[list(members[b])].any()):
                return False
            (p, h), (q, z) = ((np.vstack([np.empty((0, 2)), *(s[0] for s in v)]), np.concatenate([[], *(s[1] for s in v)])) for v in ([seen[m] for m in members[k] if seen[m]] for k in (a, b)))
            if not len(p) or not len(q):
                return False
            d, k = cKDTree(p).query(q)
            near = d < d.min() + 1.0
            return bool(abs(np.median(h[k[near]] - z[near])) > STEP)
'''),('''                    if merge(o, k):
''','''                    if not across(o, k) and merge(o, k):
'''))
ed('fill.py',('''    never dropped. So it is over a way below the ground (a metro, a subway) where the deck stands
    on a survey building: such a way is under the building's floor, not under the deck, and the
    ground outside the building says nothing of what is between them. A route the map puts below a deck (a lower layer, under cover, below the
    ground) that''','''    never dropped. So it is over a way more than a storey below the ground (a metro) where the deck
    stands on a survey building: such a way is under the building's floor, not under the deck, and
    the ground outside the building says nothing of what is between them. A route the map puts
    below a deck (a lower layer, under cover, below the ground) that'''),
('housed = f is not None and C.sunk(t) and foot','housed = f is not None and min(C.layer(t), F.levels(t)[0]) < -1 and foot'),
('''                    # (Nothing says how high it is: solid, and told.)
''','''                    # (Solid, and told: nothing says how high it is, or it is under the building.)
'''),
('''"why": f"under {s.name} with nothing in the survey or the map to give its height: kept solid"})
''','''"why": f"under the building that {s.name} stands on, more than a storey below the ground: kept solid" if housed else
                                        f"under {s.name} with nothing in the survey or the map to give its height: kept solid"})
'''))
