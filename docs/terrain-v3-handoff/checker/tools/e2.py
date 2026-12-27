from ed import Ed
e=Ed("../repo/pipeline/terrain3/expect.py")
e.sub('''            inside = np.full(len(p), tags.get("tunnel", "no") != "no" or level < 0 or str(tags.get("level", "")).startswith("-") or id(tags) in landings)''','''            inside = np.full(len(p), unseen(tags))''')
e.sub('''np.minimum(doubt[ids], HIDDEN)), how)
''','''np.minimum(doubt[ids], HIDDEN) if rid in buried else HIDDEN), how)
''')
e.sub('''            kept.append((rid, g, s, np.array(ids), found))
''','''            if mode == "way" and tags.get("highway") in WALKS and unseen(tags):
                buried.add(rid)
            kept.append((rid, g, s, np.array(ids), found))
''')
e.sub('''        sure0, height0 = [], []
''','''        sure0, height0, buried = [], [], set()
''')
e.sub('''# How far it may be, by the way to the nearest known height: what its height may be wrong by, a metre of the way.
''','''# How far a walk below ground may be, by the way to the nearest known height: what its height may be wrong by, a
# metre of the way. (In the open what LiDAR does not see may be a bank or a wall, and the full HIDDEN stays.)
''')
e.save()
