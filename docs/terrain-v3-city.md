# Terrain V3 for the whole map

**State on 29 December 2026:** the bar is not met. On the 161 tuning tiles there are 93 fault clusters on tracks, 246 on streets and 855 on footpaths (3.43 per km), and 36 tiles have none (dab490ef6). The work is wrapped up at a clean point. What is unfinished, what waits for the owner and how to go on: [handoff notes](terrain-v3-handoff/HANDOFF.md).

This is how the Terrain V3 solver (`pipeline/terrain3`) goes from four solved sites to the Prague map, and how it is tested on the way. **In short:** the spikes on today's code (Phase S, 22 December) kept the design and changed its numbers: decisions settle no sooner than 450 m (a measured lower bound), not 300 m, and only with a global station grid and atlas-owned chains; pinned transport stays feasible, but the robust fit must converge and its shared rows must not depend on the window; 15.7 % of tiles crash or refuse, in about 13 classes. The quality bar, not seams, is the long pole. So the bar work comes first: input hygiene, semantics fixes, a per-line survey verdict (the survey wins on open, steady, level-0 ground) and footpaths, gated at an owner checkpoint (G3), before the atlas interface is frozen. Then make every decision that depends on a whole feature once, in an atlas; give every height on a tile edge one owner, and make the later tile take it exactly; never read LiDAR for a floor under a deck, roof or cover. Prove it on the 64 tiles round the main station (R1), then run the hard regions with the photo mesh as a numeric judge and contact sheets at each checkpoint. A region passes only on an absolute bar: no unexplained track or street faults, footpaths under a set density, decks within 0.5 m of the photo mesh, and every fault fixed or explained. It then goes into the game whole, over V1, bounded by the river, parks, cuttings or open ground; the old map never bends to meet it. No calendar is given until G3 shows whether the bar is reachable.

What the solver is and why it exists is in [the solver plan](terrain-v3-solver.md). What it got right and wrong at the four sites is in [the review](terrain-v3-review.md), and how to set it up is in [the continuation notes](terrain-v3-continue.md). Fable's review of the previous version of this plan is in `docs/evidence/terrain-v3/city-plan-fable-review.md`; the spike results are in `docs/evidence/terrain-v3/spikes-cps.md` and Fable's review of them in `spikes-cps-fable-review.md` beside it (all local).

