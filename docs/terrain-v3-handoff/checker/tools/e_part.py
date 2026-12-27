from ed import Ed
e=Ed("../repo/pipeline/test_terrain3_parity.py"); e.t=e.t.replace("P.exact(","alike(")
e.sub('''flat = lambda x, y: 200 + 0.01 * x + 0.02 * y
''','''flat = lambda x, y: 200 + 0.01 * x + 0.02 * y
alike = lambda r: P.exact(r, least=(0, 0))  # (each test here has only what it is about: how much was judged is `Judged`'s)
''')
e.sub('''class Floors(unittest.TestCase):
''','''class Judged(unittest.TestCase):
    """An edge is exact only where each tile says one thing, and says enough."""
    line = np.array([(240.0, 50.0), (260.0, 50.0)])

    def test_both_verdicts_on_one_line_in_one_tile_are_told_and_never_exact(self):
        torn = [(self.line, True, "step"), (np.array([(247.0, 50.0), (260.0, 50.0)]), False, "level")]
        for one, two_ in ((torn, [(self.line, True, "step")]), ([(self.line, True, "step")], torn)):
            r = P.compare(*two(a={"walls": one, **routed([way()])}, b={"walls": two_, **routed([way()])}))
            self.assertEqual(r["walls"]["differ m"], 0)  # (the other tile agrees with one of the two)
            self.assertEqual(sorted(r["walls"]["both verdicts m"]), [0, 8.5])
            self.assertFalse(P.exact(r))
            self.assertIn("| (a) line with both verdicts in one tile | ", P.markdown(r))

    def test_where_a_wall_ends_is_no_line_with_both_verdicts(self):
        run = [(self.line[:1].tolist() + [(250.0, 50.0)], True, "step"), ([(250.0, 50.0)] + self.line[1:].tolist(), False, "step")]
        r = P.compare(*two(a={"walls": run, **routed([way()])}, b={"walls": run, **routed([way()])}))
        self.assertEqual(r["walls"]["both verdicts m"], [0, 0])
        self.assertTrue(P.exact(r))

    def test_an_edge_beside_which_nothing_was_judged_is_not_exact(self):
        w = {"walls": [(self.line, True, "step")]}
        for more, line, route in (({}, 0, 0), (w, 11.0, 0), (routed([way()]), 0, 12.0)):
            r = P.compare(*two(a=more, b=more))
            self.assertEqual((r["walls"]["least line m"], r["transport"]["routed in both m"]), (line, route))
            self.assertFalse(P.exact(r))
            self.assertTrue(P.exact(r, least=(line, route)))
        self.assertTrue(P.exact(P.compare(*two(a={**w, **routed([way()])}, b={**w, **routed([way()])}))))

    def test_the_least_is_asked_of_the_tile_that_judged_less(self):
        a, b = two(a={"walls": [(self.line, True, "step")]}, b={"walls": [(self.line[:1].tolist() + [(245.0, 50.0)], True, "step")]})
        self.assertEqual(P.compare(a, b)["walls"]["least line m"], 0.5)


class Floors(unittest.TestCase):
''')
e.save()
