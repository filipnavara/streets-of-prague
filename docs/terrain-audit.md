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

For a drive that changes level or records an impact, add `--ride-trace`
to either audit command in a fresh results directory. To use a running
game, set `SCENE_URL` to its local URL. This works with `--grid`. A
widths-only run has no drive to observe.

The optional `rideTrace` records the scored line. `mappedRideTrace`
keeps the first drive separately when a surveyed centre line exists.
Each trace contains the initial position, samples at car updates and
the final reading. The contact list begins with `follow`, excluding
setup. A contact tick is the first sample after the event. The test
kit's `car` contact can also mean a hard landing.

In `summary`, `jump.ground` and `jump.support` are signed changes over
the same interval. Check `step` for the largest single-tick change under
the car and `changes` for transfers between levels. All distances are
in metres. `stop` marks the first unusable sample. Inspect the records
before it, including any contacts, and keep the original score and
later observations. A missing measurement is stored as `null`.

If entry fails before `follow`, record a setup error and keep it out of
the paired driving scores. On a stacked road, check the driver's level
and height against the car's at the door. The test can put the car under
a bridge and the driver on top. A deck hint supplied after entry comes
too late in that case. Repeat the original start alone, then run a
separate control with both on the intended level before entry. Keep
the route and driving inputs fixed and retain all three records.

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

## Second full Prague build, 20 December 2026

Compare this run with the first city pass above. Both use a complete
14,595-tile map. Each runs with its own renderer. For attribution, load
the first map in the current renderer and compare the same world
coordinates. Use the original map as a separate, longer-term control.
The screenshots, measurement files and interactive review stay local
under `screenshots/v2-finished/`.

#### Build time and storage

The latest run took 4 h 4 min from resuming the terrain stage on
the city clone to a complete map. That includes refreshing the
ground, rebuilding stale meshes, assembling the layers, fitting V2
and copying the finished tiles. It excludes the earlier source
preparation and uses cached surveys. Only the V2 fit has matching
process measurements from both city runs.

| Whole-city fit | First V2 | Second V2 |
| --- | ---: | ---: |
| Elapsed time | 46 min 48 s | 44 min 38 s |
| CPU time, user plus system | 2,212 s | 2,322 s |
| Peak memory footprint | 12.23 GB | 12.10 GB |
| City files | 1,659.77 MB | 1,656.11 MB |
| Tile JSON | 1,221.22 MB | 1,217.63 MB |
| Estimated city size with compressed tile JSON | 765.23 MB | 765.24 MB |

These are individual builds with different host loads. Elapsed time
fell 4.6% and CPU time rose 5.0%. The measurements do not establish
a speedup. The size estimate compresses each tile's JSON separately
at zlib level 4, adds 12 bytes for gzip framing and counts the
remaining files at their existing sizes. The original city occupies
1,281.03 MB, or an estimated 661.65 MB with the same compression.
All units here are decimal. A visit streams a subset of the city.

#### Geometry and survey checks

| City measurement | First V2 | Second V2 |
| --- | ---: | ---: |
| Car streets over a hard limit in the interior, out of 57,406 | 27 | 26 |
| Car streets over a hard limit including endpoints | 117 | 116 |
| Surveyed stair records | 11,747 | 11,741 |
| Fitted surveyed flights | 6,991 | 6,987 |
| Additional flights from mapped paths | 201 | 208 |
| Fitted flights in total | 7,192 | 7,195 |
| Missing, covered or raised tread samples | 1,295 | 0 |
| Landing outliers | 63 | 62 |
| Rough landing transitions | 145 | 149 |
| Rail bends over 8° with over 20 cm lateral deviation | 298 | 58 |
| Isolated grid outliers over 2 m after fitting | 169 | 167 |

No new street crossed a hard limit. Checking only the number of streets
would miss six larger excursions on five already flagged roads. Keep
the endpoint measurements separate from the interior scan.

Two four-lane approaches on 5. května show why a check at each lane
and a drive with collision logging both matter. The lane checks take
the highest available road or deck surface every half metre. Compare
them with the top of the IPR photo mesh at the same section. Count
lanes from the right in the direction of travel.

* At 50.03876, 14.48793 the upper road continues over a lower link.
  Lane four used to lose 4.25 m before reaching the deck. Its largest
  step is now 1.4 cm. Lane three has only 1.2 cm of step but the car
  hits a wall at 37.3 km/h. It arrives despite two wall contacts.
  The earlier car stopped after 30. A replay in a fresh browser
  reproduced the obstruction with 28 contacts. Drawing each nearby
  edge into an empty collision grid isolates the end of a parapet.
  That edge alone marks the same half-metre cell solid inside lane
  three in both builds.
* At 50.04022, 14.48210 the through road passes above another link.
  The rightmost test line loses the upper road at 11 consecutive
  samples in both builds. At the end of the gap the IPR mesh reads
  272.68 m and the ground survey below reads 267.93 m. The fitted
  surface rises from 268.42 to 272.77 m in half a metre. The car
  falls through the lane and lands at the same position in both
  replays. The game records a 93.3 km/h impact. The reported lift
  of 87 m happens after the driver dies and respawns elsewhere. The
  abandoned car is still being measured when its tile unloads and
  the ground sample returns zero. Keep the failed drive and discard
  this measurement when estimating the depth of the gap.

The right kerb on the second approach is 9.30 m from the mapped axis.
The shoulder fitting starts at 6.75 m because it caps the search at
half the nominal 14 m width, less 25 cm. At the outer test line
7.31 m from the axis, only 16% of the road height correction remains.
The IPR markings put the lane centre about 65 cm farther in. This
leaves the test line on the asphalt. Moving the drive to the painted
centre of that lane still produces a fall. The first approach
benefits from the upper street preference in `withMagistrala`. Turning
that preference off on identical data restores the old dip there.
The same preference sharpens the step at Bubenečský tunel below.

Repeating six drives with the same sedan and sampling the suspension
until the first impact confirms the discontinuity on the second
approach. Before impact, two height queries just 85 cm apart under
the car differ by 4.71 m in both versions. The car lifts 3.78 m
relative to the surface below it. On the adjusted line along the
paint, the car meets the edge even earlier. The two heights there
differ by 5.15 m over 1.64 m on the rebuild.

