# Terrain V2 across Prague

We held the fitter and runtime fixed and selected 30 new routes from the
original Prague graph. The control used the same game with its default map.
Only the second run mounted the 119-tile V2 overlay.

| Routes (six each) | Control drives | V2 drives | Control scans | V2 scans | V2 passed both |
| --- | ---: | ---: | ---: | ---: | ---: |
| Mapped bridge approaches | 1 | 5 | 0 | 4 | 4 |
| Junctions | 6 | 5 | 1 | 3 | 3 |
| Hills | 2 | 6 | 1 | 1 | 1 |
| Curves | 3 | 6 | 1 | 2 | 2 |
| Other stretches | 6 | 6 | 1 | 5 | 5 |
| **All** | **18** | **28** | **4** | **15** | **15** |

The control passed both checks at three locations. V2 retained all three
and added twelve. Twelve drives went from fail to pass and two went from
pass to fail. All 60 initial drives arrived. Median peak lift fell from
2.12 to 0.24 cm. The 90th percentile fell from 7.39 to 1.13 cm. Each map
had 59,313 height samples. No passing scan became a failure.

## What failed

A second scan widened the strip in half-metre steps from ±1 m. All 30 full
width measurements reproduced exactly. The first failing width depends on
whether the failure is a steep grade or a sharp change in grade.

| First breach of the 2.5 cm change-in-rise limit | Sites |
| --- | --- |
| Within ±1 m | P15 |
| Wider than ±1 m, before the final half-metre | P04 at ±2 m, P08 at ±5.5 m, P27 at ±3 m |
| Only in the final half-metre on either side | P01, P02, P11, P12, P16, P17, P19, P20, P24, P26, P28 |
| No breach | Other 15 sites |

At ±1 m, P04 and P24 failed only on rise, about 6.55 cm over half a metre.
That can be a steady hill. The original pass criteria are unchanged.
The strongest recurring signal is near the sides of the mapped carriageway.
Inspect pavement coverage and the transition to kerbs before attributing
every scan failure to the longitudinal road fit.

- **Repeatable bridge landing defect.** At P15 Lidická the pedestrian view
  shows a jagged transverse lip at the tram tracks. The sharpest longitudinal
  change in rise was 32.61 cm on the centreline, 41.45 m into the scan.
  Lift was 1.05 and 0.89 cm on the two control runs, 16.97 and 21.32 cm
  with V2. The coarser 3 m centre profile alone misses the lip.
- **Borderline ride at a junction.** At P04 Nad Havlem the ride kink rose
  from 4.75 to 6.63 cm. The repeat measured 4.69 and 5.60 cm. Both V2
  scans still failed. The patch of contrasting paving appears in both
  versions and does not by itself explain the ride.
- **Pavement coverage.** At P11 K Chaloupkám a pole appears in the road
  where the control shows pavement. At P19 Nad Želivkou, P24 Litošická
  and P26 Květová, asphalt covers part of the former pavement. These are
  visible differences even where the car stays smooth.
- **Bridge detail.** At P07 Bavorská the folded approach disappears but
  a square pavement end remains. At P08 Radlická the wall across the road
  disappears and lift drops from 67.01 to 0.29 cm. The scan still finds
  a 29.08 cm transverse change in rise. At P18 Černokostelecká the lane
  join improves but fewer barriers are visible. Check roadside detail
  separately from smoothness.

These categories can overlap. The original paired runs determine the totals.
The two repeat pairs only test reproducibility. Moving actors, parking,
vegetation and roof differences limit pixel comparisons.

## Crossing evidence

All 30 locations had IPR photo mesh coverage. The mesh was also a fitting
input, so it is a visual reference rather than independent validation.
The road graph and exposed approaches support Bavorská over Rozvadovská
spojka, Radlická over rail, Lidická over Hořejší nábřeží, and
Černokostelecká over Jižní spojka and a slip road. Dobříšská climbs beside
the rail yard. Its farther crossings above tracks and a path extend beyond
this drive. At P05 Türkova the graph indicates a bridge but neither the
relief nor bare-earth heights resolve a lower crossing. Its order remains
**unverified**. Hidden under-deck details also remain unverified. No
grade-separated crossing was identified along the other 24 sampled lines.

## How to repeat the comparison

Use the [same prerequisites as the fitter](terrain-v2.md), Node with
TypeScript stripping, and a running dev server. Use a fresh directory for
each experiment. The runner resumes completed batches in that directory.

```sh
out=$(mktemp -d)
cache="$out/cache"
uv run --project pipeline python pipeline/terrain_audit.py "$out"
uv run --project pipeline python pipeline/terrain_v2.py "$out/overlay" --regions "$out/regions.json" --cache "$cache"
node scripts/terrain-audit.mjs "$out"
node scripts/terrain-audit.mjs "$out" "$out/overlay"
node scripts/terrain-audit.mjs "$out" "$out/overlay" --widths
uv run --project pipeline python pipeline/terrain_audit_report.py "$out" --cache "$cache"
```

Open `index.html` in the output directory. The report pairs top-down and
1.6 m eye-level views with IPR Praha photo mesh relief. The optional
`review.json` maps route IDs to human observations. The raw scans, drives,
camera positions, centre profiles and classifications are in `results.json`.
For a repeat drive, put a subset of `routes.json` in a new directory and
run the two drive commands with that directory and the original overlay.

The selector assigns one route per point on a 6 × 5 grid, within 1 km.
It minimises total distance with a 100 m penalty for unnamed roads while
balancing the five groups. It excludes edges entering the earlier ten
windows plus 80 m. Each route covers 42 m either side of the test point.
Hills have at least 4% net ground slope. Curves have at least 20° heading
range after hills are selected. Tunnels, very sharp turns and roads narrower
than 3.5 m are excluded. This is a balanced stress test. Its pass rates
cannot estimate the fraction of all Prague streets that are smooth.

The existing approach test steers a sedan at a target of 40 km/h. It requires
arrival, deviation below 3.5 m, lift below 6 cm, a change in vertical travel
below 6 cm across successive sixth-second intervals and a change of grade
below 0.01 per metre. The separate surface test uses approximately 0.5 m
spacing, prefers the mapped deck where available and otherwise samples
ground. It requires less than 6 cm rise per step and less than 2.5 cm change
in rise along and across the road. The strip stops about 0.75–1 m inside the
mapped road edge. It can miss kerbs and can include paving if mapped widths
disagree with rendered widths. A passing drive only samples one path.

## Comparing two fitted versions

Keep the previous output folder with its overlay, measurements and images.
Use the same built map, survey cache and routes. Start a fresh output folder.
The current runner saves intermediate strip widths with each drive. The
separate `--widths` command remains available for an independent rescan.

```sh
next=$(mktemp -d)
cp "$out/routes.json" "$out/regions.json" "$next/"
cp -R "$out/fitted" "$next/control"
uv run --project pipeline python pipeline/terrain_v2.py "$next/overlay" --regions "$next/regions.json" --cache "$cache"
node scripts/terrain-audit.mjs "$next" "$next/overlay"
uv run --project pipeline python pipeline/terrain_audit_report.py "$next" --cache "$cache" --previous "$out"
```

The report measures the extra asphalt covering original pavement polygons
within 3 m of either side of the scanned strip. It excludes places already
mapped as both asphalt and pavement. This measures a change in material
coverage. It does not determine the true kerb position or the usable width
of a footway. The original scan widths and pass criteria stay fixed even
when they extend over a restored kerb.

## Second pass on the same 30 sites

