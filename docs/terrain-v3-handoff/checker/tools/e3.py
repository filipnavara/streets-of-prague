from ed import Ed
e=Ed("../repo/pipeline/terrain3/expect.py")
e.sub('''    trams_di = {r["id"]: own_di(r, notin) for r''','''    def unseen(tags):
        """Whether LiDAR is not read on a way: it is below something, and LiDAR has what is over it."""
        return tags.get("tunnel", "no") != "no" or layer(tags) < 0 or str(tags.get("level", "")).startswith("-") or id(tags) in landings

    trams_di = {r["id"]: own_di(r, notin) for r''')
e.save()
r=Ed("rules.py")
r.sub('''    e.sub(\'\'\'or str(tags.get("level", "")).startswith("-") or id(tags) in landings)\'\'\',\'\'\'or str(tags.get("level", "")).startswith("-") or id(tags) in landings or below(tags) is not None)\'\'\')
''','''    e.sub(\'\'\'or str(tags.get("level", "")).startswith("-") or id(tags) in landings
\'\'\',\'\'\'or str(tags.get("level", "")).startswith("-") or id(tags) in landings or below(tags) is not None
\'\'\')
''')
r.save()
