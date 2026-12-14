"""Small geometry regressions and full cache consistency checks."""
from replay import *
import unittest
class Checks(unittest.TestCase):
    def setUp(self):
        self.site=json.loads((HERE/'manifest.json').read_text())[0]
    def test_bad_rows(self):
        self.assertFalse(validate('l',['wrong',3,20,20,[0,0,10,10]]))
        self.assertFalse(validate('l',['lane',3,20,20,[0,0,10]]))
        self.assertFalse(validate('p',['bike',float('nan'),5,0,21]))
    def test_roundtrip(self):
        a=Scene(self.site)
        for xy in [(0,0),(480,480),(940,900)]:
            self.assertLess(math.dist(xy,a.photo(*a.game(*xy))),.05)
    def test_no_invented_paint(self):
        a=Scene(self.site)
        a.contrast[:]=0
        a.run()
        self.assertEqual(len(a.accepted),0)
    def test_crossing_veto(self):
        a=Scene(self.site)
        runs=[({'key':str(p)},['lane',3,20,20],LineString([p,q])) for p,q in [((0,5),(100,5)),((120,5),(250,5))]]
        self.assertEqual(len(a.join(runs.copy(),box(105,0,115,10))),2)
        self.assertEqual(len(a.join(runs.copy(),Polygon())),1)
    def test_phasing(self):
        a=Scene(self.site)
        a.road=box(0,0,960,960);a.cross=[];a.rails=LineString();a.parking=Polygon()
        a.contrast[:]=0
        for x in range(60,900,40):a.contrast[178:183,x:x+20]=22
        a.raw=[];a.logs=[]
        for i,(l,r) in enumerate([(60,515),(380,900)]):
            item=dict(group='l',kind='lane',key=str(i),status='pending')
            a.logs.append(item);a.raw.append((item,['lane',3,20,20,[l,180,r,180]],np.array([[l,180],[r,180]])))
        a.run()
        self.assertEqual(len(a.accepted),1)
        it,shape,axis=a.accepted[0]
        self.assertEqual(it['dash'],[1,1])
        self.assertEqual(it['count'],21)
        x=sorted(g.centroid.x for g in parts(shape))
        self.assertTrue(np.allclose(np.diff(x),40,atol=.25))
    def test_tiles(self):
        for name in ['tiles','mosaic']:
            data=json.loads((ROOT/(name+'.json')).read_text())
            for key,packet in data.items():
                x,y=map(float,key.split(','))
                tile=box(x-.001,y-.001,x+250.001,y+250.001)
                for r in packet['white']+packet['yellow']:
                    g=Polygon(r[0],r[1:])
                    self.assertTrue(g.is_valid and tile.covers(g),(key,g.bounds))
    def test_replay_totals(self):
        rows=json.loads((ROOT/'results.json').read_text())
        self.assertEqual(len(rows),21)
        self.assertEqual(sum(r['export_matches'] or 0 for r in rows[:-1]),34)
        self.assertEqual(sum(r['matched'] or 0 for r in rows[:-1]),41)
        self.assertEqual([r['z'] for r in rows if r['id'] in [17,117]],[4,4])
        self.assertTrue(all(not r['z'] for r in rows if r['id'] in [7,8,10]))
        for r in json.loads((ROOT/'audit.json').read_text()):
            self.assertNotEqual(r['status'],'pending')
            if r['group']=='p' and r['status']=='verified':self.assertIn(r['kind'],['bike','chevron'])
if __name__=='__main__':unittest.main()
