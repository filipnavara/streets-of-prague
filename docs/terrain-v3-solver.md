# Terrain V3 solver proposal

**Status** · Design for independent review. No solver implementation or migration is approved by this document.

**Review and MVP results** · [terrain-v3-review.md](terrain-v3-review.md)

**Decision to review** · Make a connected 3D model of transport surfaces and the space needed to use them the authority for geometry. Resolve which routes join, which pass above others, where the roof starts and where traffic needs open space. Then attach the surrounding terrain. Reject a component that cannot satisfy its constraints and report the conflict.

A useful falsification test is to remove the finished V2 heights and meshes. The new builder must still reconstruct the crossing from source observations. A second test is to perturb a nearby hillside. With transport evidence held fixed, the change must stop at the solved retaining edge.

## Why this is a different project

[V2 already fits a road network](terrain-v2.md#what-the-generator-decides). It shares junction heights, fits crossfall, separates levels and constructs ribbons before clipping. It also has [rail alignment](../pipeline/rail_alignment.py), [rail grades](../pipeline/rail_grade.py), [rail tunnels](../pipeline/rail_tunnels.py), [road portals](terrain-v2.md#deck-landings-and-road-portals) and [tram beds](../pipeline/tram_beds.py). Keep the observations, candidate generators and useful mathematics. Change who owns the final positions and who can modify them. Today a feature solved in one pass can conflict with geometry from another.

The experiment labelled V3 in the [30-site comparison](../screenshots/v3-30/index.html) is a control for this proposal. Its [ground fit](../experiments/terrain-v3/build.py) starts from final V2 samples, accepts nearby survey values within 38 cm, limits corrections to 35 mm and protects discontinuities. Its [wall builder](../experiments/terrain-v3/walls.py) excludes ground routes but skips tunnel and bridge ways when making that exclusion. [Seating](../experiments/terrain-v3/seat.py) checks adjacent heights. None of these operations decides where a railway, portal and upper track belong relative to each other. Keep this experiment frozen. Call it **V2 plus corrections** in comparisons.

The proposed solver has one authoritative output per connected component. Road, tram, rail, walk, stair, wall, deck and tunnel geometry must all reference that output. V2 is a comparison and optional whole-component fallback. An invisible dependency on its final heights would invalidate the experiment.

## Evidence and requirements

These links point to local worktree evidence. The screenshots are intentionally outside Git. The [site ledger](../screenshots/v3-30/classification.json) includes coordinates through the [route manifest](../screenshots/v3-30/routes.json), measurements and verification limits. Observations below justify requirements. Numerical methods and thresholds proposed later are design choices to test.

| Observation | Consequence for the design |
| --- | --- |
| At 50.105183, 14.480077, [V2 facing south](../screenshots/v3-30/south/final/B-upper-raised.jpg) shows a cutting, a portal and upper tracks. The user identified a possible intrusion farther along the rails. [IPR overhead](../screenshots/v3-30/south/B-ipr-top.jpg) supports the open cutting. The roof extent and actual intersection remain unverified. [Both V2 levels](../screenshots/v3-30/south/index.html) are outside the 30-site sample. | Use the whole rail approach as the first test. Measure the 3D intersections before claiming a collision or choosing a repair. Model the lower train space and the formation supporting each upper track together. |
| At 50.104429, 14.481640 the [upper roadway](../screenshots/v3-30/south/final/A-upper-south.jpg) and [lower tram corridor](../screenshots/v3-30/south/final/A-lower-south.jpg) share XY. [IPR](../screenshots/v3-30/south/A-ipr-side.jpg) confirms the order. | Represent multiple surfaces per XY. Tie embedded rails to the street they run in. Keep an independent slab above. |
| At Výstavní [the V2 entrance](../screenshots/v3-30/foot-through-5760/opening.jpg) becomes [a wall in the experiment](../screenshots/v3-30/foot-through-5761/opening.jpg). [V2](../screenshots/v3-30/foot-through-5760/opening.json) and [experimental traces](../screenshots/v3-30/foot-through-5761/opening.json) both traverse the 14 m route in both directions, changing between levels 0 and −1. | Reserve openings as 3D volumes before building walls. Check final render triangles against those volumes independently of collision and route arrival. |
| [Ratibořská](../screenshots/v3-30/car-baseline/X02.jpg) has only [2.07–2.09 m between sampled surfaces](../screenshots/v3-30/car-baseline/X02.json) before slab thickness. [IPR](../screenshots/v3-30/X02-car-side.jpg) suggests a higher connection. Similar concerns at [T04](../screenshots/v3-30/index.html#T04) and [X04](../screenshots/v3-30/index.html#X04). All three sedan rides pass. | Test clearance to the underside throughout the footprint using the intended vehicle classes. A centreline height difference and a successful sedan run are insufficient. |
| [Zlochova](../screenshots/v3-30/index.html#W06) has a 2.56 m step where a path crosses two breaks. [Poděbradská](../screenshots/v3-30/index.html#T10) loses 1.63 m on the metre approaching otherwise even steps. [Z16](terrain-audit.md#stair-direction-checkpoint-after-z16) shows how the steepest direction can select the wrong stair axis. | Use connected approaches and landings to determine stair direction and elevation. A path crossing a break requires a connection, a separated passage or an explicit unresolved conflict. |
| [Paired scores](../screenshots/v3-30/scores.json) show 30/30 rides, 55/60 walk arrivals, eight abrupt arrivals and 23/30 full strips in each build. Five [strip extrema cross asphalt boundaries](../screenshots/v3-30/edge.json). Two sample below a deck. Removing parked vehicles restored four stalled walks per build at [W02](../screenshots/v3-30/foot-parked-5761/W02.json) and [X02](../screenshots/v3-30/foot-parked-5761/X02.json). | Preserve raw results. Classify the travelled level, road interior, boundary, obstacles and path validity separately. Include routes through every generated opening. |
| [Ground parity](../screenshots/v3-30/parity.json) passed, yet [the fitter](../experiments/terrain-v3/constraints.py) read 12 plain level-zero segments and missed 1,593 packed runs. The [runtime decoder](../src/map/terrainPacking.ts) recovered 23,577 level-zero segments. [Rechecking the unchanged fit](../screenshots/v3-30/grade-audit.json) found 139 of 35,838 road triangles outside the intended correction bounds, and 9,963 of 48,611 including margins. | Decode and validate once at import. Compare canonical primitives, active constraints, gradients, levels and final geometry. A matching height sample proves only that both consumers reproduce the same value. |

## Build contract

1. **Inputs.** Start from mapped network edges and route connectivity, survey contours, kerbs, rail observations, bare-earth and classified LiDAR, bridge and tunnel outlines, stair footprints and IPR photo geometry. Preserve source, date, uncertainty, vertical datum and units. Use [survey readers](../pipeline/terrain_survey.py) and [existing graph discovery](../pipeline/terrain_v2.py) where they expose source evidence. Record any derived hints separately. No final V2 lattice, stair fit, packed street grade, runtime callback or hand-labelled test coordinate may anchor the solve.
2. **Canonical records.** Give each observation a stable ID. A corridor has a mode, direction, stations in metres, a reference axis, left and right extents, candidate connections and source IDs. A surface has a stable ID, boundary loops, a vertical profile and its incident corridors. A relation connects two station intervals with a type, confidence and witnesses. A solid owns its top, underside, sides, openings and allowed contacts. A protected volume names its route, station interval, cross-section and required clearance. Save all records in a common metric coordinate system. Decode optional packed inputs at the boundary and round-trip them against the game decoder. Reject unknown formats and unexpected empty classes.
3. **Outputs.** Emit a surface graph, triangulated surfaces and solids with stable parent IDs, permitted transitions, lane and rail paths, material coordinates, collision geometry, bounds and a per-component report. The report lists accepted and rejected observations, chosen relations, competing interpretations, binding constraints, minimum clearances with witness coordinates, residuals, unknowns and any fallback. Every triangle can be traced to its owner. No renderer or physics pass can silently re-fit a profile.

## Solve a connected neighbourhood

### 1. Recover horizontal paths and boundaries

Build continuous chains across tile boundaries. Split at real junctions, switches, changes of support, portal candidates, stair ends, abutments and the ends of overlap intervals. Keep separate carriageways and parallel tracks. Match survey observations to chains in sequence so a nearby parallel track cannot steal the fit. Use [existing rail matching](../pipeline/rail_alignment.py) as a candidate generator. Constrain shared turnout points, ordering, gauge, spacing and curvature. Fit kerbs independently on each side and infer missing widths with lower confidence. Carry position uncertainty into overlap tests.

Generate possible interactions using buffered footprints and spatial indexing. Include parallel walls and paths, skew crossings and side-by-side rail formations. A centreline intersection alone misses a slab corner cutting into a neighbouring track. Grow the window along each affected corridor until bracketing reliable observations or a stable junction can anchor each free end. Log insufficient support.

### 2. Decide topology before committing heights

For each interaction enumerate plausible relations. Examples include a shared junction, embedded tramway, at-grade rail crossing, independent parallel beds, a deck over a route, an open cut, a roofed interval and a connecting ramp or stair. Use routing nodes, mapped levels, bridge and tunnel spans, paired survey edges, returns on exposed approaches and continuity along the same route. A mapped layer is local ordering evidence. It is neither an absolute elevation nor proof that two ways connect.

Distinguish physical support from navigable connection. An embedded tram can share asphalt without allowing a car to follow the tram graph. A ground road can become a bridge on the same continuous profile. A lower track can run through open cut, covered tunnel and open cut without changing track identity. Only the support and roof intervals change. Store the mouth station as an uncertain variable with a bounded search range.

Fix reliable relations. For ambiguous clusters, enumerate a bounded set of consistent alternatives, solve each continuous problem, and compare survey residuals and evidence penalties. Reject impossible local ordering cycles at the same overlap and disconnected required routes. A pair of routes may exchange order at different stations. If several solutions fit within measurement uncertainty, emit the alternatives and mark the component unresolved. Record search limits and truncation. Never choose by site ID.

### 3. Fit coupled profiles and clearances

Use shared station variables for centre height, gradient, crossfall, width and any permitted lateral adjustment. Use a smooth longitudinal interpolant with a shared derivative at ordinary continuations. A road cross-section can use height plus lateral offset times crossfall plus a crown term. Junctions share a patch boundary and compatible slopes. Rails use a paired running surface with gauge and cant. Embedded tram rail heads agree with the host paving at the rail contacts. Separate tram beds retain their own profile.

For fixed topology and horizontal assignment, start with a sparse constrained least-squares problem. Use robust reweighting for noisy measurements. The proposed objective is

```text
sum robust((prediction − observation) / uncertainty)
+ weighted changes in gradient, crossfall, curvature and width
+ penalties for moving uncertain boundaries and unsupported structures
```

Hard constraints enforce connection positions, rail continuity, admissible grades and curvature for the mode, positive slab thickness and required free space. Distinguish physical limits from preferences about smoothness. Derive initial envelopes from the game's actual permitted vehicles, walkers and train dimensions, with documented margins and separate provisions for overhead equipment. Verify against survey examples. Do not silently adopt a universal clearance or reuse the prototype's correction limits as absolute grades.

At every relevant point of a crossing, require the upper solid's underside to clear the lower swept volume. Include the horizontal extent of vehicles through curves, transverse slopes, supports, parapets, sleepers and slab depth. Independently keep every upper track's swept space clear of the lower tunnel shell, portal crown, bridge returns and terrain. Allow intentional contacts only on named interfaces such as wheel and rail or ballast and formation.

Alternate between small, bounded horizontal refinements and the constrained height solve where a changed width or lateral position alters an overlap. Recompute the actual 3D intersections after each iteration. Insert constraints at the worst missed positions, including between stations, and re-solve. Check the final tessellated geometry independently. If infeasible, identify the contradictory witnesses, retry a different supported topology and report any remaining failure. Do not shave the slab, move a fixed track or bury the opening to make a residual disappear.

### 4. Generate the structures and fill the remaining ground

Build pavements, banks, walls and approaches from solved boundary curves. Assign each boundary one owner and reuse its vertices on both incident pieces. High and low sides may share XY with different heights. For a retaining face, use the actual upper rim and lower toe and end it at returns or openings. An inclined bank is possible only where its footprint clears the reserved routes. Keep a quay wall separate from water and lower pavement. A dry survey drop alone does not establish wall material or continuity.

Create tunnel lining and deck solids from the solved intervals. Split or clip intersecting walls and supports around the complete portal volume, including oblique approaches. A roof carrying an upper track must meet its formation at the designated interface. If the upper and lower envelopes leave no room for the structure, return the problem to the solver. Never stretch a tunnel cap through a track to close a mesh.

Fit stairs between actual landing boundaries. Test both directions and competing footprint axes against connected paths and survey returns. Solve integer tread count, rise, run, landing depth and side returns together. Share the end heights with the approaches. Preserve genuine steps while checking the level difference immediately before and after the flight.

Triangulate the unclaimed land separately on each exposed side using fixed boundaries and robust ground samples. Forbid triangles across voids, walls and platform edges. Check for holes, inverted faces, unintended overlaps and unusable slivers. Generate lane paint and rail furniture from corridor station coordinates so phase and tangent survive deck and tile changes.

### 5. Compile and query one result

Solve before tile clipping. Use stable world-space seam vertices and consistent quantisation. Cache component solutions by inputs and configuration, invalidate neighbours when a shared boundary changes, and compare a small window against an enlarged version on the common interior. A component that cannot be anchored locally must expand or fail explicitly.

Use the same compiled geometry for the runtime spatial index, collision and rendering. Simplification requires a conservative clearance test. A floor query returns candidate surface IDs, heights and normals. A moving actor follows its current surface and allowed neighbours, using prior position and direction. An ambiguous spawn returns the alternatives. Picking the highest, lowest or nearest global level cannot reliably handle a crossing. Check the actual drawn mesh after clipping and level-of-detail changes, including with cutaways off.

## Implementation and review gates

| Phase | Deliverable and stop condition |
| --- | --- |
| 0 · Independent oracle | Snapshot inputs and existing outputs. Build synthetic cases for a skew bridge, embedded tram, switch beside a portal, stair landing, quay and underpass. Inject a face across an opening, an intrusion between stations, a swapped level and a dropped packed run. Each must fail the intended check. Normal supporting contacts must pass. |
| 1 · Rail and road proof | Reconstruct the two south-facing windows from raw evidence in a separate map. First trace every upper and lower track, map the user's suspected intrusion to triangle IDs and distance along the track, and locate the roof transition. Show longitudinal and transverse sections, clearance witnesses and paired overhead, eye and track-height views in both directions. Require zero unexplained intrusions, correct connections and no dependency on V2 heights. If the suspected intrusion is a camera or rendering issue, report that distinction. |
| 2 · Coupled structures | Add W01, X02, T04, X04 and X10. Require clear openings in the rendered mesh and collision, correct road and tram ownership, valid lower and upper route sweeps and no extra crossing transitions. Replay both directions at every portal. Keep original tests unchanged and add targeted probes separately. |
| 3 · Boundaries and access | Exercise W06, T10, Z16 and the Smíchov quay. Check approach continuity, stairs across and along the flight, wall toe and rim, and every adjacent walk. Compare with [IPR and prior stair evidence](terrain-audit.md#z16-orientation-review) and [quay evidence](terrain-audit.md#prague-and-the-smíchov-waterfront-19-december-2026). Mark obscured facts unverified. |
| 4 · Generalisation | Replay the frozen 30 as regressions. They are now development evidence. Freeze a new disjoint sample before tuning, stratified by crossing, rail, tram, stairs and retaining structures. Publish coverage, abstentions, fallback, newly failed and newly fixed cases separately. Include automatically generated probes on all levels and opening centre and edges. Keep parked-vehicle controls separate. |
| 5 · Integration decision | Compare window and wider-area seams, packed and unpacked records, offline and live surface IDs, normals, gradients and heights. Measure build time, memory, tile size, load time and frame times on the same machine and cameras against V2. Agree acceptable costs before a city build. Keep production unchanged until review. |

**Release blockers for the pilot** include any penetration of required free space beyond documented numerical tolerance, a missing or invented connection, a wall visible across a usable opening, a level switch without a connection, an unexplained seam or a silent fallback. Preserve [existing ride checks](../scenarios/terrain-v2.ts) and [strip measurements](../scenarios/terrain-v2-crossings.ts). Also check complete wheel paths on the correct surfaces, including where the original driver starts late or ends early. Report maximum steps both on landings and between treads. A 25 cm change per 100 ms is a review flag from this experiment, not a physical limit.

**Parallel work once approved.** One person can build the source adapter and interaction graph, another the independent collision and rendering oracle, and another the sparse profile solve on synthetic inputs. Agree on IDs, units, interval conventions, tolerances and negative test cases first. Integrate the rail example before growing the scope.

**Questions for independent review**

- Which data can distinguish an open cutting from a covered segment beneath an adjacent track? What observation would disprove each proposed roof interval?
- Which vehicle classes actually need passage at each crossing? Where should clearance remain unknown rather than inventing a dimension?
- Can the horizontal assignment be frozen for most components? Which switches or skewed crossings require joint refinement, and how should uncertainty be reported?
- Can the independent oracle detect a portal sealed only by the renderer? Can a solver pass by dropping a difficult route, changing its level or falling back to V2?
- Which V2 input readers already embed inferred heights or location repairs? Can each be replaced by source observations or clearly marked hypotheses before the independence test?
