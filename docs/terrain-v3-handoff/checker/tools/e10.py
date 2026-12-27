from ed import Ed
r=Ed("rules.py")
r.sub('''floors(tags)[0] == floors(tags)[1] < 0:
            q_''','''floors(tags)[0] == floors(tags)[1] < 0 and not absent(tags):
            q_''')
r.save()
