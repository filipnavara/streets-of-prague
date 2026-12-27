from ed import Ed
T="../tests/"
e=Ed(T+"00.py")
e.sub('''FLAT_GROUND = ''','''OUT = [("wout", {"highway": "footway"}, [(22, 50), (5, 50)]), ("eout", {"highway": "footway"}, [(78, 50), (95, 50)])]  # (the paths outside, whose height LiDAR gives)
FLAT_GROUND = '''); e.save()
e=Ed(T+"M.py")
e.sub('''("east", UP, [(70, 50), (78, 50)])][:2 + flights]''','''("east", UP, [(70, 50), (78, 50)]), *OUT]''')
e.sub('''def underpass(self, down=0.0, flights=2, foot=0.0):''','''def underpass(self, down=0.0):''')
e.sub('''200.0, 196.0 + foot, owner="walk/west"), slab(70, 48, 78, 52, 196.0 + foot, 200.0''','''200.0, 196.0, owner="walk/west"), slab(70, 48, 78, 52, 196.0, 200.0''')
e.sub('''        q = {"west": (np.array([[30.0, 50, 196], [22, 50, 200]]), 0.9), "east": (np.array([[70.0, 50, 196], [78, 50, 200]]), 0.0)}
        z = lambda: None

''','')
e.sub('''
    def test_a_street_hidden_in_the_open_keeps_its_slack(self):
        # (A bank or a wall beside it may be what LiDAR has: only a walk below ground is held to its ends.)
        self.assertEqual(expect.HIDDEN, 1.2)
''','''
    def test_only_a_walk_below_ground_is_held_closer_to_its_ends(self):
        # (In the open a bank or a wall may be what LiDAR has, and a street in a tunnel may climb.)
        for way, tags, want in (("walk", {"highway": "footway"}, 0.4), ("street", {"highway": "service"}, 1.2)):
            data = town(FLAT_GROUND, [("in", tags, [(5, 50), (30, 50)]), ("dark", {**tags, "tunnel": "yes", "layer": "-1"}, [(30, 50), (70, 50)]), ("on", tags, [(70, 50), (95, 50)])])
            z = {r[0]: r[3] for r in expect.evidence(data, shapely.box(*BOX[0]))}["OSM/dark"]
            self.assertAlmostEqual(z(np.array([33.0, 50.0]))[1], want, delta=0.13)
''')
e.save()
e=Ed(T+"00.py"); e.sub('''import numpy as np
''','''import numpy as np
import shapely
'''); e.save()
e=Ed(T+"B.py")
e.sub('''        ways = [(k, {**t, **({"level": "-1"} if k == "tunnel" else {})}, p) for k, t, p in self.WAYS]
        self.assertEqual(of(judged(town(FLAT_GROUND, self.WAYS), GROUND, *ramps)''','''        over = [slab(0, 0, 30, 100, 200.0), slab(70, 0, 100, 100, 200.0), slab(38, 0, 62, 100, 200.0)]
        self.assertEqual(of(judged(town(FLAT_GROUND, self.WAYS), *over, *ramps)''')
e.sub('''line_of((30, 50), (70, 50))''','''shapely.LineString([(30, 50), (70, 50)])''')
e.sub('''def line_of(*p):
    import shapely
    return shapely.LineString(p)


''',''); e.save()
e=Ed(T+"C.py"); e.sub('''        import shapely
''',''); e.save()
e=Ed(T+"F.py"); e.sub('''"incline": "up"}, [(70, 50), (78, 50)])]''','''"incline": "up"}, [(70, 50), (78, 50)]), *OUT]''')
e.save()
e=Ed(T+"ST.py"); e.sub('''("east", [(70, 50), (78, 50)])))]''','''("east", [(70, 50), (78, 50)]))), *OUT]'''); e.save()
e=Ed(T+"L.py"); e.sub('''("east", UP, [(70, 50), (78, 50)])]''','''("east", UP, [(70, 50), (78, 50)]), *OUT]'''); e.save()
e=Ed(T+"X.py"); e.sub('''    DATA = lambda self: town(FLAT_GROUND, [("s", {"highway": "residential"}, [(0, 50), (100, 50)]), ("walk", FLAT, [(50, 20), (50, 80)]), ("n", UP, [(50, 20), (50, 12)]), ("m", UP, [(50, 80), (50, 88)])])
''','''    DATA = lambda self: town(FLAT_GROUND, [("s", {"highway": "residential"}, [(0, 50), (100, 50)]), ("walk", FLAT, [(50, 20), (50, 80)]), ("n", UP, [(50, 20), (50, 12)]), ("m", UP, [(50, 80), (50, 88)]),
                                           ("nout", {"highway": "footway"}, [(50, 12), (50, 2)]), ("mout", {"highway": "footway"}, [(50, 88), (50, 98)])])
'''); e.save()
e=Ed(T+"H.py"); e.sub('''        ways = [("w", way, [(0, 50), (100, 50)]), *([''','''        ways = [("in", {"highway": "service"}, [(0, 50), (20, 50)]), ("w", way, [(20, 50), (80, 50)]), ("on", {"highway": "service"}, [(80, 50), (100, 50)]), *([''')
e.sub('''"layer": "-1"}, [(0, 50.5), (100, 50.5)])]''','''"layer": "-1"}, [(20, 50.5), (80, 50.5)])]'''); e.save()
