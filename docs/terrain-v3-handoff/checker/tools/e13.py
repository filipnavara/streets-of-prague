import sys
p=sys.argv[1]; t=open(p,encoding="utf-8",newline="").read(); nl="\r\n" if "\r\n" in t else "\n"; t=t.replace("\r\n","\n")
def sub(a,b):
    global t
    assert t.count(a)==1,a; t=t.replace(a,b)
sub('''        """The solver still replaces the five by LiDAR (corridors.misread, until step 5 part 3).
        The checker no longer does (part 2): the survey verdict sets aside only the run's two
        ends, off their own axis and the axes beside it; the three between agree with their own
        axis and stay evidence, so the floor there is a told fault, on that track only."""
''','''        """The solver replaces the five by LiDAR (corridors.misread, until step 5 part 3). The checker
        reads no LiDAR for it: the survey verdict sets aside the run's two ends, and the three between,
        which agree with each other, are outvoted by the tracks beside them, for no rail climbs 4 m in
        10 m. So the floor, at the height of those tracks, is no fault."""
''')
a='''        problems = judged(data, r, BOX)["problems"]
        self.assertEqual({(p.check, p.route) for p in problems}, {("evidence", "DI/45/0")})
        self.assertTrue(all(20 < p.at[0] < 80 for p in problems))
        self.assertEqual(len(r.misread), 5)
'''
sub(a,'''        self.assertEqual(judged(data, r, BOX)["problems"], [])
        self.assertEqual(len(r.misread), 5)
''')
open(p,"w",encoding="utf-8",newline="").write(t.replace("\n",nl))