The comparison uses the previous V2 run as the control. We kept the
routes, scan widths, 59,313 samples and pass limits fixed. We repeated
affected drives as the fit and bridge sampler changed. These sites are now
regression cases and cannot tell us how often the next unseen road will pass.

| Measure | Previous V2 | Revised V2 |
| --- | ---: | ---: |
| Drive passes | 28 | 30 |
| Full-width scan passes | 15 | 16 |
| Median peak lift | 0.24 cm | 0.14 cm |
| 90th percentile peak lift | 1.13 cm | 0.53 cm |
| Worst peak lift | 16.97 cm | 1.54 cm |
| New asphalt over mapped pavement | 685.2 m² | 131.8 m² |

At Lidická the transverse lip across the tram tracks disappeared. The worst
longitudinal change in rise fell from 32.61 to 0.10 cm. Peak lift was 0.12 cm.
The approach and deck still differ in brightness. A separate 46 m drive on
Hořejší nábřeží underneath passed with 0.20 cm lift. This extra drive used
approximately 3.3 m waypoint spacing and is outside the paired figures.
At Nad Havlem the ride kink fell from 6.63 to 3.72 cm, but the road edges
still fail the scan.

At K Chaloupkám the pole stands on pavement again. Bavorská still has a
square kerb end. All six bridge windows passed the deck regression check.
A 2.23 m footway join discrepancy remains at the other end of Palackého
most outside the driven section. The lower crossing at Türkova remains
unverified. Across four checked tiles the area of paved triangles whose
centres lay more than 30 cm from the ground fell from 12.5 to 11.1 m².

Fourteen full-width scans still fail. Only Nad Havlem and Litošická fail
within ±1 m, both on steepness alone. Wider scans include restored kerbs
in some places. The 90th percentile transverse change in rise actually
increased from 9.79 to 11.72 cm. Compare each failing sample with the
surveyed kerb and the usable carriageway before smoothing those edges.

The separate regression runs covered the Strahov portals, the crossings,
the station garage and the lane grids. The final Mozartova lane grid
measured 1.90 cm against a 2.5 cm change-in-rise limit. All three separate
holdout grids passed. Two of six holdout drives still failed. Dobrovolského
reached 10.62 cm lift with the original waypoints and passed with denser
ones. On 5. května the original drive passed, but the 4 m waypoint run
strayed 3.7 m against a 3.5 m limit.

## Surveyed carriageway audit

The third run kept the second pass terrain, route geometry, starting lines,
camera settings and limits. It reproduced every full-width peak exactly over
59,313 samples. The same 14 strips failed and all 30 fresh drives passed.

The independent boundary comes from the original IPR DTM ZPS set 2 road
polygons, before smoothing or filling. On each scan row, intersect a normal
with the road containing the axis. Take the first exit on each side. Do not
cross an island or extend into a parking bay. The two distances in
`kerbs.json` are left and right in metres. A null edge means no established
boundary within the search, which extends 8 m beyond the original strip.
The scan never expands past the old grid. It cannot certify unsampled lanes.

Use the sampled road level. A continuous surveyed approach connected to
the surveyed deck can change levels at a different station from the game.
Align the mask to that first span only if it overlaps the game deck. Keep
the original game heights, including at the join. Where a span has no
survey support, retain the original result and flag unsupported failures.
For example, only 1,596 of 3,230 samples on Dobříšská have matching road
coverage. The lower crossing at Türkova remains unverified.

47,767 samples fall on connected surveyed road. Require the complete
two-point rise or three-point change in rise to lie on that road, including
the line between points. Of 6,086 overlapping failed comparisons, 5,191
include mapped non-road surfaces, 822 remain on the road and 73 have
insufficient evidence. All 73 are on Litošická. Comparisons are not
independent defects.

| Outcome | Sites | Interpretation |
| --- | --- | --- |
| Outside only | Werichova, Na Výsluní, Nad Želivkou | All failures touch mapped pavement, parking or greenery. |
| Kerb zone | Koterovská, K Chaloupkám, Milešovská, Pražákovská, Květová, K Bohnicím, Vršní | Every remaining failed comparison reaches within 14 cm of the surveyed edge. Keep these seven red for kerb and surface alignment. |
| Interior grade | Nad Havlem, Litošická | At least 50 cm inside, peak rises are 7.06 and 6.51 cm per roughly half metre. Neither interior change in rise exceeds 2.5 cm. |
| Interior kink | Radlická, Sklářská | Sharp longitudinal changes survive well inside the surveyed road. |

The 50 cm inset is a sensitivity test at one grid interval. It never replaces
the strict road result. Eleven sites still fail within the measured boundary.
The same two interior kinks remain if the diagnostic inset is reduced to 15 cm.

- **Radlická, P08.** On the approach over the railway, the game deck begins
  about 8 m earlier than the surveyed span. The two offending lines are
  5.5 and 6 m right of the axis. The larger change is 3.29 cm at
  50.0555032, 14.3729778, with 67 cm minimum clearance. The other is 2.89 cm
  with 1.17 m clearance. The IPR relief rises more gradually there.
- **Sklářská, P12.** At 50.0564919, 14.5369701, 3 m left of the axis, one
  2.94 cm change survives with 1.19 m clearance. The corresponding photo
  mesh profile is smoother. Check the lateral extent before changing the fit.
- **Grades and alignment.** Litošická's median rise near the centre over
  the steep rows is 6.14 cm in the game and 6.08 cm in the photo mesh.
  Vegetation obscures parts of Nad Havlem. The surveyed polygons put 36
  axis samples on greenery there and 24 on pavement on Litošická. Treat
  those conflicts as unresolved. A smooth grade alone is weak evidence
  for flattening either hill.

To repeat, use the same fitted overlay and mesh cache as the second pass,
a running scene server and local DTM district packages in
`pipeline/.cache/dtm/ZPS_OPL`. The output includes an offline gallery
with hoverable sample rows and the exact coordinates of failed comparisons
in the JSON file. The report checks route identity and the original pass
flags against the previous run.

```sh
audit=$(mktemp -d)
cp "$next/routes.json" "$next/regions.json" "$audit/"
node scripts/terrain-audit.mjs "$audit" "$next/overlay" --grid
uv run --project pipeline python pipeline/terrain_kerbs.py "$audit" --previous "$next" --cache "$cache"
```

## Separating the road profile from the kerb

The follow-up used the same 30 routes, fitted tiles and game camera views.
It kept the 6 cm rise and 2.5 cm change-in-rise limits. The middle run
replayed the full grid with the profile change alone. The final run repeated
the drives and images with the kerb change enabled. The report checks
coordinates and sampled levels for every point in all three grids.

### Fitted road profiles

A wheel near a segment end was penalised twice for its distance beyond
that end. The segment distance already includes this longitudinal component.
Adding a second penalty made the weighting switch rapidly at two-metre
stations. At Radlická the road bends at the landing. At Sklářská a narrow
branch diverges from a wider road. Both arrangements put the outer wheel
track near several segments with different grades and crossfalls.

Separate the longitudinal and lateral distances. Only widen the lateral
weighting on a wide road. Where a deck plane is also projected onto the
ground, average the same planes on both levels. Apply the longitudinal
taper to the reach of the projected fit after computing the mean. Retain
the independent height gate for an underlying road. Removing the taper
entirely regressed footways in two bridge windows. With it restored on
the footprint, all six windows passed the strict bridge comparison.

