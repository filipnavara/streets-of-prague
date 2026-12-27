from ed import Ed
e=Ed("../repo/pipeline/terrain3_compare/parity.py")
e.sub('''LEAST = (1.0, 1.0)  # m of surveyed line, and of route, that both tiles judged beside an edge, or it says nothing
''','''LEAST = (1.0, 0.0)  # m of surveyed line, and of route, that both tiles judged beside an edge, or it says nothing (some
                    # edges have no route: where there is one, ask for it)
''')
e.sub("must have judged for an edge to read as exact (1,1)","must have judged for an edge to read as exact (1,0: how much route was judged is printed)")
e.sub("group {t['group m']:g}, at least","of {t['routed in both m']:g} m routed in both, group {t['group m']:g}, at least")
e.save()
e=Ed("../repo/pipeline/test_terrain3_parity.py")
e.sub('''        for more, line, route in (({}, 0, 0), (w, 11.0, 0), (routed([way()]), 0, 12.0)):
            r = P.compare(*two(a=more, b=more))
            self.assertEqual((r["walls"]["least line m"], r["transport"]["routed in both m"]), (line, route))
            self.assertFalse(P.exact(r))
            self.assertTrue(P.exact(r, least=(line, route)))
''','''        for more, line, route in (({}, 0, 0), (w, 11.0, 0), (routed([way()]), 0, 12.0)):
            r = P.compare(*two(a=more, b=more))
            self.assertEqual((r["walls"]["least line m"], r["transport"]["routed in both m"]), (line, route))
            self.assertFalse(P.exact(r, least=(1, 1)))
            self.assertEqual(P.exact(r), line > 0)
            self.assertTrue(P.exact(r, least=(line, route)))
''')
e.save()
