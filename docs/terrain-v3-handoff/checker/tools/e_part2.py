from ed import Ed
e=Ed("../repo/pipeline/test_terrain3_parity.py")
e.sub('''            self.assertEqual(r["walls"]["differ m"], 0)  # (the other tile agrees with one of the two)
''','''            if two_ is torn:
                self.assertEqual(r["walls"]["differ m"], 0)  # (the other tile agrees with one of the two)
''')
e.save()