The longitudinal peak on the connected surveyed road at Radlická fell
from 3.29 to 1.32 cm. Sklářská fell from 2.94 to 2.32 cm. These figures
include the outermost valid measurements, without a kerb inset.
The profile pass alone still left all seven kerb cases.

### Kerb alignment

For the seven cases, the road polygon already covered almost every sample
in the offending comparisons. The raster was thresholded to whole 25 cm
cells and clipped to a maximum 12 cm drop before bilinear interpolation.
A wheel just inside the polygon could therefore ride partway up the ramp
even though the asphalt mesh stayed at street height.

Terrain V2 tiles now retain fractional coverage through the blur and
interpolation. Half coverage puts the wheel at street height. A smooth
ramp occupies the pavement side. Apply the bridge and tunnel fade at the
actual sample position, independently of coverage. The legacy depth field
and the road and pavement polygons are unchanged.

| Measure | Before | Profile | Profile and kerbs |
| --- | ---: | ---: | ---: |
| Fixed-width grids passing | 16 | 17 | 19 |
| Sites with failures on the surveyed road | 11 | 9 | 2 |
| Sites with interior kinks | 2 | 0 | 0 |
| Sites with failures confined to the kerb zone on the road | 7 | 7 | 0 |
| Radlická peak longitudinal change in rise | 3.29 cm | 1.32 cm | 1.34 cm |
| Sklářská peak longitudinal change in rise | 2.94 cm | 2.32 cm | 2.34 cm |

All seven kerb sites now have peak changes in rise below 0.56 cm on the
connected carriageway in both directions. All 30 final drives passed.
Maximum lift fell from 1.54 to 1.22 cm. The original wide strip still
fails at 11 sites. Nine have only off-road failures, including Sklářská.

The 664 remaining failures entirely on surveyed roads are all rises on
two hills. Peak rise on Nad Havlem increased from 7.65 to 7.97 cm and
Litošická fell from 7.48 to 6.60 cm. Retain the grade warnings. The
65 unresolved comparisons on Litošická include 19 transverse checks.
The survey supported 47,767 of 59,313 samples. P25 has no matched road
coverage and only its original grid and drive can be assessed. The
lower crossing at Türkova remains unverified.

To compare three runtime revisions, capture the initial and final runs
with `--grid`, and the intermediate run with `--grid --widths`. Use the
same fitted tiles each time. Each directory needs the original routes
and region list. In the interactive comparison the first table shows
the final run and the second compares the same road mask at each stage.

```sh
uv run --project pipeline python pipeline/terrain_kerbs.py "$final" \
  --previous "$before" --intermediate "$profile" --cache "$cache"
```

### Additional outer-lane drives

The standard drives aim near the axis. Two extra sedan drives at 40 km/h
followed points about 4 m apart, 5 m right of the Radlická axis and 2 m
left of the Sklářská axis. These are separate from the 30 paired runs.
The initial Radlická edge ride reached 0.01087/m change in grade per
metre, above the 0.01000/m limit even though the half-metre grid passed.

At a two-arm level transition the fit penalises crossfall at the shared
node because the lateral axes can point in opposite directions. A banked
through road could flatten briefly at that node. For arms long enough to
supply three stations clear of the joint, orient their slopes away from
the node. Where both show a consistent bank in travel direction, use the
average at the transition and interpolate back to the fitted bank on
each side. Leave short arms, turns, opposing banks and junctions with
more than two arms alone.

Six of the 30 route windows had changed tiles. We drove and rescanned
all six and retained the other 24 runs. All 30 normal drives still passed,
as did the two additional edge drives. The final peaks on the surveyed
road were 0.66 cm at Radlická and 2.29 cm at Sklářská. On the additional
drives, the maximum change in grade per metre was 0.00210/m and 0.00144/m
respectively. The car stayed within 0.2 and 0.4 m of the offset routes.
The classifications in the table are unchanged by this fourth stage.
To include that stage in the comparison above, set `$final` to the last
run and supply the earlier kerb pass with `--aligned "$aligned"`.

### Scenario checks

All seven main scenarios had passing results. After rebuilding the
landing profiles we reran lanes, crossings, approaches, station and
edges. The Strahov portal and station garage walking checks passed
in the kerb run. The earlier exit-ramp drive had strayed 2.6 m and
reached 0.0150/m. The repeat strayed 1 m and reached 0.0018/m.
The different paths limit how much of that improvement can be
attributed to the fit.

All three holdout surface scans passed. The same two driving failures
remained. Dobrovolského recorded 9.35 cm lift with the original
waypoints, falling to 0.12 cm on the 4 m repeat. On 5. května the
original drive passed and the 4 m repeat strayed 3.7 m against a
3.5 m limit.

## Second independent set of 30 routes

Route IDs below belong to this set only. The selector shifted the grid
0.010° west and 0.006° north and rejected edges entering a 250 m buffer
around the previous 85 m windows. It kept the original quotas and excluded
the seven regression windows and three holdouts as before. No driving edge
was reused. The nearest new route was 527 m from an earlier sampled route.
The minimum separation within this set was 1.92 km. Selection used the
source graph before any results were measured.

We compared the default game map with the current V2 overlay in the same
runtime. Each run used the same 84 m routes, sedan, 40 km/h target, scan
limits and clear 11 am lighting. We compared the overhead and 1.6 m views
against IPR Praha photo mesh relief. The mesh also contributes to the fit,
so it is useful for checking the scene layout but cannot independently
establish centimetre accuracy.

### Paired results

The table includes one assisted build at P04, detailed below. Counting
only the 29 sites that built unassisted gives 17 → 29 passing drives and
6 → 20 passing full-width scans. No passing route became a failure on
either test. There were 56,861 identical sample positions per map, of
which 48,995 lay on connected surveyed road. The median peak lift per
route fell from 1.89 cm to 0.13 cm. The median change in vertical travel
fell from 5.73 cm to 0.64 cm.

| Six routes per group | Default drives | V2 drives | Default scans | V2 scans |
| --- | ---: | ---: | ---: | ---: |
| Bridge approaches | 0 | 6 | 0 | 6 |
| Junctions | 4 | 6 | 2 | 4 |
| Hills | 6 | 6 | 2 | 4 |
| Curves | 4 | 6 | 2 | 4 |
| Other stretches | 3 | 6 | 0 | 3 |
| **All** | **17** | **30** | **6** | **21** |

### Nine remaining full-width failures

| Evidence on V2 | Sites | Interpretation |
| --- | --- | --- |
| Interior | P20 Horoměřická | 65 transverse failures entirely on surveyed asphalt |
| Kerb and gaps | P11 Na Slatinách | Six on-road failures within 10 cm of a boundary, four uncertain and 120 outside |
| Survey gaps | P19 K Šárce | 28 uncertain and 68 outside, none confirmed inside |
| Outside only | P10 Na květnici, P13 Stochovská, P17 Zvěřinova, P21 Maďarská, P26 Štěpnice, P28 Hovorčovická | Every failing comparison included a mapped exclusion |

The number of sites with any failure on connected road fell from 23
to two. With 50 cm clearance it fell from 19 to one. The two sites
without connected survey coverage, P07 Ke Konstruktivě and P25 Akátová,
passed their original V2 strips and drives. Their kerbs are unverified.
The survey only checks samples in the original strips. It cannot certify
an entire road or the area below a deck.

