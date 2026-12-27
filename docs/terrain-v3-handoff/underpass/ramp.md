# Ramp OSM/w27124962 (tile 60_63): cause and candidate rule (27 December, HEAD 7447c3955)
Cause: OSM/w1393474699 is mapped at layer -1 with no tunnel tag. `routes` makes a "covered" gap only of
tunnel=yes, so `observe` gave that road the upper deck's edges (ZPS transport edges, filed at level 0,
210.5-211.1 m, s >= 16.7) as its own; its real level is about 206.5 m. It then demanded 3.8 m of room over
w1393474695 AND was tied to it as one surface; its neighbours were pushed up to 213.6 m.
Trials (exp.py): without that road, or with tunnel=yes on it, the ramp settles; removing only the room limit or
only the touch does not settle everything.
Candidate rule: in `routes`, `tunnel == "yes" or below(tags)`. (all.py wraps it in memory; not patched, no tests.)
Checker clusters base -> rule: 60_63 street 31 -> 21, track 5, foot 59; 55_59 and 58_64 unchanged;
60_73 street 5 -> 6: w114356230 now 3.73 m under what is over it, 4.20 needed (both runs a fallback there).
Ramp minus photo mesh: median 2.62 -> 0.33, max 3.38 -> 0.66, min 1.23 -> -0.47.
55_59 w1297337246: up to 0.95 m too low before, within about 0.2 m of the photo mesh where that sees the road after.
City (OSM): 141 such driven ways, 7.5 km, 117 tiles; 9 crossed by a higher street with no shared node.
Before landing: settle 60_73, a unit test, the suite, the gate.
