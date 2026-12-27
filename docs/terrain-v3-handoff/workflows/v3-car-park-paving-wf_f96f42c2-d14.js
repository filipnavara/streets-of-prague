export const meta = {
  name: 'v3-car-park-paving',
  description: 'Trace and fix tilted paving where a roof one walks on meets lower ground (60_63 car park), check from two sides, repair, run the full gate',
  phases: [{ title: 'Build' }, { title: 'Check' }, { title: 'Repair' }, { title: 'Gate' }],
}
const N='$S/seams/next'
const C=`
Project: Streets of Prague, Terrain V3 solver (pipeline/terrain3). Worktree, READ ONLY for you (no writes, commits, pushes, stashes): B:/streets-of-prague/.claude/worktrees/terrain-v3-street-faults-a1af8c, HEAD 442c021e2 (the underpass rule is in it). N = ${N}. Other lanes are running in N/s1c*, N/s2*, N/s3*, N/review-2-3: read them if useful, never write there.
Owner's rules: no location-specific fixes (no ids, tiles, coordinates or constants tuned to one place); no V2 heights; no city build or deployment; no commits. LiDAR is a very bad source for tunnels, bridges and subways and is not read under cover. The photo mesh may judge a result, never feed the solver. Never hide a fault: don't change the checker (expect.py), verdict.py or the gate, and don't drop a surface from being drawn or judged.
THE PROBLEM. The owner: the car park's pavement in tile 60_63 (near x -2215, y 2712; 50.0840 14.4347) is wrongly not flat, at the upper and the lower level. Pictures and evidence: N/look/park/park.png (photo mesh, solve's top floor, LiDAR, lowest floor), N/look/park/sec.py and roof.py (sections, owners, records; run with bash N/u1-gate/tools/py.sh P FILE), N/look/rampU/*.jpg. Google Maps' aerial picture, seen 27 December, agrees with the photo mesh: a flat upper car park (about 210.8 to 211.2 m), an upright wall along a straight surveyed line from about (-2235,2727) to (-2201,2712), and a flat lower level (about 205.8 to 206 m) right up to that wall. The solve has no wall: the lower paving climbs from 206.1 to about 208.3 over the last 5 m, and the upper paving dips to 206.3-209 over 10 to 15 m behind the line.
WHAT IS KNOWN (verify it, don't trust it):
(1) The station hall under the upper car park is a survey building at level 0 with road and pavement at level 1 on top. corridors.grounded puts most of that upper surface on the ground's level (a roof that is ground), so it becomes land, but no LiDAR is read there (corridors.unread, Faces, Land.houses), so its interior has only its edge lines. Something then pulls it down to about 206.3 under OSM way 348878558, which is drawn as a deck (road at 210.95, underside 209.75) over it: probably fill.beneath / below_deck's soft pins or lines of the lower level.
(2) Faces has nothing seen on the building's side of the line, so the pair is "unsure" and gets merged: no wall. Land._fit's rule that drops a line at the wall's other end (wrong) only works near faces.walls, so the wall's TOP edges (filed at level 0 too, z 211.2) pull the lower paving up and bend it.
(3) walk/subway at 207.7-208.3 is drawn along the wall, just inside the line; find out whether that is right and whether it is part of the bend.
The same pattern (a surveyed top edge at a building or a roof one walks on, open ground lower beside it) must occur all over the city. The survey itself says there is a step: the line's surveyed height is metres off the open, readable ground on one side. That needs no LiDAR under cover. The upper level's height likewise can come from the survey's own edges of that surface (level 1 and up), and from streets solved on it. A roof one walks on and drives on should be about as flat as its surveyed edges say.
N/s2 (walls.py, not in HEAD) judges walls on surveyed lines but leaves lines at cover's edge undecided (EDGE, UNDER); N/s3-fix changes the land's grid. Your patch goes on HEAD; say whether it also applies with N/s3-fix/patches and what step 4 of N/PLAN.md should take from it.
N/tiles.json says which tiles are for tuning and which are held back: never solve or look at held-back tiles.
Environment: work in plain copies made by git archive HEAD under your own folder. Link caches with S0/perf/batch1/repair2/land/tools/link.ps1 -Copy PATH and remove the links with unlink.ps1 when done (S0 = N/../..); never follow, copy or delete through directory junctions. Leave the links of N/u1-gate/code/P in place. Tools to copy and adapt: N/u1-gate/tools (py.sh, full.sh, photo.sh, gate.sh, floor.py, env.sh); N/u1-gate/runs/U holds the solves of HEAD's rule for all 161 tuning tiles, so it is the baseline: don't solve it again, but check on 3 tiles that a fresh HEAD solve has the same mesh. No system python. Suite: cd pipeline; PYTHONPATH=. PYTHONIOENCODING=utf-8 OPENBLAS_NUM_THREADS=1 PYTHONHASHSEED=0 PATH="$HOME/micromamba/envs/osmium/Library/bin:$PATH" .venv python -m unittest discover -p "test_terrain3*.py" (HEAD: 725 OK, 2 expected failures; about 6 minutes, run in the background with a long timeout). At most 8 worker processes. Patches must apply on HEAD with git -c core.autocrlf=true apply. Leave no process of yours running; leave the running dev server, the browser and other lanes' processes alone. Write plain full sentences; mark estimates; say what was not done.`
phase('Build')
const b=await agent(`${C}
BUILD in N/p1.
1. Trace, with ablations on 60_63, exactly which rows and which merges tilt each of the two levels. Report each cause's share.
2. Write the smallest general rule or rules that cure both levels, in the code's own style (comments say what and why, plainly). If the levels need separate rules, make them separate patches that also work alone. Unit tests that fail on HEAD, among them: a flat roof square with surveyed edges beside lower flat ground (both must come out flat with a wall on the line); the same with a street on the roof; a ramp or steps that really join the two levels (must stay a slope); a building whose edge line is at the ground's height (no wall); a sloping roof whose surveyed edges slope; a line that is wrong by metres where the ground on both sides is open and readable (no false wall).
3. Solve and judge on 60_63, its tuning neighbours, and every tuning tile that has the pattern (list how many places and m2), then all 161 if time allows. Report the paving of both levels against the photo mesh before and after: median, p95, m2 over 0.5 m and over 1 m, and slope. Also every new street, track or footpath fault, and false walls or holes.
4. Whole suite.
Leave N/p1/*.patch and N/p1/REPORT.md with a proposed commit message. Return the report's content.`,{label:'build-paving',phase:'Build'})
if(!b)return {error:'build died'}
phase('Check')
const K=[
 ['results',`Folder N/p1-check-results. Fresh archive plus the patch: run the suite, solve and judge 60_63 and at least 20 tuning tiles, most of them ones where the rule acts and that the builder did not discuss. Recompute the report's numbers. Judge every moved place of over 4 m2 by the photo mesh where it can see, by the survey otherwise. Look for new false walls, holes, slits, lids, steps at tile edges, stairs or ramps cut by a wall, and for the paving still not being flat at either level.`],
 ['rule',`Folder N/p1-check-rule. Attack the rule: read the diff line by line; at least 15 synthetic cases that could break it (stairs up to a terrace, a sunken yard, a loading ramp, a line filed on the wrong level, a building on a slope, a retaining wall with a coping, a roof with only one surveyed edge, two roofs at different heights, a roof cut by the window's edge, a building over a passage, a platform, missing LiDAR), and at least 10 mutants its tests should catch. Look for place-specific constants, LiDAR read under real cover, faults hidden rather than cured, and a place judged differently from two neighbouring windows (solve the same place from both).`]]