**P20** deserves a closer look. Over about 32 m near the fork the right
side bends down. At the worst cross section, the heights at 1.5, 2 and
2.5 m right of centre relative to the centre were +0.60, −0.94 and
−7.62 cm. The change in rise was 5.13 cm against a 2.5 cm limit.
The comparison was 1.46 m inside the surveyed boundary and each point
was on the game's road polygon. At those same three positions the
default heights were +0.17, +0.22 and +0.28 cm. The default failed
elsewhere on the route. The route-level pass count hides this local
regression.

**P11** has the largest on-road change in rise at 20.86 cm near the
edge. With 50 cm clearance the peak along the road is 0.25 cm. This
warrants a separate kerb alignment investigation.

### Visual review and crossings

The transverse lips at P03 K Barrandovu and P04 Jižní spojka disappeared.
The largest remaining visual seam is P23 Spojovací. Two rounded dark
asphalt ends stop abruptly on a light slab. P22 Vrbenského still pinches
at a rectangular apron. At P29 Vysočanská the divider changes width
abruptly and a dash is interrupted. All three pass both numerical tests.

We checked the map graph and IPR relief at all 30 sites. P04 carries
Jižní spojka above Na strži. P22 carries Vrbenského over the footway and
Argentinská beyond the end of the drive. P23 passes above Sokolovská
and its tramway. P29 passes above Liberecká. P03 spans wooded terrain
with the lower track farther along hidden by vegetation. P24 Kolbenova
runs across a diagonal cutting beside the tramway. The lower track at
P03 and use of the cutting at P24 remain unverified. The other 24 samples
had no identified grade-separated crossing on their test lines.

### Additional driving checks

We repeated all six bridges plus P05, P09, P11 and P19. All ten failed
again on the default map and passed again on V2. The grids reproduced
exactly on each map. At K Barrandovu peak lift was 29.0 and 29.8 cm on
the default map versus 0.46 and 1.13 cm on V2. At Jižní spojka it was
20.36 and 20.37 cm versus 0.11 and 0.06 cm with the adapter.

Three more V2 drives followed P20 through rows 56–160 of the scan at
4 m waypoint spacing. Starting on the requested line, the sedan passed
at the centre and at 2 and 2.5 m right. It strayed at most 0.4 m. Peak
change in vertical travel was 0.74, 0.92 and 1.63 cm respectively. These
drives ran along the depression. Crossing it laterally remains untested.

### Build failure and control check

The unmodified builder stopped on P04 Jižní spojka. Offsetting the lane
guide produced a multipart line. The code both assembles the solid paint
and cuts the dashes assuming a single line. P04 alone reproduced the
exception. The other 29 windows built successfully together.

For the comparison we used an audit-only adapter in the evidence bundle.
It emits each solid piece separately and clips dashes by cumulative distance
across the pieces, checking the length of every clip. It creates no connector
across a gap. Only P04 generated multipart markings. Of the 113 tiles in
the successful 29-site build, 111 matched the corresponding audit tiles
exactly after JSON parsing. The other two differed in polygon representation
with 0 m² symmetric difference for road and pavement. Treat P04 as a build
failure with a separate assisted result. The production pipeline is unchanged.

### Reproduce this sample

The first command recreates the previous selection without building it.
Use the same source map and local survey data as above. The paired report
checks starting poses, camera positions and scan coordinates. Add a
`review.json` keyed by route ID to include observations in the gallery.

```sh
previous=$(mktemp -d)
out=$(mktemp -d)
uv run --project pipeline python pipeline/terrain_audit.py "$previous"
uv run --project pipeline python pipeline/terrain_audit.py "$out" --exclude "$previous"
# Copy build_audit.py from the evidence bundle into $out first.
PYTHONPATH=pipeline uv run --project pipeline python "$out/build_audit.py"
node scripts/terrain-audit.mjs "$out" --grid
node scripts/terrain-audit.mjs "$out" "$out/overlay" --grid
uv run --project pipeline python pipeline/terrain_audit_report.py "$out" --cache "$out/cache" --survey
```

Open `index.html` for the paired images and `kerbs.html` for surveyed
cross sections. The coloured grid shows V2. The table compares both maps.

## Split markings and neighbouring hillside streets

V2 still uses the original graph and survey windows. No site IDs or
coordinates enter these decisions.

A parallel offset can split into several disjoint lines at a tight bend.
Solid stripes now emit each piece. Dashed stripes carry the same 3 m
paint and 6 m gap schedule through the cumulative lengths of the pieces.
A dash crossing a break is split, with no line drawn across the gap.
For portals only the component beside the mouth can follow its tangent.
The normal build now completes the second 30-site set including Jižní
spojka. Its deck and paint data match the previous audit adapter.

At Horoměřická the lower street's extended shoulder reached onto the upper
street. The runtime also used this enlarged width to weight the adjoining
planes. Inspecting fitted cross sections reproduced the 5.13 cm transverse
change in rise even with a constant terrain grid underneath.

The general check compares fitted ground stations across neighbouring
streets. Their nominal carriageways must be apart, their graph endpoints
distinct, and the optional shoulder must reach the other road's outer
sample track. A single nearby station is insufficient. Two consecutive
stations must see more height separation than the solver's maximum 3.5%
crossfall can cover. Limit the extension for that edge while keeping
support through the wider of the two measured kerbs and the nominal
half-width. This preserves the ordinary transition to the bank. The
sampler, terrain format and driving thresholds are unchanged.

Applying a narrower weighting to all roads caused a regression at
Výstavní. Removing the whole shoulder between separate roads got the
upper route through its scan but raised peak lift on the lower road's
right track to 6.77 cm. The final fit kept the measured width. On three
repeats at 2.5 m right of centre on V Šáreckém údolí the sedan lifted
5.25–5.45 cm, compared with 4.39–4.71 cm before this iteration. These
are below the 6 cm threshold, with less headroom than before.

On Horoměřická the original three samples at the defect changed from
+0.60, −0.94 and −7.62 cm relative to the centre to +0.74, +0.98
and +1.20 cm. The largest transverse change over the whole route is now
2.41 cm near the junction against a 2.5 cm limit. The regular drive and
three drives along the centre and right tracks passed. An additional
probe 3.5 m left on the next segment of V Šáreckém údolí strayed about
4 m and failed on both versions. Its peak was outside the fit window.
## Bridge asphalt and lane continuity

A routing node can be metres from the end of the slab. The old asphalt
ribbon ended in a round cap at that node, although the markings followed
the whole chain. Continue the asphalt onto the adjoining ground section of
the same chain, clipped to the connected upper footprint. Assemble the
footprint across tiles first. A separate crossing on the same road receives
no extension across the gap.

For an undivided road with both measured kerbs beyond the nominal width,
the span can be split into a central strip and separate footways. Restore
missing road only where the measured corridor also intersects the mapped
bridge and connects to the existing span. This runs after fitting the
ground axes and repairing ground polygons to preserve the road below.

On Spojovací the missing asphalt within the original scan strip on the
deck fell from 78.9 m² to zero. At Vrbenského the extra width connected
the central span to the wider approach. The first experiment also moved
lane guides on Argentinská underneath. The final surface pass leaves
all ground road polygons and drive axes unchanged. All six fresh bridge
approaches passed their scans and drives, as did the separate crossing
scenario including Průmyslová. Small gaps outside the deck remain in the
ground polygon measurement at Vrbenského (0.28 m²) and Kolbenova
(0.004 m²). The exact lower use at Kolbenova is still unverified.

### Regression results

We reran both 30-route sets with their original grids and drives. After
the separate surface pass and last shoulder adjustment we rebuilt all four
sets of windows and repeated affected checks, retaining the other runs.

