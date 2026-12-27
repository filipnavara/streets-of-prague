def ed(f, *subs):
    b = f.read_bytes(); crlf = b"\r\n" in b; t = b.decode().replace("\r\n", "\n")
    for a, c in subs:
        assert t.count(a) == 1, (str(f), t.count(a), a[:90]); t = t.replace(a, c)
    f.write_bytes((t.replace("\n", "\r\n") if crlf else t).encode())
