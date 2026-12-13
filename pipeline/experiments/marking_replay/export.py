from replay import *
from shapely import set_precision
from scipy.optimize import linear_sum_assignment
def rings(g,d=3):
    def pts(r):return [[round(x,d),round(y,d)] for x,y in list(r.coords)[:-1]]
    return [[pts(q.exterior)]+[pts(h) for h in q.interiors] for q in parts(set_precision(g,10**-d)) if q.area>.0001]
def summarize(s,a):
    ref=s['reference']
    detected=[axis for k,g,axis in a.accepted if k['group']=='z']
    matched=[]
    if ref and detected:
        dist=np.array([[Point(x,y).distance(g.centroid)/20 if (abs(g.coords[-1][0]-g.coords[0][0])>abs(g.coords[-1][1]-g.coords[0][1]))==(o=='h') else 1000 for g in detected] for x,y,o in ref])
        matched=[round(float(dist[i,j]),3) for i,j in zip(*linear_sum_assignment(dist)) if dist[i,j]<=2]
    return dict(id=s['id'],name=s['name'],ref=len(ref) if ref!=None else None,matched=len(matched) if ref!=None else None,errors=matched,**{k:sum(r['group']==k for r,_,_ in a.accepted) for k in 'zhlp'})
def export():
    tiles={};rows=[];records=[];gallery=[]
    for site in json.loads((HERE/'manifest.json').read_text()):
        a=Scene(site).run();i=site['id'];summary=summarize(site,a)
        from types import SimpleNamespace
        playable=SimpleNamespace(accepted=[entry for entry in a.accepted if not entry[0].get('review')])
        summary['export_matches']=summarize(site,playable)['matched']
        rows.append(summary)
        records.extend([dict(site=i,**it) for it in a.logs])
        gallery.append(dict(**summary,logs=a.logs,shapes=[dict(key=it['key'],group=it['group'],polys=rings(shape,1)) for it,shape,_ in a.accepted]))
        # Keep the nine-crop mosaic as an independent replay, not a second layer over site 17.
        output=tiles if i!=117 else {}
        for t in a.tiles:
            region=box(*t['box'])
            packet=output.setdefault(','.join(f'{v:.2f}' for v in t['box'][:2]),dict(white=[],yellow=[],paths=[],z=[],h=[],l=[]))
            for it,shape,axis in a.accepted:
                if it.get('review'):continue
                geometry=transform(a.game,shape).intersection(region)
                if geometry.is_empty:continue
                packet['yellow' if it.get('color')=='y' else 'white'].extend(rings(geometry))
                group=it['group']
                if group in 'zh':mask=geometry.convex_hull.buffer(.52 if group=='h' else .85)
                elif group=='l':
                    path=transform(a.game,axis)
                    mask=path.buffer(.42,cap_style=2)
                    if it['kind'] in ('lane','edge') and path.length>=4:
                        packet['paths'].append([it['kind'],[[round(x,3),round(y,3)] for x,y in path.simplify(.07).coords]])
                else:continue
                packet[group].extend(rings(mask.simplify(.035)))
        if i==117:(ROOT/'mosaic.json').write_text(json.dumps(output,separators=(',',':')))
        print(i,summary['ref'],summary['matched'],summary['z'],summary['h'],summary['l'],summary['p'])
    for name,obj in [('tiles',tiles),('results',rows),('audit',records),('gallery',gallery)]:
        (ROOT/f'{name}.json').write_text(json.dumps(obj,ensure_ascii=False,separators=(',',':')))
    with open(ROOT/'results.csv','w') as f:
        writer=csv.DictWriter(f,fieldnames=rows[0]);writer.writeheader();writer.writerows(rows)
if __name__=='__main__':export()