| Sample | Drives passing | Full strips passing | Interior kinks |
| --- | ---: | ---: | ---: |
| First 30 | 30 | 19 | 0 |
| Second 30 | 30 | 22 | 0 |

Only the Horoměřická grid differed from the previous V2 results across
116,174 sample positions. Keep the two steady-grade warnings, incomplete
survey coverage and the other edge findings above. All seven original
scenarios passed the grade run. The crossing and edge scenarios also
passed their respective reruns after the bridge and shoulder changes.
All three holdout scans passed. The two
previous holdout driving failures repeated. Dobrovolského recorded 9.13 cm
lift on the original line and passed at 4 m spacing. The 5. května drive
passed the original line and strayed 3.7 m at 4 m spacing. The independent
holdout suite is still red. The original region build also still skips
a portal whose tunnel profile cannot reach a valid floor.

## Surveyed kerbs at tile corners

Na Slatinách exposed a discontinuity in the height sampler. A grid point
9 cm inside the surveyed road was 3 cm east and less than 1 cm south of
a four-tile corner. The road polygon contained it. The tile clamped its
blur and interpolation to its last cells, which covered mostly pavement.
At the next sample, the adjoining tile saw asphalt again.

The V2 builder now clips the eight neighbours’ asphalt, setts, tram beds
and parking to a 50 cm border. The worker draws this coverage into two
extra cells on each side, one for the blur and one for interpolation.
The coarser bridge and tunnel fade retains its own origin. Older overlays
without neighbour data still use their original boundary behaviour.
No road or pavement outlines, test widths or pass limits changed.

On the problem track 2.5 m left of centre, the height fell 10.43 cm at
the spike. The peak longitudinal change in rise on connected road fell
from 20.86 to 0.25 cm. All six on-road and four uncertain failures
cleared. All 120 remaining failures include a surveyed exclusion.
The original drive passed in both builds. At 40 km/h on paths sampled
every 4 m, the centre and both 1.5 m offsets also passed in both builds
with less than 3 mm of lift. The normal overhead and eye-level views show
little change. The IPR photo mesh shows a tree-lined surface street here.

To isolate this effect, compare the two independent kerb samplers at
the same position every 10 cm along a shared tile edge. The browser
check disables the bridge and tunnel fade and excludes base terrain.
It rebuilds the earlier sampler from the same road polygons.

```sh
node scripts/check-kerb-seams.mjs "$fresh/overlay" "$kerbs/overlay" "$regions/overlay" "$holdouts/overlay"
```

| Overlay | Shared edges | Differences over 2.5 cm before | After | Largest after |
| --- | ---: | ---: | ---: | ---: |
| First 30 | 114 | 2,742 | 0 | 1.11 cm |
| Second 30 | 113 | 2,671 | 0 | 1.56 cm |
| Original regions | 66 | 2,105 | 0 | 1.36 cm |
| Holdouts | 22 | 904 | 0 | 1.33 cm |

The 787,815 comparisons include shared endpoints and repeated map areas
across overlays. A comparison is a sample, not a separate road defect.

### Replaying both route sets

All 60 drives passed. The two fixed-width grids still passed on 19 and
22 routes respectively. Of the 19 red strips, 16 have failures only
outside the connected road, two have sustained steep grades and K Šárce
has incomplete coverage at the failures. Three other routes passed their
grids without connected survey coverage and remain unverified.

Only 20 of 116,174 sample heights changed. The builder emitted identical
tile data apart from the new neighbour polygons across 304 sparse tiles.

| Route | Changed samples | Largest absolute change | Survey at changed points |
| --- | ---: | ---: | --- |
| Na Slatinách | 8 | 10.43 cm | One road, two unknown, five garden |
| Vršní | 5 | 4.42 cm | Pavement |
| Nad Želivkou | 3 | 0.55 cm | Pavement |
| Sklářská | 1 | 0.11 cm | Green verge |
| Nad Havlem | 3 | 0.09 cm | Green verge |

The comparison count outside the surveyed road increased by one on
Sklářská and decreased by four on Vršní. The peak change in rise on the
road stayed the same on all four streets besides Na Slatinách. The largest
increase in suspension lift among these drives was on Vršní, from 0.55 to
2.75 mm. These runs do not establish a general ride improvement.

The IPR relief and game views show surface streets at the changed
locations. Tree cover obscures part of the junction at Nad Havlem.
Reviewing the overhead and eye-level pairs revealed no new visible break.

Six of the seven original scenarios passed together. In the last one
the Mozartova exit-ramp drive missed the exit and strayed 47.3 m. The
whole edge scenario passed in a fresh browser. Three additional ramp
runs per build stayed within 1 m of the route and passed. The two
builds returned identical heights at all 7,225 positions across a
12 m strip. The cause of the intermittent departure remains unverified.

All three holdout scans passed. The same two drives failed. Dobrovolského
reached 9.34 cm lift on the original path. At 4 m spacing the car on
5. května strayed 3.7 m. Both passed on the alternate path.
The unsupported tunnel portal noted above was still skipped.

## Driving the same line at different waypoint spacings

The two recurring holdout failures had different causes in the shared
scene driver. We kept the fitted map, sedan, 40 km/h target, route lines,
sampling cadence and acceptance limits fixed. The following measurements
come from instrumented replays. Small differences between runs are normal.

**Dobrovolského.** The line enters a bend with three short segments, then
runs straight for 112.35 m. Once the last vertex of the bend was within
9 m, the driver aimed at the far end of that straight. The car centre
missed the line by 3.01 m. Comparing tyre coordinates at 6 Hz with the IPR
polygons placed 30 of 292 samples on pavement, as far as 94 cm outside
the road. Two tyres were on the pavement at peak lift. The car really did
climb the kerb. The IPR photo mesh shows a surface street by the sports
ground.

**5. května.** The IPR mesh and the game show the main road crossing
above Na Veselí. The game reports 5.46 m between levels at the check.
Subdividing the approach to a maximum interval of 4 m yielded many
2 m segments. The deviation check started three segments behind the
steering target. At one sample the first segment it considered began
12 m into the route, while the car was only 8.32 m along it. This gave
3.69 m of apparent deviation. Independently projecting the recorded
positions onto the whole polyline gave a peak of 3.04 cm.

The driver now projects the car onto the local polyline within 9 m along
the route either side of its previous position. This keeps later crossings
out of the search. It measures deviation at that projection and aims 9 m
ahead along the line, interpolating inside long segments. The 6 m arrival
radius is unchanged. This affects scenarios using `t.follow`. It changes
neither player controls nor traffic or vehicle physics.

| Instrumented drive | Peak lateral distance before → after | Peak lift before → after |
| --- | ---: | ---: |
| Dobrovolského, original | 3.01 → 0.97 m | 9.83 → 0.11 cm |
| Dobrovolského, 4 m | 1.27 → 0.97 m | 0.12 → 0.12 cm |
| 5. května, original | 2.85 → 3.19 cm | 0.20 → 0.20 cm |
| 5. května, 4 m | 3.04 → 3.29 cm | 0.17 → 0.16 cm |

Distances here use the recorded car centres and the entire line in both
runs. After the change all 284 wheel positions on each Dobrovolského run
fell on surveyed road. The uninstrumented holdout scenario passed all
three surface scans, the crossing check and all six drives. Use
`node --test scripts/test-follow-route.mjs` to check spacing, real
departures, return legs, repeated points and arrival independently.

