"""The gate's patch: a report says which checker made it, and runs of two are not compared."""
from ed import Ed
R="../repo/pipeline/"
a=Ed(R+"terrain3_compare/area.py")
a.sub('''def stamp(inputs):
''','''# (What says that a floor is wrong, and how it is told: the heights a route should have and the ride on the
# floors, with the survey verdict they read; the checks; the clusters and labels made of what is found.)
CHECKER = (HERE / "expect.py", HERE / "oracle.py", HERE / "verdict.py", Path(__file__).resolve())


@lru_cache(None)
def checker(files=CHECKER):
    """A name for the checker a report was made by: a hash of its code, whatever its line ends."""
    h = hashlib.sha256()
    for f in files:
        h.update(Path(f).name.encode() + b"\\0" + Path(f).read_bytes().replace(b"\\r\\n", b"\\n") + b"\\0")
    return h.hexdigest()[:12]


def stamp(inputs):
''')
a.sub('''        "problems": [[p.route, kind(p.route, streets), p.check,''','''        "checker": checker(),  # (gate.py compares no two runs that were judged by different ones)
        "problems": [[p.route, kind(p.route, streets), p.check,''')
a.save()
g=Ed(R+"terrain3_compare/gate.py")
g.sub('''def compare_faults(before, after, limit''','''def same_checker(*runs):
    """Refuses runs that were judged by different checkers, one that was judged by several, and one whose
    reports do not say: what is new or gone may then be the checker's, and not the solve's."""
    by = {f"{n}, {r.name}": collections.Counter(rep.get("checker") for s in r.sets for rep in r.reports(s).values() if ran(rep)) for n, r in enumerate(runs, 1)}
    if len({k for c in by.values() for k in c}) > 1 or any(None in c for c in by.values()):
        said = "; ".join(f"run {n}: " + (", ".join(f"{k or 'does not say'} ({m} reports)" for k, m in sorted(c.items(), key=str)) or "none") for n, c in by.items())
        raise SystemExit(f"the runs were not judged by one checker ({said}). Judge their kept solves again with today's, without solving again: "
                         "python -m terrain3_compare.measures SOLVES OUT --reports FOLDER")


def compare_faults(before, after, limit''')
for a_,b_ in (('''    v = Verdict(before.name, after.name, "same", accepted, after.sets)
''','before, after'),('''    v = Verdict(before.name, after.name, "floors", accepted, after.sets, at)
''','before, after'),('''    v = Verdict(before.name, f"{f1.name}, with''','before, f1, f2')):
    g.sub(a_,f"    same_checker({b_})\n"+a_)
g.save()
t=Ed(R+"test_terrain3_gate.py")
t.sub('''"features": features, "clusters": dict(count), "km": {}, **more}''','''"features": features, "clusters": dict(count), "km": {}, "checker": "one", **more}''')
t.sub('''class Same(Runs):
''','''class Checkers(Runs):
    """What a run says is new must be the solve's, so both runs are judged by one checker."""

    def refused(self, change, first=None):
        for judge in (lambda a, b: G.same(a, b), lambda a, b: G.grid(a, b, b), lambda a, b: G.grid(a, a, b), lambda a, b: G.floors(a, b, {"limits": G.N.LIMITS})):
            with self.assertRaises(SystemExit) as e:
                judge(self.run_(first), self.run_(change))
            self.assertIn("not judged by one checker", str(e.exception))
        return str(e.exception)

    def test_runs_of_two_checkers_are_refused(self):
        said = self.refused(lambda r: [rep.update(checker="two") for reps in r["reports"].values() for rep in reps.values()])
        self.assertIn("one (5 reports)", said)
        self.assertIn("two (5 reports)", said)
        self.assertIn("--reports", said)

    def test_a_run_with_one_tile_judged_by_another_is_refused(self):
        self.refused(lambda r: r["reports"]["census"]["2_1"].update(checker="two"))

    def test_a_run_that_does_not_say_is_refused_even_beside_another(self):
        old = lambda r: [rep.pop("checker") for reps in r["reports"].values() for rep in reps.values()]
        self.assertIn("does not say", self.refused(None, old))
        self.refused(old, old)

    def test_a_tile_that_was_refused_has_no_checker_to_say(self):
        change = lambda r: r["reports"]["census"].update({"2_1": {"stratum": "suburban", "status": "refused", "why": "x"}})
        self.assertEqual(G.same(self.run_(change), self.run_(change)).head["verdict"] in ("pass", "open", "fail"), True)

    def test_the_name_is_the_codes_and_not_its_line_ends(self):
        f, g = self.at / "a" / "expect.py", self.at / "b" / "expect.py"
        for p, text in ((f, b"x = 1\\ny = 2\\n"), (g, b"x = 1\\r\\ny = 2\\r\\n")):
            p.parent.mkdir()
            p.write_bytes(text)
        self.assertEqual(G.area.checker((f,)), G.area.checker((g,)))
        g.write_bytes(b"x = 1\\ny = 3\\n")
        G.area.checker.cache_clear()
        self.assertNotEqual(G.area.checker((f,)), G.area.checker((g,)))
        self.assertEqual([p.name for p in G.area.CHECKER], ["expect.py", "oracle.py", "verdict.py", "area.py"])

    def test_every_report_says_its_checker(self):
        r = types.SimpleNamespace(mesh=types.SimpleNamespace(t=np.zeros((1, 3, 3))))
        self.assertEqual(G.area.report({"ways": [], "rails": []}, [[0, 0, 250, 250]], r, {"routes": {}}, [])["checker"], G.area.checker())


class Same(Runs):
''')
t.save()
d=Ed("../repo/docs/terrain-v3-city.md")
d.sub("a stretch that ended elsewhere does not pay for it.","a stretch that ended elsewhere does not pay for it. Every report says which checker made it (`\"checker\"`: a hash of `expect.py`, `oracle.py`, `verdict.py` and `area.py`, whatever their line ends); the gate refuses runs of two checkers, a run judged by several, and one that does not say. After a change of the checker the reference is judged again from its kept solves, without solving: `python -m terrain3_compare.measures SOLVES OUT --reports FOLDER`. (`verify_scope.py` is there to compare two checkers, and does not refuse them.) A walk two storeys down or more is not drawn: it is the label `absent`, told once in each tile with its metres, and counted.")
d.save()
