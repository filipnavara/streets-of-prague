"""mend.py RULE TREE [tests]: the repair's edits to one commit of the series (only the tests, with a third word)."""
import sys
from ed import Ed
# (rule "+": the edits of A to the code of a later commit)
rule, T, only = sys.argv[1], sys.argv[2], len(sys.argv) > 3
t = Ed(f"{T}/pipeline/test_terrain3_checker.py")
if rule == "M":
    t.sub('''    def test_a_flight_that_is_itself_astray_blames_no_floor(self):''','''    def hall(self, flights=None, side=196.0, foot={}):
        """`joints` on a corridor at 196 m that flights join (each: the step up onto it a metre on), and on one at
        `side` off it that none does. (Its height is known to 1.2 m.) `foot`: how much higher than it a flight ends."""
        def at(meets, buried=True):
            f = lambda p: (196.0, 1.2)
            f.meets, f.buried = meets, buried
            return f
        along = lambda x0, y0, x1, y1, z: np.column_stack([np.linspace(x0, x1, 41), np.linspace(y0, y1, 41), np.full(41, z)])
        spots = {k: (30.0 + 5 * n, 50.0) for n, k in enumerate(flights or {})}
        ridden = {"hall": (along(30, 50, 50, 50, 196.0), at([(xy, k) for k, xy in spots.items()] + [((50.0, 50.0), "side")]), []), "side": (along(50, 50, 50, 70, side), at([((50.0, 50.0), "hall")]), [])}
        for k, xy in spots.items():
            up = flights[k]
            ridden[k] = np.array([[*xy, 196.0], [xy[0], 51.0, 196.0 + up]]), at([]), [("step", (xy[0], 51.0), 196.0 + up, f"{up:+.2f} m in 0.5 m")] if abs(up) > expect.JUMP else []
        return {rid: [p.detail for p in expect.joints(ridden, set(flights or {})) if p.route == rid] for rid in ("hall", "side")}

    def test_a_step_between_two_hidden_floors_is_told_from_the_step_limit_on(self):
        for up, told in ((0.3, 0), (0.4, 1), (0.6, 1), (-0.4, 1)):
            found = self.hall(side=196.0 + up)
            self.assertEqual({k: len(v) for k, v in found.items()}, {"hall": told, "side": told}, up)

    def test_most_of_a_floors_flights_say_that_it_is_wrong_and_not_only_all(self):
        self.assertEqual(self.hall({"f0": 0.9, "f1": 0.9, "f2": 0.1})["side"], ["-0.90 m from 2 of the 3 flights that join its floor"])
        for flights in ({"f0": 0.9, "f1": 0.1, "f2": 0.1}, {"f0": 0.9, "f1": -0.9}, {"f0": 0.9}):
            self.assertEqual(self.hall(flights)["side"], [], flights)

    def test_a_flight_that_is_itself_astray_blames_no_floor(self):''')