Paths are relative to `pipeline/` unless they start with `src/`, `scripts/` or `docs/`. Figures marked *measured* were taken on this machine on 22 December 2026. Figures marked *est.* are estimates, and each has a measurement under [Unknowns](#unknowns-and-the-measurement-that-settles-each); *proposed* marks a number the owner has still to confirm. Two numberings are used: **build stages S0-S6** are the steps of one build; **phases S and 0-7**, each ending at a checkpoint (CPS, CP0-CP7), are the order of work.

## Decisions

The owner decided these on 22 December 2026, and those under "Later decisions" since. They bind the rest of the plan.

| Topic | Decision | Where it acts |
| --- | --- | --- |
| Quality bar | Absolute, not "no worse than today". 0 track faults and 0 street faults; footpath faults under a set density (below); decks within 0.5 m of the photo mesh on 95 % of their length; every fault fixed or explained before a region passes. The baselines B0, B1 and B1′ stay as measurements, never as pass bars. | [The bar](#the-bar-a-region-passes-when) |
| Photo mesh | Fetched from IPR's public server only for the nodes over the test regions, cached in the main checkout. The numeric comparison is a pass criterion per region and blocks Phase 4. | [Photo mesh](#the-photo-mesh-as-judge) |
| Edges against old ground | Whole regions only, bounded by natural edges (river, parks, railway cuttings, large open areas), so edges against the old map are rare. The old map does not bend at runtime. Refusals are per route where possible, with a fallback that never passes as clean. | [Regions and their edges](#regions-and-their-edges), [Refusals](#refusals-per-route) |
| Water | V3 owns banks, quays, walls and weir crests. The game's water plane stays for the first rollout. Pool levels and streams are a later step. | [Water](#water-banks-only) |
| Payload | Shrink first (error-bounded decimation that keeps the recorded edge vertices; solved tiles stop loading the old tin and height files), measure on the first region, then the owner sets the budget. Measured in the spikes and Phase 2, not at the end. | [Payload](#payload) |
| First step | Fable's spikes on today's code, before splitting `build.py` or building the atlas. Run on 22 December. | [Phase S](#phase-s-spikes-on-todays-code-cps) |
| Base map | V1 (`main`). V2 stays an abandoned branch. | everywhere |
| Review | Before each large implementation decision, at every phase gate, a Fable model reviews the plan and the checkpoint results. Its findings and the replies are kept in `docs/evidence/terrain-v3/` (local). | every phase |
| Zero faults | "0 street and track faults" means 0 unexplained. A fault is fixed or falls in a listed class the owner has accepted (e.g. *survey line set aside*); each class is checked on a seeded imagery sample, not witness by witness. (After the spikes.) | [The bar](#the-bar-a-region-passes-when) |
| Survey against LiDAR | On open, steady, level-0 ground a survey line wins over LiDAR (2023) whatever the offset. (November 2026 is only the date the survey was issued: most of the disputed records are older, many from before 2023. Whether those should still win is an open question for the owner.) A line is set aside only for reasons that have nothing to do with LiDAR: a point of it lies on a bridge, roof or other level, or it contradicts neighbouring survey lines. Every set-aside line is listed. Never applies under a deck, roof or cover: there LiDAR is never read. (Owner, 22 December, confirmed on the Italská case below.) | [LiDAR is never trusted…](#lidar-is-never-trusted-under-decks-roofs-or-in-tunnels), [The checker](#the-checker) |
| Robust verdict before the fit | Implements "survey wins": each survey line or stretch is judged once, as an input product: *in scope* (open, steady, level-0) or *set aside* (a vertex on another level or structure, or a contradiction with neighbouring survey lines), never by its offset from LiDAR. In-scope survey rows win in the fit, and the global fit is then plain weighted least squares. Meanwhile the robust reweighting runs to convergence or the build stops. (Plan, after the spikes; follows from the owner's rows.) | [Frozen values](#the-seam-rule), [The checker](#the-checker) |
| Unsurveyed service track | Spurs, yards and sidings with no surveyed axis are drawn from open-ground LiDAR with rail grade limits, ends pinned to the surveyed lines they leave; status `unsurveyed`, not a fault. Depot halls and covered yards are not drawn. | [Refusals](#refusals-per-route) |
| Tunnels and garages | Road tunnels with no heights and multi-storey garages are solved portal to portal in the first rollout. | [LiDAR is never trusted…](#lidar-is-never-trusted-under-decks-roofs-or-in-tunnels) |
| Offset running track | Running track 5–11 m off its surveyed axis is a per-route fallback that counts as a fault: its region can't pass until imagery decides. | [Refusals](#refusals-per-route) |
| Footpaths on a step | A footpath within about 1 m of a surveyed step may be moved off the step, as a general input rule. | [The atlas](#the-atlas-decisions-made-once-from-whole-features) |
| Order after the spikes | Quality-bar work first (input hygiene, semantics fixes, the survey verdict, footpaths), gated at owner checkpoint G3, before the atlas interface is frozen. The first region comes later than first estimated. | [The order of work](#the-order-of-work) |

**Later decisions** (owner, 27 to 30 December):

| Topic | Decision |
| --- | --- |
| Judging a change | Two parts. Streets and tracks: every new or grown fault over 0.5 m is fixed or named. Footpaths and land: nearer the photo mesh over more area than further, and no more area over 1 m off, with growth under 4 m² told but not failed. |
| Survey against LiDAR in the checker | On open streets either source passes, and the disputed metres are listed ([below](#where-the-survey-and-lidar-disagree-on-an-open-street)). The photo mesh stays an option, after specific spots have been judged. In the solver the survey still wins. |
| Jiráskův most | Stays on the survey. |
| A mapped way below the ground | Opens the space under a deck (rule E1), and isn't narrowed. |
| Deep walks and the metro | Walks two storeys down or more and the metro stay undrawn, listed with their metres, and aren't faults. |
| The weld | On by default. Accepted by name: street w537653024 (68_76) and footpath w851815920 (62_65). |
| Tiles the photo mesh can't judge | Accepted for the changes of 28 December: 60_73, 62_91, 63_75, 64_80, 69_78, 74_71, 83_63, 99_61. |
| Small losses accepted | A strip of 0.4 m² in 64_65, with the fix for islands. With the Wilsonova fix: footpaths 1 m² nearer and 2 m² further from the photo mesh, and 0.1 m² more land over 1 m off. |
| The four patches of 29 December | Station pit and passage, LiDAR under covers, street bending (alone, without the two-stage judging) and the car park are in, with their faults accepted by name: the lists are in the [heights](terrain-v3-handoff/2026-12-28/reports/heights-check.md) and [car park](terrain-v3-handoff/2026-12-28/reports/car-park-check.md) checks, and footpath w1335929231 (60_62). |
| Survey or LiDAR in the solver | The survey stays first, whatever the date of the line. Half weight for lines of before 2023, or for all, was tried and dropped on 29 December. Krásova (63_63), Řehořova (62_64) and a service road in 58_60 stay as known street faults. |
| Negrelli viaduct | Rebuilt from 2017 to 2020: nothing from before 2020 counts as evidence there. The arches at 50.090937, 14.442333 (62_66) are open, with parking. |
| Round 10 | To be committed if it improves. It went in with the faults named in [its notes](terrain-v3-handoff/2026-12-30/round-10.md), five short walking links newly cut among them. |

**The Italská case** (close-out critic, unverified on imagery). At Italská/Kunětická the east edge ZPS/100021868564 is +0.18 to +0.49 m above LiDAR at six of its own vertices (the census median per-line offset is 0.41 m). It lies on open, steady, level-0 ground, so it wins. ZPS/100021868579 seemed to have a vertex +5.23 m above LiDAR, but against the photo mesh (Phase 0 step 2) that vertex is +0.15 to +0.46 m above LiDAR in both issues, on open level-0 ground (a green area beside the road, nothing over it): it wins too. The 5.23 m was most likely the spike's LiDAR read clamped at its window's edge (the vertex is in 61_61), not verified. Today's converged robust fit rejects both lines, so LiDAR wins there until Phase 0 step 5: a known break of the owner's rule, listed, not a result.

Accepted on 22 December: the footpath bar, the photo-mesh thresholds for open floors, the region-edge step limits, the 0.02 m decimation bound and the building-base rule, as written below. Still open: DMR 5G outside the survey (U14). Answered on 27 December: metro and deep walks (U15).

## Why

### What V1 and V2 taught

- **LiDAR was trusted where it can't see.** Under decks it returns the deck, the ground or something in between. In tunnels and subways it returns the street above. V2 "arrived" on every subway walk while 5.5-6.3 m above the subway.
- **Many owners for one height.** V2's `groundAt()` chains about ten height adjustments. At the railway cutting, one wrong roof interval became a terrace, a wall and a parapet in three other modules.
- **Local fixes moved faults around.** Most audit entries read "fix X, Y got worse". The ten centre places used for development hid citywide TIN regressions (leaning streets 1,956 → 3,398).
- **Tile and box edges were a fault class of their own:**
  - 20.86 cm at the four-tile kerb corner on Na Slatinách;
  - tile-local level numbering of 9.5 m at Malešice;
  - 0.27 m render cracks from differently refined shared edges;
  - a 1.29 m rim step at Na Výtoni;
  - in V3, white wedges, cut rails and a 1.5 m yellow-line break at x = −2000 in the owner's platforms picture. That is the edge of the platforms output box against V2, not a tile edge: with this map's origin, tile edges are at x = −2063.84 and −1813.84. In the game a solved tile's `rects` switch hard from the solved floor to the base map (`src/solvedTerrain.ts`, `covers()` is a rectangle test), so any height difference is a visible step in bed, rails, platform edge and paint. With the old map not bending, every edge against it can show such a step: hence whole regions with natural edges.
- **Audits measured arrival, not surfaces.** Look at `offHeight`, the level sequence, the peak step and the drawn triangles.

### The seam finding

We solved one box as two windows, each with its own 100 m margin, and compared them along the shared edge (`seamcut.py`, measured):

| Cut | Routes crossing / differing | Floor points over 1 / 5 / 20 cm, max |
| --- | --- | --- |
| platforms, x = −2070 | 11 / 0 | 21 / 0 / 0 of 280, 0.031 m |
| Seifertova, x = −1880 | 7 / 0 (≤ 1 mm) | 40 / 7 / 0 of 240, 0.129 m |
| Wilsonova, x = −2230 | 18 / 3 over 1 cm | 198 / 73 / 26 of 720, **2.54 m** |
| 120 m squares, x = −1810 | – | 48 of 240 over 2 cm, **10.04 m**; floor counts differ |

- **Rail profiles agree** to 0.0005 m, and roads to 2.5-8 cm.
- **These differ by window:** route chaining and identity (the "A+B+C" ids); support class and deck extent (one side had a rail deck, the other didn't); who owns a cell (track bed against land: 0.68 m); land region fits (up to 4.5 m); afoot floors (subway 0.76 m); Faces patches and walls.
- **Nothing closes the gap.** `compile_` skips any edge with only one side (`solid.py:194`), so every disagreement is an open slit.

So tolerances and margins can't fix seams. Every decision that differs by window has to be made once, and every height on a tile edge has to come from one owner. The Dutch national 3D model found the same at 30,000 tiles ([P1](#prior-art-outside-the-project)).

## Prior art outside the project

Five web research passes read primary sources on 22 December 2026; a critic opened 17 of their claims at the source. Only what changes this plan is listed. "Unverified" means the critic did not open it.

| # | Source | What it shows | Where it changes the plan |
| --- | --- | --- | --- |
| P1 | 3D TOP10NL: [Vosselman et al. 2015](https://ifpwww.ifp.uni-stuttgart.de/publications/phowo15/250Vosselman.pdf), [Oude Elberink et al. 2013](https://repository.tudelft.nl/file/File_8b2e5923-5f79-426c-96ff-f6ecb86a43f8) | 30,000 tiles of 1 km², each rebuilt with a halo into its neighbours. Locally fitted surfaces came out seamless; water, one plane per whole object, got different heights per tile and gaps. Walls above a 20 cm jump. 90 % of tiles succeeded on the first run, 97 % after a rerun (confirmed) | Atlas (whole-feature decisions once, halo only for local fits); class priority; rerun budget in [Using the machine](#using-the-machine) |
| P2 | 3dfier: [config README](https://raw.githubusercontent.com/tudelft3d/3dfier/master/resources/config_files/myconfig_README.yml), [lifting options](http://tudelft3d.github.io/3dfier/lifting_options.html) (GPL-3.0: ideas only) | At each shared vertex, soft classes move to hard ones within a threshold (0.5 m, confirmed); above it, a wall | [Class priority](#class-priority-at-shared-edges) |
| P3 | [Goebbels 2021](https://doi.org/10.1007/s41651-021-00076-9) ([preprint](https://www.hs-niederrhein.de/fileadmin/dateien/FB03/Personen/goebbels/Publikationen/bridge_preprint.pdf)) | Deck profiles pinned exactly at both abutments; an abutment is an outline edge with no height difference along it (confirmed) | [Deck ends](#how-deck-ends-stay-continuous): independent check on support changes |
| P4 | [Oude Elberink and Vosselman 2007](https://www.isprs.org/proceedings/XXXVI/3-W52/final_papers/Oude-Elberink_2007.pdf) | Predicted σ per road point by error propagation, tested against 10,922 surveyed paint strips: mean +0.5 cm, sd 15.4 cm | [w-tests](#per-class-criteria) against held-out survey vertices |
| P5 | Kenesei 2021, [slides](https://repository.tudelft.nl/file/File_2827d4a9-d8d5-4434-bcd8-26d047d1a4a6) | A tool interpolating in infilled DTM gaps "jumped to the elevation of the bridge"; surveyed motorway lines were 0.1-1 m out of date (confirmed) | [LiDAR](#lidar-is-never-trusted-under-decks-roofs-or-in-tunnels); the per-line survey verdict |
| P6 | [USGS Lidar Base Specification, DEM surfaces](https://www.usgs.gov/ngp-standards-and-specifications/lidar-base-specification-digital-elevation-model-surface) | Ground under a removed deck is interpolated from the terrain beside it, starting where deck meets approach; hydro-flattening rules for rivers (confirmed) | Ground under decks now; water rules [later](#later-pools-and-streams) |
| P7 | ČÚZK [DMR 5G report](https://geoportal.cuzk.cz/Dokumenty/TECHNICKA_ZPRAVA_DMR_5G.pdf) | Mean height error 0.18 m in open terrain, 0.30 m in forest | Open-land criteria: bias and spread reported apart |
| P8 | [val3dity](https://github.com/tudelft3d/val3dity) (GPL, separate tool only), [trimesh](https://trimesh.org/trimesh.base.html) (MIT) | Coded validity errors with locators; boundary edges, components, degenerate faces | [Seam checks](#seam-and-locality-checks) (c); checker report |
| P9 | [CloudCompare C2M](https://www.cloudcompare.org/doc/wiki/index.php/Cloud-to-Mesh_Distance), M3C2 in [py4dgeo](https://github.com/3dgeo-heidelberg/py4dgeo) (MIT) | Signed distance to a reference mesh; a level of detection that separates error from noise | [Photo mesh](#the-photo-mesh-as-judge) |
| P10 | [quantized-mesh](https://github.com/CesiumGS/quantized-mesh); EMODnet [generator report](https://emodnet.ec.europa.eu/sites/emodnet.ec.europa.eu/files/public/20181212_EMODnetBathy_HRSM_QuantizedMeshGeneratorCesium3DViewing.pdf) | Explicit edge vertex lists per tile; later tiles inherit borders; decimation that gives constrained border edges infinite cost; start a tile once its inherited borders exist (confirmed) | Edge records; [payload](#payload) decimation; scheduler |
| P11 | Edges first: [Linardakis and Chrisochoides](https://crtc.cs.odu.edu/pub/papers/journal_37.pdf) (abstract only), [Kazhdan and Hoppe 2023](https://www.cs.jhu.edu/~misha/MyPapers/CGF23.pdf) (figure unverified) | Solve the separator first, then every part in parallel | Measured choice at CP3 (U18) |
| P12 | Helmert blocking, [Del Rio and Oliveira 2015](https://pmc.ncbi.nlm.nih.gov/articles/PMC4448856) | Exact block least squares on shared unknowns. Its identity with the monolithic solve is theoretical; the reported 1e-13 compares two block methods with each other (critic's correction) | Land-ramp fallback #2 |
| P13 | [qc-opendrive](https://github.com/asam-ev/qc-opendrive) (MPL-2.0) | Contact points equal to 1e-6 m in x, y and z (confirmed, z included); one rule id per check, issues with a location | Checker report format |
| P14 | [3DBAG attributes](https://docs.3dbag.nl/en/schema/attributes/) (unverified) | Per-object RMSE, error codes, a reason the reference was or wasn't trusted, one combined flag | `report.json` per feature |
| P15 | Esri [monotonicity check](https://doc.esri.com/en/arcgis-pro/3.7/help/data/validating-data/monotonicity-check.html); [sampling formulas](https://desktop.arcgis.com/en/arcmap/latest/extensions/data-reviewer/calculation-methods-for-sampling.htm) (unverified); [Olofsson et al. 2014](https://eprints.nottingham.ac.uk/44846) | Profile rules per vertex; sample sizes from confidence and margin (about 96 per stratum at 95 %, ±10 %); a failed sample is retested on a fresh one | [Sampling](#sampling) |
| P16 | [three.js e2e](https://github.com/mrdoob/three.js/blob/dev/test/e2e/puppeteer.js); [FLIP](https://github.com/NVlabs/flip) (BSD-3); Metro/Hausdorff ([vcglib](http://vcg.isti.cnr.it/vcglib/)) | Image diffs with a per-pixel threshold and a share of pixels (0.1, 0.1 %, confirmed), retries on black frames; per-tile mesh distance | [Contact sheets](#contact-sheets-and-review) |
| P17 | [IFC 4.3 vertical alignment](https://standards.buildingsmart.org/IFC/DEV/IFC4_3/HTML/lexical/IfcAlignmentVerticalSegment.html); SUMO [NIFrame.cpp](https://raw.githubusercontent.com/eclipse-sumo/sumo/main/src/netimport/NIFrame.cpp) | Rail as grades plus vertical curves; road grade limit 10 % at 50 km/h, scaled by speed (confirmed) | Report-only plausibility checks |

**Not adopted.** A blend band at the V3/V1 edge (clipmaps): the owner ruled out bending. Smoothing after the fact (CARLA's `MergeAndSmooth`), `layer` turned into metres (SUMO, OSM2World, osm2city), draping on a DEM through decks: these are the failures V3 avoids. A junction grid as its own owner (OpenDRIVE 1.8, §12.11) only if junction faults dominate after CP4. Snapping and topology repair between levels (Kadaster 2020, unverified) is already what `solid.SNAP` and the atlas do. Stacked levels, tunnel floors, stair phases and seams with level tags have no prior art: they are ours to solve.

## The design

### Frame and units of work

- **Tile metres.** All of V3 works in X = x + 17313.84, Y = y + 13069.33. Tile (i, j) is then exactly [250i, 250i + 250] × [250j, 250j + 250].
  - Tile edges are integers, so they are exact in float64. They lie on the 0.01 m snap (`solid.SNAP`), on the 2.5 m cell grid (`solid.cells` anchors at 0: `np.ceil(x0/GRID)*GRID`) and on the 1 m land lattice.
  - In today's local frame the nearest grid lines miss tile edges by 1.16 m in x and 0.67 m in y.
  - The frame also removes `build.restrict`'s LiDAR shift: it slices at `int(x0 − d["x0"])` but labels the slice x0 (build.py:67-69), up to 1 m off on fractional boxes.
- **The unit of output is one map tile.** A tile is wholly solved or not. Its `rects` is the whole tile.
- **Colours.** stage(i, j) is A if i and j are both even, B if exactly one is odd, C if both are odd. No two tiles of one stage share an edge, and every tile corner touches exactly one A tile.
- **The unit of testing is a test region**, given as its **target tiles** in `fixtures/terrain3_regions.json`, never in code. The scheduler adds the dependency closure: every earlier-stage tile whose edge records a target needs, recursively. Closure tiles are solved but neither judged nor shipped. So a small region centred on a B tile (R8, R15) keeps its whole interior.
- **The unit of rollout is a rollout region** (below): target tiles chosen so that the outer edge runs through natural gaps.
- **The unit of decision is the atlas**: city reductions on ids, run once, plus local decisions on 1 km boxes with a 450 m halo (a measured lower bound, conditional on global stations, atlas chains and wall/kerb by line kind, the last not yet implemented).

### Build stages

Each stage is a DAG of jobs, not a phase that waits for the whole city. A job starts when its own inputs are done, as EMODnet's scheduler does ([P10](#prior-art-outside-the-project)), but with the fixed colouring, so ownership never depends on timing.

| Stage | Does | Inputs | A job starts when |
| --- | --- | --- | --- |
| S0 | Store and LiDAR lattice; coverage | raw DI, ZPS, OSM, IPR LiDAR | – |
| S1 | Atlas: city reductions, local boxes, long-structure jobs, static joint transport jobs | S0 | the store is complete (city reductions); a box job also needs the city reductions |
| S2 | Transport, A → B → C; joint transport jobs first. The plan (groups, ownership, shared surfaces) is built on the tile plus 90 m, never cut to the tile (spike (b): 0 of 7 Infeasible against 1 of 7) | S1 products touching the tile | the atlas boxes under the tile plus 450 m are done; for B and C, the earlier-stage neighbours' S2 edge records exist. The transport solve margin is set after the Lane S reruns (Phase 2) |
| S3 | Afoot (platforms, subways) and flights, one job per element | frozen S2 profiles; the land under the element | every S2 tile under the element's footprint plus margin is done |
| S4 | Ground, A → B → C: land, Faces, cells, `compile_` | S2, S3, S1 | the tile's S2 and every S3 job touching it are done; for B and C, the earlier-stage neighbours' S4 edge records exist |
| S5 | Payload per tile | S4 of the tile and its neighbours (floors within 1.5 m, normals) | the tile's and its eight neighbours' S4 are done |
| S6 | Checks per tile, then per region | S5 of the tile and neighbours within 20 m | as for S5; region checks when the region's S6 tiles are done |

**S3 and land.** Platforms need no land. Subways (`open_floor`, `floor_at`) and flights need the land at their ends. So an S3 job fits the land inside its footprint buffered 5 m, and **owns** those land nodes: S4 tiles take them as fixed, like edge nodes. If seams.py (e) shows ramps at those borders, the fallback is to run S3 after S4-A and give the B and C tiles its land.

### The atlas: decisions made once, from whole features

New `terrain3/atlas.py`. It runs today's evidence and plan code (after the Phase 0 split, `terrain3/evidence.py` and `terrain3/plan.py`) and keeps only decisions *anchored* inside its box. Fable found the earlier 2 km chunk with a 600 m halo over-scoped: a dense 3.2 km box is about 20 min single-threaded (est.), R1 straddled four chunks, and one code stamp rebuilt everything on any edit. So it is split in two:

1. **City reductions on ids, in one process:**
   - `corridors.chains` per mode over the city graph. `Route.id` = sha1 of the sorted member ids.
   - **Stations are anchored to a stable point**, not the chain start: station 0 is the first vertex of the route's smallest member id, and stations run negative before it. An upstream edit then shifts no knots, and loops and roundabouts, which have no free end, get a start too.
   - **The global station grid covers all sampling on `c.s`**, not only the knots: LiDAR axis samples, support, `trace` spans, cuts and touches. Today `c.s = linspace(0, L, ceil(L)+1)` follows the chain's length. Measured: the global knot phase alone changed nothing; the global grid removed support differences at 3 of 4 centres and the chain and group differences.
   - **Chain cuts break ties by global id**, so a point exactly on a cut belongs to the same part in every window (the last 52_43 difference).
   - `sources.tallest` over the city street graph.
   - The group union-find over box-reported touches, keyed by member ids. A group's id is its smallest member id.
   - **A global `level` and `name` for every surface group and land region.** Today `Surface.name` comes from the member with the longest intersection with `near` (build.py:508-522), levels come from `layers(decks)`, which numbers decks inside the window (build.py:746, 879-888), and land tags are `land/{k}` with a window index. That is exactly the Malešice 9.5 m class. `solve_window` reads these from the atlas and computes none of them.
   - **Long-structure jobs**, one per gap whose two ends are more than 600 m apart or that crosses a box border. `trace` runs once on the whole gap, in a corridor window: the route buffered 30 m, plus 120 m boxes at both ends. OSM has about 180 structures longer than a tile once lifecycle tags are dropped (measured). Road tunnels: 34 over 250 m, 8 over 1 km, 43.8 km in all.
   - **Flight candidates** (a stair way plus its `030102` boundary) are atlas objects, so whether a flight exists never depends on the window.
   - Ways tagged `proposed`, `construction`, `abandoned`, `disused` or `razed` are dropped. (The 22.8 km "road tunnel" was w151649582, the proposed Tachlovický railway tunnel.)
   - Deep metro tunnels with no portal in the survey are out of scope except as clearance under decks (U15).
   - Walks two storeys down or more, and metro tracks and platforms, stay undrawn for now. They are listed with their metres and are not faults (owner, 27 December). **Parallel work is building the metro stations, and this has to line up with it:** when a station is built, its walks leave the list and are judged like any other, and its floors, entrances and clearances must meet the solved ground and the underpasses. The survey has some of these floors, such as the platforms under Hlavní nádraží (197.0 to 197.3 m), and the lower hall there opens at park level (about 202.5 m), although the map counts it as two storeys down.
   - **The pass order is written down and reviewed before any atlas code.** Today chains, support, traced gaps, cuts, touches and groups form a loop (`build.py:271-298`) that is stable only under global stations. The order: chains → global stations → support → traced spans → cuts → touches → groups → cuts again, with the loop and its stop rule stated.
2. **Local decisions on 1 km boxes** (4 × 4 tiles) plus a 450 m halo (a *measured* lower bound, conditional on global stations, atlas-owned chains and wall/kerb by line kind; the last is not implemented, so 450 m is unproven until atlas locality passes on R1; 300 m was shown false), each owned by the box that holds its anchor point:
   - support class per 0.5 m station (ground / deck / covered / hidden);
   - `misread` votes, `grounded` roofs and `cut` positions;
   - ownership polygons (ground, deck, covered, beside, own: today build.py:357-479);
   - Faces atoms, the Faces partition (patch merges) and wall-or-join decisions. Atoms are `polygonize(lines ∪ tile edges)`, so no atom crosses a tile edge. **The two sides of a tile edge are always joined, never a wall**: a tile edge is bookkeeping, not a surveyed line. Faces walls settled at 150 m in the first, tolerant pass of spike (a) (not rerun under global stations, so not a bound); the merge is a non-local union-find, so it needs this single owner;
   - land region ids = (patch id, part), and region connectivity for `sure`;
   - land-edge rows: `lie` heights and FLUSH gating, as a pure function of atlas groups and global coefficients;
   - shared-surface pairs ordered by global id, every touch sample kept (no every-other parity), tight crossing rows at the geometric crossing;
   - the survey-line verdict per ZPS line or stretch: in scope or set aside, with the reason (never a LiDAR offset);
   - wall or kerb from the surveyed line's kind;
   - footpaths moved off a surveyed step (up to about 1 m, owner's rule), with their own walk band (Cause B; prototyped in Phase 0 before this interface is frozen);
   - the blind mask, by level (below);
   - the edge arrangements.

   **Guard:** if a deep blind component (more than 3 m from readable LiDAR) crosses a tile's land halo, the halo grows or the component gets one S3-style owner. Measured 0–2 times per tile.
3. **Static joint ownership** (Fable finding 7). Every coefficient touched by one crossing's clearance limit gets one owner: the atlas groups such coefficients from the geometry (routes within clearance of each other at a crossing, over their B-spline support) and gives each group to one joint transport job that runs before S2-A. An Infeasible later tile is then an error, reported with its witnesses, never a trigger to edit the atlas and re-solve.
4. **Post-solve decisions** (Fable finding 5) are window-dependent too: surface members and their blend reach, `two`, the deck joint extension, `on_side` in `lie`, `Land` sure/told and dropped piers. Rule: each is a pure function of the atlas, the global coefficients and the global lattice, and never of the window. Spike (b)'s grow test found all but `two` expressible that way; `two` is redefined locally (spec pending, written before Phase 2). `trace` spans come from the same support run as `classify`: today a one-sample fencepost between them makes a corridor blind and refuses the window (60_62 under the global grid).

**Prerequisite: no O(n²) loops.** A dense 1 km box with its halo holds hundreds of routes. These become STRtree queries or vectorised before the atlas runs:
- `touching`, `tangled`, `limits_of`, the build.py:401-469 group loops, `trace.beside`;
- `Faces.__init__`'s `for k in range(len(atoms)): m = who == k`, O(atoms × points) over a 0.5 m LiDAR lattice;
- `observe` (O(L·R)), `share()` (areas × routes, plus Voronoi), `two` (members²), `afoot.platforms` (platforms × ways), and `trace`'s `while left` / `taken` loops.

One dense box is timed before the box size is fixed (U7). With a 450 m halo a 1 km box solves about 3.6× its own area, so a 2 km box is timed as well.

**Determinism.**
- Geometry is normalised before it is written: `shapely.normalize`, snapped to the 0.01 m grid, sorted by id.
- Every tie-break is explicit: missing ends, then route id, then station; at a chain cut, the global id.
- `PYTHONHASHSEED=0` in every worker.
- Each file carries the hash of its inputs and the code stamp **of its own stage**: sha256 over `build_cache.code_key` of the modules that stage imports. An edit to `payload.py` re-runs S5 only.

**Products**, in `.cache/terrain3/atlas/`:

| File | Holds |
| --- | --- |
| `routes.pkl` | `Route{id, members, mode, coords, station origin, step, cross, support: uint8 per 0.5 m, gaps, known ends, signs, rough, part, group}` |
| `groups.pkl` | per surface group and land region: global id, `level`, `name` |
| `flights.pkl` | flight candidates with their ways and surveyed boundaries |
| `plan/{i}_{j}.pkl` | ground / deck / covered / beside / own polygons per group; Faces patches and their walls, wall or kerb by line kind; land regions and their `sure` connectivity; land-edge rows; shared-surface pairs; footpath walk bands; columns; platform outlines with `over` |
| `verdicts.pkl` | per ZPS line or stretch: in scope or set aside, the reason (vertex on another level or structure, with the structure's id; contradiction with named neighbouring lines), the open level-0 stretch it was judged on, and its offset from LiDAR, reported only |
| `edges/{i}_{j}_{E\|N}.pkl` | the edge arrangement: every atlas outline crossing that edge line, intersected once, snapped to 0.01 m |
| `blind/{i}_{j}.pkl` | the blind mask: polygons with the cover intervals over them |
| `owner.pkl` | the coefficient ranges per route per tile (from the ownership rule), the joint transport groups, and the land nodes owned by S3 jobs |
| `ledger.json` | every source way and what became of it; every refusal with its witnesses |

### Class priority at shared edges

Inside a tile, where two floors of different classes meet at a cell edge, `compile_` and Faces follow one rule, as 3dfier and 3D TOP10NL do ([P1, P2](#prior-art-outside-the-project)):

- Rail beats road, road beats paving, paving beats land. Within 0.20 m (3D TOP10NL's threshold) the softer floor takes the harder one's height at the shared vertex.
- Above it, a wall or kerb stands only on a surveyed wall, wall-boundary, terrain-edge, kerb or quay line, or on an atlas structure outline. Anywhere else the step is an **unsupported step**, a fault of the floor's kind.
- **Wall or kerb is decided by the surveyed line's kind** (kerb line, wall line), not by a rise threshold. Measured: every wall/kerb difference that never settled with the window was a step of 0.32–0.46 m against today's 0.35 m threshold. A step that exists only because survey and LiDAR disagree (56_65: road on survey, pavement on LiDAR, 0.6 m apart) is fixed through the survey verdict (an in-scope line wins), not with hysteresis.
- Today Faces walls off at `STEP` 0.7 m between ±5 m plane fits. Steps from 0.20 to 0.70 m with no surveyed line are counted on the G1 census and on R1 before the rule is switched on (the spikes did not count them).

### LiDAR is never trusted under decks, roofs or in tunnels

The IPR DTM is bare earth: under a deck it is the valley, in a subway it is the street above, under a building it is interpolated. A 2D mask would also blind the open ground *above* every subway and cut-and-cover tunnel, and roofs that `corridors.grounded` makes into ground (the car park on the hall at Wilsonova), where LiDAR is the right witness. So the mask is **keyed by level**.

- **The mask comes from cover and buildings, never from missing LiDAR.** The 2023 DTM is interpolated and has no holes: measured, 0 of the cells that differed by window under cover were missing LiDAR.
- **`blind/{i}_{j}.pkl`** holds, per polygon, the cover intervals above the ground: deck, bridge and level ≥ 1 areas (buffered 1.5 m); the `dark` slots between decks; covered and under-deck spans, banded by LANE or `beside`; OSM roofs, canopies and station sheds; subway and tunnel footprints with their levels. Survey building areas are blind at every level (the DTM is interpolated there), except roofs the atlas has marked `grounded`.
- **Every LiDAR read** goes through `store.lidar(xy, purpose, floor)`:
  - `purpose="surface"` returns NaN for a floor *under* a deck, roof or cover interval, and for deck tops. The topmost open surface, grounded roofs included, stays readable;
  - only "is something above" tests (`classify`, `grounded`) use `purpose="above"`;
  - every read is counted by purpose and tile.
- **No invented ground.** Interpolating through filled DTM gaps is how another tool's profiles "jumped to the elevation of the bridge" ([P5](#prior-art-outside-the-project)).
  - Delete the `nanmedian` fill in `corridors.Lidar` (corridors.py:106).
  - `Lidar.at` uses `map_coordinates(order=1, mode="nearest")`: NaN spreads to four neighbours, and reads outside the window return the edge value. It returns NaN outside the data instead.
  - Audit the 25 LiDAR call sites (afoot 4, build 3, corridors 10, faces 2, ground 3, trace 3), and `.range` / `STEEP` and `SMEAR` with NaN.
- **Ground under a deck** is fitted from the terrain beside the deck, starting where the deck meets its approach, as USGS specifies ([P6](#prior-art-outside-the-project)); LiDAR under it is at most a lower bound for clearance.
- **Three gates.**
  - 0 `surface` reads of a covered floor or a deck top per tile;
  - `lidar_used_under_cover` = 0: the evidence ledger holds no LiDAR observation inside a deck, roof or tunnel interval of the atlas;
  - **mask coverage** (Fable finding 10: the first two are tautological, since reads are filtered by the mask): every OSM bridge, tunnel, covered way and building passage, and every survey area off level 0, has a mask polygon at its level. Missing ones are listed by id.
- **Heights there** come from known ends, surveyed edges, DI axes and the survey witnesses below. Road tunnels with no heights and multi-storey garages are solved portal to portal in the first rollout (owner).
- **Survey against LiDAR: one verdict per line** (owner's rule). Each ZPS line (or stretch) is judged once, as an input product, from the atlas and the survey only:
  - *in scope*: its stretch is open, steady and level 0, never under cover. The survey (November 2026) wins over LiDAR (2023) whatever the offset;
  - *set aside*: a vertex lies on a bridge, roof or other level (from the atlas's structures and levels, not from the offset), or the line contradicts neighbouring survey lines. It gives no rows, and it is listed with its reason in the ledger.
  - The offset from LiDAR is never a reason. It is reported per line (median 0.41 m in the census), so a systematic offset shows, but no threshold is set on it.
  - Whether a line is a crest comes from its kind (kerb, wall, terrain edge), not from the verdict.
- **In the fit, in-scope survey rows win.** Their weights are fixed and never reweighted. LiDAR rows within 2 m of an in-scope line (*proposed*) are dropped. Out to the line's 75 m neighbourhood, LiDAR is the robust side: its weights are set before the fit from its residual against the in-scope survey, so it gives way and the survey never does.
- **The photo mesh does not overrule an in-scope line.** It is from 2023, like the LiDAR, so it can't judge a change made before the November 2026 survey. It is used for scope (is there a deck or roof at this vertex?), decks, and open floors away from in-scope lines.

**Survey classes.** Each is read as a witness, and used only once its meaning is measured (U3, U4) and its switch-on result is met:

| Code | Meaning | Today |
| --- | --- | --- |
| `010000016802` | wall (line) | read (`sources.LINES`, `dtm_walls.py`); also the crest of most quays |
| `010000019502` | culvert's course (Průběh propustku) | was read as "terrain edge": wrong. Since Phase 0 step 4 it is named "culvert course" (`sources.NO_EDGE`) and dropped from `faces.LINES`, the `Land` lines, `build.columns` and the checker. Its z is *not* reliably the culvert below ground: measured at 520 vertices on 10 tiles, median +0.24 m over LiDAR, 38 % more than 0.5 m above and 7 % more than 0.5 m below, at the deck road's height on 81_35. So it is the surface over the culvert (a deck or a fill) at least as often as the culvert; its meaning is unmeasured, and it is read for nothing |
| `010000021702` | terrain edge | unread; becomes a cut and vertex evidence |
| `010000030202` | wall boundary | unread; both faces of a wall |
| `010000030102` | stair boundary | unread; flight direction and end heights |
| `010000030902` | underground boundary | unread; floor, soffit or footprint still unknown (U3) |
| `010000031802` | crash barrier | unread; on road decks, after a fitted offset (U4) |
| `010000008502` | flood barrier | unread; quay crests |
| `010000030602` | water-work boundary | unread; quay and weir crests |
| areas `020303`, `020503`, `007803` | watercourse, water area, built channel | unread; bank outlines |
| area `033103` | dam or dike (Hráz) | unread; weir crests. No weir line code was found |
| areas `006003`, `006203`, `016603` | tunnel portal, tunnel floor, stairs | unread |

### The seam rule

**Ownership.** Every unknown has one anchor point and one owner. The owner is the earliest-stage tile whose closed square, expanded by b, contains the anchor.

| Unknown | Anchor | b |
| --- | --- | --- |
| Route height coefficient c (cubic B-spline, knot step h) | the route at station (c − 1)·h | 60 m |
| Crossfall coefficient | the same, on its own step | 60 m |
| Coefficients in a crossing's clearance group | the group | whole: one joint transport job |
| Land lattice node (1 m, at integer tile metres), edge nodes included | the node | 0 |
| Land node inside an S3 element's footprint + 5 m | – | the S3 job |
| Flight, platform, subway network | its footprint | whole: one S3 job |
| Long-structure gap | the gap | whole: one S1 job |

- **Why (c − 1)·h.** `Profile._spline` evaluates s with coefficients k..k+3, k = ⌊s/h⌋. So coefficient c acts on [(c − 3)h, (c + 1)h), and (c − 1)h is the middle of that support.
- **Why b = 60 m.** It is 2 × the 20 m crossfall step, plus the 14 m lateral blend of `Surface.at` (sheet 10 + extra 4), plus slack.
- **Why the owner is unique.** 2b < 250, so expansions of one stage never overlap. B-B corner overlaps lie inside an A tile's expansion.
- **Strips** get a `first` field, so their knots are the route's global station knots.
- **The later tile plans on the tile plus 90 m.** With frozen values from its neighbours, its plan (groups, ownership, shared surfaces) is built on the tile plus 90 m, never cut to the tile: cut to the tile, 1 of 7 pinned edges went Infeasible in spike (b); on tile + 90 m, 0 of 7.

**Land is fitted with a halo** (Fable finding 6). Fitted from one side only, the land kinks at a tile edge wherever LiDAR is blind. So each tile fits its land on the tile plus a halo, and a later tile fixes every earlier-owned node inside its halo, not only those on the edge line.
- **Halo, measured** with the joint solve's inputs frozen: 20 m gives at most 2.3 cm, 50 m under 1 cm; a fixed band reproduces the joint to 3e-11 m in any order. **Default 50 m**, plus the deep-blind-component guard of the atlas. Caveat: the test froze the land-edge rows and did not re-gate them by FLUSH per window, so the figure holds only once FLUSH gating is an atlas product (above); seams.py (e) checks it on R1.
- **Only with window-free inputs.** Land differed by up to 7.3 m with transport identical, because the Faces partition, the land-edge rows and `sure` differed by window. All three are atlas products, never computed in the tile window. Today `Land._fit` keeps only nodes with `shapely.contains_xy`, which excludes the boundary, `Land.at` falls back to IDW over the 4 nearest nodes on its own side, and `Land.meet()` averages again. So:
- edge and halo nodes become unknowns (`covers`), owned by the earlier-stage tile;
- `at` on a tile-edge line interpolates only along the line, between edge nodes;
- fixed points are excluded from `meet`.

If seams.py (e) still shows ramps, fallback #1 is the 20 m band import (the earlier tile's land as soft observations, σ 0.05 m); fallback #2 is Helmert blocking ([P12](#prior-art-outside-the-project)): edge nodes become junction unknowns, each tile factors its interior, a small edge system is solved per box, and each tile back-substitutes. That gives the joint least-squares land exactly, but only while the land fit is linear: IRLS weights must be frozen per observation in an outer loop, and it does not suit routes with limits.

**Frozen values are eliminated exactly.**
- `fit.solve(..., fixed={index: value})` (built and tested in the spikes). Fixed columns move to the right-hand side of the rows and the bending rows.
- Limits w·z ≥ least become w_free·z ≥ least − w_fixed·v.
- So a route's profile is one function across tiles: neither a soft pin nor two inequality limits.

**Robust weights must not depend on the window.** Measured: `fit.solve` stops its reweighting at `robust=15` turns (`fit.py:172-179`) while weights still move 0.05–0.27 per turn; its stop test (< 1e-3) never fired. Truncation turned a 16 mm difference between windows into 0.20 m at Italská. The weight function is redescending (exponent 1.5 from turn 3), so it is non-convex; one fixed point was shown at one place from 4 starts only.
- **Primary:** decide weights before the fit, per survey line or stretch, from a fixed 75 m neighbourhood keyed to global ids (75 m came within 4–5 mm of the full window). Under cover LiDAR is never read; an in-scope survey line wins and the LiDAR near it gives way, as in [LiDAR is never trusted…](#lidar-is-never-trusted-under-decks-roofs-or-in-tunnels). The global fit is then plain weighted least squares: convex, unique, and exact under elimination.
- **Stopgap until then:** run the reweighting to convergence with a cap of at least 150 turns (30–134 were needed), and fail loudly if it does not converge. Transport is about 4 % of tile time, so this costs at most about +35 % per tile (est.). Converged reweighting can still reject an in-scope survey line, so LiDAR wins there (Italská): until Phase 0 step 5, every such line is listed as a known break of the owner's rule, not counted as a result.
- Shared-surface rows and LiDAR axis samples sit on global stations (atlas, above). Even converged, today's windows differ by 1.6–5 cm until they do.

**The edge record** is written by the earlier tile for each edge it shares with a later one: `edges/{i}_{j}_{E|N}.rec.npz`. Like quantized-mesh's edge lists ([P10](#prior-art-outside-the-project)), it makes the seam test an exact comparison of two lists.
- `vertices`: the atlas edge arrangement plus every 2.5 m grid point on the edge, in int mm along the edge.
- `stacks`: per vertex and per segment, bottom-up spaces: floor z in **int mm**; floor tag = (atlas surface or region id, level, kind); ceiling z in int mm, or −1 for sky; ceiling tag.
- `land`: int-mm values of the owned land nodes on the edge line and in the land halo.
- `extras`: per crossing route, the ribbon station at the edge; per flight, its tread phase; the vertex normals of the floors on the edge.

**What the earlier tile does:** it rounds its own edge-vertex heights to the recorded int mm before `compile_` (at most 0.5 mm), so both payloads carry the same values, and emits nothing on one-sided edges, as today.

**What the later tile does:**
1. Builds its cells with exactly the recorded vertices: `cells(lines, window, edge=vertices)` clips lines to the tile square, inserts the vertices into `window.boundary`, and asserts set equality.
2. Fixes the land nodes: `Land._fit(..., fixed=nodes)` drops them from the unknowns.
3. Sets its floor heights at edge vertices to the record wherever the tag matches on (atlas surface or region id, level).
   - It asserts |Δ| ≤ 1 mm for transport, platform and structure tags, before rounding, and logs the land |Δ| as seam stress.
   - A difference in kind alone (asphalt against paving) is a cosmetic report, not a conflict.
   - A tag present on only one side is a **seam conflict**, reported with both witnesses and never patched.
4. Runs `compile_(cells, stack, edges=records)`. Every edge segment then has two sides, the record being the other one. Any level change becomes a wall, lining or kerb that the later tile owns.

**Corners.** The corner vertex value comes from the A tile, which owns both edges through it.

**Waves or edges first.** The A → B → C waves leave cores idle at each barrier. The alternative ([P11](#prior-art-outside-the-project)) is one job per tile edge that solves a strip across it with the atlas and freezes the record; every tile then runs at once. It costs coefficients and land near edges solved twice. Decided at CP3 from measured core occupancy (U18), not before.

**Payload rules at the edge.**
- A tile file holds exactly the triangles that tile emitted. There is no centroid binning (payload.py:243).
- Vertices are int mm relative to the tile corner. The runtime makes positions from the integer global mm (250 000·i + rel), then subtracts the origin, so both sides of an edge produce the same float32.
- Neighbours' floor triangles within 1.5 m are copied in at assembly.
- **Extras are continuous across edges.** Today `payload.tracks` keeps 1 m samples inside the box, so rails and bed stop up to 1 m short of every edge; `payload.steps` takes `low`, `count` and its plane fit from the flight's triangles in that tile, so a split flight gets two tread phases and rim risers on the edge; `normals()` smooths only over the tile's own triangles (seam shading); railings and brinks are cut per tile. So:
  - ribbons (rails, bed, sleepers, paint, railings, brinks) are cut exactly at the edge station, with sleepers and paint phased at 0.6 m from the route's station origin;
  - a flight's tread phase comes from the flight as a whole (its S3 job);
  - no rim risers on tile-edge segments;
  - normals are smoothed with the neighbours' floors within 1.5 m.

### How deck ends stay continuous

- **A deck end is not a seam.** Support is decided once per station on the whole route in the atlas. The deck and its approach belong to one atlas group, so they are one `Surface` evaluated from shared coefficients with global stations. Every deck is pinned at both ends to its approaches, as Goebbels pins decks to both abutments ([P3](#prior-art-outside-the-project)); a deck with a free end is a refusal class, not a fit.
- **One height path across a support change.** Today deck cells take their height from `d.at(xy)` (build.py:841-847), while ground cells go through `lie()`, which blends toward the LiDAR patch between 4 and 7 m from the street line (`OUT_OF_LANE`) and can switch member through `on_side`. So outer lanes and paving differ at the deck outline, `compile_` makes a kerb or wall there, and the level tag jumps from 0 to `levels[d]`. Fix: taper the `OUT_OF_LANE` weight to 0 within 5 m of a deck outline (or apply the same blend on the deck), and take the level from the atlas group, not the deck.
- Abutment and headwall faces come from `compile_` at the deck outline below the floor, which is an internal cell edge.
- **Gate.** Within ±5 m of every support change, along each running line: |z(s + 0.5) − 2z(s) + z(s − 0.5)| ≤ 0.01 m, and the floor within 1 cm of the solved profile. A step per 0.5 m is the wrong measure: 0.05 m per 0.5 m is a 10 % grade, roads may reach 16 % (`GRADE`), so it fails good ramps and passes 5 cm steps on rail. `JUMP` (0.35 m) hides deck-end steps entirely. No published C1 tolerance exists; the 0.01 m is ours and is checked on known-good ramps in R1 first.
- **Independent check.** Goebbels' abutment test: an outline edge with no height difference along it meets the ground. Support changes more than 5 m from such an edge or from a mapped or surveyed structure end are listed.
- **Test.** A deck end yields no kerb or wall triangles in `compile_` (a unit test on a synthetic deck).

### Water: banks only

V3 owns banks, quays, walls and weir crests. The game's water plane stays: in a solved tile it is drawn at the base map's level for that place, as today.

- **The water outline** (`020303`, `020503`, `007803`) is a permanent cut in Faces. Its atoms have role `water` and never become land.
- **Quay faces** run from the surveyed crest (`016802`, `008502`, `030602`, terrain edges) down to the base map's water level − 0.5 m, so there is no waterline slit above or at the plane.
- **Weir crests** come from dam and dike areas (`033103`) and OSM `waterway=weir` or `dam` lines, at their surveyed height. The water on either side stays the base map's plane.
- **The náplavka** (lower quay) is paving at its surveyed transport edges. Islands are land regions ringed by water.
- **Bridges over water** have known ends at the banks and piers from `columns()`. LiDAR under the deck is masked.
- **Criteria** (first rollout): crest within 0.10 m on ≥ 95 % of surveyed `016802`, `008502` and `030602` vertices; every quay face reaches the plane − 0.5 m; the bank floor along the water outline is at or above the plane everywhere (USGS's "water edge at or below the bank", [P6](#prior-art-outside-the-project)); 0 land vertices above the plane inside water areas (islands and piers excepted), so no land shows through.
- **Phase 2** runs one real náplavka tile pair (in R2 or R15), so the bank rules meet real data before Phase 4.

#### Later: pools and streams

Not in the first rollout. Kept from Fable's review for the step after it:
- A pool's level is a constant of a whole object, so it is an atlas product, not a per-tile value (the 3D TOP10NL water failure, [P1](#prior-art-outside-the-project)). Pools are water areas and reservoirs (`007203`, `033003`) split by dams, dikes and weirs; level = median `purpose="water"` LiDAR more than 10 m from banks, accepted if p95 − p5 ≤ 0.10 m, judged against the photo mesh or Povodí Vltavy's published normal levels.
- Measured: 187.23-187.26 m above the weir at 50.0745 and 184.63-184.66 m below it (probably Šítkovský; check the name).
- Streams (Botič, Rokytka) fall continuously, not in steps.
- The river bed is undefined today.
- USGS hydro-flattening gives the acceptance test: levels monotone downstream, the edge at or below the banks, continuous under every masked deck.

### Refusals per route

A refusal used to cost a whole tile, and every hole bordered the old map (Fable finding 2). Now:

1. **A route that can't be solved is refused, not its tile.** The ledger names the route, the check and the witnesses.
2. **Fallback:** the route is solved again with the failing constraint class dropped (a clearance limit, a support class set to ground, a missing known end replaced by the profile's own evidence). It is drawn, has status `fallback` in `report.json`, and counts as a fault of its kind. It never passes as clean. It is told of the stretch that fell back, not of every way chained or joined to it: a place with too little room marks the routes within 5 m of it (the nearest at least), 5 m each way. Where the constraint dropped is the whole route's (a grade limit, too few heights, running track off its axis), the whole route is told.
3. **A tile is refused** only if the fallback also fails. However many routes in it fall back, each is a fault told with its route and the window solves the rest (owner, 23 December, E5: the cap of 3 fallbacks per window is gone).
4. A region with a refused tile can't ship: holes would border V1, and V1 does not bend. The region is either fixed or redrawn so that the refused area lies outside it behind a natural edge.
5. **Service track** (spurs, yards, sidings) with no surveyed axis is never an abort: it is drawn from open-ground LiDAR within rail grade limits, ends pinned to the surveyed lines it leaves, with status `unsurveyed`, not a fault. Depot halls and covered yards are not drawn (owner). Only running track counts toward the unread-track check.
6. **Running track 5–11 m off its surveyed axis** (Bubny line 120 viaduct, Krč ONJ bridge) is a `fallback` that counts as a fault, so its region can't pass until imagery decides (owner).
7. **Nothing is dropped silently.** Today a DI corridor that comes out blind is removed (`corridors.py:526`) while its OSM way is still listed as solved. Every blind corridor is a refusal or fallback in the ledger.

### Regions and their edges

**Test regions** (R1-R16, below) are development blocks. Their rim is excluded from metrics, and they are never shipped as drawn.

**Rollout regions** are what goes into the game. A region's boundary is chosen, not drawn by hand, by new `terrain3/regions.py`:

1. **Candidates.** Start from a seed area (for example the area R1 covers) and list every tile edge segment that could be on its boundary.
2. **Score each segment** from the store and the atlas, with no V1 heights read by the solver: metres of route crossing it, by kind; metres of building, wall, deck or platform crossing it; and the share of its length in quiet ground: water area under the plane, parks, forest and fields, railway cutting slopes, large open paved areas.
3. **Choose the tile set** whose outer boundary has the fewest crossings of tracks, streets and structures, growing or shrinking by whole tiles along each stretch. Rivers and large parks are preferred; a track or street crossing the boundary is allowed only if the boundary check below passes on it.
4. **Boundary check** (a measurement in S6, reading the built V1 map as a comparison, never as solver input): along the boundary every 0.25 m, |V3 floor − V1 floor| at the same level. Limits: on tracks ≤ 0.02 m, on streets ≤ 0.05 m, on footpaths ≤ 0.10 m, each judged by the same checker as any other fault; on open land a skirt ≤ 0.3 m at median and ≤ 1.0 m at most; under the water plane, free. A segment that fails moves the boundary.

**What the remaining edge looks like.** The solved tile ends exactly on its tile edge. Where V3 and V1 differ there, a skirt (a vertical face in the ground colour, from the higher floor to the lower) closes it; no blend, no bending. Under the water plane nothing shows. On open ground the skirt is a few centimetres to decimetres high (est., U21). Each region's sheets include every boundary crossing at eye height and the boundary from 100 m.

### Outside the survey

- **Coverage.** S0 gives a per-tile coverage share. Measured: 10,191 tiles with full LiDAR, 411 partial and 3,993 none (1,629 of those have buildings). Of the 10,191, 6,108 also have at least 20 ZPS lines (6,044 of them outside R1). `coverage.geojson` is the polygon where LiDAR is finite and DI and ZPS exist.
- **Which tiles can be solved: 6,108** (6,044 outside R1, the pool the census and holdout are drawn from). The solvable set is the tiles with full LiDAR and at least 20 ZPS lines. Payload, cost, the holdout and the Phase 6 sample all use it. The other 4,147 fully covered tiles stay on V1 behind region boundaries; solving all 10,191 would scale the payload to about 7 GB before shrinking and the city cost by about 1.7×. Straddling tiles only if the owner permits DMR 5G and it is cached (U14); otherwise they stay on V1. The coverage edge is a region boundary like any other, chosen by `regions.py`, and closed by a skirt, never by the solver reading V1.
- **Track checks.** The unread-track check (sources.py:266-267, > 10 % + 5 m) applies only inside coverage and counts only running track. In the station box, OSM track metres without an axis are now 1,361.7 of 21,007.8 (6.5 %), against 921 before (measured). In the census it aborted 21 of 300 tiles because it counted service track, which the survey never covers (83 % of spur km has no axis, against 0.8 % of main line).

### The runtime

Needed before any visual checkpoint. Owned by one agent.

- `solved` becomes a Set. The solved file is fetched in parallel with json. A missing file falls back visibly and logs an error.
- A solved tile is whole: rects = tile; it **does not load the old tin and height files**; skip the base ground job, `withKerbs`, `withLandings`, `withTramTips` and entrance steps inside it; turn off `vinohradyCutting.ts` and `rokytkaBridge.ts` there. The water plane stays.
- The old map is never changed at runtime. A skirt is drawn only where a solved tile meets an unsolved one.
- Guard deck paint without a mask.
- Trees and furniture stand on solved floors in the worker.
- `scripts/gpu-flags.mjs` gets `--force_high_performance_gpu` behind an env switch, so headless Chrome draws on the Arc A380.
- `index.solved` is merged, never replaced (build.py:909).
- **Surfaces tuning (owner, 25 December).** Laying V1's surfaces on the solved floor, with skirts at rect edges, was accepted at its measured cost: 1.4–2.5× HEAD's worker time and 4–11× its ground triangles on every tested tile (1.25–3.1× V1's), with HEAD's 95–240 ms main-thread clip gone. Accepted now, tuned before the first rollout, as named work:
  1. cut the triangle count: merge same-look pieces per floor triangle, simplify keep-out and raised outlines before cutting, drop zero-area and sub-millimetre slivers at the source;
  2. stop building the inner ground twice;
  3. measure GPU memory and draw cost over a whole region (`bench.mjs` scenes and a GPU memory reading, against `?nosolved`), because nothing so far has measured them;
  4. **targets:** none yet. Measure first (steps 1–3 on a whole region), then the owner sets the triangle, worker-time and GPU memory targets from those numbers.

### Payload

Measured in spike (c), format 1: median 0.72 MB gzipped per tile, p90 1.02 MB, against V1's ~65 KB. Stratum-weighted over the 6,044 solvable tiles outside R1 ([Outside the survey](#outside-the-survey)) that is **4.19 GB** (mean 0.69 MB) before shrinking, on a 1.1 GB map; over all 10,191 fully covered tiles it would be about 7 GB. So, in this order:

1. **Shrink.** `payload.py` format 2: indexed int-mm tile-relative vertices; floors as an index subset of draw vertices (today about 39 % of raw bytes are duplicate floors); open land decimated by error-bounded edge collapse that never moves a recorded edge vertex (EMODnet's rule: constrained border edges get infinite cost, [P10](#prior-art-outside-the-project)), with a vertical error bound of 0.02 m on floors; written through `layers.write` (gzip mtime 0, skip unchanged bytes, `[len, sha256]` manifest). Solved tiles drop the old tin and height files.
2. **Measure** bytes per tile in both formats on R1 in Phase 2 (U10).
3. **The owner sets the budget** from R1's numbers before Phase 4. No city build without it.

### Files

| File | New or changed | Does |
| --- | --- | --- |
| `terrain3/spikes/records.py`, `reach.py`, `pinned.py`, `pinned_report.py`, `census.py`, `land_probe.py` | new (Phase S; committed at Phase 0 step 2) | The spikes, on today's code. `records.py` (all 171 survey packages in one store, `read_box`) is most of Phase 1's store. `fixtures/terrain3_spikes.json` holds the seeded centres and tiles |
| `terrain3/evidence.py`, `terrain3/plan.py`, `terrain3/fill.py` | new (Phase 0) | The split of `build.py`: evidence and strips; groups, ownership, `share`, surfaces; land, Faces use, cells and `compile_`. `build.py` keeps `solve_window`'s order and `main`. Not mechanical: `solve_window` is a 600-line closure. Oracle: byte-identical meshes on the four sites and the 56 squares |
| `terrain3/store.py` | new, from `spikes/records.py` | One pass over 57 DI, 57 ZPS_KR and 57 ZPS_OPL packages and one `osmium cat` of `praha.osm.pbf`. Vectorised S-JTSK → tile-metre transform. SQLite with an R*Tree: `features(id, src, kind, mode, level, sort, tags, coords float64, rings)`, whole and uncut. `window(box)` returns today's `data` dict |
| `terrain3/lidar_tm.py` | new | `ipr_lidar.sampler` evaluated once on integer tile metres over the tile grid: 34,750 × 26,250 float32 (139 × 105 tiles), 3.65 GB, memory-mapped; `lidar(xy, purpose, floor)` with counters |
| `terrain3/atlas.py` | new | City reductions, local boxes, long-structure and joint transport jobs, products above |
| `terrain3/city.py` | new | Scheduler with dependency closure, S2 `solve_transport(tile)`, S3 jobs, S4 `solve_ground(tile)`, edge records, content keys |
| `terrain3/regions.py` | new | Rollout region boundaries: segment scores and the tile set |
| `terrain3/water.py` | new | Water outlines as cuts, quay faces, weir crests |
| `terrain3/witness.py` | new | The new survey classes as witnesses: stairs, walls, barriers, underground, portals |
| `fit.py` | change | `solve(fixed=)` and global Strip knots (done in the spikes); weights from the survey verdict (in-scope survey rows fixed, nearby LiDAR gives way), or reweighting to convergence; σ per coefficient for the w-tests |
| `solid.py` | change | `cells(edge=)`; `compile_(edges=)`; class priority |
| `ground.py` | change | `Land(fixed=)`; 50 m halo; edge nodes via `covers`; `at` along edge lines; `meet` skips fixed points |
| `faces.py` | change | Atoms cut at tile edges, always joined there; the O(atoms × points) loop vectorised |
| `corridors.py`, `trace.py`, `afoot.py` | change | STRtree loops; NaN outside data; delete the `nanmedian` fill; report every blind corridor; `trace` spans from the support run; read atlas decisions instead of deciding |
| `sources.py` | change | Commit the reader fixes; the sanitising reader (polygon repair, DI slivers and duplicates, track classes running / service / covered / tunnel); codes as above; lifecycle filter |
| `payload.py` | change | `write_tile`, continuous extras, format 2, decimation |
| `terrain3_compare/area.py` | change | `--json` |
| `terrain3_compare/photo.py` | change | Per-region numbers, per class, against the cached photo mesh |
| `terrain3_compare/seams.py`, `region.py`, `diff.py`, `places.py`, `sheets.py`, `compose.py`, `photolook.py`, `boundary.py` | new | Testing, below |

## Testing along the way

### Baseline

- **The pipeline reads the 20261130 survey issue** (uncommitted until Phase 0 step 2). `terrain3/sources.py` accepts the `ZaznamObjektuRefV` records in DI (regex `ZaznamObjektu\w*`, sources.py:78), ZPS table names `Category#Subcategory#<code>_Name` (`code_of`), empty `gpkg_contents` bounds (`bounds_of` computes them from the geometries) and the `TypDopravniStavbyNeboPlochy` column (`sort_of`), and calls osmium by name. `packages.json` holds 114 packages with 0 null bounds (measured). Also uncommitted: the empty-land fix in `build.py` and `imagecodecs` for `ipr_lidar.py`.
- **Risk:** the V1 map pipeline's own readers (`dtm.py`, `di_tracks.py`, `dtm_heights.py`) were not checked against the new issue. Before any base-map rebuild on it, run them on one district and compare per-tile counts with the `praha_now` build.
- **`station-1130.json.gz`** was rebuilt from the new issue (measured against the old `station.json.gz`): survey lines and areas identical (same ids and geometry); LiDAR identical to 0.1 mm; rail axes 431, unchanged; tram axes 169 → 299, with 9 old axis ids gone.
- **Baselines, frozen with `area.py --json`, are measurements, not bars:**
  - **B0:** today's code on `station.json.gz`: 18 clean, 27 with none on streets or tracks, 52 track, 1,302 street, 5,992 footpath (5,994 when a few on-limit faults flip), 56 platform edge;
  - **B1:** today's code on `station-1130.json.gz` (`--records station-1130`), measured: 18, 27, 52 track, **1,258 street**, **5,994 footpath**, 56 platform edge;
  - **B1′:** B1 in the tile frame, from Phase 1.

  Each holds per-square witnesses, the commit, the dirty hash, input hashes and the code stamp. They show how far the bar is: R1 needs 52 track and 1,258 street faults gone, so the station street work (the continuation notes' "Next 1") is on the critical path.
- **`report.json` per tile**, with per-feature attributes as 3DBAG keeps them ([P14](#prior-art-outside-the-project)):
  - `status`: ok / faults / fallback / refused / crashed / seam-conflict / uncovered. A crash keeps its traceback and is never counted as a refusal;
  - counts by kind;
  - `problems[]`: a stable rule id (as qc-opendrive does, [P13](#prior-art-outside-the-project)), signature (route base id, check, station rounded to 1 m, x and y rounded to 0.5 m), x, y, z, value, limit, and `on_limit` = |value − limit| < 1 mm;
  - per route, wall and tile: RMSE and p95 against the trusted survey and LiDAR, `trust` ∈ {open, deck, roof, tunnel, building, set-aside-survey}, its rule ids, and one `ok` flag;
  - `ms` per stage, triangles, bytes, pins used, LiDAR reads by purpose, provenance. The scheduler orders tiles heaviest first by the last run's `ms`.
- **`diff.py BASE RUN`:**
  - reports new, fixed, moved (≤ 2 m), worse, and on-limit flips separately, by rule id;
  - per tile, the symmetric Hausdorff, RMS and maximum distance between the two meshes ([P16](#prior-art-outside-the-project)), so the places whose geometry changed get new sheets;
  - writes a worklist sorted crash > seam conflict > slit > clearance or order > track > street > fallback > footpath, with `?at=lat,lon` links;
  - exits 1 on any new crash, seam conflict, slit or blind read. That exit code is the gate.

### Seam and locality checks

`terrain3_compare/seams.py` runs on a region's merged meshes. For each interior tile edge it reports:

- **(a)** each tile's edge vertex list against the record: equal as sorted int-mm lists, or the mismatches;
- **(b)** floors every 0.25 m, 1 mm either side of the edge: floor counts equal, every |Δz| ≤ 0.001 m;
- **(c)** validity, as val3dity and trimesh check it ([P8](#prior-art-outside-the-project)): triangle edges keyed by rounded 1 mm vertex pairs; every edge used once, away from the region rim and atlas openings, is a slit (length, xy); degenerate faces; connected components per floor tag;
- **(d)** deck ends: the second difference and the deviation from the solved profile within ±5 m of each support change, as in the gate above;
- **(e)** land conformity: the largest |own − fixed| at halo nodes before fixing, the largest slope change within 5 m of an edge, and an assertion that every edge vertex's height after fixing equals the record;
- **(f)** extras: rails, bed and paint end within 1 mm of the edge station on both sides; one tread phase per flight; 0 rim risers on edge segments; normals at shared vertices within 1°;
- **(g)** Faces: 0 walls along tile edges;
- **seam stress:** the pre-rounding |Δ| of matched tags;
- **seam walls:** classified as "at a surveyed line or structure" (within 1 m of a survey line, area edge or chain end) or "artificial". Artificial walls must be 0.

Each metric reports its maximum and the full list over its limit, not only a percentile.

As built (26 December 2026), these rules are more exact than the list above:

- (a) is judged on each piece of the edge between two record vertices, at both its ends, because one surface can have two heights at a vertex. The tile that wrote the record matches it to the millimetre. The later tile matches every floor and ceiling it shares with the record; anything else must be closed by a wall.
- (b) also fails where neither tile has a floor on the edge: both stop short of it.
- (b) and (g) take a reference, the one-go shell: the block's mesh made in one piece and cut into tiles. A floor on one side only passes if walls close it and the reference has the same. (g) fails on a wall that the reference lacks. Without a reference, any one-sided floor and any artificial wall fails. Neither rule sees two tiles that agree with each other but not with the reference: comparing the triangles does.
- (e) fails over 0.10 m per m within 10 m of an edge. That limit is frozen.

`terrain3_compare/measures.py` measures a run's kept full solves tile by tile: open land over 1 m off LiDAR, and pairs of levels in one patch. It leaves out land under a floor or roof of the solve itself, where LiDAR has the deck. `terrain3_compare/gate.py BEFORE AFTER --rule same` then judges one run against another: strata and regions, new and gone clusters by name, land, route status in metres, photo mesh and folds. Land that is newly over 1 m off, or over 1 m worse, needs a name from 4 m2 on even where its tile gains nothing in all; land that loses every floor always does. `--rule grid --second F2` is the rule for a run that moves the solver's grid. A part that was not run leaves the verdict open; it never passes, also where neither run has it. What the build tells of a route (`fallback`, `blind`, solid under a deck) is a label, not a measured fault: it is matched within its tile and listed under its own heading. An old fault without a measure (no floor at all) does not excuse a new measured one beside it. What is new in a tile that two sets share is named once. A new stretch that fell back over 5 m from the old ones is named even where its route had a label in that tile, and a run told of whole routes is refused against one told of stretches (`verify_scope.py` refuses it too). So is a stretch that grew by over 0.1 m onto ground over 1 m from the old one; a stretch that ended elsewhere does not pay for it. Every report says which checker made it (`"checker"`: a hash of `expect.py`, `oracle.py`, `verdict.py`, `sources.py` and `area.py`, whatever their line ends); the gate refuses runs of two checkers, a run judged by several, and one that does not say. After a change of the checker the reference is judged again from its kept solves, without solving: `python -m terrain3_compare.measures SOLVES OUT --reports FOLDER`. (`verify_scope.py` is there to compare two checkers, and does not refuse them.) The build draws no walk two storeys down or more, told once in each tile with its metres. Where the map gives its storey (`level`), it is of the class that stays undrawn for now, as are metro tracks and platforms (`"undrawn"` in a report, `expect.postponed`; owner, U15): in no count and no fault. The gate still names one whose floor fitted it and does no longer, and one that was judged and is only listed. The work on the metro stations has to take what it builds out of that list; a listed walk that has a floor is counted. Where only its `layer` says that it is deep it may be a tunnel through a hill: that is the label `absent`, and a fault.

The rule is always said on the command line. `--rule same` is for a change that is to move nothing, beside the landing gate that asks for equal meshes byte by byte. `--rule floors --nearer NEARER.json` is for a change that moves floors, and is the owner's decision of 27 December 2026. It has two parts. Track and streets are strict: every new or grown measured fault over 0.5 m, and every new or longer stretch that fell back, is fixed or accepted by name with a picture, and nothing gone pays for it. The decision gives no size for "grown": a fault that is over 0.05 m more off than its route was within 5 m fails until it is named, one that grew by less leaves the verdict open, and one that only moved within 5 m is listed. Footpaths and land are weighed by size: each must be nearer the photo mesh over more m² than it is further from it, and its area over 1 m off must not grow, off the photo mesh or, for open land, off LiDAR; every new footpath fault over 1 m is still named. Gains on a deck, a street or a track are never set against a loss on a footpath or land. What the decision does not speak of leaves the verdict open, with names: a deck, street or track that the photo mesh has over 0.5 m worse, a footpath's fault that grew, a platform edge's new or grown fault, other new labels, track or street newly not drawn or no longer told of at all, and moved tiles where no photo mesh is. `terrain3_compare/photo_nearer.py BEFORE AFTER NEARER.json` makes the areas. The top floors it reads are drawn by `photo_nearer.py draw SOLVES FLOORS`, which writes beside each tile's floors of which mesh they are; floors of another mesh than the run's report, or that do not say, are refused. An acceptance holds the size it was given for (`"size"`, under every rule): what is larger later is asked for again. The judge sees only the highest floor: tunnels, floors under a deck and most of what lies under a building's outline are told as "cannot be judged".

**TODO, review again: streets mapped below ground (`corridors.lows`).** The owner accepted this change by name on 27 December 2026, over a gate that said FAIL (rule "floors", 161 tuning tiles), on the condition that it is reviewed again. It is not settled. To look at:

| Place | What is wrong | State |
| --- | --- | --- |
| 60_63, the car park's pavement, at its upper and its lower level (near 50.0840, 14.4347) | **Seen by the owner in the pictures:** part of it is not flat and should be, at both levels. In the solve, land there climbs by metres within a few metres, with and without this change. The pavement strip between the ramp and Wilsonova (near 50.0842, 14.4352) climbs in the same way: to be looked at too | to fix |
| 60_63, `OSM/w1393474695`, the bridge beside the ramp (50.0841, 14.4351) | The deck is there for about its first 14 m, then ends in a 3 m drop: the floor is 3.05 m under the route (2.94 m before) | accepted by name; the deck was missing before, to fix |
| 60_63, `OSM/w1393474699`, the underpass | Told as up to 4.49 m off: the checker holds it to the edges of the deck over it, which the survey files at level 0 | accepted by name; the checker is to be fixed |
| 60_63, `OSM/w133626208` and `OSM/w202220819` | Faults of 0.77 and 0.76 m that grew by under 0.05 m | accepted |
| 60_63, three places worse by the photo mesh | 14 m² of street 2.5 m off (50.0840, 14.4350), 6 m² of deck 1.9 m off (50.0840, 14.4348), 4 m² of street 7.4 m off (50.0848, 14.4357; part of a 16 m² lump) | accepted, to fix |
| 55_59, `OSM/w1297337246` (50.0769, 14.4188) | About 63 m² of roof 5 m over a courtyard that is open: the survey has a building outline there. The checker says nothing of it | accepted, to fix |
| 55_59, `OSM/w1239621172` | A footpath with 0.40 m of room beside that roof, 2.20 m needed | accepted |
| 39_70 and 60_73 | Moved where no photo mesh is, so not judged by it | accepted |
| Census area over 1 m off the photo mesh | Footpaths +0.4 m², land +1.4 m²; within the 4 m² the owner allows, which `gate.py` does not know yet | accepted |

Also open: a garage under a paved lot, joined at a street's node, is still read as open; and two windows can judge a long way differently where only one of them holds the open street it starts from.

Locality tests:

| Test | Compares | Must hold |
| --- | --- | --- |
| Atlas locality | local box products at h = 450 m against 600 m | identical bytes, after normalisation, for every product inside the box |
| Box border | two neighbouring boxes' products | agree on a 450 m band each side of their shared border |
| Grow | region against the same region plus one ring | interior tile payloads byte-identical |
| Transport margin | one tile solved with 300 against 450 m, after the robust-weight and station fixes | rail 1 mm; road and land limits set from the Lane S rerun (today's converged spread is 1.6–5 cm on roads, so the old 2 cm road limit was shown false); maximum and list |
| Order | colouring shifted by one tile (i + 1) | transport within 1 cm, land within 5 cm; maximum and list |

### The checker

- `oracle.py` and `expect.judge` run per tile with neighbour meshes within 20 m. Faults are counted in the core only.
- The checker imports nothing from the solver. Old and new solvers are always judged by the same checker.
- **Exact speedups in the checker (performance batch 1).** `Across._pairs` asks the prepared room whether it covers the segment (`covers`, not `covered_by`); `expect.evidence.known` makes its unions once per evaluation (`expect.Once`); `oracle.Mesh.heights_many` reads the floors under a route's points and wheels in one batch (`expect.ride` and `oracle.supported` require it: no quiet per-point fallback), `crossing` takes all segment pairs at once and `check` makes a route's boxes once. Reports are byte-identical; with the unread short cut in the reading the region judge took 0.53× the CPU on 96 tiles (measured on the prototypes). The old per-wheel `supported` and pair-by-pair `crossing` are kept test-only in `pipeline/terrain3_reference.py`; `Mesh.heights` is still what the rest of the checker reads point by point, and the reference for `heights_many`.
- **Cause A** (the census's largest street cause, about 40–77 % of clusters): the solver keeps survey edges up to about 0.9 m off LiDAR, while the checker accepts an edge only within 1 m of LiDAR and otherwise uses the nearest LiDAR cell, so they settle a disagreement in opposite ways. The fix:
  - the survey verdict (in scope or set aside, never by LiDAR offset) is an input product; the checker reads it as data and still imports nothing from the solver;
  - on an in-scope line the checker takes the survey as the truth at any offset, instead of the nearest LiDAR cell; a set-aside line is never used as truth, and is listed with its reason;
  - the checker change is frozen first, then the solver change, and each one's removed faults are reported separately;
  - held-out survey points come only from in-scope lines.
- The 56 station squares stay the yardstick: region output is clipped to each square's box and compared with B1′ per kind, as a measurement.
- New `Real` tests run R1 through `city.py` and assert seam 0, slits 0, blind reads 0 and mask coverage complete; fault counts are reported.
- **Profile rules** per route, cheap and per vertex (Esri, [P15](#prior-art-outside-the-project)): adjacent-step, monotonic over short windows (stairs excepted), and different z at crossings matching the atlas level order.
- **Report-only plausibility checks** ([P17](#prior-art-outside-the-project)): rail vertical curvature piecewise constant (grades plus curves; a wiggle is a fitting artefact); road grade against 10 % at 50 km/h scaled by speed. Not pass bars until checked on Prague's own values.

### The bar: a region passes when

This is the owner's absolute bar. It replaces every "≤ B1′" criterion.

| Kind | Bar |
| --- | --- |
| Tracks | 0 unexplained faults (on-limit included), 0 `fallback` routes; `unsurveyed` service track is not a fault |
| Streets | 0 unexplained faults (on-limit included), 0 `fallback` routes |
| Footpaths | **Accepted (U19):** ≤ 1 fault cluster (faults within 5 m of each other on one way) per km of footpath; none over 2× its limit; none on a stair, crossing, deck end or entrance |
| Decks | within 0.5 m of the photo mesh on ≥ 95 % of their length, where the mesh sees the deck top |
| Photo mesh, open floors | **Accepted:** on streets and tracks open to the sky, \|bias\| ≤ 0.10 m, median \|d\| ≤ 0.15 m, p95 ≤ 0.5 m, with the vehicle band left out on streets, footpaths and other open ground (owner, 25 December; below). Floor-above-mesh area (floor more than 0.5 m over the mesh) near zero, reported in m² and as clusters |
| Seams | (a)-(g) exact, 0 seam conflicts, 0 artificial walls, 0 blind reads, mask coverage complete |
| Tiles | 0 crashed, 0 refused |
| Boundary (rollout regions) | the boundary check passes on every segment |
| Every fault | fixed, or listed in the region's ledger under a class the owner has accepted: source error (e.g. *survey line set aside*), checker false positive (with a checker fix and test), or another accepted class. Each class is checked on a seeded imagery sample, not witness by witness |
| Visual | two reviewers give 0 `fail`; the owner has seen the region's checkpoint sheets |

### Per-class criteria

On top of the bar, tied to surveyed evidence:

| Class | Criterion |
| --- | --- |
| Quays and banks | as in [Water](#water-banks-only) |
| Decks | the photo-mesh bar; within 0.15 m of offset-corrected barrier evidence once U4 switches it on; deck ends pass the second-difference gate and make no kerb or wall in `compile_`; both ends pinned; valley streets never lifted toward the deck |
| Stairs | 100 % of flights in the direction of `030102` heights; rises 0.12-0.20 m; ≤ 0.05 m step in the metre before and after; one tread phase per flight |
| Walls | every sheer face on a surveyed wall, wall-boundary or terrain-edge line, ending at returns or openings; 0 unsupported steps; 0 walls in reserved route volumes; 0 walls on tile edges |
| Open land | against open LiDAR (> 1 m from walls, readable by the mask): \|bias\| ≤ 0.05 m, median \|error\| ≤ 0.15 m, p95 ≤ 0.5 m. Bias is reported apart from spread, since DMR 5G's own error is 0.18 m ([P7](#prior-art-outside-the-project)) and only a bias shows a systematic offset |
| Survey checkpoints | a seeded 10 % of ZPS transport-edge (in-scope lines only) and DI rail-axis vertices is held out of the fit. At each, w = (z_solved − z_survey) / √(σ²_solved + σ²_survey), σ_solved from `fit.solve`'s covariance plus a model term ([P4](#prior-art-outside-the-project)). Faults: \|w\| > 3.29 (0.1 %) |
| Portals | within 5 m of surveyed portal areas `006003` |
| Rail | within 0.02 m of DI where exposed; turnouts pass the deck-end gate |
| Passages | every footpath or street under a survey building area or covered courtyard keeps its opening: 0 render triangles in the reserved volume, walked both ways |
| Building bases | **Rule before CP3 (U16):** a building's base is the lowest solved floor along its outline; an entrance more than 0.20 m above its floor gets steps, and one below it is a fault |

### The photo mesh as judge

- **Source.** IPR's public 2023 mesh (`photomesh.MESH`, an ArcGIS SceneServer layer). Only nodes over the test regions (target tiles plus 50 m) are fetched, at level 16, by `photomesh.fetch_all` (12 workers), into the main checkout's `pipeline/.cache/mesh/`, which every worktree reads. Phase 0 fetches R1 and R2; the rest before Phase 4. Size per region is measured on R1 (U20).
- **Numbers per region** (`terrain3_compare/photo.py`, extended): per 0.25 m cell of a floor open to the sky, the signed vertical distance d from the V3 floor to the mesh top, as a cloud-to-mesh distance ([P9](#prior-art-outside-the-project)). The mesh is the top of everything (trees, cars, parapets), so cells under trees or with mesh points more than 2 m above the floor are dropped, and medians and shares are read, not extremes. Reported per class (streets, tracks, footpaths, decks, open land): bias, median |d|, p95, the share over 0.5 m, and the worst 20 places for sheets.
- **The vehicle band (owner, 25 December).** IPR's 2023 mesh has the parked cars in it: on open streets, footpaths and other open ground (`photo.VEHICLE_CLASSES`), cells where the mesh stands 0.8–2.0 m above the floor (`VEHICLE_LOW`, `VEHICLE_HIGH`) are left out of bias, median, p95 and the share over 0.5 m, and their area is reported as "vehicle band dropped m2" beside the p95 with them. Decks and rail beds keep every cell. The band also hides a floor 0.8–2 m too low under no car (pinned by a test); the dropped area is how a reader sees it. Nothing changes for a floor above the mesh.
- **Floor above the mesh.** Per class, the area where the floor is more than 0.5 m above the mesh (`FLOOR_ABOVE`), which no car, tree or roof explains: m² in all and clusters of 2 m² or more with their place (`photo.above_clusters`: a 2 m grid, a grid cell counts with 0.5 m² over, one-cell gaps closed). The owner wants it near zero on the open floors.
- **Decks:** per 0.5 m station on each deck's running line, |d| ≤ 0.5 m on ≥ 95 % of the length.
- **Not a judge of in-scope survey lines.** The mesh is from 2023, like the LiDAR, so where the floor follows an in-scope survey line it never moves the line. Those cells are reported apart in the open-floor numbers. Whether they count toward the open-floor bar is still open (asked at G3).
- **An option for the checker, off by default: judge between survey and LiDAR on open streets.** See the next section, "photo".
- **It blocks Phase 4.** No hard region passes without its photo-mesh numbers.
- Places the mesh can't see (under decks, in bores, subway floors) are marked **unverified** and listed, as AGENTS.md asks.

### Where the survey and LiDAR disagree on an open street

**Owner, 28 December 2026:** where they are over 0.35 m apart on an open street, the street passes if it is at either height, and the disputed metres are listed apart. It is one switch of the checker, `TERRAIN3_DISPUTED` (`terrain3/by_photo.py`):

| Setting | A street in dispute passes at a point where it is |
|---|---|
| `survey` | within 0.35 m of the survey |
| `either` (default) | within 0.35 m of the survey or of LiDAR |
| `photo` | within 0.35 m of the one the photo mesh has the ground at; of the survey where the mesh doesn't say |

- **What is in dispute:** points of streets on open ground whose height is the survey's. LiDAR is not read under cover, nor (with `either`) where its nine cells differ by 0.8 m or more, as elsewhere in the checker.
- **Nothing else changes with `either`.** The street is ridden by the survey's heights as before, so its steps, missing floors and clearances are told as with `survey`; only "off its height" can go, and only where the floor is at LiDAR's height. A floor between the two and near neither is told.
- **A step is not hidden by changing source.** Where a street goes from one height to the other steeper than the survey verdict lets a street climb (0.3 of the way plus 0.05 m) and neither source does, the points there stay faults. A source speaks only where a surveyed edge gives the height of open ground: next to a bridge, neither LiDAR under it nor the evidence's own change of source excuses a step. Every change of source is listed in the report, steep or not.
- **It is listed, never silent.** Each tile's report has `disputed`: the setting, the metres at the survey's height, at LiDAR's and at neither, and the ways. The setting is part of the checker's name, so gate.py refuses to compare runs judged by different ones.
- **`photo` is kept for later,** after specific spots have been judged (owner). The mesh must have flat ground 5 m across within 0.15 m of one height, with the other at least 0.2 m further off; a car, a crown, a hole or no mesh in the cache leaves the survey's height, told as undecided. On the region tiles in tuning the mesh lies on LiDAR almost everywhere, so it makes LiDAR win; the two may come from one campaign, both are from 2023, and neither can show a street rebuilt since.
- The solver still takes the survey, and reads neither the switch nor the mesh.

### Contact sheets and review

- **`places.py` writes `places.json`** from the store and the atlas, never from site code. Each region's frozen witness list holds:
  - the 10 worst seams by (b)-(g);
  - every tile corner where at least 3 floors meet (up to 10);
  - every deck end (up to 10 per region), every portal, every stair top and foot (up to 10);
  - every bank and quay crossing;
  - every covered passage and every closed chain (loop or roundabout), up to 5 each;
  - every route crossing a rollout boundary;
  - the prior-art hard places inside the region (from `fixtures/terrain3_sites.json`);
  - 10 seeded random points, the 5 worst problem clusters and the 5 worst photo-mesh places of the run.
- **`sheets.py`** writes `t.look` scripts in batches of 20. Each place gets top at 100 m (readability), high, third person, close, and four eye-height corners at 1.6 m. **Each seam witness** also gets a view along the edge at 1.6 m and a top view at 30 m, both with and without the edge line drawn. `t.look` returns its actual camera poses (eye, target, fov) as JSON. Each batch runs on the V3 overlay and once with `?nosolved` (V1, `praha_now`, 2 Dec, `007be940`). Base rows are cached by (pose, map build). Sessions go through `game-lock`.
- **`photolook.py`** renders the cached photo-mesh nodes at the same poses with a static three.js page on the Arc. It takes no game lock and runs at most 2 at a time.
- **`compose.py`** builds one JPEG per place to `screenshots/terrain3/<run>/`: rows V3, V1, photo mesh; the caption gives stratum, status, nearby problems, and seam, slit, deck-end and photo-mesh metrics; problem witnesses are drawn as markers.
- **Image regression.** Each view is diffed against its last accepted image with FLIP or pixelmatch ([P16](#prior-art-outside-the-project)); thresholds are fitted from two runs of an unchanged build; a black frame is retried once in a fresh session. Unchanged views skip review.
- **Reviewer agents** judge images with a fixed rubric and return JSON per place: `top_readable` and `eye_realism` (pass / minor / fail); `vs_imagery` (agrees / disagrees / unverifiable); `defects[]` from fixed categories (step, slit, white wedge, wall across opening, missing wall, floating object, seam shading, straight line on the tile grid, inconsistent deck height, inconsistent abutment, vegetation as ground, land through water) with the view each appears in; `what_above_below`. Gate sheets get two reviewers, and their disagreement rate is reported.
- **A browser agent** checks Google Maps 3D and Street View wherever the photo mesh is blind or reviewers disagree, and says what runs above and below each crossing.
- **Walks and drives.** `traverse.py --part` walks and drives every route that crosses a tile edge, deck end, portal or rollout boundary in the region, both ways. It records `offHeight` (≤ 0.2 m), levels, peak step (≤ 0.25 m), `drawn` on every tile, and console errors. **Repeat rule:** a failing traverse is rerun once in a fresh session; failing twice is a fault; passing on the rerun is logged as flaky, and more than 5 % flaky traverses in a run fails the harness, not the terrain.

### Sampling

- **Development set:** R1 and the hard regions below.
- **Holdout.** 200 tiles drawn with a fixed seed from the 6,044 solvable tiles, disjoint from every region, stratified: dense centre 30, residential 30, suburban 30, rail 25, tram on structures 15, river and streams 20, steep slopes and stairs 20, forest and fields 15, coverage edge 15. Frozen in `fixtures/terrain3_holdout.json` **before** any tuning on the hard regions, never tuned on, judged from CP4 on against the same absolute bar, per stratum. Every failure is a general class for the worklist, never a site fix.
- **Visual review of the holdout** samples *places* within tiles: about 96 per stratum gives ±10 % at 95 % ([P15](#prior-art-outside-the-project)). Each stratum's pass rate is reported with a Wilson interval; a stratum fails only when the interval excludes the bar; a retest draws a fresh sample.
- **Inner loop after any solver change:**
  1. R1 (64 targets, est. 20-45 min wall: see [Using the machine](#using-the-machine));
  2. the regions it touched;
  3. `diff.py`;
  4. sheets only for places whose metrics or meshes changed (about 30, about 5 min).

  R1 must pass again after every change. Unchanged tiles cost nothing (content keys).

## The order of work

Hardest areas come first, but the premises are tested before anything is built, the bar work comes before the atlas is frozen, and the seam mechanics are proven on R1 before anything is widened. Every phase ends with a Fable review of the checkpoint results and of the next phase's plan, and the owner sees the results at CPS, G3, CP3 and each rollout.

**Test regions.** Tile indices were checked with pyproj and OSM. The ranges are target tiles; the scheduler adds the closure.

| Region | Targets | Why it is hard |
| --- | --- | --- |
| R1 Station | i 58-65, j 59-66 (64) | the 56 squares, Wilsonova (60_62), platforms, Seifertova, Italská, Vinohrady tunnels, Florenc edge, Wilsonova's court |
| R2 River | i 52-55, j 54-61 (32) | Smíchov crossing (53_55), Výtoň rail bridge (54_55), turning stair (53_56), Rašínovo nábřeží and the Palackého pit (54_58), náplavka, Dětský ostrov (52-53 × 59-61), the weir at 50.0745 |
| R3 Nusle-Vyšehrad | i 57-62, j 49-57 (54) | Nuselský most (59_53 to 59_56, about 40 m over the valley, metro in the girder), Vyšehrad ramparts (59_53), Z16 (59_56), Na Veselí under 5. května (61_49, 61_50, 62_50 to 62_52) |
| R4 Malá Strana | i 50-53, j 64-67 (16) | Thunovská (51_65), Chotkova hairpin (52_66), Old Castle Stairs, courtyard passages |
| R5 Radlická-Strahov | i 48-51, j 55-58 (16) | Radlická fork, Kartouzská ramp (50_57), Mozartova, Strahov south portals |
| R6 Karlín-Štvanice | i 61-64, j 65-69 (20) | Negrelli viaduct (62_65 to 62_69), Florenc (63_65), Karlín turnout (62_65), Hlávkův most over Štvanice (61_67 to 61_69) |
| R7 Libeň-Vysočany | i 72-75, j 70-73 (16) | the railway cutting site (73_72), Balabenka (74_71), Vysočany cutting |
| R8 Malešice | i 81-83, j 52-54 (9) | yard under the Štěrboholská flyover (82_53), the 9.5 m tile-level history |
| R9 Survey edge | conditional on U14 | With DMR 5G: i 117-119, j 84-86 (the D10 north-east of Satalice, 118_85, 31 % LiDAR) and i 6-8, j 62-64 (7_63). Without it: a coverage-edge boundary chosen by `regions.py`, testing skirts |
| R10 Control | i 86-88, j 38-40 (9) | Jižní Město: size and cost of a plain housing estate |
| R11 Troja-Bubeneč-Holešovice | i 58-61, j 71-78 (32) | Blanka ends, the Bubenečský tunnel ramp (59_76), Bubny (61_71), the Holešovice bridge (61_74) |
| R12 Southern flyovers | i 72-76, j 41-44 (20) and i 66-68, j 41-43 (9) | 5. května over Ryšavého (73_43, 75_42) and Jižní spojka (67_42): upper lanes that leave before the deck |
| R13 Barrandov | i 51-53, j 41-45 (15) | Barrandovský most and the Barrandov tram ramp (52_41 to 52_45) |
| R14 Brusnice | i 44-46, j 64-66 (9) | Blanka west, where tunnel faces cross streets (45_65) |
| R15 Old Town embankment | i 55-57, j 66-68 (9) | Staroměstská náplavka (56_67), the known one-tile wall seam |
| R16 Výstavní | 3 × 3 round the portal, located from OSM when the fixture is written | the sealed-portal class (the continuation notes' Next 5) |

Loops and roundabouts, and covered courtyard passages, are classes rather than places: `places.py` lists them in every region.

### Phase S: spikes on today's code (CPS)

Run on 22 December 2026, before splitting `build.py` or writing atlas code, on today's code with the 20261130 survey issue. Code is in `terrain3/spikes/`, seeds in `fixtures/terrain3_spikes.json`, the write-up in `docs/evidence/terrain-v3/spikes-cps.md` (local). Verdicts are strict, as Fable's review and the close-out critic read them. No place was checked against imagery: Google 3D does not render in this machine's browser pane, Street View gives only thumbnails, and the photo mesh is not cached yet. Every place below is **unverified**.

| Spike | Ran | Criteria (confirm / change / kill) | Result, measured | Verdict |
| --- | --- | --- | --- | --- |
| (a) Decision reach | 20 seeded centres at 150-600 m (108 windows); 8 centres again at 300-750 m with and without a global station grid (96 windows) | confirm: ≥ 18 of 20 settle every local decision by 450 m; change: support or walls differ 450↔600 at > 2 centres; kill: > 5 of 20 never settle by 600 m | 8 of 20 differ 450↔600 (support at 4, walls or wall/kerb at 6). 5 of 20 still differ 600↔750 on today's station phase; 4 hard centres have no 600 m result. With global stations only 3 differ: one 0.5 m support point at a chain-cut tie-break (52_43) and wall/kerb at 61_74 and 56_65, all steps of 0.32-0.46 m against the 0.35 m threshold. Faces walls settled at 150 m in the first, tolerant pass (not rerun under global stations) | **Change.** Halo at least 450 m (a measured lower bound), conditional on global stations, atlas chains and wall/kerb by line kind (not yet implemented). Kill not met, narrowly |
| (b) Pinned transport | `fit.solve(fixed=)` with exact elimination; 2×2 blocks at Wilsonova and the platforms edge, pinned and joint; grow test | confirm: 0 Infeasible, edges ≤ 1 mm, pinned within 1 cm road / 2 mm rail of joint; change: Infeasible at a crossing, or over 5 cm; kill: Infeasible on > 1 in 4 edges, or a post-solve decision can't be made window-free | 0 of 7 Infeasible with the plan on tile + 90 m (1 of 7 with the plan cut to the tile). Edges: 56 of 58 within 0.21 mm, 2 at 1.35 and 3.28 mm (unexplained, U22). Roads: 16 of 103 routes over 1 cm, 6 over 5 cm, max 0.247 m; rail 1.55 mm. Cause: the robust reweighting is cut off at 15 turns, and shared-surface rows and LiDAR stations depend on the window; converged, the spread is still 1.6-5 cm. All post-solve decisions but `two` are expressible from the atlas | **Change, not killed.** b and the anchor stand; robust weights, shared rows and stations change |
| (c) Breadth census | 300 seeded fully covered tiles, stratified as the holdout | confirm: crashes plus refusals ≤ 10 % in ≤ 10 classes, median ≤ 90 s per tile at today's margin; change: more classes, cost over 2×, payload p50 over 1 MB | 47 of 300 (15.7 %) in about 13 classes; 27 of 108 reach windows refused at design margins. Cost 24.7 s median at 90 m; 83 s at 450 m; 161-247 s per tile for a full solve at 300 m. Payload p50 0.72 MB, p90 1.02 MB; 4.19 GB stratum-weighted | **Change.** The census work moves ahead of the atlas (Phase 0) |

- **Distance from the bar** (253 solved tiles, fault lists capped, so lower bounds): streets 1.6 clusters per km listed (about 2.6 est.), footpaths 1.5 listed (about 3.7 est.), track 45 clusters on 14 tiles; about 78 of 253 tiles meet all three bars. Two general causes dominate: **Cause A**, survey against LiDAR settled in opposite ways by solver and checker (about 40-77 % of street clusters), and **Cause B**, footpaths drawn on the wall or kerb line with no width or level of their own (about 275 of 411 footpath clusters).
- **Close-out measurements:** the robust weights at the 61_62 bump (one fixed point, truncated at 15 turns, triggered by the shared rows with Kunětická; the survey/LiDAR conflict under it is real, see [Decisions](#decisions)); reach at 750 m (above); land differences classified (79 % LiDAR-blind; caused by the Faces partition, land-edge rows and `sure`, not by the halo; a 20 m halo is exact to 2.3 cm with window-free inputs).
- **Sheets:** seven, of the largest differences, in the session scratchpad (`cps/sheets/`, with `index.md`). The Wilsonova Infeasible sheet is missing: its pickle was overwritten; rerun B_60_63 with plan = 0 (about 1 min).
- **CPS status: open.** Done: the three results with their numbers, Fable's review, the close-out, and this plan update. Left: the Wilsonova Infeasible sheet, and the owner seeing the summary.

### Phase 0: the bar first (G1-G3), then the atlas pass order

Fable's recommended order. The bar, not seams, is the long pole, so this work comes before the atlas interface is frozen (owner). Each step is diffed on the census and the 56 squares; each gate gets a Fable review.

1. **Close CPS:** the Wilsonova Infeasible sheet; the owner sees the summary.
2. **Baselines and the judge.**
   - Commit everything the baselines run on, so they are frozen on known code: the reader fixes, the empty-land fix, `imagecodecs`, the spike code (`terrain3/spikes/`), `fit.solve(fixed=)`, the `solid.py` change, the fixtures (`terrain3_spikes.json`, `terrain3_sites.json`) and this plan.
   - `area.py --json`; freeze B0 and B1 with the fault lists uncapped and blind DI corridors counted.
   - Rerun the 300 census tiles with uncapped fault lists (about 2 CPU-h, est.): the baseline G2 and G3 are measured against.
   - `report.json`, `diff.py`, `fixtures/terrain3_regions.json`, and `gpu-flags.mjs --force_high_performance_gpu`.
   - Fetch the photo mesh for R1 and R2 (owner: fetch for regions) and write R1's photo-mesh numbers for V1, the first measurement of the judge.
   - Check Italská/Kunětická, A_60_62 and Wilsonova against the fetched mesh. At Italská it settles scope only (does ZPS/100021868579's vertex sit on a structure?), never the height of an in-scope line.
   - Run the cheap measurements U2-U4.
   - **Gate G0:** B0 reproduces its counts (18, 27, 52 track, 1,302 street, 5,992 or 5,994 footpath, 56 platform edge), and the test suite passes (only the expected failure, 0 skipped).
   - **Done 22 December (commit 285569819). G0 passed:** B0 and B1 refrozen on the clean commit in `.cache/terrain3/baselines/` reproduce their counts exactly (B0 clusters: 15 track, 76 street, 204 footpath; 0.59, 3.89 and 7.27 per km); 77 tests, 1 expected failure. The uncapped census (`census/uncapped/`, 7 min on 20 workers) repeats the first run's status on all 300 tiles: 71 clean, 182 with faults, 37 crashed, 10 refused. Its clusters, the G2 and G3 baseline: track 71 (1.44 per km), street 480 (1.75), footpath 521 (1.95). Worst strata: streets on steep slopes and stairs 3.2 per km, track by the river 3.08, footpaths by rail 3.84. Photo mesh fetched for R1 and R2 (geometry only, 1.5 GB). V1 in R1 against it: open streets bias −0.01 m and median 0.03 m, but p95 1.06 m (vehicles under 2 m need filtering before p95 can be a bar); decks within 0.5 m on 72.6 % of cells. Still to build: the deck bar per 0.5 m station along each running line, R2's numbers, `on_limit` and the `fallback`/`unsurveyed` statuses in `report.json`.
3. **Input hygiene.**
   - First: the sanitising reader (polygon repair at read time, DI slivers and duplicates, no corridor shorter than 2·JOIN) and per-route refusal (`fallback` / `unsurveyed`) in place of the window abort.
   - Track classes: running, service, covered, tunnel. Service track is `unsurveyed`, drawn from open LiDAR; running track 5-11 m off its axis is a `fallback`.
   - The `trace`/`classify` fencepost: traced spans from the same support run.
   - No silent blind-corridor drop; the empty-window guard.
   - DI tram axes that repeat an existing axis within 0.2 m (U2: 139 in the station box in the November issue) are merged into one, keeping the heights.
   - Class-count checks in `objects_in`: a package raises if it yields 0 objects of a class present in every district, or 0 objects in all. Classes absent from whole districts (tram axes, portals, crash barriers, water) are checked only as city totals.
   - **Gate G1:** rerun the 300 census tiles (the 47 known failures among them), 100 fresh tiles and about 60 tiles at a 300 m margin. The rate is taken over the 400 tiles at 90 m (the 300 and the fresh 100), not over the 47: crashes plus refusals ≤ 10 % in ≤ 10 classes. The 47 are reported apart, each fixed or in a named class.
   - **Done 23 December, after four fix rounds, each verified by Fable. G1 passed: 14 of 400 (3.5 %) in 5 classes.**
     - The classes: more than 3 fallbacks in a window (61_72, 67_50, 68_50, 116_79); a road stretch with no height at either end (51_17, 59_76, 50_31, 46_62, 50_68); a road with too few heights once LiDAR under its roof is masked (76_39, 79_67, 104_73); two crashes, an empty interpolation after the solve (112_78) and a GEOS TopologyException in `build.voronoi` (53_71). Of the 47 known failures, 41 are fixed and the rest are in these classes.
     - Built: the sanitising reader (`sources.clean`, `city()` class counts), per-route status (`fallback`, `unsurveyed`, `not drawn`, with metres; MOST = 3 fallbacks per window), one-to-one matching of mapped track to surveyed axes (`corridors.matched`), the hall rule for service track, and one LiDAR mask, `corridors.Cover`, that every height consumer reads through: survey buildings, a corridor's own cover of any class (a covered end is a portal only where an open way of its kind continues), and decks.
     - Audit on the 400 tiles: 0 LiDAR-derived heights under their own cover (2,513 before round 4). A +0.3 m LiDAR bump under cover still moves heights through LiDAR used as a classifier (`trace.py` tunnel-evidence test, up to 4.4 m in 76_39; `build.rows_of`; `grounded()`).
     - Cost against B0: street clusters 76 → 88, all in the station roof-deck complex, where roads on a building lost the LiDAR of their own surface. Footpath 204 → 205; track unchanged.
     - Runs: `census/g1e-300`, `g1e-fresh`, `baselines/S3e`. 137 tests, 1 expected failure. No place was checked against imagery; all stay unverified.
   - **Carried on (owner, 23 December):** LiDAR used as a classifier is masked under cover too; an uncovered way with layer ≥ 1 over a lower survey building may read LiDAR (streets on roofs); service track in a tunnel is left undrawn and listed, like a covered yard. Also to do: a blind road is refused per route, not per window (`build.py`); a street beside another street's covered way at its layer, and driven ways below ground with no tunnel tag, are under cover; footway subways and passages in buildings in the land model (`ground.py`, `faces.py`).
     - **Done, uncommitted (23 December):** `corridors.Cover` is the one mask (survey buildings, halls, the corridor's own covered ways; P2 neighbours at its layer; P3 below ground; O2 roof streets read LiDAR), and `classify`, `hidden`, `trace`, `observe`, `misread`, `grounded`, `limits_of`, `level_in`, `top_of`, `Land`, `Faces`, `Platform` and `open_floor` read LiDAR only through it; `settle` gives build-stage readers no roof LiDAR. Under cover a surveyed railway is on its deck, "covered" in its own tunnel or under a survey surface, otherwise on the floor; a survey surface over a building is its roof (on the ground) unless the survey has traffic under it. O3: `SERVICE_BORE`. P1: a blind street is refused alone. Results: suite 148 OK (1 expected failure); B0 track 15 → 18, street 88 → 94, footpath 205 → 211 against S3e, 2 blind (in a bus-station building); census 300: refused 10 → 5, track 130 → 153 (20 of them in one depot hall, 30_66: undrawn service track judged on land that no longer reads the roof), street 580 → 600, footpath 712 → 758, 6 blind; fresh 100: 2 refused → 0, 2 crashes as before, 4 blind. Whole-solve +0.3 m perturbation: no profile, walk or platform move under its own cover or in a building that is not from an O2 roof read or a portal leak; one walk in an open cutting (`afoot.cutting`) still moves.
     - **Done, uncommitted (23 December, second round: owner decisions D1–D7):** LiDAR never decides whether a level > 0 survey surface is ground (`grounded` is survey-only: a surface over a building is its roof unless the survey has traffic under it, or the map has a street or track under cover, below ground, or through the building at its level); every non-building level > 0 survey surface is a deck (`Areas` "aloft") for `over`, `Cover`, `Land`, `Faces`, `open_floor`, the classifiers and `afoot` (`Platform`, `comes_down`, `cutting` read no LiDAR under a deck, a roof or in a building); `on_roof` excludes bridges and O2 reads only over the building; the rail classifier, the tram bridge and `misread` decide by the map and the survey, not LiDAR; a blind route, track or street, is refused alone and counted as a fault (G1 reports "refused" and "refused or blind"); routes not drawn are listed with their metres, not scored; the checker no longer rides a route it has no height for at nought; the report stamp hashes the solver's code. Results: suite 160 OK (1 expected failure); B0 square run S3g: track 20, street 102, footpath 208, 1 blind (26 m, a parking aisle in a building under a deck), against S3f 18/94/211; census 300 (`g1g-300`): refused 5 (all "more than 3 fallbacks in a window"), 3 more tiles with a blind route, track 153 → 131, street 600 → 603, footpath 758 → 768, fallback 36 → 58 routes (2.4 → 6.3 km, trams and streets on or under decks no surveyed edge lies on); fresh 100 (`g1g-fresh`): 1 crash (53_71), 2 tiles with a blind route, track 38 → 60. G1: 6 of 400 refused or crashed (1.5 %), 11 of 400 with blind routes counted (2.75 %). Whole-solve +0.3 m perturbation on the 400 tiles: nothing moves for LiDAR raised in survey buildings, on or under any level > 0 surface, or under a roof at the ground's level; raising the open ground over bores moves the surface, and through it subway depths (up to 0.035 m) and covered streets tied to the streets above by room limits (up to 0.16 m), with no LiDAR read in the bores (observation audit: every read off open ground is an O2 roof read or within 2 m of a portal). The 0.26 m subway move in 50_68 is not a bore: it is LiDAR read under a covered area polygon (gap 1 below). No place was checked against imagery; all stay unverified. Committed as a checkpoint with these gaps carried on (Fable's verification, 23 December):
       1. a covered area polygon is masked only along its outline (`floored` buffers it as a line), so Land, Faces and `open_floor` read LiDAR inside it (50_68, subway walks up to 0.29 m); a covered footway over a street is not cover for the street (13_73);
       2. a mapped bridge the survey has no level > 0 surface for still reads LiDAR as an embankment (`trace.embankment`, `lies`), in 12 of 400 tiles (51_27 tram bridge up to 0.31 m; 71_81 re-cut);
       3. layer 1 parking aisles over covered ground-level aisles read LiDAR with no survey building or surface there (82_81);
       4. a service axis mostly under cover is left wholly undrawn and unscored, its open part too (30_66: 228 m of 896 m in the open);
       5. the refusal for more than 3 fallbacks is still per window;
       6. a platform's "no ramp" note overwrites a drawn street's ledger entry (`build.py` ~:706).
     - **Done (23 December, third round: E1–E7 and gap 6, committed as a checkpoint in cf0d3fffa):** E1, under a deck (a mapped bridge, an E3 deck, a level > 0 survey surface) the ground is solid at the deck (`build.beneath`, Land pins), except where something is below: a way at a lower layer or passing under, a covered or tunnel way, a waterway, a surveyed level-0 surface under the deck, another route's running surface more than `APART` lower, or a survey bridge outline (the stand-in for water, which the records lack: to confirm); there the deck is open over that thing's footprint and the mesh is cut along it. No LiDAR is read on or under a deck: `Lidar(hide=under_decks)` gives cells under a deck the nearest outside cell's height, so neither a bilinear height beside a deck nor the 3×3 spread reaches in. E2: covered areas (as polygons) and covered ways of any kind are cover for everything under them. E3: a layer ≥ 1 way over a mapped covered way is a deck. E4: the open part of a mostly covered service axis is drawn and scored. E5: more than 3 fallbacks no longer refuses a window; each route is a fallback alone. E6: a test pins that no LiDAR is read in a bore. Gap 6: the platform note is on the platform's id. Results: suite 170 OK (1 expected failure); B0 square run S3h: track 20, street 102, footpath 208 (as S3g; 7 squares' clusters moved, all at the station decks; one new fallback, the w133626208 chain by the bridge w1393474695); census 300 (`g1h-300`): refused 5 → 0 (the old 'more than 3 fallbacks' windows, now judged: 116_79, 61_72, 67_50, 68_50, 76_39; 76_39 adds 10 blind streets in its roof-deck complex), track 131 → 184, street 603 → 699, footpath 768 → 912 (a net 284 of the 293 added clusters are in those 5 tiles), fallback 58 → 93 routes (6.3 → 9.0 km), not drawn 114 → 115 (5.27 → 4.94 km), blind 4 → 14 (0.65 → 1.26 km); fresh 100 (`g1h-fresh`): no status change, track 60 → 59, street 191 → 190, footpath 172 → 172, 1 crash (53_71). G1: 1 of 400 refused or crashed (0.25 %); refused or blind 4 of 300 and 3 of 100. Under decks on the 300: 85 decks, 6.6 km of route on bridge and 1.3 km on embankment (route metres). Whole-solve +0.3 m perturbation on the 400 tiles: nothing moves for LiDAR raised under covered areas, covered footways, mapped bridges, E3 decks or covered floors; under survey buildings and level > 0 surfaces that held only for outlines shrunk by 2.5 m (Fable, below); raising the open ground over bores moves the surface and, through it, subway depths (up to 0.14 m, 97_73) and covered streets tied by room limits (up to 0.16 m, 60_73). No place was checked against imagery; all stay unverified.
     - **Open after the third round (Fable's verification):**
       1. Ground above the deck on embankments: on 51_27 the game's ground stands 0.2–0.7 m above the tram deck from s = 14 to 40 m, though the solver's own measure puts it at the deck (Land pins have weight 0.02).
       2. A deck's own track counts as something below: `beneath` knows only the survey axis ids, so the map ways matched to them open the deck (60_76, `tram/1000413716080@0`; about 30 m on the 400 tiles, and bridge metres for surveyed track decks are overstated).
       3. Open by rule with nothing giving the height below: a path with no profile of its own under a deck leaves land at the deck and the void is dropped (about 400 m on about 40 routes: 13_73 w48051277, 76_39, 51_17).
       4. LiDAR read from just outside survey buildings and level > 0 survey surfaces: bilinear reads and the 3×3 spread reach about 2.4 m inside; ground moves up to 5.19 m (52_66) and 15 route profiles up to 0.068 m. Older than this round.
       5. Footbridges (140 mapped ways, about 4 km) are neither decks nor embankments; they lie on the land or the water below.
       - **Done, uncommitted (fourth round):** 1. On an embankment the payload had no ground floor (only the deck's, at level 1), so the game took V1's ground; the deck's floor now also stands at level 0 (`solid.compile_`, `payload.write`), and the loader puts the kerbs under the solved ground, not over it (`src/tiles.ts`). A surface under a deck's underside (a track field under a road bridge, 74_71, 72_48) is something below too. On 51_27 the game's ground and deck now coincide at every embankment station (0.00 m), and `build.embanked` gives |ground − deck| max 0.0 m on all 400 tiles (1,788 stations, none without ground, none above). Fable's verification added one fix: the deck's floor is the ground triangle by triangle, not cell by cell (an abutment's cell, open at one end, left 40 m² of deck in 19 of the 400 tiles with no ground under it; now none). 2. A deck's own track is its sources and the map ways `corridors.matched` puts on its axes. 3. A way below a deck with no profile takes its height from the routes it runs on where they are on the ground, the survey's level-0 edges past the deck and, failing both, the open ground past it (`build.below_deck`); where nothing gives one, the deck stays solid over it, told in the ledger and as an "under deck" fault (72 routes, 986 m on the 300; 7, 54 m on the fresh 100). 4. LiDAR is not read in survey buildings (but O2 roof streets), on or under level > 0 surfaces, or under ground-level cover (`corridors.unread`, `Lidar(hide=)`). +0.3 m inside those outlines, raster and point-wise: no profile, walk or mesh moves on the 400 tiles (the checker's own reads and indoor rooms outside survey buildings, both owner decisions, still do). E4's metres for an axis undrawn in pieces are their sum. G1 unchanged (300: 0 refused, 4 blind, 1.33 %; fresh: 1 refused, 2 blind, 3 %); footpath clusters 912 → 974 on the 300, most of them the newly told paths under decks and the ones lying solid on them; 76_39's shopping-centre ramps move most.
       - **Owner decision (23 December, after the fourth round):** a way below a deck with no profile of its own may take its height from LiDAR on open ground past the deck (`build.below_deck`'s last source), never under the deck. On the 400 tiles 101 of the 137 heights given under decks come from it; without it about 77 more ways would be solid and told.
       - **Open after the fourth round (Fable's verification):**
         1. Deck ends where the mapped bridge is longer than the structure: a fallback deck runs straight between its off-deck ends while the ground surface past the deck outline follows the survey, so the surface steps up 0.27–0.62 m at the outline's end and the route runs up to 0.57 m under the drawn ground for about 10 m (51_27 w338644891 at s ≈ 40; told as fallback, with an evidence fault). Of 15,351 deck-route stations on the 400 tiles, 113 are more than 0.15 m off their floor, 108 of them just past a deck's outline; ground stands above the route on 7 routes (51_27, 94_73 by 2.07 m, 51_17, 106_53, 38_53).
         2. 51_17: a hard pin is outweighed by the robust reweighting (`ground.py` `Land`), leaving 62 m² open 2.9 m under a deck that is solid by rule, untold (`embanked` samples route stations only). The motorway under bridge w906486684/5 is a member of the bridge's own deck surface, so it never opens it (117 route stations open by rule and solid in the game; the bridge carries evidence faults of −3.75 and −9.58 m).
         3. Open by rule, solid in the game: 2,442 m² of deck in 31 tiles (13_73, 51_17, 50_42, 63_75); the report's bridge metres by rule overstate the mesh's by about 450 m on the 300.
         4. One way below a deck is solid and untold: 99_64 w32272834 (2 m). Platforms and proposed ways count as street clusters; a way under two decks is told once, with the first deck's metres; a told stretch whose middle lies just outside the unit gets no cluster.
         5. Indoor rooms outside survey buildings still move the mesh on 9 tiles (up to 1.26 m, 89_49): owner decision.
       - **Later (owner, 23 December): the staircase at the 51_27 tram stop** (50.0037010 N, 14.4036659 E). A stair between the eastern tram track and Generála Šišky leads from the tram stop down to the U Kina underpass; the game has none. It is mapped: platform w179326394 → footway w179326400 → steps w1484250390 (about 10 m, `incline=up`, no layer) → footway w782172988 → underpass sidewalk w782172987 → w782172983 (layer −1, tunnel). The steps and their footways carry no layer or tunnel tag, so they lie on the land, and since the third round the embankment under the tram deck fills the stairwell (the chain is now told as solid under the deck). A general rule to try: steps that join a layer −1 or tunnel way, inside a deck's outline, are something below, open over their outline with heights from both ends.
       - Owner decisions: the survey bridge outline as the water stand-in (2.7 km of opening rests on it alone, and it leaves thin voids in 50_42 and 54_48); footbridges; solid medians under bridges over dual carriageways (81_35); indoor rooms outside survey buildings as cover; the checker's own LiDAR reads; the hillside test exemption in `Real.test_all_routes_pass` (path problems within 1 m of a deck outline, at most 5).
4. **Semantics fixes, one at a time:** scope-test order for tunnels, decks and courtyards (the road-tunnel order bug at `corridors.py` behind 59_76, 46_62 and 50_68); the two crash classes (112_78, 53_71); a checker for unsurveyed track; the judge's own LiDAR reads under roofs (`expect.py:known`), as an owner decision; deck rims; survey building areas LiDAR-blind; end contacts in `touching()`, and two ground routes never refused; railway land a running surface only near its tracks; the culvert code renamed and dropped from `faces.LINES`, the `Land` lines and the checker; the robust reweighting run to convergence (cap ≥ 150, fail loudly); wall or kerb by line kind. **Gate G2:** on the uncapped 300 and the 56 squares, no stratum worse on any kind; Cause-A clusters are reported apart from the rest. **If a stratum is worse,** the fix that made it worse is reverted or reworked before the next fix starts; G2 never passes with a worse stratum.
   - **Done (24 December). G2 passed, with two told exceptions** (gate review; one fix at a time, each diffed on the 300, the squares and, at the end, the fresh 100; a fix that made a stratum worse was reverted). Kept:
     - *Crashes:* `build.voronoi` repairs a cell GEOS returns crossed (`make_valid`) before the union: 53_71 solves. 112_78's cause was already fixed in the base (`expect.of_rail` on a track with no heights).
     - *Scope order:* `corridors.sealed`: a driven tunnel way is in scope only if the map's network in the window joins it to a way that is no tunnel (end to end within JOIN, or at a node); otherwise it is "not drawn", told with its metres (9 routes: 59_76, 46_62 ×2, 50_68, 51_53, 51_59 ×4). No layer and no LiDAR decide it. Still blind and in scope: the 59_76 and 50_68 bores joined partway by a ramp (`trace` takes a stretch's heights from its ends only), and garage aisles in 104_73 and 50_31.
     - *Touching:* end contacts (END 1.0 m) whatever else runs beside, in either order; two routes both on the ground at a place are never "neither one level nor two" (`build.grounded`): 5 fallbacks gone (61_72, 87_50, 112_77, 112_78, -2290_2720). Over a deck or under cover it still falls back.
     - *Reweighting, in part:* Land's hard pins are never weighed down (`firm`) and are set exactly after the solve; `build.solid_gap` measures the whole solid area under decks, not only under routes (the 300: 8,900 m² on 31 tiles, 74 m² more than 0.05 m off the deck, 27 m² with no ground at 51_17). **Convergence is not done:** three tries (redescending weights converged in land and fit; a convex land loss; the transport alone converged) each made a stratum worse with new errors (land 0.4-0.6 m off clean LiDAR), so `fit.py` is unchanged and `ground.LAND_TURNS` = 8. It needs the survey verdict (step 5) or another estimator, not a cap.
     - *Deck rims, deck end only:* `build.clear_of`: where the map has a route on a bridge but the survey has level-0 traffic surface there and nothing above, the route lies on its share of the survey's ground (the deck ends where the survey's ground ends). Deck-route stations more than 0.15 m off their floor near a deck: 113 → 70 on the 400. The tram-rim part was backed out: on 71_68 the survey's tram-area rims (208-214 m) and the DI rails (227 m) disagree (owner).
     - *Railway land:* level-0 railway land is a running surface only within BED (4.5 m) of the surveyed tracks on it; an unsurveyed spur off their level gets its own bed. The four "no room under rail" fallbacks are gone; rail stratum street 2.49 → 2.01 and footpath 3.77 → 2.91 per km. New errors inside improved strata: 74_71 (a level-1 deck outline narrower than the track's band, support −6.9 and −7.1 m), 73_69 (step +2.92 m up to a retaining wall), 61_72 (w1124812161 a fallback again, under a mapped rail bridge the formation had made ground).
     - *Culvert:* see [Survey classes](#lidar-is-never-trusted-under-decks-roofs-or-in-tunnels); its z was measured, not below ground. Existing faults grew where culvert lines had held the land up: 81_35, 86_72, 99_61, 100_65.
     - *Wall or kerb by line kind:* `solid.compile_` takes `build.crest`: on a wall or building-edge line a step is a wall; on a transport edge a kerb up to `faces.STEP` (0.7 m), a wall above; on no line the old 0.35 m rule, counted. Look only, no fault moves. On the 300: 59.5 km of steps on wall lines, 460 km kerbs, 23.7 km of transport edge drawn as wall, 288.7 km on no surveyed line (40.8 km rising 0.2-0.7 m: the unsupported steps, told, not faults).
     - *Unsurveyed track checker:* `expect.unsurveyed` (grade, kink, step, end, clearance, support), reading LiDAR only through `lidar_open` to pick a first floor; told apart from the faults. The 300: 59 routes, 5.3 km, 10 clusters on 6 tiles; fresh: 24 routes, 2.8 km, 6 clusters, all 112_78; squares: 10 routes, 0. The gate added: a closed covered area or platform is shut over its whole polygon.
     - **Reverted:** *building fill* (survey-only floors in survey buildings), after five tries: footpath worse in most strata and track on steep slopes, mostly new errors at passages, entrances and subway mouths. It needs a rule for where a building's floor meets the ground outside (owner); the survey's level-0 heights are too sparse to floor most buildings.
   - **Results.** Suite 197 OK, 1 expected failure; each of the 19 new tests fails on the state before its fix. The 300 (`g1i-300` → `g2x-300`): track 187 → 174, street 709 → 680, footpath 974 → 939, no stratum worse on any kind, blind 14 → 13. Fresh 100 (`g1i-fresh` → `g2x-fresh`): track 61 → 61, street 191 → 188, footpath 177 → 173; only steep-slopes footpath is worse (21 → 25 clusters), all of it 53_71, which crashed before and is now solved and told. Squares (`S3i` → `S4x`): street 109 → 102, footpath 269 → 258, track 24 → 25: the 2 new are the traverser pair on square -1930_3080 (w239769708, w1388934416, railway=traverser at layer 0 under the movable yard bridge w907537618), now kept solid and told, which the whole-yard formation used to override silently. G1: 0 of 400 refused or crashed (53_71 solves); refused or blind 5 of 400 (1.25 %). Whole-solve +0.3 m perturbation on the 400 with every mask raised (survey decks and buildings, mapped bridges, covered areas and ways, E3 decks): no profile, walk, platform, mesh, status or ledger moves; only the "rooms" mask moves the mesh (8 tiles, up to 1.26 m at 89_49: owner decision); the checker's own reads differ on 95 tiles as before. Cause-A clusters were not reported apart at G2: that is the first measurement of step 5. No place was checked against imagery; all stay unverified.
   - **Provisional, both reversible by the owner:** tunnels with no portal in the window are "not drawn", listed with their metres and unscored (1 street cluster fewer on the 300, 3 on fresh); 53_71 and the traverser pair on square -1930_3080 count as told exceptions, not as strata made worse.
   - **Owner decisions open after step 4:** the checker's own LiDAR reads under roofs (`expect.known`, 95 tiles); indoor rooms outside survey buildings as cover (also `lidar_open`'s building clause, which never fires); on tram decks, the survey's rims or the DI rails; where a building's floor meets the ground outside; robust convergence (with step 5); wall boundaries (030202) and wall areas (016804), unread until the survey store is rebuilt, and whether a step on no surveyed line is a fault; the in-scope bores still blind; whether to accept the new errors railway land and culvert bring inside improved strata; from step 3, unchanged: the water stand-in, footbridges, medians under bridges (81_35), the hillside test exemption, the 51_27 staircase.
5. **Cause A:** the per-line survey verdict (in scope or set aside, never by LiDAR offset; every set-aside line listed with its reason), then the frozen checker change, then the solver change (in-scope survey rows win, nearby LiDAR gives way), each one's removed faults reported separately.
   - **Part 1, the verdict (done, carried only).** `terrain3/verdict.py` judges every level-0 ZPS transport edge and every DI axis once, from the survey and the map only (it cannot import LiDAR: a test traps it), stores it under `.cache/terrain3/verdict/<key>` (store and station site), and `restrict` cuts it into each window; reports carry "survey set aside" (each stretch with its reason and the ids behind it), "survey verdict m" and "two levels, no wall surveyed between". A stretch is *covered* under decks, roofs, survey buildings and cover (not tunnels), and *aside* when it has no height, is steeper than 0.3 between its own vertices, lies on a surveyed wall line, is a deck's edge recorded at level 0 inside the mask, is more than 8 m (plus 0.3 of the distance) from most survey lines within 40 m, contradicts the lines within 5 m (2.5 m, three lines or more, none across a wall; a point two other lines agree with is a level of its own, not a contradiction), or is one of a carriageway's two edges that disagree. City: 16,926 km in, 134 km covered, 256 km aside (pair 107, steep 85, deck edge 30, contradiction 27, wall line 6, gross 1.6). Solver and checker do not read it yet: meshes, payloads and fault lists are byte-identical on the 300, the fresh 100 and the squares (`g3-verdict-300`, `g3-verdict-fresh`, `S5-verdict`). The reporting tool `terrain3_compare.verdict_audit` (it may read LiDAR) finds about half of the contradiction and pair metres within 0.3 m of LiDAR; they are listed for imagery, not tuned. `python -m terrain3.verdict list [--out FILE]` writes every aside stretch of the store's product with links (by default `aside.csv` in the product's folder). No place was checked against imagery.
   - **Part 1, round 2: the verdict fixed before anything reads it.** Four rules changed, all from the survey's own records and the map, none tuned on LiDAR or on a place:
     - *Local contradiction, run or part.* A gentle run is set aside whole only when the votes cover at least half its points and at least half of the voted points are bad; otherwise only the voted stretches with a bad majority go (the run is split there), or nothing.
     - *Only lines in scope vote.* A covered point and a point already aside neither vote nor are judged; the votes are passed again on the points left in until nothing changes (a deterministic fixed point: after four passes the voters may only shrink, and the build stops past 40). The pair rule reads only edges in scope. City: 7 passes (17,612 lines changed what votes in the first, then 273, 83, 16, 2, 1, 0).
     - *A block does not win by count.* Runs are joined into groups by their own steep stretches and by touching ends; a join is broken where the two sides differ by more than 8 m plus 1.0 of the distance between them (no street or stair climbs that). The groups on either side of a broken join are suspects (a group with ten times the in-scope metres of the one across is no party), and each suspect is judged by the gross rule on the survey lines of the other groups only; a suspect most of whose voted points are far has its in-scope points set aside as *in a group joined to the rest only by jumps of more than 8 m* (covered points stay covered). City: 29 runs on 29 lines, 208 m. The 55_59 terrace (survey 76.7 m above the photo mesh, R2) and the náměstí Míru stretch at 60_59 and 61_59 (20.8 m below it, R1) are set aside by it; the rest (103_93, 18_54, 40_82, 45_50, 51_62, 68_57, 68_65, 74_65, 79_93) have no photo mesh and are unverified.
     - *Pinned.* Tests for the three-line minimum, the 50 m margin, the pair rule on in-scope edges, each release rule alone, run against part, voters in scope, covered not judged, the passes and the block rule; 36 mutations, every one killed; ten of the 15 new tests fail on the round-1 verdict (the other five pin rules it already had).
     - City, round 1 to round 2: in 16,925.5 to 16,940.7 km; covered 133.6 to 138.1 km; contradiction 26.6 to 5.0 km; pair 106.6 to 108.3 km; gross 1.61 to 1.66 km; block 0 to 0.21 km; steep, deck edge and wall line unchanged; two levels 1,738 to 669; axis vertices gross 17 to 10, spike 51 to 47. Of the contradiction metres, 17.5 km went back in and 4.3 km became covered. Meshes, payloads and fault lists stay byte-identical (`v7-300`, `v6-fresh`, `S6v`).
   - **The verdict, after the checker's review (round 2).**
     - *Three record-only rules.* A stretch in scope shorter than 2 m with a steep stretch of its own line at both ends is *part of the step* (Dudova 61_63: 100021738926's 1.6 m and 100021738918's 0.8 m go; 918's 1.3 m at the line's start and its 1.9 m that ends at a paired stretch stay in). A stretch steeper than 0.3 to most of the other lines' nearest points on its own area's outline within 12 m (no wall between, not its own line) is *steeper than 0.3 to most other edges of its area's outline* (Hořejší nábřeží 53_57: 100021545208's 0–6.2 m at 196.3 goes, its pair 100021545206 at 190.6 stays). The pair rule now finds the edge across among every point within 12 m, not the 24 nearest (on a carriageway 10–12 m wide the line's own points filled them): Svornosti 52_57's 100021975304 is paired over 0–23.5 m. City: in 16,940.7 to 16,921.4 km; part of the step 4.6 km, outline 6.7 km, pair 108.3 to 116.3 km, contradiction 5.0 to 4.9 km, gross 1.66 to 1.68 km, block 0.21 km; 6 passes; two levels 669 to 615.
   - **Structure phase: steep ground (done, 25 December; Fable's round-2 gate passed it).** `ground.Land` dropped every LiDAR square steeper than STEEP as a wall's smear, so a cliff with no survey wall was filled by the stiff membrane and drawn as a wall against what lay at its foot (48_87: 36.8 game m against V1 5.3). Now steep LiDAR is smear only within REACH = 2√2 m of a wall line the survey drew (level-0 lines of the face kinds), of the deck mask's outline or of a house, or where it is no face: a face is a steep component with a square deeper than DEEP, derived as the deepest square a straight step's smear can have (√10). Mapped walked ways are benches (never face). Transport outlines and the patch walls no longer count as wall lines. 48_87 now meets the track at 5.50 (V1 5.33). G2: no stratum worse on the 300, the fresh 100 and the regions; one told exception on the squares (footpath 263 → 264, w1031507399 along the top of a face, the open test at `test_the_land_follows_a_path_along_the_top_of_a_face`); the benches rule is pinned only by G2 (mutant S07). LiDAR perturbation under every mask moves only the rooms mask, as before. No place was checked against imagery.
   - **Structure phase: footbridges as decks (done, 25 December; Fable's round-3 gate passed it).** Footbridges lay on the land or the water below. Now a footbridge is a deck, as a street's bridge is (owner, 24 December): its heights from the survey's edges on the deck and from where it meets the ground or a street at each end, never LiDAR on or under it, and what is below it is open (E1). A surveyed deck is at least THIN 0.3 m thick; one without steps rises from its ends at no more than HUMP 1 in 12 to clear a street; two footbridges within LEVEL 0.3 m of each other's height are one level there, and an end with no landing on another footbridge takes that one's height (`corridors.joined_ends`). Census 300: drawn 81 → 85 footbridges (2,031 → 2,188 m), share 17 → 29 %, footpath clusters 957 → 933. Told by the gate: 51_36 w230862150 is worse (a wedge up to 2.9 m off its edges); 28_43's footbridge is not drawn at a rounding edge (3.0 over 3.0 needed); 8 mutants in the join rules survive. No place was checked against imagery.
   - **Structure phase: land reads no set-aside line (fix A; done, 25 December; same gate).** `ground.Land` read every survey line, so a line the verdict sets aside as mislevelled still lifted or sank the land (the 55_59 spike, 75 m; the 60_59 pit). Now `build.adrift` drops the stretches the verdict sets aside as GROSSED, SPIKE or BLOCK before the land reads them; every other line is read as before. 3 mutants survive. The graded-deck change tried with it (fix 2) did not pass the gate (a new solid block under Palackého most, 53_58) and is not part of this.
   - **Part 2, round 2: the checker on the round-2 verdict (built, not committed).** `terrain3/expect.py` judges the unchanged step-4 meshes; nothing in it is tuned on a place, and LiDAR decides nothing:
     - *Who speaks for an open level-0 point:* a cross-section of the area holding it (an edge each side within ALONG 1.5 m along, at most 12 m apart: the line between them); one edge alone within ONE_SIDE 2 m (today's reach; round 1's 6 m told faults against kerbs across junctions); a walk the nearest kerb within 2 m of the road or pavement area holding it; a tram its own in-scope DI within 10 m. Between two attributed cross-sections of the route within GAP 4 m either way the straight line between them (round 1 read LiDAR there); with one within SLAB 2 m, that one. A junction's mouth or a longer gap keeps today's rule.
     - *Today's pick*, where no area attributes an edge but one lies within 2 m, reads the carriageway lines' own near-level vertices as before, but only of stretches in scope or covered: never a set-aside one (round 1 read the in-scope samples every metre, which grew the metres judged by their ends on 72_41 and 81_61). An edge only on the outline of another area than the one holding the point is not its pick: LiDAR, today's rule with no edge.
     - *Not open ground*, besides the verdict's mask: within SPAN 1.5 m of a bridge's way, past its ends too (the mask's band stops square there; -2290_2720's ramp met its bridge on the kerbs of the street below).
     - *`terrain3_compare/verify_scope.py`*, the counter-test, now uses the checker's own rule at the checker's stations (not an envelope of the edges): stations by the survey, by today's pick or by open steady LiDAR, read between across stations it is not sure of; open ground as the checker has it (a bore below is open ground, rule 7); a floor within 1 cm of the limit passes; growth of the metres judged by their ends is explained by a set-aside stretch along the route or by edges of two levels beside it (the old checker's 1.5 m LiDAR test of the survey is gone, as the rules require). New classes of added clusters: "kept" (the same fault point before), "told fault (rail: DI held past its kept vertices)".
     - *Results on the step-4 meshes* (`b2-300`, `b2-fresh`, `SB2`; meshes and payloads byte-identical to `g3x-300`, `g3x-fresh`, `S5x`): the 300 track 174 → 177, street 680 → 611, footpath 939 → 959; fresh track 61 → 57, street 188 → 179, footpath 173 → 176; squares track 25 → 30, street 102 → 96, footpath 258 → 263. Every lost fault point passes the counter-test (5,621, 1,245 and 135), no route's metres judged by its ends grow unexplained, no added cluster is unexplained. Added clusters are mostly told hidden faults (floor on LiDAR, off the attributed survey): 235, 74 and 21.
     - *Photo mesh (R1 and R2, report only):* both checkers on the same 96 region tiles. Of 131 removed clusters the mesh sees 102 and confirms 51 (floor within its limit of the mesh); of 245 added it sees 206 and confirms 20, and of the 168 told hidden faults it sees, 1. LiDAR is within its limit of the mesh at 202 of 205 added points, the survey at 25 of 204 (median survey − mesh +0.30 m). The 2023 mesh and IPR's 2023 bare-earth raster may come from one campaign, so the mesh cannot settle survey against LiDAR on its own; what it does say is that the floors the new checker calls hidden faults lie on the ground it sees. **For the owner:** whether rule "the survey wins on open level-0 ground" stands where the mesh and LiDAR agree and the survey is off both.
   - **Part C2, round 2: the checker review's changes (built, not committed).** All from the survey's records and the map; nothing tuned on LiDAR or on a place.
     - *The checker speaks only where its edges agree* (`expect.Across`): two sides within ALONG and 12 m attribute only if they agree within 0.10 of their distance plus 0.15 m; one edge alone only if every edge within ONE_SIDE agrees with it; a walk's nearest kerb only if every kerb within WALK_REACH agrees; a GAP fill never across a station of two levels nor between two that disagree. Where they disagree nothing is attributed, the station keeps today's rule and is told as "metres where its edges disagree (two levels)".
     - *The counter-test, independent:* the same agreement test; a class *attribution in doubt* (the survey's height there is a copy, a blend, or its attributing lines disagree within the cross-section), counted apart from faults; the flag "S blended with LiDAR at the next station" is now "S only between a survey station and a LiDAR one" (true only where no rule gives a height there); today's pick is also read at the checker's stations either side of a point (`pick_near`: 44_52's footpath stood 2.03 m from the kerb, its station 2.0 m).
     - *Still gated on LiDAR:* today's pick, where no area attributes an edge, takes the edges' height only within 1 m of LiDAR (`expect.known`, `z = where(off <= 2 & |low - bare| < 1, low, bare)`, line 530; the counter-test mirrors it at `verify_scope.station_value`). Also `ground.Land` drops a line within 0.3 m of a wall that is more than 1.0 m off LiDAR (line 128). Both are today's rules, listed as known breaks.
     - *B2 rerun* (the old one kept as `b2c-300`, `b2c-fresh`, `SB2c`): `b2-300` track 177, street 600, footpath 957; `b2-fresh` 57, 176, 175; `SB2` 30, 95, 263 (against step 4: 174/680/939, 61/188/173, 25/102/258); meshes and payloads byte-identical to `g3x-300`. Every lost fault point passes the counter-test (5,574, 1,247, 133, regions 1,396); added clusters on the 300: told hidden fault 102, attribution in doubt 112, moved 38, kept 60, told fault 1, told by a remaining offset pick 2, rail held 1, no defect (rerun after the pick fix; before it, 44_52 was a defect).
     - *The photo-mesh gate fails:* in R1 and R2, 14 told hidden faults have their attributing lines on the mesh at their own vertices (wanted: none). Their survey height is not a vertex's: a straight chord between vertices 6–125 m apart (54_58, 55_58, 59_61, 61_61, 62_62, 63_63, 63_64), a walk across a step 0.8 m from its kerb (55_59, 55_60), a 0.33 m in-scope stub beside a paired stretch (60_60), kerbs at a deck's end under cover (60_62), kerbs 2.8 m off whose street is 0.3 m lower (58_65), and 55_57, 63_61. Classes for the owner: (a) the survey record off both the mesh and LiDAR: 25 added; (b) the lines on the mesh but the height at the point made up between them: 14; (c) in doubt or unseen: attribution in doubt 70, mixed 36, not seen 26.
     - *Pinned.* 12 new or changed tests (three verdict rules, four checker agreement cases, the report's new key, the counter-test's agreement, its doubt class, the photo gate, `pick_near`); each fails on the state before round 2, and 20 mutations are all killed. Suite: 258 tests, OK with the one expected failure.
     - *The photo-mesh criterion for Part S:* open-floor cells within 2 m of an in-scope survey stretch are reported apart from the rest ("on in-scope survey" and "away from it"), for streets and rail beds; decks by the share of 0.5 m stations of each bridge way within 0.5 m of the mesh.
     - *The open-floor judge with the vehicle band (owner, 25 December; built, not committed):* `terrain3_compare/photo.py` leaves out the vehicle band on open streets, footpaths and other open ground and reports the floor-above-mesh area and its clusters (rule under [The photo mesh as judge](#the-photo-mesh-as-judge)). On the round-3 gate floors (`st3/gate/floors`), old → new: R1 open streets p95 1.037 → 0.276 m, share over 0.5 m 9.2 → 2.4 %, bias −0.015 → −0.011 m, median |d| 0.044 → 0.040 m, vehicle band dropped 33,892 m²; R2 open streets p95 1.102 → 0.199 m, 10.0 → 2.3 %, bias −0.023 → −0.018 m, median 0.042 → 0.038 m, dropped 18,265 m². Both meet the open-floor bar now. Footpaths: R1 p95 0.544 → 0.199 m (dropped 9,165 m²), R2 0.371 → 0.205 m (2,198 m²). Other open ground: R1 1.455 → 0.529 m, R2 1.665 → 1.255 m (still over). Floor above the mesh, open streets: R1 1,142 m², 41 clusters (1,083 m²), the largest 210 m² by the main station (50.08423, 14.43491) and 203 m² at a Vinohrady junction (50.08556, 14.44659); R2 70 m², 5 clusters (54 m²). Footpaths: R1 551 m² in 22 clusters (one of 270 m² at +5.2 m, 50.08820, 14.43455), R2 968 m² in 26 (one of 494 m², 50.07200, 14.41390). R2's other open ground has 93,468 m² above the mesh, almost all the river (a 50,297 m² cluster at 50.07756, 14.41126): the floor there is about 1 m over the water the mesh sees; not looked into. Decks and rail beds are unchanged. No place was checked against imagery; all stay unverified.
   - **Part S, round 2: the solver change (reverted).** Started from round 1's 3a (in-scope rows firm at 0.03 m and never reweighted, LiDAR on the axis giving way between kerbs and moved to them within 10 m, set-aside rows none, DI misreads by the verdict's V7). Three variants on the 300 against `b2-300`:
     - *s1*, 3a with give-way only between agreeing kerbs: street 600 → 671, track 177 → 179. A kerb 6.4 m off a service road's axis, 1.7 m above it, was a firm row and moved LiDAR up to it (16_74).
     - *s2*, firm only where the checker's rule attributes (two agreeing sides within 12 m, or one within 2 m): street 569, but rail, river and tram strata worse.
     - *s3*, s2 with the unattributed in-scope rows as before (robust, dropped more than 0.4 m off LiDAR as every row was before step 5): installed for the gate. `g4-300` track 177, street 561, footpath 952; `g4-fresh` 57, 164, 173; `S6` 39, 93, 265. Worse: the 300's rail street 1.61 → 1.71 and river footpath 2.64 → 2.77 per km, tram on structures track 3.17 → 3.27 and footpath 6.19 → 6.21; fresh rail street 2.2 → 2.6, river footpath 4.8 → 4.92, coverage-edge street and dense-centre footpath; squares track 30 → 39 (the -2290_2360 yard: tracks fell back, up to 10 m off). Regions: track 101 → 126. Photo mesh, R1 open streets: median |d| 0.044 → 0.051 m, p95 1.04 → 1.06, over 0.5 m 9.2 → 9.8 % (on in-scope survey 17.6 → 18.2 %, away 5.0 → 5.6 %); rail beds over 0.5 m 2.8 → 3.1 %; decks within 0.5 m 93.9 → 94.0 %. Reverted: no rule here puts the survey above LiDAR without making some stratum worse. Added clusters on the 300 (s3): told fault 73 (floor off LiDAR where no survey is attributed: profiles pulled by firm rows nearby or at a shared node), moved 74, attribution in doubt 10, told hidden fault 7, defect 9 (not looked into: the change is reverted).
6. **Split `build.py`** into `evidence.py`, `plan.py` and `fill.py` (one agent, before the lanes start: it removes the ownership clashes below). It is not mechanical; the oracle is byte-identical meshes, not counts.
   - **Done (26 December, seam layer L1).** `solve_window` is now these stages, in this order, each a function of one `Work` (evidence.py): `evidence`, `plan`, `transport`, `surfaces`, `land`, `afoot`, `outlines`, and `shell(w, out)`, which makes the mesh of all the output or of any part of it. The first seven run once; `shell` changes nothing they decided, so tiles can be shelled in any order. `build.py` has the order and still exports the functions and numbers that tools and tests read as `build.NAME` (`build.beneath` and the rest); what nothing read is only in its own module.
   - How far past the output Faces and the land reach is the argument `past` (6 m). The corridors that count reach 14 m further (`BEYOND`), so a wider window has its streets in it. There is no `MARGIN` any more: it cancelled out of the window, so raising it widened nothing.
   - To replace a function in a test, patch the module that calls it (`plan.nearest_of`, `plan.Faces`, `evidence.trace`), not `build`: set there, it does nothing and says nothing.
7. **Cause B prototype:** footpaths moved off a surveyed step (up to about 1 m) with a walk band of their own. **Gate G3, owner checkpoint:** on the uncapped 300 and the 56 squares, after Causes A and B, the bar is judged reachable with this street model when, in every stratum (*proposed*):
   - street clusters ≤ 0.5 per km and track clusters ≤ 0.2 per km;
   - ≥ 80 % of the remaining street and track clusters fall in classes the owner accepts;
   - footpath clusters are reported per km against the 1 per km bar.

   Otherwise the classes go to the owner before the atlas is frozen. The owner also answers whether open-floor cells on in-scope survey lines count toward the photo-mesh bar. The first calendar estimate follows G3.
8. **The written atlas pass order** (chains → global stations → support → traced spans → cuts → touches → groups → cuts, with its loop), the local `two` spec and the product list, reviewed by Fable. First, after step 4: rerun pinned B_61_62 with converged reweighting, window-free shared-surface rows and global stations (1–2 CPU-h), so the pass order is written on a measured pinned result. Then Phase 1.

- **CP0 passes when:**
  - G0, G1, G2 and G3 have passed and the owner has answered at G3;
  - the pinned B_61_62 rerun is written;
  - the test suite passes with only the expected failure `Seams.test_two_windows_agree_along_their_shared_edge` (77 tests at CPS), 0 skipped; `verify --site platforms` says "problems: none";
  - B0 reproduces its counts, and the split leaves every mesh byte-identical;
  - every square that moves more than 5 % from B0 to B1 is explained by an input change (tram axes or OSM ways), with a witness;
  - the empty-package test fails the build;
  - R1's photo-mesh numbers for V1 are written;
  - the atlas pass order has a Fable review.
- **Visual inspection:** at G3, sheets of the places each fix moved most, against the photo mesh for R1 and R2.

### Phase 1: store and LiDAR in tile metres

- **Build:** `store.py` (grown from `spikes/records.py`), `lidar_tm.py`, `store.window`, coverage.
- **CP1 passes when:**
  - the store builds in under 30 min wall;
  - for the station box, the feature id sets of `store.window` and `restrict(load(station-1130))` are equal;
  - the new grid is bit-equal to `ipr_lidar.sampler` evaluated at the same points, and at shared edge nodes. (The old grid can't be the yardstick: tile-metre nodes sit 0.16 m in x and 0.33 m in y from the records' integer local metres.)
  - B1′ is frozen, and each difference from B1 is explained per witness;
  - the class counts are written as the reference for the next survey issue;
  - the coverage list is written.

### Phase 2: two lanes in parallel on R1

**Lane S, seam mechanics (CP2a).** Fable's finding 1 drops the per-window tag census: spike (b) proved the elimination on transport, but not yet the road deviations.
- **First, before CP2a:** rerun the two pinned 2×2 blocks with the reweighting converged, window-free shared-surface rows and global stations. Target: pinned within 1 cm on roads and 2 mm on rail of the joint solve. This sets the transport solve margin and the margin test's limits.
- **Build:** `cells(edge=)`, `compile_(edges=)`, `Land(fixed=)` with the 50 m halo; edge records; `city.py` with the dependency closure, scheduling S2 and S4 A → B → C. Agent 6 builds `payload.write_tile` and format 2, agent 5 `seams.py`, to interfaces agreed at the start.
- **Run:** the two spike 2×2 blocks with global ids from the city reductions (lane T's first product).
- **CP2a passes when:** (a)-(c) and (e)-(g) are exact on both blocks; the class-priority rule is on, with its unsupported-step count.

**Lane T, the atlas (CP2b).**
- **Build:** the loop prerequisites; city reductions (chains, global ids, levels, names, station origins and the global station grid, flight candidates) in the written pass order, long-structure jobs and clearance groups; local boxes with the products above; the level-keyed blind mask with read counters and the mask-coverage audit; NaN outside the data and the call-site audit.
- **CP2b passes when:** atlas locality and box-border tests pass inside R1; one dense box's time and memory are measured; blind reads are 0 and the mask audit lists nothing missing; the 56 squares solved in window mode on atlas inputs are reported against B1′ per witness; the extended `Sources` test passes (no place names, coordinates or V2 in the new modules).

**Alongside:**
- agent 4 builds `water.py` and runs one real náplavka tile pair;
- agent 6 builds the runtime (whole tiles, no old tin and height, skirts);
- R1 is written in formats 1 and 2: bytes per tile (U10). **The owner sets the payload budget from these numbers.**

### Phase 3: seam-exact R1 (CP3, owner checkpoint)

- **Run:** S1-S6 on R1 with the atlas: 64 targets, 112 interior edges.
- **CP3 passes when:**
  - 0 vertex mismatches, every |Δz| ≤ 1 mm, equal floor counts, 0 slits, 0 seam conflicts, 0 artificial seam walls, (f) and (g) clean;
  - deck ends meet the second-difference gate;
  - 0 blind reads, 0 `lidar_used_under_cover`, mask coverage complete;
  - 0 Infeasible tiles (static ownership makes one an error); fallback routes and refusals each listed with witnesses;
  - the locality, box-border, grow, margin and order tests pass;
  - traverse offHeight ≤ 0.2 m and step ≤ 0.25 m both ways, under the repeat rule;
  - the `expectedFailure` on `test_two_windows_agree_along_their_shared_edge` is removed and the test passes;
  - R1's photo-mesh numbers are written; R1's bar is measured and every fault is on the worklist.
- **Visual inspection, owner checkpoint:** about 20 sheets, chosen from the seam witnesses, tile corners, deck ends and the platforms. Both reviewers give 0 `fail`: no visible seam, slit, step or straight line along the tile grid, from 100 m, at 30 m or at eye height. The yellow platform lines, rails and track beds are continuous across x = −2063.84 and −1813.84. Every witness is compared with the photo mesh, or with Google 3D or Street View where it is blind; unverifiable places are listed. The owner looks at the sheets before Phase 4.
- **Decide waves or edges first** from R1's measured core occupancy (U18).
- **Then freeze the holdout.**

R1 passing the full bar is not needed for CP3, but it is needed before R1 goes into the game. The street work that gets it there starts in Phase 0 (G3).

### Phase 4: hard regions in parallel (CP4)

**Blocked until** the photo mesh is cached for every region in it. R2-R8 and R11-R16 run at once: 266 targets plus closure, est. 30-50 CPU-h with the holdout (cost table below). Each region's pass is the bar plus CP3's seam criteria plus:

| Region | Specific criteria | Look for, top-down and at 1.6 m |
| --- | --- | --- |
| R2 River | bank and quay criteria; no pit at Palackého's east end (within 0.3 m of the photo mesh); rail-bridge deck ends pass the gate; Smíchov crossing ≥ 4.2 m or a reported conflict; stairs in the survey's direction | waterline against the plane, quay face, náplavka stairs, island banks, bridge ends |
| R3 Nusle | deck within the photo-mesh bar and 0.15 m of offset-corrected `031802` evidence; deck ends pass the gate; valley streets within 0.35 m of open evidence and never lifted; seams on the deck exact at every edge it crosses; rampart tops within 0.10 m; Z16 climbs west; Na Veselí under 5. května clear | deck edge from the valley, rampart terraces, Z16 landings |
| R4 Malá Strana | open-land and wall criteria; no ground overhanging a street; no path crossing a wall without steps or an opening; passages open | Thunovská at eye height (V1 showed a crumpled sheet), terraces from above |
| R5 Radlická | portals within 5 m; tunnel profile within grade everywhere; elevated roads ≤ 0.35 m off evidence; drives through both mouths arrive both ways | mouths, headwalls, ramp sides |
| R6 Karlín | rails within 0.02 m of DI; turnout criterion; Hlávkův trams within the photo-mesh bar; Těšnov trams on the ground; streets under arches ≥ 4.2 m or listed | viaduct arches, turnout, island |
| R7 Libeň | the review's cutting results kept; Balabenka levels | cutting walls, viaduct ends |
| R8 Malešice | 0 level-tag conflicts across every seam | yard tracks under the flyover |
| R11 Troja-Holešovice | portals within 5 m; streets over Blanka read LiDAR (surface reads > 0) with 0 blind reads; Holešovice bridge deck ends pass the gate | Blanka mouths, Bubny rail, bridge ends |
| R12 Flyovers | every upper lane that leaves before the deck has its own support change, passes the gate and is never lifted into the deck; streets underneath ≥ 4.2 m or listed | ramp splits from above, the underpass at eye height |
| R13 Barrandov | tram ramp within tram `GRADE` (0.09) and the gate; deck ends pass the gate | ramp and bridge ends |
| R14 Brusnice | 0 walls in reserved route volumes where tunnel faces cross streets; portals within 5 m | tunnel faces against the streets |
| R15 Embankment | 0 artificial walls (the one-tile wall seam gone); quay criteria | the náplavka wall along the tile edge |
| R16 Výstavní | the opening is open: 0 render triangles in its reserved volume, walked both ways | the portal at eye height |

- **CP4 also measures:** support intervals against the abutment test and mapped or surveyed structure ends (within 5 m, or listed); cost per tile; bytes per tile; the holdout against the bar per stratum.
- **CP4 passes when** every region meets its bar or has a worklist of general classes the owner has accepted as the next work; R1 has not regressed; the holdout's failures are all general classes; and a Fable review has read the results before rollout.

### Phase 5: the first rollout region (CP5)

- **Run:** `regions.py` proposes the first rollout region (expected round R1 or R2, whichever passes the bar first) with its boundary scores; R10 as the control for cost and size; R9 as U14 decides; the runtime and format 2 in the game.
- **CP5 passes when:**
  - the region meets the bar, and the boundary check passes on every segment;
  - the boundary from 100 m and every crossing at eye height show no line or step the reviewers or the owner reject;
  - bytes per tile within the owner's budget;
  - tile appearance within 10 % of `?nosolved` (the review's unexplained 2 s cold delay gone or explained);
  - `bench.mjs` p95 frame time within 5 % of `?nosolved` on its scenes;
  - the surfaces tuning ([The runtime](#the-runtime)) done: GPU memory and draw cost over the region measured, and the targets the owner set from those numbers met;
  - 0 drawn faults at internal edges; no object at base-map height inside a solved tile;
  - R9, if run: no read outside coverage, no crash on tracks outside coverage, every boundary closed by a skirt with no white gap at 100 m.
- **Then the owner decides** whether it goes to beta.

### Phase 6: transport census on a sample (CP6)

- **Run:** `city.py --transport-only` (S1 and S2) on a stratified 15 % sample of the 6,044 solvable tiles (about 910), plus every tile with a structure. The sample answers the question; a full census is run only as a measurement, if the sample leaves a class uncounted.
- **CP6 passes when:** refusals and fallbacks ≤ 2 % of sampled tiles; 0 crash classes left; the worklist holds general failure classes only, no site-specific entry.
- Measured beforehand: 2 of 4 arbitrary outskirts tiles failed (95_45 crashed, 76_39 refused); spike (c) gave about 13 classes on 300 tiles, and G1 the next count.

### Phase 7: more regions, then the city (CP7, only for a change that goes in)

- Rollout regions are added one at a time, each passing CP5's criteria. A city build is only for a change going in.
- **CP7 passes when:** CP3's seam criteria hold citywide; every shipped region meets the bar; a run with no changes is a no-op (0 tiles, identical bytes); `check-map-rebuild` passes; the owner reviews before any deploy.

## Using the machine

16 cores / 32 threads (Ryzen 9 9950X), 94 GB of RAM, 2.6 TB free on B:, the Arc A380 for games, the iGPU for the monitor.

**Processes.**
- `ProcessPoolExecutor(26)`, spawn, `max_tasks_per_child=40`.
- The initializer sets `OPENBLAS_NUM_THREADS=MKL_NUM_THREADS=OMP_NUM_THREADS=1` before numpy loads (without it each process commits about 1.5 GB) and `PYTHONHASHSEED=0`, opens the store read-only (`mode=ro&immutable=1`), memory-maps the 3.65 GB LiDAR once for all workers, and sets BELOW_NORMAL priority.
- Tiles are ordered heaviest first by the last run's `ms`. A ready tile starts as soon as its own inputs exist.
- **Reruns.** The national Dutch run lost 10 % of tiles on the first pass, mostly to memory ([P1](#prior-art-outside-the-project)). Each run ends with one rerun pass of crashed tiles at 2 workers' memory each, and the crash rate after it is what is reported.
- **Wall time.** With three colour barriers in S2 and three in S4, a region's wall time is roughly the sum, over the six steps, of the slowest tile. Tile 60_62 took 45 s to solve and 22 s to judge at a 90 m margin (67 s, measured). At design margins a tile costs far more: a full solve is 161-247 s at a 300 m margin and a reach window 83 s median at 450 m (measured in the spikes), against 24.7 s median at 90 m. The transport margin is set after the Lane S reruns. R1 is est. 20-45 min.
- **Memory, est.:** 26 × 0.35-0.6 GB + 3.65 GB LiDAR + the atlas (1-3 GB) + 3 Chrome sessions × 2.5 GB ≈ 30 GB.
- **Content-addressed keys.** key = sha256(the stage's code stamp, config, the atlas digests touching the box, the store feature hashes in the box, the LiDAR slice hash, the hashes of pinned edge records, frozen coefficients and S3-owned land). A byte-identical record stops the cascade. Completion records follow `chunk_cache` (begin clears, complete writes, resume checks both).
- **OSM index** (performance batch 1). Build it once per extract: `python -m terrain3.osm_index build` (about 15 s; writes `.cache/terrain3/osm/praha.osm.pbf.index.pkl`, 93 MB), and check it if in doubt: `python -m terrain3.osm_index check [--tiles N]` (osmium against the index on the map's box and N census tiles; with 80: 219,984 ways, 0 differences). `sources.osm_ways` then cuts each window from it in Python instead of running osmium twice per read (0.59 s wall and 2.2-3.05 child CPU-s a read, measured), with the same ways: both read OSM through one OPL reader and tag filter (`sources._opl`, `sources._kept`). The index holds the extract's size, mtime and sha256 and a hash of the reading code; on any difference it refuses to load (`osm_index.Stale`) and is never rebuilt on its own. That hash (`osm_index.code()`) takes osm_index.py's raw bytes, so a checkout with other line ends (CRLF against LF) refuses an index built from the other: rebuild it. A box's corners are read as osmium reads the `-b` string: its decimal digits rounded half away from zero to the 1e-7 degree grid (`osm_index.corner`). It is checked once per process, so rebuild it between runs, not during one. Without it, osmium as before. It adds about 0.34 GB a worker (its objects are frozen out of the garbage collector).
- `sources.unread` skips the 5 m band of the axes where every 0.5 m sample of the track is within 5 m × cos(π/32) − 0.25 m − 1 mm of one, so the difference is empty anyway (a tram junction's band took 8 CPU-s); otherwise it makes the band as before. (The band is GEOS's buffer with 16 segments a quarter circle, which holds everything within 5 m × cos(π/64); cos(π/32) leaves a margin.)
- 4-6 threads stay free for 3 game sessions (`game-lock.mjs`, `SOP_MAX_GAMES=3`) and agents.
- **Network.** Photo-mesh fetching (12 workers) runs alongside CPU work; it is bandwidth, not cores.

**Agents and the files each owns.** One owner per file avoids merge conflicts. The Phase 0 split makes this possible.

| Agent | Owns | Phases |
| --- | --- | --- |
| 1 Inputs | `sources.py`, `store.py`, `lidar_tm.py`, coverage; the `build.py` split; spike (c) | S-1 |
| 2 Atlas | `evidence.py`, `plan.py`, `corridors.py`, `trace.py`, `afoot.py`, `faces.py`, `atlas.py`; spike (a) | S, 2T |
| 3 Seams | `fill.py`, `build.py`, `fit.py`, `solid.py`, `ground.py`, `city.py`; spike (b) | S, 2S |
| 4 Water and classes | `water.py`, `witness.py` | 2-4 |
| 5 Checks | `area.py`, `region.py`, `seams.py`, `diff.py`, `places.py`, `photo.py`, `boundary.py`, holdout, `Real` tests; photo-mesh fetches | 0-7 |
| 6 Runtime | `src/solvedTerrain.ts`, `src/tiles.ts`, `payload.py`, `gpu-flags.mjs` | 2-5 |
| 7 Sheets | `sheets.py`, `photolook.py`, `compose.py`; 2 game sessions | S, 3-7 |
| 8 Traverse | traverse walks and drives; `regions.py`; 1 game session | 3-7 |
| Reviewers (2-3) | images only, no game | S, 3-7 |
| Browser | Google 3D and Street View | 3-7 |
| Fable | plan and checkpoint review at each gate | every gate |

Changes another agent needs in a file it doesn't own go to that file's owner as a request with a test.

**What runs at once.** While agents write code, the CPU runs measurements and earlier stages:
- in Phase 0, the G1 census reruns, B0/B1, U2-U4 and the photo-mesh fetch, and each fix's diff on the census and the 56 squares;
- in Phase 1, the store build;
- in Phase 2, R1 atlas iterations (minutes each) and the 2×2 runs;
- from Phase 4, region runs on 26 workers while 3 games shoot the previous round's sheets and reviewers judge images.

**Estimated cost.** Per tile at design margins (160-250 CPU-s solve plus about 22 s judge, from spike (b)), before any vectorisation:

| Step | CPU-h | Wall |
| --- | --- | --- |
| Census rerun, 300 tiles uncapped (Phase 0 step 2) | about 2 | 5-10 min |
| G1 census: 300 + 100 tiles at 90 m, about 60 at 300 m | 6-10 | 15-30 min |
| Pinned B_61_62 rerun (before Phase 0 step 8) | 1-2 | 10-20 min |
| Lane S reruns, two 2×2 blocks pinned and joint | 1-2 | 15-30 min |
| Store + LiDAR resample (once per issue) | 2-4 | 20-40 min |
| B0, B1, CP0 | < 1 | 15 min |
| Atlas, one region (1 km against 2 km boxes: U7) | 0.3-1 | 2-5 min |
| Atlas, city (U7) | 10-30 | 1-2 h |
| R1, 64 targets plus closure (S1-S6) | 4-8 | 20-45 min |
| Hard regions (266 targets plus closure) + holdout (200) | 30-50 | 1.5-2.5 h |
| Sheets round, 300 places (Arc) | GPU | 40-60 min first, 20-30 after |
| Transport census, sample (margin set after Lane S) | 4-8 | 20-40 min |
| City S1-S6 + checks (6,044 solvable tiles) | 300-460 | 12-18 h |
| No-change run | ≈ 0 | seconds |

All est., scaled from the spikes' measured per-tile cost. All 10,191 fully covered tiles would cost 460-760 CPU-h (18-30 h). The city figure is over the 300 CPU-h risk line below, so vectorising `on_side` and `lie` (surfaces are 51 % of tile time) comes before any city run.

**Exact speedups in the solve (performance batch 1).** `Surface.on_side` and `Surface.at` read a member only where it can count (within its reach, or possibly the nearest; a surface with a member whose heights are not all finite is read whole), `build.nearest_of` and `build.nearer_seen` do the same for `rough`, `nearest` and `ahead` (`rough` and `nearest` are `build.group_rough` and `build.group_nearest`), `Corridor.locate` reads the line once, and `Land._fit` builds its rows as arrays. Every mesh, payload and judge report is byte-identical. Solve CPU 0.45× at 90 m on 12 tiles and 0.64× at 300 m on 6 (measured on the prototypes), so the city figures above shrink by about a third; evidence (`Cover.of`, `limits_of`, `ends_of`) then dominates at design margins. The landing gate passed (R1+R2, the census and the squares: every mesh, payload and ledger hash and every judge report identical), so terrain3 keeps no copy of the old code: `test_terrain3_exact.py` compares each faster path, bit for bit, with the old code kept test-only in `pipeline/terrain3_reference.py`. Those are oracles for changes that keep every answer. When the solver's behaviour changes on purpose, change the faster path and its oracle alike, so the test still compares two readings of one rule, or retire that oracle and its tests and say so in the change; never loosen the bit-for-bit comparison to let a change through.

**Calendar.** None for now. The bar work comes first (Phase 0, G1-G3); a calendar follows G3, when it is known whether the bar is reachable.

## Risks and when to stop

| Signal | Action |
| --- | --- |
| The robust reweighting does not converge within its cap | Stop: the result depends on the window. Never ship a truncated fit. |
| The fit rejects or down-weights an in-scope survey line | Before Phase 0 step 5: listed as a known break of the owner's rule. After it: a bug, stop. A line leaves scope only for a vertex on another level or structure or a contradiction with neighbouring survey lines, never for its LiDAR offset. |
| G0 fails (B0 does not reproduce, or a test fails) | Stop: the baselines are not on known code. Find the difference before any fix. |
| G1 fails (> 10 % or > 10 classes over the 400 tiles after input hygiene) | No semantics fixes until the new classes are understood. |
| G2: a stratum worse on any kind | Revert or rework the fix that made it worse before the next fix. |
| G3: a stratum misses the G3 numbers after Causes A and B | Report the classes to the owner before the atlas is frozen. |
| Atlas locality fails at h against h + 150 m for a decision that can't be bounded (trace chains, giant groups) | Move that decision into a whole-feature job. |
| One dense box too slow or too large after the loop work (U7) | Smaller boxes with the same halo before anything else. |
| Any Infeasible tile in S2 | A missing clearance group: find it from the witnesses; never fix by re-solving. If they keep coming, switch to edge-first strip jobs. |
| Land conformity (e) shows > 0.3 m change within 2.5 m at > 0.5 % of edge nodes, or ramps at S3 land borders | Band import, then Helmert blocking; for S3, run S3 after S4-A. |
| Fallbacks or refusals over 2 % of a region, or crashes over 0.5 % after the rerun pass | Stop going wider; fix the solver first. |
| Any blind read, `lidar_used_under_cover` > 0, or a gap in mask coverage | It is a bug: stop. |
| Any fix needs a location-specific rule, a coordinate or a V2 height | Stop and redesign. |
| R2 can't put quay crests within 0.10 m on 95 %, or land shows through the plane | Stop the rollout at the river; redesign banks. |
| A region's photo-mesh median over 0.5 m off on open streets in more than 10 % of it | Stop: something is systematically wrong. |
| The street faults at the station don't fall toward 0 by CP4 | Report the remaining classes to the owner before more regions. |
| Holdout failures that are not general classes | Overfitting: go back to rules, not numbers. |
| Reviewers disagree on more than 20 % of gate sheets | Fix the rubric before trusting it. |
| Median S4 over 60 s per tile outside the centre, or extrapolated city cost over 300 CPU-h (already over, est., at design margins) | Vectorise `Surface.on_side` and `lie` (5.3 of 13.5 s in the profile) before any city run. (`on_side` and `at` pruned in batch 1; the evidence stage at 450 m is next.) |
| Bytes per tile over the owner's budget after format 2 | No rollout until it fits or the owner raises the budget. |
| No natural boundary passes the boundary check round a passing region | Grow the region to the next river, park or cutting; never bend V1. |
| Unread running-track metres reach the 10 % abort on a new issue | Find the missed DI input before relaxing the check. |
| The V1 readers misread the 20261130 issue | No base-map rebuild on it until they are fixed and checked against `praha_now`. |
| The owner rejects a straight tile-grid line or a step in any sheet | Stop growing and fix the cause. |

## Unknowns and the measurement that settles each

| # | Unknown | Cheapest measurement |
| --- | --- | --- |
| U1 | Tile cost across strata, and at design margins | **Answered by the spikes:** median 24.7 s at 90 m (p90 44 s); 83 s at 450 m; 161-247 s full solve at 300 m. The transport margin itself waits on the Lane S reruns |
| U2 | How tram heights moved from DI 20260930 to 20261130 (tram axes 169 → 299 in the station box, 9 old ids gone; rail 431 unchanged) | Diff tram ids and vertex heights, old record against `station-1130`: minutes. **Measured (step 2):** no height moved (160 kept ids identical, rail identical). The 139 new ids are copies of existing axes (within 0.11 m) that carry heights (tram length with heights 1,202 → 4,677 m; median +0.04 m against LiDAR), and the 9 gone had no heights. Readers must deduplicate them (step 3). |
| U3 | Whether `030902` boundaries are floors, soffits or footprints (in Praha 1 and 2: 450 at level −1, median −2.89 m, from the drafts) | Compare them with the solved platforms subway floors (204-206 m) and OSM rooms in the station box. Floors if ≥ 90 % of vertices lie within 0.10 m of a solved floor, soffits if as close to a ceiling, otherwise footprints only. **Measured (step 2):** the test can't run as written (no `030902` within 271 m of a solved underground floor); none lies on an OSM room or subway, 92 % lie under roads and pavements, about 3 m below LiDAR. Read as footprints (vaults and collectors), never as floors. |
| U4 | The offset of crash barriers above the carriageway on road decks | Median `031802` z minus transport-edge z on Wilsonova, Nuselský most and Hlávkův most. Switched on if the interquartile range is ≤ 0.05 m on each deck. **Measured (step 2): stays off.** Hlávkův most has no barriers on its deck, Wilsonova's barriers share their heights with sort-16 edges and have almost no carriageway edge beside them, Nusle's IQR is 0.054 m. |
| U5 | Whether the base map's water level sits below V3's banks and quay crests everywhere in R2 and R15 | Bank floor minus plane along the water outline, in the Phase 2 náplavka pair |
| U6 | Snap determinism of edge intersections from two tiles' line sets | A unit test with two clipped line sets, then CP2a's mismatch count |
| U7 | Atlas time, memory and box size | One dense R1 box after the loop work at the 450 m halo (a lower bound, so 600 m is timed too), as a 1 km box (about 3.6× its own area with the halo) and as a 2 km box; extrapolate by route count |
| U8 | How often frozen values make later tiles infeasible | **Answered by spike (b):** 0 of 7 edges with the plan on tile + 90 m, 1 of 7 with the plan cut to the tile. Plan on tile + 90 m is a requirement; CP2a and CP3 must show 0 |
| U9 | Whether fixed land and S3-owned land make ramps | seams.py (e) on the 2×2 blocks and R1 |
| U10 | Bytes per tile at full density, in format 1 and 2 | Format 1 measured in spike (c): p50 0.72 MB, 4.19 GB stratum-weighted. Format 2: R1 in Phase 2 |
| U11 | `t.look` time on the Arc against the iGPU with 3 sessions, and whether poses can be returned | Time 10 sheets with 1 and with 3 sessions, flag on and off, before the G3 sheets (not run in Phase S) |
| U14 | DMR 5G for the 411 straddling tiles | Owner decision. Without it they stay on V1 behind a boundary, and R9 tests skirts only |
| U15 | Metro tunnels without portals, and walks two storeys down or more | Answered 27 December: undrawn and listed, not faults, until the parallel metro station work; the two must line up (see the note on deep walks) |
| U16 | Building bases and door steps on solved ground | In R1: solved floor minus base terrain at building outline vertices, against the rule above, before CP3 |
| U17 | Whether `withKerbs` lowers walkers 0.12 m on solved asphalt, and the 2 s cold-load delay | One scene at a CP3 tile with `?nosolved` A/B |
| U18 | Waves or edges first: idle cores at the colour barriers | R1's core occupancy in S2 and S4 at CP3; prototype edge-first if over 30 % idle in S2 |
| U19 | The footpath bar: today's density per km of footpath | Accepted at ≤ 1 cluster per km. Spike (c): 1.5 listed, about 3.7 est., with capped fault lists; the uncapped B0/B1 and G3 give it by stratum |
| U20 | Photo-mesh size and fetch time per region | R1 and R2 in Phase 0 |
| U21 | How high the skirt is on open ground at a rollout boundary | `boundary.py` on R1's best boundary in Phase 3 |
| U22 | Why 2 of spike (b)'s 58 pinned edges differ by 1.35 and 3.28 mm when the other 56 are within 0.21 mm | Trace the rows at those two edges in the pinned B_61_62 rerun and Lane S's reruns; CP2a requires ≤ 1 mm |

U12 (photo mesh) and U13 (base map) were settled by the owner's decisions.
