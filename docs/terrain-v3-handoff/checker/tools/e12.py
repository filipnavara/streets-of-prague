from ed import Ed
r=Ed("rules.py")
r.sub('''    e.sub(\'\'\'STEP_RISE, STAIR_SLOPE = 0.16\'\'\',\'\'\'ROOFED = 1.8 ''','''    e.sub(\'\'\'def joints(ridden\'\'\',\'\'\'def bare(mesh, pts):
    """[problem] where a walk in a tunnel lies on a street in the open for over MEETS: there is no floor of its
    own there, however near the street is to the height it should have. (Not at a mouth, and not beside a
    street in the street's own tunnel, which has something over it.)"""
    on = []
    for (x, y, z), found in zip(pts, mesh.heights_many(pts[:, :2])):
        h, k = found[0] if found else (np.inf, -1)
        on.append(str(mesh.owners[k]) if abs(h - z) < 0.01 and str(mesh.owners[k]).startswith("road/") else "")
    out, start = [], 0
    for i in range(1, len(on) + 1):
        if i == len(on) or bool(on[i]) != bool(on[start]):
            if on[start] and (i - 1 - start) * STEP > MEETS:
                out += [("support", pts[k, :2], pts[k, 2], f"no floor of its own: it lies on {on[k]}, in the open") for k in range(start, i)]
            start = i
    return out


def joints(ridden\'\'\')
    e.sub(\'\'\'        problems += [Problem(c, rid, (*xy, h), t, mesh="collision") for c, xy, h, t in bad]
\'\'\',\'\'\'        if rid.split("#")[0] in tunnels and not any(t == UNTOLD for *_, t in bad):
            bad += bare(collision, pts)
        problems += [Problem(c, rid, (*xy, h), t, mesh="collision") for c, xy, h, t in bad]
\'\'\')
    e.sub(\'\'\'STEP_RISE, STAIR_SLOPE = 0.16\'\'\',\'\'\'ROOFED = 1.8 ''')
r.sub('''    # (Nothing taller than the signs\'\'\')
    e.sub(\'\'\'over, reach, mode''','''    tunnels = {i for i, k in covered.items() if k == "flat"} & {w["id"] for w in data["ways"] if w["tags"].get("tunnel", "no") not in ("no", "building_passage")}
    # (Nothing taller than the signs\'\'\')
    e.sub(\'\'\'over, reach, mode''')
r.save()
b=Ed("../tests/B.py")
b.sub('''    def test_without_a_floor''','''    def test_a_tunnel_that_lies_on_the_street_has_no_floor_of_its_own(self):
        street = lambda x0, x1: slab(x0, 0, x1, 100, 199.0, owner="road/w1")
        for x0, x1, told in ((40, 60, True), (30, 31.5, False)):  # (the second is a mouth on the street)
            found = judged(town(FLAT_GROUND, self.WAYS), slab(0, 0, x0, 100, 199.0), slab(x1, 0, 100, 100, 199.0), street(x0, x1))
            self.assertEqual(any("no floor of its own" in p.detail for p in of(found, "tunnel", "support")), told)
        found = judged(town(FLAT_GROUND, self.WAYS), GROUND, slab(30, 48, 70, 52, 197.0, owner="road/w1"))
        self.assertFalse(any("no floor of its own" in p.detail for p in of(found, "tunnel")))  # (in the street's own tunnel)

    def test_without_a_floor''')
b.save()