if rule == "A":
    t.sub('''    """The map may count a walk's floors from a street far above it: one that a path in the open leads onto
    without a step lies on the ground, and is judged on it."""
''','''    """The map may count a walk's floors from a street far above it, and the ground may be the floor of one that a
    path in the open leads onto. Nothing is drawn for it all the same: it is told like any other, however well
    the ground there fits, and lends what joins it the height of that path."""
''')
    i, j = t.t.index("    def test_where_the_ground_is_its_floor_it_is_judged_on_it(self):"), t.t.index("    def test_a_lift_down_from_it_leads_to_no_floor_on_the_ground(self):")
    t.t = t.t[:i] + '''    def test_it_is_told_wherever_the_ground_is(self):
        # (Nothing is drawn for it. On open ground that fits it was called clean, and told nowhere.)
        for low in (0.0, 0.6, 0.9, -0.6):
            found = self.found(low)
            self.assertEqual({k: v[0] for k, v in found["absent"].items()}, {"OSM/deep": 30.0, "OSM/deeper": 28.0}, low)
            self.assertEqual((of(found, "deep"), of(found, "deeper"), found["problems"]), ([], [], []))
            self.assertFalse({"OSM/deep", "OSM/deeper"} & set(found["routes"]))

    def test_a_floor_there_that_moves_is_a_new_label_for_the_gate(self):
        def labels(low):
            found = self.found(low, over=slab(28, 40, 90, 60, 207.0, owner="road/w1"))
            r = types.SimpleNamespace(mesh=types.SimpleNamespace(t=np.zeros((1, 3, 3))))
            rep = area.report(self.data, BOX, r, found, [])
            self.assertEqual((rep["clusters"], rep["routes"]["absent"]), ({"footpath": 2}, {"routes": 2, "m": 58.0}))
            return gate.faults_of("1_1", rep)
        self.assertEqual([f.checks for f in labels(0.0)], [("on the ground",)] * 2)
        self.assertEqual(len(gate.matched(labels(0.0), labels(0.0))[2]), 0)
        for low in (0.6, 0.9, 1.6, -0.6, -0.9):
            self.assertIn("OSM/deep", [f.route for f in gate.matched(labels(0.0), labels(low))[2]], low)

    def test_so_is_one_under_a_deck_that_the_ground_fits(self):
        deck = slab(28, 40, 90, 60, 207.0, owner="road/w1")
        self.assertEqual(set(self.found(over=deck)["absent"]), {"OSM/deep", "OSM/deeper"})

    def test_no_deep_walk_inside_is_ever_left_out(self):
        for kind in ("footway", "corridor", "steps", "path"):
            for tags in ({"level": "-2"}, {"level": "-2", "tunnel": "yes"}, {"level": "-4", "covered": "yes"}, {"level": "-2;0"}, {"tunnel": "yes", "layer": "-3"}):
                ways = [("path", {"highway": "footway"}, [(10, 50), (30, 50)]), ("deep", {"highway": kind, **tags}, [(30, 50), (33.9, 50)])]
                found = judged(town(FLAT_GROUND, ways), GROUND)
                self.assertEqual({k: v[0] for k, v in found["absent"].items()}, {"OSM/deep": 3.9}, (kind, tags))

    def test_it_lends_the_height_of_the_path_that_leads_onto_it(self):
        for first, want in (("footway", 200.0), ("steps", np.nan), ("residential", np.nan)):  # (below a flight, or a street, nobody knows how deep it is)
            ways = [("path", {"highway": first}, [(10, 50), (30, 50)]), ("deep", {**Absent.DEEP, "level": "-4"}, [(30, 50), (60, 50)]), ("hall", {"highway": "footway", "tunnel": "yes", "layer": "-1"}, [(60, 50), (80, 50)])]
            z = {r[0]: r[3] for r in expect.evidence(town(FLAT_GROUND, ways), shapely.box(*BOX[0]))}
            np.testing.assert_allclose(z["OSM/hall"](np.array([70.0, 50.0]))[0], want, atol=0.1)

''' + t.t[j:]
    t.sub('''    def found(self, low=0.0, flight=False):''','''    def found(self, low=0.0, flight=False, over=()):''')
    t.sub('''        return judged(town(FLAT_GROUND, ways), *[slab(0, 0, 58''','''        self.data = town(FLAT_GROUND, ways)
        return judged(self.data, *[slab(0, 0, 58''')
    t.sub("from terrain3_compare import area\n", "from terrain3_compare import area, gate\n")
    t.sub('''*[slab(0, 0, 58, 100, 200.0), slab(58, 0, 100, 100, 200.0 - low)])''','''slab(0, 0, 58, 100, 200.0), slab(58, 0, 100, 100, 200.0 - low), over)''')
    t.sub('''    def test_a_lift_down_from_it_leads_to_no_floor_on_the_ground(self):''','''    def test_a_lift_down_from_it_does_not_lead_the_height_further_down(self):''')
    t.sub('''        self.assertEqual(list(judged(town(FLAT_GROUND, ways), GROUND)["absent"]), ["OSM/lower"])''','''        data = town(FLAT_GROUND, ways)
        self.assertEqual(expect.reached(data), {"OSM/deep"})
        self.assertEqual(set(judged(data, GROUND)["absent"]), {"OSM/deep", "OSM/lower"})''')
    t.sub('''    def test_below_a_flight_it_is_not_on_the_ground(self):
''','''    def test_below_a_flight_it_is_told_too(self):
''')
if rule == "B":
    t.sub('''    def test_without_a_floor_of_its_own_it_is_on_what_is_there(self):''','''    def test_a_floor_is_covered_only_where_there_is_room_to_walk_under_what_is_over_it(self):
        for over, on in ((1.0, 200.0), (1.7, 200.0), (1.9, 198.1)):   # (the first two: a kerb, a wall's top, a culvert)
            q = GROUND + slab(20, 40, 80, 60, 200.0 - over, owner="land/1")
            mesh = Mesh(np.array([t for t, _ in q], float), [o for _, o in q])
            got = expect.ride(mesh, shapely.LineString([(30, 50), (70, 50)]), lambda p: (200.0, 0.0), 0.0, 0.6, below="flat")
            self.assertEqual({round(float(z), 2) for z in got[0][:, 2]}, {on}, over)

    def test_without_a_floor_of_its_own_it_is_on_what_is_there(self):''')
if rule == "X":
    t.sub('''    def test_a_street_that_is_itself_wrong_there_is_told(self):''','''    def test_a_street_that_is_wrong_is_not_excused_by_a_walk_that_is_wrong_too(self):
        found = judged(self.DATA(), slab(0, 0, 100, 100, 190.0))
        self.assertTrue(of(found, "walk", "evidence") and of(found, "s", "evidence"))
        self.assertTrue(of(found, "s", "order"))
        self.assertEqual(of(found, "walk", "order"), [])

    def test_a_street_that_is_itself_wrong_there_is_told(self):''')
