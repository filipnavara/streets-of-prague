from ed import Ed
import shutil
# M: joints of walks below ground only; not where the other way is itself off its evidence; one telling a way
e=Ed("../variants/expect_M.py")
e.sub('''            for o in parts[other]:
                there = at(o, xy)
                if there is None:
                    continue
''','''            for o in parts[other] if getattr(z_at, "buried", False) else ():
                there = at(o, xy)
                if there is None or astray(o, xy) and not astray(rid, xy):
                    continue  # (the other is the one that is not where it should be: told of it already)
''')
e.sub('''    def steps_out(rid, xy):''','''    def astray(rid, xy):
        """Whether a route is off its own evidence, or has no floor, where it meets another."""
        return any(c in ("evidence", "support") and np.hypot(*(np.asarray(w)[:2] - xy)) <= 2 * STEP for c, w, _, _ in ridden[rid][2])

    def steps_out(rid, xy):''')
e.sub('''    flights = collections.defaultdict(dict)
''','''    flights, told = collections.defaultdict(dict), {p.route for p in out}
''')
e.sub('''    for rid in floor:
        q = np.array(''','''    for rid in floor.keys() - told:
        q = np.array(''')
e.sub('''    the ways that are; two at least) end over or under: every way of it is told, whether or not a
    flight joins that way itself."""''','''    the ways that are; two at least) end over or under: every way of it that is not told yet is told,
    whether or not a flight joins it."""''')
e.sub('''    """[Problem] where a way that is judged by its ends meets''','''    """[Problem] where a walk below ground that is judged by its ends meets''')
e.save()
r=Ed("rules.py")
r.sub('''and t.get("bridge", "no") == "no" and floors(t)[0] <= -2


def reached''','''and t.get("bridge", "no") == "no" and storey(t) <= -2


def storey(t):
    """The lowest floor a walk is on, as the build reads it (afoot.levels): by its level, else by its layer
    if it is under something."""
    try:
        return min(float(k) for k in str(t["level"]).replace(",", ";").split(";"))
    except (KeyError, ValueError):
        pass
    n = int(float(t.get("layer", 0))) if re.fullmatch(r"-?[0-9.]+", str(t.get("layer", 0))) else 0
    if n < 0 and all(t.get(k, "no") == "no" for k in ("tunnel", "covered", "indoor")):
        n = 0  # (in the open, under a bridge)
    return min(n, -1) if t.get("tunnel") == "yes" or n < 0 else 0


def reached''')
r.sub('''.append((g, floors(w["tags"])[0]))''','''.append((g, storey(w["tags"])))''')
r.sub('''    """A deep walk is told once."""
''','''    """A deep walk is told once."""
    e.sub(\'\'\'import collections

\'\'\',\'\'\'import collections
import re

\'\'\')
''')
r.sub('''(t.get("tunnel", "no") != "no" or sunk(t) or floors(t)[0] < 0)''','''(t.get("tunnel", "no") not in ("no", "building_passage") or sunk(t) or floors(t)[0] < 0)''')
r.sub('''    """Whether the map has a walk under something ("steps": a flight): in a tunnel or a building passage, on a
    layer or a floor below the ground."""''','''    """Whether the map has a walk below the ground ("steps": a flight): in a tunnel, or on a layer or a floor
    below it. (A passage through a house is on the ground, whatever tunnel there may be under the house.)"""''')
# ST
r.sub('''def counted(w):
    """How many steps a flight has, or None: not counted, or not believably (a tread outside TREADS: two
    flights counted as one, or one of two)."""
''','''def counted(w):
    """How many steps a flight has, or None: not counted, or not believably (a tread outside TREADS: two
    flights counted as one, or one of two; or a flight with long landings)."""
''')
r.sub('''    e.sub(\'\'\'    up = int(t["step_count"]) * STEP_RISE if t.get("step_count", "").isdigit() else shapely\'\'\',\'\'\'    up = counted(w) * STEP_RISE if counted(w) else shapely\'\'\')
''','''    e.sub(\'\'\'    up = int(t["step_count"]) * STEP_RISE if t.get("step_count", "").isdigit() else shapely.LineString(w["pts"][:, :2]).length * STAIR_SLOPE
\'\'\',\'\'\'    # (A count that is not believed still says the most a flight with landings climbs; one of too many steps
    # says nothing.)
    n, slope = t.get("step_count", ""), shapely.LineString(w["pts"][:, :2]).length * STAIR_SLOPE
    up = counted(w) * STEP_RISE if counted(w) else min(slope, int(n) * STEP_RISE) if n.isdigit() and int(n) else slope
\'\'\')
''')
r.save()
a=Ed("../tests/A.py")
a.sub('''for more in ({}, {"bridge": "yes"}, {"tunnel": "yes", "layer": "-2"})]''','''for more in ({}, {"bridge": "yes"}, {"tunnel": "yes", "layer": "-2"}, {"tunnel": "building_passage", "layer": "-2"}, {"covered": "yes", "layer": "-3"}, {"layer": "-2"}, {"tunnel": "yes"}, {"tunnel": "yes", "layer": "x"})]''')
a.sub('''"-3;0", "1")''','''"-3;0", "-2,-1", "x", "1")''')
a.save()
b=Ed("../tests/B.py")
b.sub('''    def test_without_a_floor''','''    def test_a_passage_through_a_house_is_not_on_the_railway_in_the_tunnel_under_it(self):
        ways = [(k, {"highway": "footway", "tunnel": "building_passage"} if k == "tunnel" else t, p) for k, t, p in self.WAYS]
        self.assertEqual(of(judged(town(FLAT_GROUND, ways), GROUND, slab(45, 0, 55, 100, 170.0, owner="rail/1")), "tunnel"), [])

    def test_without_a_floor''')
b.save()
s=Ed("../tests/ST.py")
s.sub('''    def test_a_count_that_can_be_is_held_to''','''    def test_a_long_flight_with_landings_climbs_no_more_than_its_steps(self):
        up = lambda n, m: expect.climb({"id": "OSM/w1", "tags": {**UP, "step_count": str(n)}, "pts": np.array([[0.0, 0], [m, 0]])})
        self.assertAlmostEqual(up(35, 25.1), 35 * expect.STEP_RISE)   # (treads of 0.72 m, landings shared out)
        self.assertAlmostEqual(up(56, 9.3), 9.3 * expect.STAIR_SLOPE)  # (0.17 m: two flights counted as one)
        self.assertAlmostEqual(up(25, 8.0), 25 * expect.STEP_RISE)

    def test_a_count_that_can_be_is_held_to''')
s.save()
m=Ed("../tests/M.py")
m.sub('''    def test_the_floor_at_a_mouth''','''    def test_a_flight_that_is_itself_astray_blames_no_floor(self):
        def at(meets):
            f = lambda p: (196.0, 1.2)
            f.meets, f.buried = meets, True
            return f
        hall = np.column_stack([np.arange(30, 70.1, 0.5), np.full(81, 50.0), np.full(81, 196.0)])
        for bad, told in (([("evidence", (30.0, 50.0), 200.0, "+4.00 m from the height between its ends")], 0), ([], 1)):
            ridden = {"hall": (hall, at([((30.0, 50.0), "up")]), []), "up": (np.array([[30.0, 50, 200], [29.5, 50, 200]]), at([]), bad)}
            self.assertEqual(len(expect.joints(ridden, {"up"})), told)

    def test_the_floor_at_a_mouth''')
m.save()
