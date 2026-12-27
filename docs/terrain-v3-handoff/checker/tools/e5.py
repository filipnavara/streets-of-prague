from ed import Ed
e=Ed("../repo/pipeline/terrain3/expect.py")
e.sub('''                if abs(off) <= JUMP:
                    near = [float(t.split()[0]) for c, w, _, t in ridden[o][2] if c == "step" and np.hypot(*(np.asarray(w)[:2] - xy)) <= MEETS]
                    off = -max(near, key=abs, default=0.0)
                if rid in floor and other in stairs:
                    ends[rid][other] = off
''','''                if abs(off) <= JUMP:
                    off = -steps_out(o, xy)
                if rid in floor and other in stairs:
                    # (The step may be in the way itself, which starts on the flight's foot.)
                    ends[rid][other] = max(off, steps_out(rid, xy), key=abs)
''')
e.sub('''    floor = {rid: rid for rid, (p, z_at, _)''','''    def steps_out(rid, xy):
        """The greatest step in a route within MEETS of a point of it, going away from there."""
        p, _, bad = ridden[rid]
        index = lambda q: int(np.hypot(*(p[:, :2] - np.asarray(q)[:2]).T).argmin())
        return max((float(t.split()[0]) * (1 if index(w) > index(xy) else -1) for c, w, _, t in bad if c == "step" and np.hypot(*(np.asarray(w)[:2] - xy)) <= MEETS), key=abs, default=0.0)
    floor = {rid: rid for rid, (p, z_at, _)''')
e.save()
