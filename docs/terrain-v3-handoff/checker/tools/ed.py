"""Edits with an exact count of one, keeping CRLF."""
from pathlib import Path
class Ed:
    def __init__(s,p): s.p=Path(p); s.t=s.p.read_bytes().decode("utf-8"); s.crlf="\r\n" in s.t; s.t=s.t.replace("\r\n","\n")
    def sub(s,a,b):
        assert s.t.count(a)==1,(s.t.count(a),a[:90]); s.t=s.t.replace(a,b); return s
    def save(s): s.p.write_bytes((s.t.replace("\n","\r\n") if s.crlf else s.t).encode("utf-8"))
