"""Measure locations, separately from the geometry of the bars or routing."""
from replay import *
from export import summarize
from types import SimpleNamespace
import statistics
def main():
    sites=json.loads((HERE/'manifest.json').read_text())[:-1]
    stacks={'Terra':[],'Reconstruction':json.loads((ROOT/'results.json').read_text())[:-1]}
    for s in sites:
        a=s['crops'][0]['paint']
        z=[({'group':'z'},None,LineString([(x,y),(u,v)])) for x,y,u,v,*_ in a['z']]
        stacks['Terra'].append(summarize(s,SimpleNamespace(accepted=z)))
    stats={}
    for kind,rows in stacks.items():
        scored=[a for a in rows if a['ref']!=None]
        errors=[x for r in scored for x in r['errors']]
        stats[kind]=dict(scored=len(scored),reference=sum(r['ref'] for r in scored),proposed=sum(r['z'] for r in scored),matched=len(errors),median=statistics.median(errors),within_half_m=sum(x<=.5 for x in errors),within_m=sum(x<=1 for x in errors))
    print(stats)
    for k,v in stacks.items():print(k,[(r['id'],r['matched'],r['ref']) for r in v if r['ref']!=r['matched']])
    (ROOT/'comparison.json').write_text(json.dumps(dict(metrics=stats,sites=stacks),indent=2,ensure_ascii=False))
if __name__=='__main__':main()