t.save()
if rule == "gate":
    g = Ed(f"{T}/pipeline/test_terrain3_gate.py")
    g.sub('''["expect.py", "oracle.py", "verdict.py", "area.py"])''','''["expect.py", "oracle.py", "verdict.py", "sources.py", "area.py"])''')
    g.save()
if only: sys.exit()
if rule in ("A", "+"):
    e = Ed(f"{T}/pipeline/terrain3/expect.py")
    e.sub('''it is not ridden on
    whatever floor is over it, blames nothing that crosses it, and lends no other way its height. (But
    `reached`.)"""''','''it is not judged on
    whatever floor is there, however well that fits it, blames nothing that crosses it, and lends no other way
    its height. (But `reached`.)"""''')
    e.sub('''the ground itself may be their floor. Where it is, they are
    judged on it as any other (`judge`)."""''','''the ground itself may be their floor. They are not drawn
    either, and are told as `absent` all the same. But they lend the ways that join them that path's height, and
    `judge` says of each whether what is there fits it: where that changes, it is told anew."""''')
    e.sub('''        problems += [Problem(c, rid, (*xy, h), t, mesh="collision") for c, xy, h, t in bad]
''','''        if rid.split("#")[0] in deep:
            if not any(t == UNTOLD for *_, t in bad):
                fits[rid.split("#")[0]] += [t for *_, t in bad]
            continue
        problems += [Problem(c, rid, (*xy, h), t, mesh="collision") for c, xy, h, t in bad]
''')
    e.sub('''    made, problems, notes, unknown, ridden = [], [], {}, set(), {}
''','''    made, problems, notes, unknown, ridden = [], [], {}, set(), {}
    # The walks that are not drawn, of which some are ridden (`reached`): {way: [what is wrong with the floor there]}
    deep, fits = {w["id"] for w in data["ways"] if absent(w["tags"])}, collections.defaultdict(list)
''')
    i, j = e.t.index("    # A walk mapped far down that opens onto the ground"), e.t.index("    problems += joints(ridden, {w")
    e.t = e.t[:i] + '''    routes = [q for q in routes if q[0].split("#")[0] not in deep]
''' + e.t[j:]
    e.sub('''{way: (metres inside, where, why)}. (A way cut by the records' edge
    # is one way.)''','''{way: (metres inside, where, why, "absent" or "on the ground")}:
    # the second where what is there fits it all along, so that a change of that floor is a change of what is told.
    # (A way cut by the records' edge is one way.)''')
    e.sub(''' and absent(w["tags"]) and w["id"] not in lying:''',''' and w["id"] in deep:''')
    e.sub('''                gone[w["id"].split("~")[0]].append((g, storey(w["tags"])))
''','''                gone[w["id"].split("~")[0]].append((g, storey(w["tags"]), fits.get(w["id"])))
''')
    i, j = e.t.index('''    result["absent"] = {i: ('''), e.t.index("    return result", e.t.index('''    result["absent"] = {i: ('''))
    e.t = e.t[:i] + '''    result["absent"] = {}
    for i, parts in sorted(gone.items()):
        wrong = [t for *_, bad in parts for t in bad or ()]
        there = "on the ground" if all(bad == [] for *_, bad in parts) else "absent"
        why = f"not drawn: {-min(k for _, k, _ in parts):g} storeys down" + (f"; what is there is not its floor: {wrong[0]}" if wrong else "; what is there would fit it" if there != "absent" else "")
        result["absent"][i] = round(sum(g.length for g, *_ in parts), 1), np.round(max(parts, key=lambda q: q[0].length)[0].interpolate(0.5, normalized=True).coords[0][:2], 1).tolist(), why, there
''' + e.t[j:]
    e.save()
    if rule == "+": sys.exit()
    a = Ed(f"{T}/pipeline/terrain3_compare/area.py")
    a.sub('''one cluster for each way, with its metres.
''','''one cluster for each way, with its metres.
    # (`there`: whether what is there fits it. gate.py takes a label with another check for a new one.)
''')
    a.sub("for rid, (m, at, why) in missing.items():", "for rid, (m, at, why, there) in missing.items():")
    a.sub('''[{"checks": {"absent": 1}''','''[{"checks": {there: 1}''')
    a.save()
if rule == "gate":
    a = Ed(f"{T}/pipeline/terrain3_compare/area.py")
    a.sub('''HERE / "verdict.py", Path(__file__)''','''HERE / "verdict.py", HERE / "sources.py", Path(__file__)''')
    a.sub('''with the survey verdict they read; the checks;''','''with the survey verdict and the sorts of edge they read; the checks;''')
    a.save()
    d = Ed(f"{T}/docs/terrain-v3-city.md")
    d.sub('''a hash of `expect.py`, `oracle.py`, `verdict.py` and `area.py`,''','''a hash of `expect.py`, `oracle.py`, `verdict.py`, `sources.py` and `area.py`,''')
    d.save()
