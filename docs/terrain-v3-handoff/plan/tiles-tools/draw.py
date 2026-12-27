"""The fresh draw's pool: census.strata (V1 features and the survey store choose tiles, never heights) and a check that it still gives the census back."""
import json,sys
from pathlib import Path
from terrain3.spikes import census as C
if __name__=="__main__":
    g,ix,n=C.strata(3); fx=json.loads(C.FIXTURE.read_text(encoding="utf-8"))
    ok=C.draw(g,C.QUOTA,fx["census"]["seed"])==fx["census"]["tiles"]
    Path(sys.argv[1]).write_text(json.dumps({"groups":g,"covered":n,"built":ix["built"],"gives the census back":ok})); print(n,ok,{k:len(v) for k,v in g.items()})
