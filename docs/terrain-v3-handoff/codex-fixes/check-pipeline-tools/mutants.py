import shutil, subprocess, os, sys
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
C = Path("$S/codex/check-pipe"); PY = sys.executable
P, B, V, G = "terrain3/payload.py", "terrain3/build.py", "terrain3/verify.py", "terrain3_compare/gate.py"
M = [
 ("least 0", P, "least=0.01", "least=0.0"), ("least 1 m", P, "least=0.01", "least=1.0"),
 ("no over", P, "| over):", "):"), ("no continue", P, "            continue  # (nothing of it: the tile's own ground stays)", "            pass"),
 ("continue drops drawn-only tiles", P, "if not here.any() and not (reach", "if not (reach"),
 ("continue forgets ground decks", P, "((level > -99) | ground)).any():\n            continue", "(level > -99)).any():\n            continue"),
 ("continue only level 0", P, "((level > -99) | ground)).any():\n            continue", "((level == 0) | ground)).any():\n            continue"),
 ("origin sign", P, "(low + origin + least)", "(low - origin + least)"), ("y uses x origin", P, 'reached(y0, y1, index["origin"][1], tile)', 'reached(y0, y1, index["origin"][0], tile)'),
 ("y axis not walked", P, 'range(*reached(y0, y1, index["origin"][1], tile))', 'range(*(lambda q: (q[0], q[0] + 1))(reached(y0, y1, index["origin"][1], tile)))'),
 ("first output only", P, "for x0, y0, x1, y1 in output for a", "for x0, y0, x1, y1 in output[:1] for a"),
 ("loaded: drawn as floors too", P, '("collision", stood))', '("collision", stood + drawn))'), ("loaded: floors drawn too", P, '("render", drawn)', '("render", drawn + stood)'),
 ("loaded: level 0 only", P, "for _, ts in parts for x in ts", "for q, ts in parts if q in (0, 'asphalt') for x in ts"),
 ("loaded: owners all one", P, "[names[k] for k in have]", "[owner[0] for k in have]"),
 ("loaded: last file only", P, "for blob in blobs:\n", "for blob in list(blobs)[-1:]:\n"),
 ("floors of the middle's tile only", P, "reach = (t[:, :, 0].max(1) >= box[0])", "reach = here & (t[:, :, 0].max(1) >= box[0])"),
 ("a deck that is ground not in level 0", P, "(ground if l == 0 else False)", "False"),
 ("build keeps the solve's mesh as both (no --data)", B, "game = loaded([f.read_bytes() for f in sorted(Path(to).glob(\"tiles/*\"))], t, owner)", "game = {k: (np.array(r.mesh.t), r.mesh.owner) for k in ('render', 'collision')}"),
 ("build --data keeps render as both", B, "game = loaded([f.read_bytes() for f in files], r.mesh.t, r.mesh.owner)", "game = loaded([f.read_bytes() for f in files], r.mesh.t, r.mesh.owner); game['collision'] = game['render']"),
 ("verify: swapped", V, '("render", "collision"))', '("collision", "render"))'), ("verify: one for both", V, "render, collision)\n    print", "render, render)\n    print"),
 ("gate: missing F2 passes when F1 no worse", G, '"open" if no_noise else "pass"\n', '"open" if no_noise and worse else "pass"\n'),
 ("gate: miss is open without F2", G, '"fail" if low or worse and not no_noise', '"fail" if (low or worse) and not no_noise'),
 ("gate: F2's miss forgotten", G, "for run, rep in ((after, b), *([(second, c)] if r in c else [])):", "for run, rep in ((after, b),):"),
 ("gate: worse with F2 missing fails", G, '"fail" if low or worse and not no_noise', '"fail" if low or worse'),
 ("gate: bar's names dropped", G, "names=low + worse", "names=worse"),
]
def run(a):
    n, (name, f, x, y) = a; d = C / "mut" / f"m{n}"; shutil.copytree(C / "new/pipeline", d, ignore=shutil.ignore_patterns(".cache", "__pycache__"))
    s = (d / f).read_text(encoding="utf-8"); assert s.count(x) == 1, (name, s.count(x)); (d / f).write_text(s.replace(x, y), encoding="utf-8")
    t = ["test_terrain3_gate", "test_terrain3_gate_floors"] if f == G else ["test_terrain3_payload"] + (["test_terrain3_build"] if len(sys.argv) > 1 and name in sys.argv[1:] else [])
    r = subprocess.run([PY, "-m", "unittest", *t], cwd=d, env={**os.environ, "PYTHONPATH": "."}, capture_output=True, text=True, encoding="utf-8")
    shutil.rmtree(d); bad = [l for l in r.stderr.splitlines() if l.startswith(("FAIL:", "ERROR:"))]
    return name, "caught" if r.returncode else "SURVIVES", bad[:3]
(C / "mut").mkdir(exist_ok=True)
only = sys.argv[1:]
with ThreadPoolExecutor(2) as ex:
    for x in ex.map(run, [q for q in enumerate(M) if not only or q[1][0] in only]): print(*x, flush=True)