On the southeast edge of the map the local road at 49.947570,
14.647276 runs below the D1 at Všechromy. Both drives from the
southwest fail before the underpass. On the rebuild the highest
sample under the car rises 5.66 m between two ticks, at points
3.8 cm apart. The car then leaves the road. The flight measures
the physics response. The original bump must be measured before
the car goes airborne. The [upper carriageway](https://www.google.com/maps/@?api=1&map_action=pano&pano=hA8yWevEdqhwiuBAp2Gnwg&heading=59&pitch=0&fov=90)
and [aerial image](https://www.google.com/maps/@49.9475385,14.6478453,421m/data=!3m1!1e3)
confirm the crossing order. The portals are outside the city photo
mesh and the interior remains unverified.

The four removed fitted survey records each overlap a retained flight
by at least 99.6% of the combined footprint. The new tread check covers
2,308,176 samples. The separate landing check covers 14,390 ends. Seven
landing warnings are new and two existing warnings increased. For a
turning stair, walk around the corner as well as probing each straight
arm. Extending an arm through a wall can produce a large landing error
even when the two flights share a level landing.

### Rail alignment and movement

At the Smíchov crossing (50.066321, 14.410068) the IPR mesh shows two
tracks above the road. The short lateral bend in the intermediate
render is gone. Both street-level walks now pass underneath. Both
previously hit the bank. The larger of the two new peak changes is
2.6 cm per six simulation ticks.

Five rail bends newly exceed the horizontal threshold. One is under
Wilsonova and four are in tunnels. All five are in the refreshed
alignment before the terrain fit. The tunnel interiors remain
unverified against imagery.

Two other mechanisms require checks at the rail head.

* At the Karlín turnout (50.088358, 14.443480), a branch terminates
  inside a through segment. The two profiles assign different heights
  there. The rendered branch drops 90 cm in 1.56 m. Omitting the network
  profile on a diagnostic copy reduces the change to 4 mm. The separate
  86 cm change under the walking player at the deck entrance occurs on
  both maps.
* On S4 (50.108675, 14.433249) the two adjoining tiles agree on the
  horizontal endpoint but the difference between the rail heads grows
  from 2 mm to 34 cm. The standard half-metre threshold misses it.
  Pair nearby rail endpoints, then inspect the final vertices after
  the renderer corrects bridge joins.

A separate walking regression appears below the straightened tracks
at 50.105268, 14.438045. The player climbs 38 cm in 36 cm of travel,
up from 20 cm. The elevated track rises about 4 cm per metre, while
the bank below it blends into two higher branch ends. Substituting
only `railGradesV2` in the earlier tile reproduces the 38 cm step.
Putting the earlier grades into the rebuilt tile restores the 20 cm
step. Both routes finish. The site was under construction in the IPR
mesh, so the final rail alignment remains unverified.

At Praha-Bubny, matching the timetable to the rails exposes an
older conflict with the buildings. The IPR photo mesh still shows
the pits for the piers. [Street View in September 2025](https://www.google.com/maps/@?api=1&map_action=pano&pano=s6J3Fu4lVt2thavEOyFnIw&heading=113.67&pitch=0&fov=75)
shows the completed viaduct passing over Bubenská, clear of buildings.
The game's separate building survey still has structures across
the track at 50.103851, 14.438407 and 50.104547, 14.437169.

Intersect each version's tracks and passenger paths with building
triangles on the same and adjacent tiles. Check 14 cm, 1.6 m and
2.7 m above the track bed. The earlier railway crossed building
faces at both sites. The earlier S5 and R45 service centrelines
missed those faces. Both new service lines intersect four faces
at the first site and two at the second, measured at 1.6 m.

As a separate check, ride the S5 from Bubny to Výstaviště. Use the
position and orientation of each moving carriage to intersect its
25.6 × 2.82 × 4.1 m body with the building triangles. Both rides
arrive with the track tiles drawn. At the first site all three cars
already clip a projection in the older map. In the rebuild they pass
through the main building. At the second site the older train clears
the roof and all three cars now go through it. Compare the moving
train with the rendered scene as well. A raw building survey can
also include a closed shell where the game draws an open train shed.

At the north end of Hlávkův most the tramway and both carriageways
run over nábřeží Kapitána Jaroše. The photo mesh shows continuous
rails. In both game builds the sleepers end in a vertical face.
The ten section traces from five tram models in both directions
show unchanged peak steps. On line 5 the rear section of the 15T
moves 77 cm vertically in one metre of travel. Both drives on top
and the drive underneath arrive without contact. One upper drive
still exceeds the lift limit at 26 cm.

### Retaining walls and the ground beside them

Of the 3,461 Smíchov crest measurements outside other decks, 54 were
more than 50 cm off the expected height at 1 m inland. Five remain.
The worst discrepancy fell from 2.71 m to 60 cm. The four jumps over
35 cm cleared. The 13 fixed wall runs on this bank total 567 m. All
37,668 wall probes pass. The reported turning stair at 50.070104,
14.410938 has both treads and wall returns in the new scene.

The fitted seam test sampled 14,419,541 points on 28,946 tile
boundaries. It found two new or increased gaps away from the roads.
None of the 661,906 car positions produced a new warning. A separate
13 kerb samples still exceed their limit on both maps.

At Staroměstská náplavka (50.093169, 14.422783) the lower promenade
crosses a tile boundary. The IPR photo mesh and LiDAR show a continuous
surface. The retaining wall influences the ground beyond its end on
one tile only. The ground difference grows from 2.3 cm to 91.3 cm.
Restoring only the old wall input in a diagnostic copy brings it back
to 2.3 cm. The visible paving separates by 82 cm at the measurement.
The gap is clear from eye height. The player reaches both ends but
moves vertically by 96 cm in a single sample. On the mapped promenade
1.5 m away the peak is 69 cm. Keep the movement trace even when the
arrival check succeeds.

### Footbridge landings and adjoining streets

Three new height mismatches over 50 cm at mapped footbridge ends
led to larger steps in the game. The walker reached the far end in
both directions at all three. Peak movement is the vertical change
over one 0.1 s sample during a walk. The join compares two surfaces
immediately on either side of the surveyed end.

| Nearest street | Join, earlier → current | Peak movement, earlier → current | Input responsible |
| --- | --- | --- | --- |
| Bělehradská | 23 → 80 cm | 19 → 42 cm | Adjacent road profile width |
| Nuselská | 14 → 59 cm | 14 → 29 cm | Adjacent road profile width |
| Trávníčkova | 11 → 81 cm | 17 → 87 cm | Stair landing blend |

Use the same four tiles with the earlier and current runtime and
the two sets of survey inputs. Restoring only the width field in
the fitted road segments restores the first two joins. These road
profiles now reach footways about 9 and 11 m from the road axes. At
the third site the fitted stair no longer fades at its high end.
Restoring just that fade brings the join back to 11 cm.

The IPR photo mesh is continuous across the player positions in
each of these three jumps. At Trávníčkova it reads 344.17 and
344.13 m during the return. The game moves from 343.12 to 343.99 m.
The new approach matches the survey more closely on the high side,
while the deck stays about a metre too low. A fix should preserve
the surveyed approach and reconcile its level with the deck.

The connected approach up the outside stairs reproduces the abrupt
change. The walker steps down 86 cm where the landing joins the deck,
up from 41 cm on the earlier map. Both samples are already on level 1.
The return still has a 70 cm step. All four attempts reach the end.

At the fourth site, the covered pedestrian crossing above the tracks
near Michelská, an existing blocked route still fails in both
directions. The approach step rose from 50 to 52 cm. The roof
obscures the interior in the photo mesh, so the exact landing height
there remains unverified.

### Rendering a complete tile

The 4 m ground mesh for `55_56` near Botičská throws
`Terrain step hole has no outer ring`. In the game the entire 250 m
tile disappears on Low and Lowest. Cars and lamps remain visible.
The same 32 m walk passes in both directions with a maximum step of
8.6 cm whether the tile renders or not. Check the tile's drawn state
and worker errors alongside movement. On High, both builds draw it.

The error follows the new renderer onto the earlier map. A fifteenth
subdivision near stairs produces a thin triangle at a terrace corner.
Rounding and simplifying its clipped vertices leaves a ring with
signed area −1.15 × 10⁻¹⁴ m². Its winding identifies it as a hole,
but no outer boundary survives. The failure reproduces without the
rest of the city using just that triangle and two terrace outlines.

In an isolated renderer, keeping ten times more precision when
merging and simplifying newly clipped vertices restored the tile
on all three tested settings. The isolated test retained the area
and both terrace labels for six vertex orders at six offsets.
Simply suppressing the unmatched hole could discard valid area.
All city measurements use the unchanged renderer.

Screening all 14,595 tiles found 2,839 with stair or footway inputs
that might require the cut. The first rendering pass already covered
355 of them. Of the remainder, 1,071 did not have both fitted stairs
and step edges at runtime. Building the other 1,413 with the full
ground renderer produced 408,764,838 triangles at normal detail and
336,934,363 at low detail. There were no further exceptions. A repeat
of `55_56` reproduced the Low failure. This tests tile construction,
not whether the resulting pavement looks right.

The paving check compares the height of each opaque ground triangle
at its centre with the pedestrian surface. Separate decks, tunnels,
paint and shadows are excluded. Summed area can include overlapping
layers. Omit a failed tile from **both** totals and report it separately.

| Detail | Matched tiles | Paving over 30 cm off, m² | Paving over 1 m off, m² |
| --- | ---: | ---: | ---: |
| Normal | 585 | 2,224 → 2,232 | 925 → 937 |
| Low | 584 | 5,676 → 5,579 | 1,090 → 1,100 |

Within five metres of a paved triangle, flag an increase of 1 m²
above the 30 cm threshold or 0.25 m² above the 1 m threshold.
Neighbourhoods can overlap. Reproject the most affected point onto
both builds, keeping its horizontal position fixed. Compare the
highest opaque ground face to the walking height at the same point.

| Detail | Local warnings | Routes | Gap grew over 5 cm | Within 5 cm | Gap shrank over 5 cm | Separate deck above |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Normal | 51 | 40 | 36 | 6 | 1 | 8 |
| Low | 96 | 71 | 56 | 22 | 5 | 13 |

At tunnel mouths, check which surface the player occupies. Near
Brusnický tunel the upper approach measures 275.18 m in the IPR
mesh and 275.14 m in the ground survey. The exposed game surface
rises from 265.40 to 275.15 m. The road underneath remains at
265.38 m. The two mapped walks pass with maximum steps of 1 cm or
less. A short approach across the roof can still switch to the road
below in a single step. Across two consecutive player positions the
IPR top goes from 275.18 to 275.17 m. The game goes from 275.16 to
265.37 m and switches to level −2. The largest step on this walk was
3.89 m in the first version and is now 9.78 m. At the second bore
the walker can also leave the edge above an exposed stretch of road.
The photo mesh shows the lower level at that second landing point.

In a second check, follow the first approach every 5 cm. At
50.088840, 14.382185 the floor goes from 275.15 to 265.37 m
between adjacent readings. The IPR roof stays within 1 cm of
275.18 m. The first mesh hit seen from above at the second point
is at 272.80 m. The renderer connects the surfaces with a steep
face while the player switches straight to the tunnel. There is
no blocking cell along the six metres tested or visible barrier
across the approach at knee or eye height.

On Komořanská the new parapet stops a deliberate attempt to cross the
edge, where the walker previously fell 4.75 m. Beside its end, the
walker still falls 6.90 m in 34 cm of travel. Both the laser and the
IPR roof remain close to 244.8 m. Keep these tests separate from
walks along a mapped path. Reaching the point beyond a parapet can
indicate a missing barrier.

### Ground paths and vertical edges

On the same 190,049 footways and 7,934 stair paths, 28 profiles
crossed a limit, 66 had a larger jump and eight moved further from
the LiDAR ground measurement. These 102 measurements cover 97 distinct
routes. Loading the earlier map with the new runtime reproduces
the earlier heights within 1 cm on 101 of them. The exception is
the footway above the mouth of Bubenečský tunel.

There, the IPR photo mesh puts the top at 190.55 and 190.56 m
at two positions half a metre apart. The ground survey agrees
within 4 cm. The latest game samples the upper road at 190.43 m,
then mixes the roads at the tunnel entrance and drops to 185.26 m.
Tracing a 16 m section at 1 cm intervals on identical earlier data,
the largest single step grows from 1.65 to 5.12 m. In both versions
the trough reaches 184.07 m. Disabling only the upper road preference
in `withMagistrala` restores the previous profile within three metres
of the drop on both sides. The underlying trench is older than this
change.

The largest apparent survey error grew from 2 cm to 11.56 m on
the path under Novopetrovická. Here the survey samples the road above.
The previous walk jumped 2.05 m and missed the lower passage in
reverse. The rebuilt path passes both ways with a 1.5 cm maximum step
on the same short test. Trees conceal the lower path in the photo
mesh. The exact height under the deck remains unverified.

Extending the walk through the entire passage reduces the largest
step from 1.94 m to 11 cm and both directions now finish. Both drives
on top also finish cleanly, but the railings beside the road have
disappeared from the driver’s view. The shape of the deck grew from
290 to 691 m². Its exposed sides now generate 23.4 m of railing along
the outer grass edge, 13–19 m from the test lane. The earlier 47.4 m
ran 1.7–5.2 m from that lane. Trees obscure the details of the actual
railings in the IPR photo mesh.

The upper footway at 50.099194, 14.482974 has a different failure.
The player drops 2.27 m through a retaining face, up from 2.05 m.
At the same two footsteps the photo mesh reads 221.75 m twice.
The ground survey reads 221.78 and 221.77 m. Substituting only the
earlier terrain triangles restores the earlier height profile.
Restoring only stair fits or rail grades has no effect.

#### Replaying the centre crossings on the complete city

The eleven `terrain-v2*` scenarios run against both complete builds.
Four passed on the first city and seven on the second. Of the 96
assertions reached on each build, 60 and 86 passed respectively.
There were no newly failing assertions in those scenarios. Three
scripts still stop early on missing numbered levels. An aborted
scenario with no assertions still counts as a failure.

| Scenario | Earlier | Rebuild | Observation |
| --- | ---: | ---: | --- |
| Access | 3/4 | 4/4 | Both outdoor stair approaches pass on foot |
| Crossings | 8/12 | 8/12 | Four failures near Radlická, then a missing starting level |
| Edges | Aborted | Aborted | The split has level 2 where the script asks for 3 |
| Lanes | 10/15 | 11/15 | Mozartova now passes. Four other approaches still fail |
| Portals | 2/4 | 2/4 | Inbound probes fail, then a missing starting level |
| Trams | 1/21 | 21/21 | Five tram types take the lower route in both directions |
| Transitions | 10/14 | 14/14 | Kartouzská and the Mrázovka exit now pass |
| Other four scenarios | 26/26 | 26/26 | Approach drives, holdouts, station and garage |

Additional runs keep the original score and follow each skipped
route. When a requested deck number is missing, choose the only
level of the requested sign, set it once and let the game track
the player. Log the levels and all impacts. The seven edge drives,
both Strahov drives and both walks under Sokolská now pass the
movement limits. The through drive still reports two contacts.
The three remaining Radlická drives reach the end. The uphill car
exceeds the change in rise limit on both builds. A drive can
finish after a hard impact. The `jump` field in `t.follow` measures
the terrain under the car, which can be a different street. Use
`lift`, `kink`, the level trace and collision records together.

Across 11 approaches the paired wheel survey takes 25,036 samples
per build, plus a third pass with the latest game and earlier data.
It records the levels at the **same horizontal position** before
choosing the road. At Mozartova the maximum change in rise on the
road fell from 91 to 1 cm. A strip across one lane and gaps along
the edge remain visible in the oblique view. At the Radlická fork
the two problems are distinct.

* At the uphill approach, the numbered scan reads the lower street
  where level 3 is absent. Its maximum change in rise increases
  from 1.10 to 2.92 m. Following the upper road gives 44 to 45 cm
  with the worst sample moving from one side to the other. The
  latest game on earlier data reproduces the increase. On the other
  arm the outside of the deck still has a 26 cm change in rise.
* At 50.071307, 14.397907 the service road passes underneath the
  ramp. The photo mesh returns 196.97 and 203.55 m at the two
  surfaces. The original map gave 6.22 m floor to floor. Both
  complete V2 builds give 1.86 m. Each of the two V2 input maps
  already gives only 44 cm before fitting. At a second point
  four metres farther along the service road, the upper surface is
  203.34 m in the photo mesh and 198.44 m in the game. The underside
  is obscured, so actual headroom remains unverified. Correcting a
  test's choice of level alone cannot restore the vertical alignment.

## Terrain-only rebase and local trials, 20 December 2026

The base for these trials is `362a50d1`. The branch keeps the terrain
changes and drops the towing and mission commits. The preceding full
Prague results refer to the earlier game. Keep them separate from a
comparison against the rebased game. Hold the course and car model fixed
for each pair of local trials. For an input-layer change, rebuild the
affected part of that layer and its dependent meshes first. The route
names and coordinates below identify observations only.

### Upper lanes on the approach to a bridge

Near 50.040157, 14.482067, 5. května crosses **above** Ryšavého.
Trees obscure the edge in oblique views. At the point where the game
drops, the IPR photo mesh gives 272.70 m and the surface scan 272.85 m.
The bare-earth return is 267.82 m. The road is visible from overhead.
A low ground return by itself cannot tell where the upper lane ends.

Check for a displaced carriageway using the near kerb and the nominal
lane width. Only extend a fitted upper shoulder where the surveyed
surface continues across it and at the adjoining station. Keep the
lower road's limits under the slab. At a fork with two broad, aligned
arms, carry their crossfall onto the shared part of the narrow branch.
Use separate probes along a painted lane, at the exposed edge and on
the street below.

On the painted line the uncorrected car recorded 16 impacts. On the other
route the car fell 4.35 m. Both drives now finish without contact. The
first shoulder trial still left a 79 cm step 22 m from the original
fault. With the flared end, the largest walking step there was 17 mm.
Both directions on the lower road stayed open.

### Elevated roads entering a shared tunnel

The upper road at Radlická reaches one opening above a service street.
The old terrain solver pinned both roads to the low portal sample.
A grade derived from several cross sections of the surface scan and
corroborated by the IPR bridge model can anchor an upper portal when
the bore immediately enters the hillside. Retain the old descending
profile where that evidence is absent.

Continue the two fitted roads over their short connectors and into
the bore. At a shared mouth, use one exterior frame and omit the
interior dividing wall. Keep the hillside over the opening separate
from the driving surface. Projecting it onto the same height field
blocked one of the two entry lanes in the rejected trial.

| Fixed course on the local build | Before | With the shared entrance |
| --- | ---: | ---: |
| Nine sedan routes reaching the finish | 7 | 9 |
| Routes passing the ride checks | 0 | 9 |
| Recorded contacts | 63 | 0 |
| Maximum lift | 6.52 m | 5.8 mm |

These routes include centre and offset drives on each entry, a reverse
trip and the lower street in both directions. All 18 walking directions
completed, with a maximum step of 41 mm. IPR imagery confirms the
mouth and the order of the roads. The obscured underside and the tunnel
interior remain unverified.

Ten further approaches selected from 1,908 one-way connecting roads
had multiple elevated returns corroborated by the bridge survey. All
ten drives and all 20 isolated walking directions completed before
and after fitting. With the scene drawn, one walk stopped on each
build at different sites. The surrounding tile data was unchanged
at both stops, and both directions completed on repeat at eye height.
Keep those two stops in the record as intermittent failures.

### Oblique bridge ends and barriers

The bridge under a lane can run several metres past the end of its
road segment. On the outside of a bend a square cut can expose the
street underneath. At Barrandovský most the IPR survey puts the two
corners of one end 2.0 m before and 4.3 m beyond the cut.

Only extend a slab where the ground falls away, the mapped bridge
continues and the IPR bridge model has one continuous edge across
the carriageway. Check the added area against the photo mesh. Reject
an interrupted span, a link to a neighbouring slab or a partial
patch across tiles. Fill missing samples only on the affected deck.
Keep the surface and collision grid below it intact.

Separately, a guardrail following a surveyed deck must inherit its
level even if the whole road segment is elevated and has no bridge
tag. The original code handled a change of level along a segment.
Of 971 tiles containing crash barriers, this changed one 16.9 m
stretch. It had been blocking the street under the bridge.

The local trial began with 565 ends of divided roads meeting ground
level. Of these, 62 had a continuing drop and 27 also showed a gap
in the modelled slab on a mapped bridge. Nine ends had sufficient
survey evidence to extend the slab. The largest height change between
successive centre samples on the upper surface fell from 5.64 m to
3.3 cm. Sample the deck on both approaches, including when the car
starts at ground level. The bare-earth profile can legitimately drop
several metres as the car moves onto the bridge.

| Fixed local sedan courses | Before | Both corrections |
| --- | ---: | ---: |
| Upper routes reaching the finish | 26/27 | 27/27 |
| Upper routes passing the ride checks | 24/27 | 26/27 |
| Lower routes passing the ride checks | 30/33 | 33/33 |
| Lower route contacts | 6 | 0 |

Two nominal wheel paths still crossed a kerb or a median. Keep
these stress tests. On Jižní spojka the car lifted 1.04 m on the
median and 8 mm on the lane centre measured from the road markings.
Three separate painted-lane controls passed without contact on
both builds. A finish alone does not establish a smooth ride.

Walking the 33 lower routes both ways gave 59 of 66 completions
before and 65 after. All six walks through the misplaced guardrail
recovered. The seventh stop moved between trials on an unchanged
tile. In three reproduced stops a police car blocked the walker,
who advanced 1.8 m in the next half second when the car was cleared.
The test kit's `empty()` releases current traffic, but the patrol
system can still dispatch a car during the walk.

### Tangent road strips at tile boundaries

Clipping a carriageway to a tile can return a polygon together with a
line or a point from a neighbouring street. These contacts contribute
no surface. At a bend, GEOS 3.13.1 rejected the mixed geometry both
when joining the gap to the road and when subtracting the road from a
gap that parking had already covered.

Keep the polygonal parts at the ribbon clip, before combining lane
cores, shoulders and existing roads. Use the same rule for placing
approach paint. There is no distance tolerance at this step. The tests
keep a one-millimetre overlap and an interior hole. A neighbouring strip
that merely touches the boundary leaves an independent bend unchanged,
including the case with reserved parking.

Clipping is only the first place these contacts arise. Subtracting the
surveyed road from a repair strip can leave coincident lines inside a
tile. One city input had 17 polygons and five such lines. Keep only the
area of the addition before updating the pavement or ground. Stop
subtracting when a bend is covered. For a surviving gap, use polygonal
inputs on both sides of the final fixed-precision union.

### Measuring changes across the rebase

Keep the earlier game on its own tiles, then repeat those same tiles in
the updated game before switching to the new fit. This separates a
change that can occur with identical map bytes from one that first
appears with new tiles. Also run upstream on the source of the new fit.
Compare individual scenario checks and missing checks as well as overall
verdicts. Keep the first attempt when a repeat returns a different result.

In the 658 two-way walking controls, both games on the preceding V2
map passed 421 records. Two gained a pass and two lost one. Both
losses exactly matched the earlier game's walking traces when landmark
collision had finished loading. A useful repeat records the level, the
first blocking cell and the height under the player at spawn. Keep a
separate count for routes that reach the destination with a large step.

For drives, compare the height of the occupied road with the generic
ground probe on each physics tick. Record chassis lift, contacts and
the lateral error independently. A large change below a bridge can
leave the car's own surface continuous. Of 16 failures in the 228
preceding V2 sedan tests, 13 reached the end and 12 recorded a contact
on the primary line. A contact alone does not establish a cause.

When reading `t.follow` in [the test kit](../src/testkit.ts), keep the
sampling intervals with the measurements.

* `jump` compares the base terrain at the start and every ten physics
  ticks thereafter. At a portal that terrain can be the roof.
* `kink` is the largest absolute second difference of three successive
  supporting heights, one sixth of a second apart. The first three
  samples are ticks 10, 20 and 30. The probe uses `c.gz` when available
  and falls back to the base terrain otherwise.
* `lift` compares the body origin with `c.gz` every tick at 60 Hz. A
  collision can raise the body on an otherwise smooth road.

In a diagnostic replay, save the level, supporting height, tile presence
and occupancy every tick, including the initial position. Compare the
two heights at the same time and position. End the height comparison
at the first missing tile or loss of the car. Preserve the full drive
result separately. Count setup contacts separately from those between
the first and last ticks of the scored drive.

The sound event named `car` covers both a collision between vehicles
and a hard landing. In a diagnostic repeat, match each event by order,
kind and speed with the original crash listener on that repeat. Check
whether there is a second body, and whether the physics step reported
a landing. Keep any unmatched contacts unclassified. A different
sequence on a repeat cannot explain the original impacts.

## Rebuilt city on `362a50d1`, 21 December 2026

The rebase excludes towing and missions. This comparison uses the full
14,595-tile V2 fit on the new upstream data. It includes 6,247 refreshed
height targets and 3,268 refreshed meshes. The comparison city used the
previous upstream data. All 925 primary checks ran on both versions.
The routes deliberately include difficult approaches and some repeat a
physical site. They cannot estimate the success rate of a random trip.

| Same routes and thresholds | Earlier V2 | Updated game on earlier tiles | Rebuilt V2 |
| --- | ---: | ---: | ---: |
| Walks meeting the 35 cm limit both ways | 421 / 658 | 421 / 658 | 418 / 658 |
| Drives meeting the ride limits | 212 / 228 | 212 / 228 | 211 / 228 |

The remaining 28 crossing profiles and 11 quay views have no binary ride
score. Walking arrivals fell from 1,027 to 1,013 of 1,316 directions.
Six walks lost a pass, three gained one. Of 240 failed records, 72
still reached both ends. Instrumented replays reproduced 477 of the 480
directions to within 10 cm at the endpoint and 1 cm on the peak, with
the same level. Count a failed approach once per direction, even when
several collision tests fire in the same step.

| First obstacle or failure seen on repeat | Missed directions |
| --- | ---: |
| Retaining edges, walls and railings | 122 |
| Wrong level, deck edge or tunnel boundary | 73 |
| Trees, signs, fences, hedges and parked vehicles | 50 |
| Building masks | 39 |
| Water or unreachable ground | 16 |
| Changed on repeat | 3 |

Those are observations at a stop. A correct barrier in the path of a
test and a barrier in the wrong place can produce the same count.

### Separate physical passages from test lines

* Four of the six lost walking passes are at the same lock staircase.
  Exchanging the building footprints between fits transferred all ten
  lost arrivals on six approaches. The photo mesh shows an actual
  building here. Moving the test half a metre away from it recovered
  both directions with 17 cm steps. Check the usable width between
  obstacles and tread edges before deciding to remove a collision.
* A previously failing path above Mrázovka changed from a 46 cm step
  with both arrivals to a 7.12 m fall with neither. At the fall the
  photo mesh changes by 3.2 cm and the bare-earth scan by 2 mm. The
  height error first appears when applying the rounded approach grade
  across the roof. Both directions failed on all 13 tested parallel
  lines. Limiting the reach of the approach in a separate build
  restored five lines. Using precise collision at wall ends as well
  restored eight. The wall change also let two other walkers climb
  abrupt steps of 1.05 and 1.65 m. These trials remain separate.
* At Vrbova both unobstructed lanes pass in both versions, with zero
  impacts. The original route crosses 10.85 m of newly mapped pavement
  on a real refuge. At K Zelené louce 150,849 ground samples match.
  A replay on each map caught a parked vehicle moving 3.88 m in a
  single tick when a distance on the road centre was reused on the
  offset lane. The first failing drive lacked this trace. Preserve it
  as unresolved. On a repeat the tile unloaded after control was lost,
  giving a late zero-height reading.

### Check the surface above and below every entrance

For a separate stress check, select pedestrian tunnels on tiles with
changed levels or ground triangles. At each mouth, follow the interior
centreline for up to half a tunnel and continue along each connected
outside path. Retain the joint in the route, match the directed ways
on both maps and choose the level on each map independently. Exercise
the same geometry in reverse. Keep unavailable start levels, a blocked
spawn, a missed exit, a large vertical step and a collision distinct.

The 206 paths across 116 entrances on 71 links passed 21 times before
and 23 after, with eight gains and six losses at four openings. Arrivals
fell from 199 to 187 of 412 directions. The updated game alone changed
neither verdicts nor arrivals on the earlier tiles. At one mouth of a
new passage under Generála Šišky both connected routes still finished
but developed 1.12 m and 94 cm steps. Both surveys change by less
than 3 cm at either step. Interiors hidden by roofs remain unverified.

All 19 lost directions also failed on the new source before the fit.
Ten walkers stopped at a level boundary, seven ended on the wrong level
and two hit solid cells. The 1.12 m and 94 cm steps already occur on the
unfitted map. At a different opening under 5. května the fit increased
an existing rise from 74 cm to 1.17 m. Compare the same game with and
without fitting to separate these effects.

The unfitted control had 193 arrivals and 23 passes. Relative to this
control the fit gained four arrivals and lost ten in the first run.
Two of the ten varied with a van on Modřanská. On the rebuilt city six
of twelve repeated walks completed both ways with no vehicle contact.
In the other six, a van at the same position deflected the walker in
both directions. The maximum step stayed at 9.8 cm in all twelve.

Across ten roads over newly mapped pedestrian passages all 28 test
lines reached the end in all three configurations. The same 27 met
the ride limits. A Legerova line missed the 60 mm kink limit in all
three. Three lines had post contacts in the new game on both maps.
Record these events even for a passing drive.

### Compare recorded walks

Run `scripts/terrain-stair-audit.mjs` into a separate directory for each
version. Use the same paths and sample cadence. The comparison reads the
expected IDs from the routes file, including those absent from both runs.

```sh
node scripts/compare-terrain-walks.mjs routes.json before/ after/ > changes.json
```

The command accepts an array of route objects or ID strings. It exits
with a nonzero status and lists incomplete pairs if a recording is
missing or invalid. A pass requires both arrivals and a maximum step of
35 cm or less. Set `forbidDeck: true` on routes that must stay below a
bridge throughout. A walk that crosses a positive level and returns
to the right endpoint will then count as a missed arrival.

For passages, add ordered interior checkpoints to the route list. Use
local game metres for the checkpoint positions. The route polyline
retains its usual latitude and longitude coordinates. A level can be
an integer or a pair when the two exports number a passage differently.
For example, this would check a ground-to-ground trip through a passage
whose level changed from −1 to −2.

```json
[{
  "id": "passage-01",
  "fromLevel": 0, "toLevel": 0,
  "via": [{ "x": 12.5, "y": 17.8, "level": { "before": -1, "after": -2 } }]
}]
```

The comparator checks for a sample within 60 cm on each specified
level. It reverses the order on the return trip. A sample can satisfy
only one checkpoint. A missing visit, a wrong level and a visit out of
order have distinct labels. For these routes the report keeps the
original arrivals and counts successful crossings separately. A crossing
requires an arrival, an unobstructed start, the specified endpoint levels
and all interior visits. The 35 cm step limit still applies to the pass
score. Supply both endpoint levels to catch a walker who starts and
stays inside a tunnel. Missing recorded levels make the pair incomplete
when the test requires them.

New recordings include the route polyline and the tunnel start flag.
The comparator rejects a different guide under the same ID. It also
checks each available guide against the requested route if the list
contains the polyline. Older files remain usable. `pathsChecked` counts
only pairs with both guides available. Keep the original route lists
for older comparisons.

The report keeps gains and losses by direction. It also compares steps
whose endpoints match in plan within 5 cm, in the same order and on the
same levels. It reports the largest increase and decrease over 10 cm
where either step exceeds 35 cm. Signed heights distinguish climbs from
drops. An unrecorded first movement has no inferred sign. A shifted
edge can trigger both warnings. Check the surrounding samples, the
actual level numbers and the two views before calling it a new defect.

A fall into a tunnel can take the walker onto a different level at
the same position. Look for `levelChange.larger` and
`levelChange.smaller` on each direction. These observations use the
same distance and step thresholds, but require a level transition in
at least one walk and a different pair of levels in the other.
`levels` gives the start and end levels before and after the change.
The comparison uses only the gaps between ordinary step matches and
never reuses a movement. It skips missing levels. A renumbering with
unchanged heights will not trigger a warning.

`summary.levelChanges` counts routes once per kind of warning, even
if it occurs in both directions. The original pass and arrival scores
stay the same. A smaller step on a different level can mean the walker
missed an entrance. Check the route and interior checkpoints before
treating it as a repair.

Each leg reports overlapping observations in `flags`. A blocked start,
stopping at least 42 cm short, missing the requested level, entering
a forbidden deck and exceeding the step limit can all occur on the
same walk. The recorder saves the initial height used for scoring
separately from the synced player height. Check `spawnDelta` before
attributing a large first step to the ground itself.

For example, the number of directions exceeding the step limit fell
from 207 to 201 after the rebase. Only two of those six cleared steps
were on a line that now passes both ways. The other four still missed
their destination or level. Directions finishing short rose from 258
to 275. Count both outcomes before concluding that a walk improved.

The comparator reproduced all 1,316 direction results in the paired
city replay. The only larger matched step in this panel was on the
Mrázovka path. The path failed the step limit in both cities. Comparing
the current source and its fit on the separate underpass panel flagged
larger steps on 27 routes at 16 entrances and smaller steps on 11 at
eight entrances. The panels overlap.

### Distinguish train movement from the rendered track

R45 has 23 frames with a carriage changing height by more than 65 cm
on each V2 map. Near the Negrelli viaduct the largest change is about
2.98 m. Reconstructing the two bogie readings reproduced all 9,295
carriage heights observed on the rebuilt trip. At abrupt changes the
supporting sample entered or left the 60 m profile window. A separate
trial preferring a single rail deck aligned with travel reduced the
largest change to 8 cm. At a junction or an oblique crossing, proximity
to a rail alone is ambiguous.

S7 supplied a separate loading control. At the same two track positions,
delaying the next tile reproduced the observed 66 cm rise in both the
regular and experimental versions. With that tile available beforehand,
the same carriage descended 2 mm in both. Record tile readiness and
track position before attributing a jump to alignment.

### Check the occupied space on an elevated railway

The earlier Praha-Bubny result measured the conflict before building
clearance. On the rebased city the S5 and R45 both arrived. Freeze the
236 measured carriage positions near the two conflicts. At each position,
clip the building triangles to the oriented carriage body with the
clearance filter off and on. Exclude the cabs, wheels and roof equipment.

| Service | Carriage samples | Intersections before clearance | After clearance |
| --- | ---: | ---: | ---: |
| S5 | 67 | 22 | 0 |
| R45 | 169 | 60 | 0 |
| Of these, samples with the tile drawn | 223 | 76 | 0 |

These are repeated observations at two locations. The static check
includes the 13 samples where the tile had yet to appear. Review the
moving train separately for incomplete frames. The IPR imagery shows
construction, so the finished station layout remains unverified.

### Test each side of a covered pedestrian crossing

The city scan found three uses of the short rectangular pedestrian
tunnel. All nine car routes above these tunnels reached the end. The
ordinary overhead camera still showed concrete across the road. Eight
lane centres had asphalt above the tunnel lining. At the ninth, on
Sokolská, the opening had removed the asphalt and its rim stood 69 cm
above the road height.

Check the overhead image at player zoom and repeat with the lining
hidden. If a road reappears, compare the height of the lining with
the depth surface that conceals the tunnel. If a hole remains, check
the portal cut against the full width of the crossing road. Retain the
unfitted map as a control with the same game and source data.

In the 28-drive panel, 4,501 wheel-path samples covered the upper roads.
For the short rectangular tunnels, flag a road sample if both the base
and asphalt are missing, or the tunnel is more than 1 cm above the
available depth cover. Count each position once. Adjacent samples can
represent a single fault.

| Crossing | Before fitting | After fitting | Trial cover over the closed span |
| --- | ---: | ---: | ---: |
| Vysočanská | 0 | 87 | 0 |
| Legerova | 3 | 90 | 0 |
| Sokolská | 24 | 100 | 48 |

Walk from outside one entrance to outside the other in both directions.
Require the underground level at the middle and inspect both openings at
eye height. At Legerova, the player reached the far side along the upper
road. At Sokolská, an alternative shell restored the upper road but
drew a wall across the entrance. The player walked through that wall
with the same recorded positions as before. Neither arrival nor surface
height alone can verify a crossing.

### Abrupt pedestrian steps at deck ends and stair landings

The comparison here starts after the pedestrian collision pass, with
436 of 658 bidirectional walks passing on the same V2 city. Keep the
35 cm limit per six simulation ticks and the original routes. Count the
largest in-motion change in either direction. Check both endpoint levels
and the actual floor sequence, including transitions away from the peak.
A valid arrival can still conceal a jump or a walk along the wrong deck.

| Primary diagnosis among the 68 abrupt walks | Before | Still failing |
| --- | ---: | ---: |
| Terrain or surface fit, including intended transfers at unequal heights | 54 | 38 |
| Unexpected level selection | 2 | 2 |
| Diagnostic route outside the supported path | 7 | 7 |
| Insufficient evidence | 5 | 5 |

These are working diagnoses. IPR imagery clearly resolved only eight
sites in the previous reference review. Keep obscured and missing views
unverified. Compare the surveyed cut, stair footprint, nearest walk edge
and bridge mask at the peak. Shift the route half a metre either way as
a diagnostic. Of 136 such probes on the original build, 12 did not finish
both ways. Do not treat a stopped probe as evidence of a smooth surface.

The footbridge fit uses a connected ground approach and an interior deck
sample to grade the mask overlap and first metres of the span. The worker
and movement sampler use the same fit. The lower surface stays independent.
A second fit connects compatible surveyed stair toes along a mapped
transverse walk, before applying the measured stair profiles. The latter
removes the central hump between flights on two Holečkova walks, but the
sides of the paving still look too steep at eye height.

The first candidate improved 20 centrelines but introduced a 98 cm
step on a previously smooth offset. Reject approaches that cross the
side of the fit or span different shelves. Test the original 20 gains
and two nearby controls half a metre either side. Of those 44 offset
probes, 36 finish both ways within the height limit, up from five.
All five previously smooth offsets remained smooth. At J101 the centre
passes but one offset still has a 36 cm step.

Keep the remaining cases distinct. J49 briefly drops off the deck and
re-enters it. J63 selects the overlapping road deck. O07 and O08 have
an open footway between two covered sections, so the floor sequence
is expected but the portal height is discontinuous. J03, J37 and J105
cross metre-scale retaining cuts while still on the ground. Inspect the
approach and wall opening together before adjusting the span. T15 runs
past the end of the surveyed flight and across the bank.

The guarded fit raised the result to **452 of 658** with all earlier
passes preserved. Fourteen gains came from deck ends and two from
lower landing connections. The number of valid one-way arrivals stayed
at 1,045, of which 925 met the height limit, up from 893. All 21 selected
full-scene walking repeats reproduced the final peak within 1 cm.
J46 still passes with a larger peak of 12.1 cm instead of 5.0 cm.
The IPR mesh is unavailable there. B06 failed in both runs and showed
the same 3.01 m peak on both full-scene repeats. At J130 a wedge
remains visible beside the railing despite the smoother centreline.

The final suite also ran 228 drives, 28 cross-sections and 11 visual
controls. Driving passes changed from 213 to 214. All 228 sampled driving
grids and profiles matched the previous build. P62 passed paired repeats
in both builds, so do not attribute its gain to terrain. Contact counts
varied on three more drives. The one changed cross-section, F05, had
a smaller peak but the same wheel-path metric. The E06 oblique camera
remains obstructed. The other quay views revealed no clear new defect.

### Pedestrian bridge pads and retaining cuts

A straight projection back from a span can sample a higher shelf while the
footway turns along the bank or descends to a pontoon. The resulting flat
abutment then creates a wall across the approach. After the quay and stair
fits, compare the actual ground and deck collision surfaces with the exposed
deck in the IPR mesh and the bank along each connected path. Require a
measured discontinuity, agreement at the far ends and an isolated compact
pad. Reject unsupported banks, ambiguous continuations and road conflicts.
Grade only the pad's labelled face, leaving its opposite side independent.
Stop adjacent stair blends short of the walk. The build records the changed
landings in `path-pads.json`.

Running this stage over the completed V2 city found 72 candidate tiles among
1,132 with pedestrian spans. Three tiles changed. The 35 cm threshold and
routes stayed fixed. Peak changes over six simulation ticks were as follows.

| Walk | Before | After |
| --- | ---: | ---: |
| J03 | 4.513 m | 0.185 m |
| J37 | 3.203 m | 0.127 m |
| J105 | 5.818 m | 0.028 m |

All three passed both directions with full scenery. Of the original 68
abrupt walks, 19 now pass and 49 still fail. The two lower quay controls
L08 and L09 now cross the graded stair approach and their peaks increased
from 10 and 9 cm to 17 and 19 cm. The negative half-metre offset at J03
still hits a solid cell beside water. The J105 offset stopped in one run
and passed the subsequent repeats including full scenery. The IPR mesh
does not fully resolve the pontoon elevation or the wooded channel.
A sharp bank edge is still visible beside J37.

The full sweep recorded 454 of 658 walking passes, up from 452. Keep the
loss at J87 in the raw count. Both builds passed the full-scene repeat and
all 24 directions apiece in fresh scenes. In one repeated traffic scene,
all 24 failed directions recorded car pushes without a blocked ground
probe. The initial failure had no contact telemetry and the IPR mesh
had no coverage, so its exact cause remains unverified.

Driving remained at 214 of 228. The sampled driving grids, profiles and
28 cross-sections matched. P62 and paired P20 had different vehicle and
tram contacts. Both passed paired full-scene repeats. P62 lacked IPR
coverage. The 11 quay and wall views showed no clear new wall gap.
The E06 oblique view remains obscured.

### Covered courtyard paths and false tunnel descents

At openings O07 and O08, the exposed pavement matches the bare-earth
survey. The IPR mesh shows a roof over each adjoining path around a planted
courtyard. The ground beneath the roof is inferred from LiDAR and the
open pavement, since the mesh cannot see through the roof. The tunnel
model imposed cover depth even where the pavement stays level.

Reuse the same open links as the underpass fit. Leave actual cuts and
previously fitted bores alone. Require a low roof on both arms, continuous
ground, a false descent, an isolated footprint and no road or rail conflict.
Keep the tunnel mask, ground and level transitions. Fit the full covered
floor including the flared junctions. Using only the mapped path width
left a 2.10 m drop on the far exit of O07. Record fitted ways in
`covered-passages.json`.

A citywide candidate scan changed two tiles. The original worst steps
over six simulation ticks fell from 81.5 to 2.6 cm and 62.3 to 6.6 cm.
All four longer walks passed both directions with full scenery. Extending
them up to seven metres beyond the opposite exit confirmed ground to
covered path to ground in all eight directions, with an 8.6 cm maximum.
The negative half-metre offset return at O07 still stops in full scenery
on both builds. Parts of the shelter still look enclosed in the game.

The 925 checks included 658 walks, 228 drives, 28 cross-sections and 11
visual controls. The full sweep began before the far-exit refinement.
Both affected standard routes were replayed on the final tiles and all
four traces matched exactly. Walks rose from 454 to 457 with no losses.
J87 is traffic-sensitive and its gain is unrelated. Of the original 68
abrupt walks, 21 now pass. Driving stayed at 214 passes with unchanged
sampled grids, profiles and cross-sections. P03 and paired P35 had variable
hedge and tram contacts. The quay views showed no clear new defect.
The E06 oblique view remains obscured.

### Z16 orientation review

At 50.068047, 14.431811, tile 59_56 flight 1, the survey polygons used
for the diagnostic and its walking line imply a roughly northbound ascent.
The mapped steps run west along the path. LiDAR and the IPR photo mesh
show a rise toward the west from about 222.4 to 224.1 m across the flight.
Treat this as a source orientation conflict. Successful arrivals on the
existing diagnostic do not validate the stair orientation. No stair or
test route was changed in the covered passage pass.

### Stair direction checkpoint after Z16

The technical map supplies the outline and elevations at the boundary.
The tread strips in the game are reconstructed from a plane through those
elevations. At Z16 the plane slopes across the real staircase. The original
test follows those same reconstructed strips. It could pass while the
character crossed the steps sideways.

Across 11,741 flights, a screen of mapped stair segments crossing at least
a metre of a flight with four or more treads found 60 near-perpendicular
intersections. Intersections include legitimate turns and landings. A
separate scan of all 1,642 flights rejected for unconfirmed height found
ten plausible replacements from the ground scan. Seven survived the
photo-mesh and fitting checks across five tiles. The checks include shorter
flights than the initial screen.

In the general fit, preserve confirmed survey profiles. For an unconfirmed
rise on a rectangular footprint, require a mapped stair segment across it
and a consistent LiDAR climb on three parallel lines. Check exposed photo
samples through the climb and at both ends. Reuse the normal clearance,
landing, shared edge and neighbour handling. Reoriented high side walls
use the narrow collision bands of the stone. A half-metre cell stamp
blocked a valid walk along the north edge of Z16. Do not remove the wall
to make the transverse diagnostic pass.

The seven stair IDs are tile and flight index pairs, after deduplication.

| Tile | Flights | Observation |
| --- | --- | --- |
| 58_47 | 0 | Joins another flight via a shared landing |
| 59_56 | 0, 1 | Z15 and Z16 climb west. Check the halo in 59_55 |
| 61_53 | 1, 4 | Two short climbs along the same path |
| 64_51 | 1 | Fitted northbound climb |
| 75_60 | 1 | Long climb alongside a road |

All seven mapped routes passed in both directions. All 42 directions on
the fitted centrelines and half-metre offsets passed with a peak of 17.1 cm.
At Z16 the mapped walk improved from 22.0 to 16.4 cm. The main improvement
is tread orientation. The original northbound Z16 diagnostic now stops at
the retaining wall. Z15 also stops there and already failed the height test
before the change. Keep the original routes unchanged. For future audits,
pass `--reoriented <overlay>/stairs.json` to `pipeline/terrain_stair_audit.py`
to generate additional paths from mapped segments and LiDAR using the
original flight outlines. The IPR views support the direction at Z16.
Occlusion by trees leaves individual tread details unverified elsewhere.

The original 658-walk comparison went from 457 to 458 passes. The two
gains, L09 and Z09, are outside the edited tiles. The lost pass is Z16.
Do not attribute the net change to improved terrain. The first 396 walks
ran on the remote PC before the wall refinement and the remaining 262
ran locally. Rechecked all eight original routes in the five edited tiles
on the final build. No original route requested the halo tile. The eleven
quay and wall views showed no new defect. E06 still has an obscured view.

Paused on 22 December 2026 after drivers-P60. The axisCity comparison
against portalCity has 718 of 914 records plus all 11 visual checks.
All 60 drives passed on both builds. Review the impact flags on
drivers-P06, drivers-P08 and drivers-P23 before classifying them.
Still pending are 168 drives and 28 cross-sections. The runner exited
cleanly and its pause flag was removed. Type checking, 1,287 Python tests,
417 Node tests, startup and build checks passed.

The local handoff in `screenshots/v2-transit/orientation/RESUME.md`
covers the frozen server, fixtures, raw results and comparison commands.
After verifying the frozen 5693 server in this worktree, resume with
`caffeinate -i bash screenshots/v2-transit/orientation/local.sh 5693`.
It skips completed records. Preserve the existing results under
`screenshots/v2-rebased/qa/{foot,car}-axisCity`. These local files
are outside Git. This checkpoint used tile overlays on the existing
city build. No new full build or deployment was performed.
