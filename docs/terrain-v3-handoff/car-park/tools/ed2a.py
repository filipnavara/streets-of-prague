import sys
from pathlib import Path
P=Path(sys.argv[1])/'pipeline/terrain3'
def sub(f,a,b,n=1):
    s=(P/f).read_bytes().decode().replace('\r\n','\n'); assert s.count(a)==n,(f,a[:60],s.count(a)); (P/f).write_bytes(s.replace(a,b).replace('\n','\r\n').encode())
sub('corridors.py','return {**data, "areas": [a for a in areas if a], "lines": lines}, count','return {**data, "areas": [a for a in areas if a], "lines": lines, "flat": shapely.union_all(roofs)}, count')