All seven original scenarios passed together, including the Mozartova
exit ramp. Both Prague samples passed all 60 drives on the unchanged
overlays. All 116,174 grid positions and heights matched the kerb run
exactly. The same 41 full strips passed. The 19 remaining wide-strip
findings are unchanged. Reported deviations from the earlier driver
should be remeasured before using them to judge a terrain change.

## Paired drives on surveyed carriageways

Generate a second driving path once from a completed reference run with
`--grid`. Reuse the resulting file for every map under comparison. The
first argument is the original route file, the second is a folder of
measurement batches, and the output must be a new file.

```sh
pipeline/.venv/bin/python pipeline/terrain_drive_paths.py \
  "$audit/routes.json" "$audit/fitted" "$paired/routes.json"
node scripts/terrain-audit.mjs "$paired" "$overlay" --grid
```

The path generator uses the grid coordinates and deck presence to choose
the matching IPR DTM carriageway. It ignores fitted heights, scores and
vehicle telemetry. At each half-metre station it takes the midpoint of
the connected road section containing the mapped axis. It rejects sudden
widening into side streets and sections shorter than a car, smooths the
lateral offsets and returns toward the mapped axis across long gaps.
`centre.used` counts stations with accepted pairs, before interpolation.
Zero means the whole drive used the mapped line. Partial coverage is
common and should be reported separately from full coverage.

The audit still scans and photographs the mapped line. It drives that
line first and records `mappedDrive` and `mappedStart`, then drives
`driveLine` and records `drive` and `start`. Files without `driveLine`
retain the original single drive. Use a fresh results directory after
changing any path or overlay. Both drives use the same car, target speed
and thresholds. A centre drive tests the surface and does not model legal
lane choice in traffic.

## Narrow ground forks and the 160-route regression

At the at-grade fork of Ke Kozím hřbetům and Starosuchdolská, both
graph edges have a nominal width of 8 m. The kerb distances on the
descending branch add up to 3.37 m. Its plane influenced the uphill
road well beyond those kerbs. Reducing the entire contribution exposed
the base surface on the descending arm and failed a separate drive.

Terrain V2 now reduces the relative weight of a narrow two-way arm at an
acute ground fork when the nominal width taper missed it. The initial
weight uses the squared measured to nominal width ratio. It recovers as
the two axes separate. The optional final RoadGrade field affects only
the weighted average. Full fitted coverage is preserved on the branch.
Older profiles default to unit weight.

The worst connected crosswise second difference on Ke Kozím hřbetům
fell from 2.58 to 1.36 cm at the same 0.5 m sample spacing. The original
failing triple now measures 1.06 cm. The wider strip still has 445
outside and 21 uncertain differences. The separate 38 m Starosuchdolská
strip at ±1 m passed, as did its drive with 2.31 cm peak lift.

All seven original scenarios and the holdout suite passed. The three
automatic batches retained all 324,466 sample positions and level masks.
Only Ke Kozím hřbetům and Litošická changed by more than 0.00000001 m.
The latter changed by at most 0.013 mm. The independent survey classified
98 strips as clear at full width, 53 as outside only, six as unresolved
and three as interior grade. No interior kink remained. The interior
grade findings were Skloněná, Nad Havlem and Litošická.

Of 160 mapped drives, 159 passed. All 59 fully supported, 92 partly
supported and nine mapped fallback replays passed. The mapped
Meziškolská drive started just 9 cm from the right kerb. Its peak lift
varied from 61.9 to 111.5 cm in two runs. Centring reduced it to 0.45 cm
in both, with identical terrain samples. The original failure remains
recorded. Existing imagery and coverage limitations still apply.

## Roadside visual regression