const k=await parallel(K.map(([n,t])=>()=>agent(`${C}
ADVERSARIAL CHECK of the patches in N/p1. Do not edit N/p1. Builder's report:
${b}
${t}
List blocking defects, each with a concrete reproducible case, apart from minor ones. Write REPORT.md in your folder and return its content.`,{label:'check-'+n,phase:'Check'})))
phase('Repair')
const r=await agent(`${C}
REPAIR in N/p1 (keep the old patches as *.v1.patch). Builder's report:
${b}
Checks (null means that check did not report: say so):
${JSON.stringify(k)}
Fix every blocking defect and the cheap minor ones, each with a test that fails first. If a defect can't be fixed generally, narrow the rule rather than special-case. Repeat solves, comparisons and the whole suite. Update the patches and REPORT.md; return the final numbers, what changed, what is open.`,{label:'repair-paving',phase:'Repair'})
if(!r)return {build:b,checks:k,error:'repair died'}
phase('Gate')
const v=await agent(`${C}
FINAL VERIFICATION AND GATE in N/p1-gate. Repairer's report:
${r}
On a fresh archive of HEAD apply the final patches, run the whole suite, solve all 161 tuning tiles (as N/u1-gate/tools/full.sh does) and run the gate with rule "floors" against N/u1-gate/runs/U, with the photo mesh areas (photo.sh, gate.sh) and floor.py for the agreed 4 m2 allowance. Confirm or refute each claim, and that the checks' blocking defects are gone. For each thing the gate fails or leaves open, find out whether it is real, and give name, place (lat lon) and size. Measure the car park's paving at both levels against the photo mesh, before and after. Leave the solves in place and N/p1-gate/code linked, for pictures. Return: every number, claims confirmed or refuted, the gate's verdict with its named items, and "ready to commit" or "not ready" with the reason.`,{label:'gate-paving',phase:'Gate'})
return {build:b,checks:k,repair:r,gate:v}