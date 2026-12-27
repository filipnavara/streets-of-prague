import numpy as np,tempfile,zipfile,sys,time,os
bad=0;t=time.time();n=0
with tempfile.TemporaryDirectory() as d:
    while time.time()-t<float(sys.argv[1]):
        a=np.full(62500,3);b=np.random.default_rng(n).random(62500);p=f"{d}/{n%40}.npz";np.savez(p,what=a,off=b);n+=1
        try:
            with np.load(p) as z: ok=(z["what"]==a).all() and (z["off"]==b).all()
        except zipfile.BadZipFile as e:
            ok=False
            try:
                with np.load(p) as z: again=(z["what"]==a).all() and (z["off"]==b).all()
            except Exception: again=False
            print("BAD",n,e,"second read ok:",again,flush=True)
        bad+=not ok
print("files",n,"bad",bad)