The [roadside rendering pass](terrain-v2.md#roadside-rendering-checkpoint)
reused the five sparse overlays from the narrow-fork run. Across all
160 automatic routes, all 324,466 grid samples matched exactly, including
the coordinates, heights and deck availability. All intermediate strips
also matched. The full-width pass count remained 98. The comparison
covers sampled lines and cannot establish that every mesh is watertight.

| Primary run | Previous | Roadside pass |
| --- | ---: | ---: |
| Mapped drive | 159/160 | 158/160 |
| Centre drive with nine mapped fallbacks | 160/160 | 159/160 |

Keep the primary counts separate from these three fresh-browser repeats
with collision recording.

- Meziškolská failed the mapped drive every time, with wall contacts on
  all three repeats. Every centred run passed.
- Nebušická timed out on its first mapped drive with a maximum deviation
  of 0.1 m. All six repeat drives passed. The cause remains unverified.
- Zálužská failed the primary centre drive on a 20.8 cm vertical second
  difference. All three centre repeats passed. One mapped repeat failed
  at the same spot with an 11.5 cm second difference and no recorded
  collision. About 53 m along the line, the DTM classifies the axis as
  woodland with disconnected road beside it. Both paths pass within
  12 cm of the reported peak. The same roughly 12 cm step exists in the
  earlier grid. Tree cover limits photo verification. Investigate this
  boundary before treating the outside-only classification as benign.

All seven original scenarios and the holdout suite passed across completed
runs. Browser network suspension interrupted one batch and the bridge
edge scenario, and a holdout launch timed out. Resume from the last saved
batch and rerun interrupted scenarios in a fresh browser. The crossings
scenario needed three attempts. Sekaninova strayed 3.6 m on the first
run, then Průmyslová north timed out on the second. Both passed together
on the third. The tests used the original limits throughout.

TypeScript checking, 184 Node tests and 53 Python tests passed. The
local comparison is in `screenshots/v2-visual/index.html`, with primary
results in `results.json` and repeated drives under `repeat/`.

## Connected Prague centre

The [centre overlay](terrain-v2.md#preview-a-connected-area) covers
about 13 km² of the December 15 map. The fitter used 63 overlapping photo rasters and
produced 2,935 surface edges in 252 tiles. The IPR index for one mesh
piece returned a JSON 404. Its own geometry was available one level
coarser, located by the parent record. All rasters reported 1.000
coverage to three decimal places. The local raster cache was primed
using a compiled top-height sampler checked against the ordinary
rasteriser on the first block. The ordinary builder can fill the cache
unaided.

Before fitting, we chose one route per cell of a 6 × 5 grid with
`terrain_audit.options`, excluding a 100 m buffer around nine earlier
routes wholly within the bounds. We kept those nine as P31–P39. All
three runs used identical surveyed driving paths and 68,942 fixed grid
samples. The local comparison used 85 m windows on the same roads.
The local review page and data are in `screenshots/v2-centrum/`.

| Passed out of 39 | Default | Local V2 | Centre V2 |
| --- | ---: | ---: | ---: |
| Survey-centred drive | 25 | 38 | 38 |
| Mapped drive | 30 | 38 | 38 |
| Full strip | 12 | 27 | 27 |

No pass changed between the two V2 builds. No sampled level appeared
or disappeared. The maximum absolute height difference was 1.55 mm.
Both V2 builds had eight outside-only strip failures, two interior
grade flags (U Rajské zahrady and Vlašská), a 26 mm kink at Týnská
and one unresolved boundary at Wilsonova. The Anenská centre drive
hit a car and a wall in both V2 runs. Its strip passed. The mapped
Vlašská drive exceeded the lift limit but the centred drive passed.

We compared IPR relief with overhead and pedestrian views. Both V2
builds removed a grass spike at Vlašská and the sawtooth verge at
U Brusnice. A sharp material change remains where Lidická continues
onto Palackého most above Hořejší nábřeží. The crossing at Mánesův
most also changes paving above the Vltava. Wilsonova passes above
the tramway and paths in the north. Hidden passages and the exact
lower alignment at the station remain unverified. Passing trams
obscured parts of some eye views.

The kerb-only seam test covered 472 internal tile edges and 1,180,472
samples. None exceeded 25 mm and the peak was 21.24 mm. This check
excludes the outer boundary and does not test asphalt materials.

### Network scan

We ran `check-road-flatness.mjs` with places and scan comparison
disabled on matching subsets of the base map and overlay. The subset
index lists the centre tiles and retains the surrounding data for
sampling. All 3,614 car segments matched by ID, including perimeter
tiles. The offline sampler screens road profiles without the runtime
kerb drop. A hard-limit reading needs a separate drive and level check.
Of 42 segments over at least one hard limit on the default map, 33
cleared and nine remained. Three others crossed a limit for the first
time, bringing the total to 12.

### Targeted checks outside the sample

We drove the three newly flagged segments and five portal approaches
separately. Seven failed on the default map and all eight failed on
centre V2. This deliberately difficult group should stay separate from
the grid sample. R1–R8 and their IPR relief are in the local
`targets/index.html` comparison.

- R1, the ramp approaching Kartouzská, had a 6.2 m step in the offline
  check at 50.07244, 14.39920. The previous Mozartova overlay reproduces
  the same reading. The upper ramp stands above the adjacent lanes and
  the tunnel. A vertical face cuts into the merge in the V2 eye view.
  The original drives stopped at a post on both maps before reaching it.
  Two further starts past the post failed on both maps with collisions.
  One V2 run recorded a 6.53 m jump near the join. The absolute jump
  remains unreliable because of the collisions and forced starting level.
- R2, the elevated Wilsonova slip road, was a clear new driving failure.
  The chevrons disappeared, the transverse kink rose from 6 to 84 mm,
  and lift from 5 to 76 mm. Neither drive recorded a collision.
- R3, Pod Bruskou, is a steep side street omitted by the fitter’s
  living-street filter. Its 2 m wave changed from 10 to 37 cm in
  magnitude. Both drives failed and the V2 drive hit cars. Investigate
  the transition to adjoining fitted roads.
- Four tunnel edges generated five unsupported portal warnings. R4–R7
  cover both ends of Těšnovský tunel under the riverside surface. R4
  looks sealed on approach in V2 although the car reached the end.
  R6 rose from 92 to 422 mm lift and recorded no collision on V2.
  R8 follows the Mrázovka tunnel exit toward the elevated ramp. The
  exit cameras caught the surface above the bores, and collisions
  complicate the drives. Covered tunnel geometry remains unverified.

### Existing scenes

The centre tiles took precedence over the earlier regression windows.
All three holdout routes passed. Five of seven scenario groups passed
on the first run. The exit ramp passed its surface test and failed
one drive, then passed three repeat drives. Two repeats recorded
post contacts. All three default-map repeats failed.

Sekaninova spans the channel south of the requested area. Tile 57_55
overwrote part of its earlier local fit in the combined test. Its strip
failed on the default map, the centre overlay alone and the combined
overlay. The previous fitted window passed. This is a coverage problem
when composing overlays. Include the whole crossing in the fit before
retiring that window. The other original views retained the upper roads
over the lower streets at Mozartova and Radlická, the Sokolská pedestrian
passage and the station access beneath Wilsonova.

The centre run took longer than the small-window run with other tests
running concurrently. We did not isolate frame time or loading cost.
Keep this as a preview pending the ramp, portal and boundary work.

## Centre follow-up on multilevel roads and tunnel mouths

The control is the earlier centre V2 build. The extent, drive lines,
kerb checks and hard limits stayed fixed. All geometry decisions use
connectivity, layer masks, profiles and survey samples. Location names
and coordinates are confined to tests and observations.

The final network scan retained all 3,614 segments. Ten exceeded a
hard limit, down from twelve. No segment newly crossed a limit. The
6.2 m step on the ramp to Kartouzská disappeared and the Wilsonova
fork returned below the cross-slope limit. The padded kerb seam check
found no difference above 25 mm in 1,180,472 samples on 472 boundaries.
The maximum was 21.24 mm.

### Matched approaches

The original eight drives at 40 km/h all failed on the previous centre
build. Six passed after the repairs. The table gives peak chassis lift
in millimetres. Post contacts on the westbound exit and traffic or post
contacts on some earlier drives make the comparison less conclusive
than a clean paired run.

| Approach | Previous | Revised |
| --- | ---: | ---: |
| Wilsonova elevated fork | 76 | 2 |
| Těšnov eastbound entrance | 169 | 17 |
| Těšnov eastbound exit | 3,090 | 1 |
| Těšnov westbound entrance | 422 | 23 |
| Těšnov westbound exit | 810 | 7 |
| Mrázovka bore to elevated ramp | 4,481 | 7 |

- Both versions hit a post near the original Kartouzská start. A
  second start about 12 m farther along the same upper ramp, still
  before the joint, completed the drive with 13 mm lift. The largest
  half-metre second difference along that centreline was 2.1 mm.
  The vertical face across the lane disappeared at eye height.
- Pod Bruskou remains a steep living street outside the fit. Its
  surface scan was unchanged and both drives had vehicle contacts.
- The seven routes in `terrain-v2-transitions` include the downstream
  Kartouzská start, Wilsonova and the five portals. All seven passed
  their transition checks and drives. A fixed-level strip through an
  entrance samples the roof. Use the connected levels in this scenario
  when checking a portal. Likewise the generic drive's ground jump
  can describe the street beneath the car. The reported lift and kink
  use the level the vehicle actually followed.
- We checked overhead and pedestrian-height views against IPR's
  surface relief. Wilsonova's upper fork retains its chevrons above
  the lower street network. Těšnov passes under the riverside roads.
  Mrázovka exits from under the hillside directly onto the raised
  carriageway. The reverse views from outside the exits show the
  openings where the fixed eye cameras only see pavement or grass.
  The covered floors and exact underground geometry remain unverified.

### Paired streets and regression windows

We ran all 39 paired routes during the iteration. After the portal
adjustments we repeated every elevated route and every route within
50 m of the changed coverage or a tunnel mask. After the final landing
blend we repeated the three affected Wilsonova routes again. The table
uses the latest run for each route. It reuses measurements from this
iteration for routes outside subsequent changes.

| Check | Earlier centre | Revised centre |
| --- | ---: | ---: |
| Drives along the surveyed centre | 38/39 | 39/39 |
| Drives along the mapped centre | 38/39 | 38/39 |
| Full-width strip | 27/39 | 27/39 |

Anenská's repeat passed on unchanged heights, so the extra drive pass
does not establish an improvement in the fit. Vlašská still fails the
mapped drive. The eight excursions outside the carriageway, two interior
grades, one interior kink and one unresolved Wilsonova width check remain.
On the latter, P36, both drives pass but the transverse kink at the
survey boundary still reaches 194 mm.

An intermediate deck fit introduced 125 and 68 mm transverse kinks on
P17 and P23. The two landing profiles now agree to within the existing
strip limits, with transverse kinks of 3 and 8 mm. Both drives also pass
on each route. At the station, Wilsonova stays above the access roads
and tram passage. Obscured details beneath the deck remain unverified.

The comparison pages live under `screenshots/v2-transitions/` and
`screenshots/v2-transitions/targets/`. The final centre overlay,
kerb scan, network scan and final landing repeats are under
`screenshots/v2-portals/`. Earlier scene runs are under
`screenshots/v2-third/`. The saved images combine overhead and
1.6 m views and include separate reverse views of the three exits.

### Pedestrian and railway pass

The first pass found 979 flight records in the same 252 centre tiles.
After removing eight exact duplicates it fitted 75 of the remaining 971
records. The subsequent coverage audit separates the 253 records in the
tile margin from the 718 in the requested area.

Both requested examples and three further stairways were compared against
IPR relief and photographed in the game from overhead and from each end.
A walker started one metre before the first sampled nosing and walked uphill.
The baseline walker finished four of five. The revised walker finished all
five. The two requested examples are the first two rows.

| Probe | Position | Measured flight rise | Observation |
| --- | --- | ---: | --- |
| S1 | 50.082016, 14.407760 | 3.52 m | Taper beside a building. The new camera stands inside the flight to avoid the facade. |
| S2 | 50.092107, 14.417255 | 6.34 m | The lower quay connects to the street above via two intermediate landings. The old walker stopped below the first riser. |
| S3 | 50.091898, 14.406275 | 8.18 m | Long climb between terraces. Vegetation still clips part of the upper approach. |
| S4 | 50.086395, 14.402510 | 6.30 m | The straight transect leaves the curved run. The profile probe follows its bend. The largest change per 0.12 s of walking fell from 5.53 m to 0.21 m. |
| S5 | 50.093144, 14.427433 | 4.16 m | The pre-existing bridge walkway takes precedence after terrain sampling. It climbs 2.99 m between the same endpoints. The exact connection under the bridge remains unverified. |

At 1,346 cross sections the three terrain probes agreed with the emitted
profile within 1 cm. This checks consistency between the builder and
runtime before walkway overrides. It cannot verify the number of real
treads. In the loaded game the first four flights reproduce the surveyed
rise. Exact riser counts, obscured landings and wall finishes remain
unverified.

The rail controls include a ground approach to the bores, four railway
decks above lower streets or paths, and five additional ground sections.
IPR relief shows the upper crossings. Canopies, vehicles and decks obscure
parts of the underlying surfaces. Those details remain unverified. On the
four deck controls the lower samples stayed unchanged and the upper track
was probed separately. No train simulation was used.

The table compares the same fitted stations with and without the rail
layer. Cross-level is the absolute difference between ground samples
1.5 m apart. Stations on an intentional fade are reported separately.

| Rail sample | Stations | 95th percentile before / after | Above 50 mm before / after | Newly above 50 mm |
| --- | ---: | ---: | ---: | ---: |
| Full fit | 10,018 | 67 / 5 mm | 814 / 0 | 0 |
| Transitions | 709 | 93 / 55 mm | 113 / 43 | 0 |

The worst remaining transition is 421 mm. The ground fit deliberately
stops before mapped decks, bores and vehicle envelopes. Check the owning
level before extending it. An intermediate approach that required opposing
tangents at a switch produced ten new exceedances. Sharing support through
connected sleeper beds at a common height removed the new exceedances.

The final build and network scans are in `screenshots/v2-access7/`.
The comparison page is `screenshots/v2-access/index.html`. The ground rail
controls are under `screenshots/v2-rail-study/`. The page uses repeat
captures where the profile changed. The last change to the shared taper
did not change any fitted rail plane within five metres of these probes.

## Stair coverage in the centre

The original run fitted **75 of 718** flights in the selected area
(10.4%). We replayed the acceptance tests on the same records, logging
only the first failure for each. The largest exclusions came from the
assumptions about the length and width of stairs and the requirement
for one mapped path to follow the entire flight.

| First decision in the original run | Records in area | Fitted in the revised centre |
| --- | ---: | ---: |
| Fewer than five usable cross sections | 180 | 91 |
| No mapped ground stairs in the tile | 76 | 23 |
| Width or taper outside limits | 169 | 106 |
| No single mapped path covers the run | 118 | 80 |
| Clearance or tile boundary | 70 | 38 |
| Direction or length | 15 | 12 |
| Grade, ground measurements or profile | 15 | 12 |
| Originally fitted | 75 | 74 |
| **Total** | **718** | **436** |

This centre run (`v2-slab17`) fitted **60.7%**. The survey supports
258 fits without a matching stair path. The laser scan supports 430
of the 436 profiles. The other six use the photo mesh with checks at
both ends. Of 230 records with fewer than six estimated treads, 100
now have a fit. All 19 single steps keep their earlier treatment.
The one withdrawn fit intersects a building over 2.64 m of an 8.90 m
centreline. Of the 282 unresolved records, 119 lack a confirmed height,
68 intersect buildings and 39 conflict with traffic or water.

The 34 additional mapped runs and two stairways to raised bridge decks
are separate. A mapped way that coincides with a surveyed flight counts
once, in the surveyed total. All tread counts are reconstructed from
geometry and elevation. The technical map does not measure each riser.

We kept the stair routes fixed across builds, including two independent
samples, short flights, tile cuts and deliberately difficult landings.
Each walk includes the approach in both directions. A clean route requires
arrival in both directions and no height change above 35 cm in one
observation. A collision, a wrong level and a jump are separate findings.
Compare the two player traces and the overhead and eye-level views with
the IPR photo mesh before interpreting a failed route. Trees, buildings
and bridges can hide either end of a flight. Those details and the order
of hidden levels remain unverified. The local comparison page is
`screenshots/v2-stairs/index.html`.

## Prague and the Smíchov waterfront, 19 December 2026

The first city pass used a fresh copy of the source map. The original
map lacked the DMR 5G ground blocks. Mixing new road heights with that
older hillside generated large steps at the edge of the survey. We
rebuilt the ground, its meshes and the dependent layers together, then
fitted all 14,595 tiles. The original map remains a second control.

| First pass | Original map | Refreshed ground | Terrain V2 |
| --- | ---: | ---: | ---: |
| Car streets over any hard limit, out of 57,406 | 650 | 569 | 27 |
| Tram breaks over 50 cm | 87 | 90 | 74 |
| Tram joins over 50 cm | 31 | 29 | 21 |

The road totals count distinct street IDs. Against the refreshed ground,
547 cleared the limits and five crossed them for the first time. Against
the original map the corresponding counts are 642 and 19. Inspect each
new finding on the correct level. The tram check includes the bore floor
at a covered crossing. The first pass fitted 6,991 of 11,747 surveyed
flights, plus 201 flights found only on mapped paths. The subsequent
duplicate, landing and wall corrections require a new count.

### Upper edge of the Smíchov quay

The test follows surveyed wall edges, railings and kerbs where the laser
scan puts a level walk above a drop towards the river. We sampled 3,464
stations at 25 cm northing intervals. Three have a separate deck overhead.
Compare consecutive stations on the same continuous edge. Keep the
1 m inland trace separate from the last 50 cm by the wall.

The first pass retained four jumps over 35 cm on the 1 m trace. The
source mesh had spread the stair slope up to 3.5 m from the centre of a
mapped flight. That lowered the upper walk and caused the wall fitter
to reject a sound wall end. Rebuilding the affected tiles with a
survey-limited shoulder removed those four jumps. Two repeat walks
reduced the worst observed changes from 50 and 79 cm to 5.5 cm and
3 mm. At the second site the uphill walk had also stopped short.

These are intermediate results. The outer strip and the corner of the
turning stair still need separate inspection. The IPR photo mesh is
partly obscured by tree cover and decks. Mark those sections and sites
outside its coverage unverified. Keep the local traces, paired views
and test overlays under `screenshots/v2-praha/`.
