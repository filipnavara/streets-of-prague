from ed import Ed
r=Ed("rules.py")
r.sub('''    at, todo, got = collections.defaultdict(list), [], set()
    ends = lambda w: (tuple(np.round(w["pts"][k][:2], 1)) for k in (0, -1))
''','''    at, todo, got = collections.defaultdict(list), [], set()
''')
r.sub('''            todo += ends(w)
    while todo:
        for w in at.pop(todo.pop(), ()):
            if w["id"] not in got:
                got.add(w["id"])
                todo += [tuple(p) for p in np.round(w["pts"][:, :2], 1)]
''','''            todo += [(tuple(np.round(w["pts"][k][:2], 1)), None) for k in (0, -1)]
    while todo:
        p, on = todo.pop()
        for w in at.get(p, ()):
            # (From one floor to another there is a lift, or a point that is only one in plan.)
            if w["id"] not in got and on in (None, floors(w["tags"])):
                got.add(w["id"])
                todo += [(tuple(q), floors(w["tags"])) for q in np.round(w["pts"][:, :2], 1)]
''')
r.save()
e=Ed("../tests/A.py")
e.sub('''    def test_below_a_flight_it_is_not_on_the_ground(self):
''','''    def test_a_lift_down_from_it_leads_to_no_floor_on_the_ground(self):
        ways = [("path", {"highway": "footway"}, [(10, 50), (30, 50)]), ("deep", {**Absent.DEEP, "level": "-4"}, [(30, 50), (60, 50)]), ("lower", {**Absent.DEEP, "level": "-5"}, [(60, 50), (88, 50)])]
        self.assertEqual(list(judged(town(FLAT_GROUND, ways), GROUND)["absent"]), ["OSM/lower"])

    def test_below_a_flight_it_is_not_on_the_ground(self):
''')
e.save()
