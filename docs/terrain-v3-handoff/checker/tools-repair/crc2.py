import numpy as np,tempfile,sys,time,io,zlib,os
how,T=sys.argv[1],float(sys.argv[2]); n=bad=0;t=time.time(); info=[]
with tempfile.TemporaryDirectory() as d:
    while time.time()-t<T:
        b=np.random.default_rng(n).bytes(1000000); n+=1
        if how=="crc":
            a=zlib.crc32(b); bad+= zlib.crc32(b)!=a
        elif how=="copy":
            bad+= bytes(bytearray(b))!=b
        elif how=="mem":
            f=io.BytesIO(); x=np.frombuffer(b,np.uint8); np.savez(f,x=x); f.seek(0)
            try: bad+= not (np.load(f)["x"]==x).all()
            except Exception: bad+=1
        elif how=="raw":
            p=f"{d}/{n%40}"; open(p,"wb").write(b); c=open(p,"rb").read()
            if c!=b:
                bad+=1; u=np.flatnonzero(np.frombuffer(b,np.uint8)!=np.frombuffer(c,np.uint8)) if len(c)==len(b) else []; info.append((len(c),len(u),*(map(int,(u[0],u[-1])) if len(u) else ())))
print(how,"tries",n,"bad",bad,info[:6])
