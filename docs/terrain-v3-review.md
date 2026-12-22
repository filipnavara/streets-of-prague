# Terrain V3 review and MVP results

Review of [the solver proposal](terrain-v3-solver.md) for the [phase 0 and 1 handoff](terrain-v3-handoff.md). To carry the work on, start with [the continuation notes](terrain-v3-continue.md). The critique was written before the implementation. [Results](#results) come after it, with what the results disproved. **Recommendation: go on to a few harder sites, not to a city build** ([why](#recommendation)).

Heights are metres Bpv. Positions are the map's local metres, x east and y north. Track names T0–T14 are only labels for this review.

## Critique

### What V2 gets wrong at the railway

The suspected intrusion is real. It isn't a camera artefact.

| Finding | Evidence |
| --- | --- |
| A stone parapet crosses two upper tracks (T5 and T14) at y 4963–4966, near (1056.5, 4964.3). | The parapet stands from 212.8 to 213.9. The rail is at 213.2, so the wall reaches 0.5–0.6 m above it, 0.63 m from the track axis. It is drawn from `stepLines[9]` of tile 73_72, the edge of a terrace cut for the lower bore. `parapetArrays` in [stepEdges.ts](../src/stepEdges.ts) puts a parapet on such an edge without knowing that a track runs over it. |
| The roof over the lower tracks starts too far north. | T3 is covered from y 5038 and T4 from y 5067 in V2. In the survey and the photo mesh the portals are at y 5019 and 5038. About 45 m of open track is buried. |
| The bore's lining cuts into the train's space. | The soffit comes down to 3.2 m above T4's rail and the wall to 1.05 m from its axis. |
| The headline picture shows none of this clearly. | The south-facing view shows a portal that exists only in V2. |

One wrong roof interval causes all of it. `rail_tunnels.extend` carries a bore outwards until the terrain model is less than 2 m above its floor. Here that terrain is the *neighbouring* track's embankment. The terrace, the wall and the parapet then follow from that interval in three other modules.

### What the proposal gets right

- One owner for final positions. V2's `groundAt()` in [tileWorker.ts](../src/tileWorker.ts) stacks about ten height adjustments, and the railway fault crosses four modules.
- Several surfaces at one position, with a track keeping its identity through cutting, roof and deck.
- An independent check on the drawn triangles. Reaching the far end of a route proves nothing about clearance.
- Reporting a conflict instead of hiding it.

### What it misses or overstates

1. **The rail heights are already surveyed.** The proposal plans to infer rail profiles. The city's rail axes (DI, `OsaKolejeZeleznicniTrate`) are 3D lines, and every one of their 969 km has heights. `di_tracks.axes` reads them and drops the third column. `rail_grade` then rebuilds a profile from the terrain model. At this site the axes agree with LiDAR and the photo mesh to 0.1–0.2 m wherever the track is exposed. For railways the hard part is reading the data, not optimisation. Trams are different: only a third of their 358 km has heights, and 0 means missing.
2. **Portals and roof ends are surveyed too.** The technical map (ZPS) has the formation edges as 3D lines. They trace both stepped portals, the southern roof edge and the abutments, including what is under the decks. Roof intervals can be *classified* by comparing the rail's height with bare-earth LiDAR and then snapped to those lines. Treating the mouth as an unknown inside the optimiser is unnecessary here.
3. **Enumerating topologies is premature.** At both sites every relation follows from evidence with metres to spare: about 7 m between the upper and lower rails, and 7.7 m between the roads. Enumeration should wait for a site where two readings really compete. Until then, contradictory evidence should be an error.
4. **Alternating horizontal refinement can be left out.** The axes are survey-grade in plan. Freezing them makes the height problem convex, with one answer and a certificate when there is none. Alternation loses both. Position uncertainty can widen the clearance envelope instead.
5. **The numerical method is underspecified.** "Sparse constrained least squares" with robust reweighting has no stated treatment of infeasibility. With few binding constraints, a dual active-set method gives the conflicting witnesses directly and needs nothing beyond scipy.
6. **Clearance needs a named source.** The proposal warns against a universal clearance and gives no starting values. Slab depth can't be observed from above either, so it must be reported as an assumption.
7. **The scope is too wide for one solver.** Stairs, quays and generic walls share the *ground fill*, not the transport solve. Phase 3 should use the same boundaries and a separate fitter.
8. **The runtime is the larger risk.** [tiles.ts](../src/tiles.ts) reads heights or levels in some forty places, trains have their own grade lookup, and the ground is drawn without depth in a fixed order. A correct solve can still be re-fitted, hidden or walled up there.
9. **"No V2 heights" is not enough.** Some raw-looking inputs carry repairs: OSM tracks moved onto the DI axes, `survey_skip.json` and the hand-kept terrain lists. The solver must read the original files.

### Order of work

The proposal solves transport, then structures, then ground. That order is right, with one change: **classify support before solving**. Which stations are on a deck, in the open or under a roof decides which observations are valid. LiDAR over a roofed track measures the roof.

### How each assumption could be shown wrong

| Assumption | Test that would disprove it |
| --- | --- |
| Rail axis heights are rail heights | Offset from LiDAR and the photo mesh on exposed track is not constant, or exceeds 0.3 m |
| LiDAR above the rail means a roof | OSM tunnel ends or surveyed portal lines disagree by more than 5 m |
| Horizontal positions can stay frozen | Any clearance binds, or turns feasible, within the axis position uncertainty |
| Transport doesn't depend on nearby ground | Raising a hillside beside the track moves a solved profile |
| A local window is enough | Solving a larger window changes the shared interior |
| Checking triangles finds what routes miss | A sealed opening with working physics passes the checker |

### Questions left open

- The true slab depths, and the inside of the covered section. No source here sees them.
- The owner's clearance rules for this line. The envelope below is a documented assumption.
- How much position error the DI accuracy class allows. The attribute table should be confirmed with IPR.

## Results

The solver is in [pipeline/terrain3](../pipeline/terrain3), the checker in its `oracle.py` and `expect.py`, which import nothing from the solver. The game reads solved tiles through [solvedTerrain.ts](../src/solvedTerrain.ts), only where a map's index lists them. No published map does, so the default game and the V2 pipeline are unchanged. Site coordinates are only in [terrain3_sites.json](../pipeline/fixtures/terrain3_sites.json).

### Railway cutting and Sokolovská

| Check | V2 | Solved |
| --- | --- | --- |
| Checker's faults in the drawn mesh, inside the box | 7,948 | 0 |
| The same at the edge, where the solved mesh meets V2 | – | 56 clearance hits |
| Walks over 11 routes, both ways | 20 of 22 | 22 of 22 |
| Drives over 5 routes, both ways | 10 of 10 | 10 of 10 |
| Rail beds more than 0.5 m off the photo mesh | 11.4 % | 6.6 % |
| Road deck against the photo mesh, median | +0.11 m | **−0.16 m** |

A fault is one sampled point, so long faults count many times. The two walks V2 fails are the upper middle track, blocked by the parapet.

Tightest places, from the solved mesh:

| Route | Free | Needed | At |
| --- | --- | --- | --- |
| Lower west track | 5.77 m | 4.75 m | (1038.57, 5018.74) |
| Lower east track | 5.79 m | 4.75 m | (1065.83, 4963.33) |
| Service road under the railway | 5.67 m | 4.20 m | (1067.57, 4945.62) |
| Tram under Spojovací | 6.20 m | 3.80 m | (1161.26, 4971.67) |

These were measured before the station and Wilsonova work. The rebuilt site was judged again with the final solver, walls included: no faults inside, 56 at the edge, the same walks and drives. Tolerance is 5 mm. Rail uses the UIC GC outline (3.15 × 4.65 m) plus 0.275 m each side and 0.10 m above. The tram is 2.5 × 3.6 m and the lorry 2.5 × 4.0 m, each plus 0.25 m each side and 0.20 m above. The tram's overhead wire isn't counted. Deck thickness is assumed: no source here shows it.

A larger window changes the shared interior by less than 2 cm, and raising a hillside beside the track doesn't move the track. A made-up sealed portal of the Výstavní kind fails the checker, as it must. Výstavní itself wasn't solved.

### Praha hlavní nádraží

Added at the owner's request, as a much harder place: 0.8 km² in 56 squares of 120 m.

Both solvers were judged by the same, final checker:

| | Before Wilsonova | With Wilsonova solved | With the walls rebuilt |
| --- | --- | --- | --- |
| Squares refused | 11 | 0 | 0 |
| Squares with no fault on streets or tracks | 20 | 23 | 24 |
| Squares with no fault at all | 15 | 16 | 18 |
| Street faults in the 45 squares all three solve | 1,367 | 702 | 792 |
| Track faults in the same 45 | 63 | 75 | 75 |
| Footpath faults in the same 45 | 3,992 | 3,973 | 4,252 |
| Street faults in the 11 formerly refused | not counted | 998 | 754 |
| Footpath faults in the same 11 | not counted | 4,796 | 4,033 |

Rebuilding the walls helped where levels meet and cost a little elsewhere. The squares it made worse are (−2410, 2480), streets 95 to 177; (−2170, 3080), 2 to 25; (−2290, 2720), 79 to 96; and for footpaths (−1930, 2720), 188 to 391, and (−1930, 2840), 291 to 447. In the last two, an outline or a path runs across a wall.

The rail bridge over Seifertova (box −1940, 2880 to −1820, 3000) solves and was put in the game:

| Check | V2 | Solved |
| --- | --- | --- |
| Faults on tracks | 982 | 5 |
| Faults on streets | 3 | 3 |
| Faults on footpaths | 1,815 | 495 (414 before the walls) |
| Track walks, both ways | 4 of 6 | 5 of 6 |
| Street drives, both ways | 6 of 6 | 6 of 6 |
| Rail beds more than 0.5 m off the photo mesh | 22.1 % | 5.2 % |

V2 has an open pit between the tracks on this bridge. The photo mesh shows none, and neither does the solved version.

### Wilsonova: tunnels and ramps

The box is 120 by 360 m (−2290, 2480 to −2170, 2840): the tunnel streets, the car park on the hall's roof and the ramps up to it. It was refused before.

**LiDAR is no witness for a tunnel or a bridge.** It has the roof, the ground below, or something between. The owner pointed this out, and it changed the rules:

- A stretch in a tunnel, on a ramp or under a deck is solved from its two known ends inwards. Between them the way is taken that the most surveyed edges lie on, and a straight line where there are none.
- LiDAR counts on a mapped bridge only where it climbs unbroken from a known end, so only on the earthen part. Flat ground at the foot of a ramp used to count a little, and held the ramp down for 20 m.
- Known ends still often come from LiDAR, but on open street, where it is good.
- With neither end known, the street is still refused. That no longer happens here.

Other general rules it needed: a surface the survey calls upper, but which open ground lies on, is ground (the hall's roof, embankments); a posted height limit, also one passed on the only way in, is the headroom needed; a street may lean at most 10 %; a column mapped on a lane is left out and listed.

| Check, in the drawn mesh | V2 | Solved, heights only | Solved, walls rebuilt |
| --- | --- | --- | --- |
| Places on 2,121 m of street with a fault | 1,181 | 205 | 194 |
| Places on 2,956 m of footpath with a fault | 3,344 | 2,992 | 3,003 |
| Street drives, both ways | 8 of 12 | 8 of 12 | 11 of 12 |
| Street walks, both ways | 7 of 12 | 7 of 12 | 12 of 12 |
| Decks more than 0.5 m off the photo mesh | 16.2 % | 12.6 % | 12.5 % |
| Open streets more than 0.5 m off | 21.4 % | 13.8 % | 12.1 % |

A place is a square metre, counted once: V2's finer mesh multiplies its hits. The drive that always fails is the lane under the ramps, in reverse. The middle ramp in reverse is unreliable: it arrived in one of the last five runs, so 10 of 12 is the usual result.

#### The walls

With the heights right, the ground between the levels was still broken: wedges at the tunnel mouth and in the court below the ramps, a dark slit along the hall's edge. The cause was the same everywhere. The land was cut where metre squares of LiDAR changed height, and along a wall those hold a mix of both levels. Now:

- The plan is cut along every surveyed line and outline, and joined again wherever the ground goes on over the line ([faces.py](../pipeline/terrain3/faces.py)). What stays cut is a wall, sheer and exactly on the surveyed line. LiDAR only says that there is a step, never where.
- LiDAR within 1 m of a wall is ignored, and so is land with nothing measured on it.
- No wall is made up where LiDAR can't see: under decks and in slots between them.
- A street's height and lean hold for its lanes. Paving further out follows its own ground. A lane ends at a wall and doesn't climb onto the roof over it.
- A kerb in a tunnel says nothing of the land above.
- A deck reaches the edge of other ground at its height, up to 1.5 m away. The hall's roof had a slot of 0.4 m there that stopped cars.
- A path that crosses a low wall gets steps. Where the drop is over 3.5 m it gets them only if stairs are mapped.
- Decks are paved as streets, unless the survey has only a pavement up there.

The light well at the tunnel mouth is now a clean rectangle, the court is level and the slit is gone.

**What blocked the ramps** in both maps was the hall itself: OSM's outline of the station counted as a solid building, on whose roof the ramps end. The survey has no such building and draws streets there. In solved tiles, a building the survey doesn't have no longer blocks ground that is paved. V2's tiles are unchanged and still block.

**What still looks wrong:** the concrete parapets of the photo mesh aren't drawn, only railings. Pale scraps of paving lie on Wilsonova above the tunnel's traffic islands. East of the ramps there are odd steps and a white shard at the edge of the box.

Ramp heights against the photo mesh, before the final fit: medians from −0.01 to −0.73 m over six ramps. The worst is the middle ramp, w27124962. One spot is 5.6 m off, where another structure stands over the ramp.

### Platforms and pedestrian subways

The box is 140 by 140 m (−2140, 2480 to −2000, 2620), over platforms 2 to 7 and two of the subways under them. The rules are in [afoot.py](../pipeline/terrain3/afoot.py):

- A platform follows the solved rail beside it. Its height over the rail is what LiDAR mostly has on the part no roof hides, else 0.55 m. Where a street meets a platform's end, the platform ramps down to it.
- A subway and its stairs are solved as one network, from the platforms and streets they come out on. A flight rises 0.16 m for each step OSM counts, and level floors stay flat. Where counts contradict each other, the odd one is outvoted and listed. If nothing agrees, the subway is refused.
- LiDAR says nothing of a subway's floor, except in an open ramp that leads out of it.
- Openings in platforms get walls and railings, with a gap wherever a path goes through. Stairs are walked as a slope and drawn as steps.

| Check | V2 | Solved |
| --- | --- | --- |
| Checker's faults in the drawn mesh, 191 routes | not measured | 0 |
| Walks path, subway, stairs, platform, both ways | 6 of 6 arrive, but on the surface, 5.5–6.3 m too high | 6 of 6, through the subway, within 0.18 m |
| Lane on the platform, driven in reverse | arrives, 5 bumps | arrives, 4 and 6 bumps in two runs |

In V2 the platforms melt into pits where the stairs should be, and there are no subways. The game also raised solved platforms a second time, by 0.71 m; that is fixed in `tiles.ts`.

The 56 squares again, both solvers judged by the checker as it is now. It is stricter than for the table above (platform edges, stairs, joints), so the two tables can't be compared:

| | Before platforms | With platforms and subways |
| --- | --- | --- |
| Squares refused | 0 | 0 |
| Squares with no fault on streets or tracks | 23 | 28 |
| Squares with no fault at all | 17 | 19 |
| Track faults | 82 | 52 |
| Street faults | 1,548 | 1,539 |
| Footpath faults | 11,821 | 5,993 |
| Platform edge faults | 14,970 | 56 |

One square got clearly worse, (−2050, 3080), where a platform edge stands beside a road's wall.

The other sites, by the same checker: the railway cutting has no faults on 51 routes. The Seifertova bridge has 415 in the walked mesh, mostly on three paths. The Wilsonova box has 3,968 on 210 routes. Most of those are floors two or more storeys down, the metro and the lower halls, which nothing here solves yet.

**The insides of the subways are unverified.** The photo mesh shows only roofs there. It confirms the platforms' outlines and nothing below them.

What the station broke in the solver, each now with a test that fails on the old code:

- A track cut by the window between two surveyed points lost its height.
- A deck drawn only as the street on it wasn't seen as a deck.
- Narrow slots stayed open where a deck's outline doesn't quite meet its approach. The checker's wheels fell in.
- Two carriageways 1.7 m apart in height were averaged into a slope.
- The tops of retaining walls, filed as street edges, lifted Příběnická by 1.5 m.
- Eleven surveyed track heights are wrong by 1.7 to 8.3 m. They are replaced by what at least four neighbouring heights agree on, only where LiDAR sides with them and no tunnel is mapped, and are listed in the result. The checker uses the same rule, so it can't judge that rule independently.
- In the game, nobody could cross the border between two solved tiles. The first site lies in one tile and couldn't show it.

The checker was wrong too, and is now stricter about its own evidence. It took undersides for floors, a lower deck's edges for the bridge beside it, and LiDAR for the floor of a tunnel. In tunnels and on ramps it now allows 1.2 m from the line between the known ends, so **an error under 1.2 m there goes unseen**.

### Streets at the station

Run on Windows from the records alone, on 22 December. The setup matched the notes: 72 tests, none skipped, and the same counts, except 5,994 footpath faults for 5,993. At least twelve footpath faults lie exactly on a limit (−0.60 m against 0.60 m), so one point flipping between Linux and Windows arithmetic is expected. Streets, tracks and platforms matched exactly.

The 1,539 street faults fell into these groups:

| Group | Faults | Routes | Squares |
| --- | --- | --- | --- |
| Off the evidence by under 0.7 m, in the open | 657 | 37 | 20 |
| Something 0.25–0.6 m over the running line: a step or a wall in the way | 375 | 17 | 12 |
| Off by more, or between a hidden street's ends | 310 | 12 | 12 |
| A roof under 4.2 m | 106 | 3 | 2 |
| Other (side room, support, steps, order) | 91 | | |

**The shared cause of the largest group: chords taken for heights.** Many kerbs are surveyed with only a vertex at each end. On Italská one has two vertices 105 m apart, another 61 m, a third 125 m. The solver sampled them every 2 m and took the straight line between the vertices for the kerb's height, at 5 cm uncertainty. Over the crest of Italská that line runs 0.3–0.6 m under the street. LiDAR is level across the carriageway there and agrees with the surveyed vertices themselves. The fit leaned the street 9.6 % across to meet both "kerbs" and put its middle 0.44 m low.

The rule: **a surveyed line tells a height only within 10 m of one of its own vertices.** A 20 m chord sags 0.1 m on a 4 % change of grade. Further from a vertex the line still says where the street's edge is, but not how high. It doesn't make LiDAR count for more. LiDAR only stays where it was, the only witness in the open where nothing was surveyed. Under decks and in tunnels, where LiDAR is left out, a street is still solved between its surveyed vertices and known ends. The checker already used the vertices alone. The test `test_a_kerb_surveyed_only_at_its_ends_does_not_flatten_a_crest` fails on the old code (0.50 m low at the crest).

| 56 station squares, same checker | Before | With the rule |
| --- | --- | --- |
| Squares refused | 0 | 0 |
| Squares with no fault on streets or tracks | 28 | 27 |
| Squares with no fault at all | 19 | 18 |
| Street faults | 1,539 | 1,302 |
| Track faults | 52 | 52 |
| Footpath faults | 5,994 | 5,992 |
| Platform edge faults | 56 | 56 |

The worst square, (−2050, 2240), went from 215 street faults to 25, and (−2050, 2360) from 66 to 29. One square got a fault it didn't have: a 4.5 m driveway off Španělská at (−2160, 2288) now ends in the retaining wall beside the street, inside a lorry's width. The street there is closer to the evidence than before (0.02 m off instead of 0.09 m), and the land beside it moved with it. Two routes are slightly worse, by 3 and 5 points, all within a few centimetres of the 0.35 m limit. A limit of 5 m would give 1,199 street faults and 20 m 1,346. It wasn't chosen by count: a shorter one only leaves more to LiDAR, which the checker also reads.

Applied to the land fit as well, the rule changed no street and added 4 footpath faults, so the land is left as it was.

The four sites, judged in the solved mesh, without and with the rule: the railway cutting and the platforms have no faults either way. The Seifertova bridge is unchanged (3 on streets, 5 on tracks, 389 on footpaths). Wilsonova has 471 → 468 on streets and 3,256 → 3,239 on footpaths. (These are counts in the solved mesh, not the walked one above, so they differ from the earlier numbers.)

In the game, at Italská and Helénská (site `italska`, a new box of 120 m): before, the eastern kerb stood as a dark ledge over a street 0.45 m too low. With the rule, the road meets kerb and grass evenly. The game's heights at three points rose 0.45, 0.48 and 0.03 m, to within 0.1 m of LiDAR and the surveyed vertices. The comparison is with the map built on 2 December from `007be940`, which is older than V2. The V2 map isn't on this machine, so the V2 column couldn't be repeated. The photo mesh isn't there either. Street View shows Italská level across at the place, but it can't measure tenths of a metre, so the height stays unverified against imagery.

**What is left, and why it wasn't touched:**

- **Kerbs above LiDAR.** On Španělská, Italská's north end and a few service roads the surveyed kerb vertices themselves are 0.3–0.4 m over LiDAR's carriageway, and LiDAR reaches that height a metre further out, on the pavement. They look like kerb tops, but a kerb is usually 0.12–0.15 m high. Which one the street is at needs the photo mesh. With Wilsonova's, these are most of the 402 small offsets left.
- **Wilsonova**: 315 of the street faults are in one square, mostly a step where the lane under the ramps meets the court (w1247118073, 139). That box is already known to be hard (see above).
- **A low roof** over the service tunnel w22756845 at (−2170, 2840): 3.9 m of 4.2 m, under land the solver made. Not looked into.

Two things were broken on Windows and are fixed: `scene.mjs --map` never served a map folder's files there, because it listed them with backslashes. And the tile writer crashed on a box with no railway in it.

### What the results disproved in the critique

- "Rail heights are already surveyed" holds, but they need checking against their neighbours.
- "LiDAR above the rail means a roof" is false on its own: wrong track heights look the same. A mapped tunnel is the second witness.
- Trams and railways were the easy part. Streets in tunnels, ramps and footpaths decide whether this can cover the centre.

### Still wrong or missing

- Floors two or more storeys down: the metro and the lower halls.
- Footpaths are still the largest group of faults, 5,993 in the 56 squares. One path, w276923576 in square (−2170, 2600), has 280 of them because the checker trusts a single reading from a roof that the solver outvoted.
- OSM's step counts contradict the heights at w1156900074 (14 steps for 5.7 m) and w458092958. The subway ways w893395135 and w893395130 are refused.
- The floor of the subway under Wilsonova (204.2) doesn't agree with its park side.
- Small white gaps at the top of some stairs. A break of about 1.5 m in the yellow platform line at x −2000, where two tiles meet.
- The pale strip along platform edges isn't drawn in solved tiles, only the yellow line.
- One track along the edge of the Seifertova box is blocked in one direction, just outside the box. In the other direction the walker went along the street 7 m below it.
- Gaps show at the edges of solved boxes: in sleepers and rails, as a pale sliver south of Seifertova, and as white wedges in the track bed at x −2140 between the platforms.
- Low parapets round the cutting and Sokolovská's crash barrier aren't drawn. Trees and street furniture still stand at V2's heights.
- The first site's tile appeared about 2 s later than V2's on a cold start. Only about 0.1 s of that is explained. Frame times were equal, at the display's limit. The station wasn't measured.
- Kerb vertices stand 0.3–0.4 m over LiDAR's carriageway on Španělská and elsewhere ([Streets at the station](#streets-at-the-station)). Which is right is unknown. On Italská most of the difference was the solver's own chords, now gone.
- Clearance limits bind at Wilsonova (the lane under the middle ramp has nothing to spare) but not at the first site. Refusing the impossible is tested only on made-up cases.

### Not verified

- Tracks were walked and swept by geometry. No train was ridden on them.
- Imagery is IPR's 2023 photo mesh. Street View was used only at Italská, and can't measure heights. The insides of the bores and the undersides of decks are dark or missing in it, so those stay unverified.
- At the station only the Seifertova bridge, the Wilsonova box and Italská were compared with imagery or tried in the game. Italská only against the map from before V2, and not against the photo mesh.
- The subways' insides, as said above. In the game only the platforms' box was tried, not the station's other subways.
- Floors inside Wilsonova's tunnels. No source here sees them, so they stay unverified.

## Recommendation

**Go on, one step: more hard sites, no city build yet.** Solving transport first, classifying what carries it, and checking the drawn triangles separately worked at both places. They also found faults nobody had pointed to. Tunnels and ramps no longer stop it, and at Wilsonova the walls between levels are now better than V2's. Platforms and subways followed from the solved tracks by general rules, and halved the footpath faults. But 29 of 56 squares at the station still have a fault on a street or track.

1. Clear the streets: 1,302 faults left (from 1,539). Next, find out from the photo mesh whether kerb vertices over LiDAR are kerb tops, and look at the low roof over w22756845.
2. Make the solved mesh meet V2 at the edges, draw parapets, and seat trees and furniture on it.
3. Solve Výstavní.
4. Decide on a wider rollout when the station area is clean, or faulty only for reasons the owner accepts.

## Reproducing

From `pipeline/`. The survey files must be in `.cache`; each site's manifest lists them with their hashes, projection and coverage.

    .venv/bin/python -m terrain3.sources --site prague      # or station; raw records and the manifest
    .venv/bin/python -m terrain3.build --map ../public/data/praha_now --data .cache/terrain3/map
    .venv/bin/python -m terrain3.verify --report .cache/terrain3/report.json
    .venv/bin/python test_terrain3_oracle.py; .venv/bin/python test_terrain3_fit.py; .venv/bin/python test_terrain3_build.py
    .venv/bin/python -m terrain3_compare.area --site station  # the 56 squares

For the station's bridge add `--site station` and use `--data .cache/terrain3/station`; for Wilsonova `--site wilsonova` and `--data .cache/terrain3/wilsonova`, and for the platforms `--site platforms` and `--data .cache/terrain3/platforms` (both use the station's records). In the game, from the repository root, with the dev server running:

    node scripts/scene.mjs eval --map "$PWD/pipeline/.cache/terrain3/map" --stdin < script.js

`terrain3_compare/traverse.py` writes the walking and driving scripts, `dump.js` with `drawn.py` checks what the game draws, and `photo.py` compares with the photo mesh. A scene server keeps the map it started with, so stop it before changing `--map`.
