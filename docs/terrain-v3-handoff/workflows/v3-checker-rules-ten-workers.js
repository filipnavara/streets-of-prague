export const meta = {
  name: 'v3-checker-rules-and-rails',
  description: 'Build the checker corrections found in stage 1 as tested patches, recheck the rails patch on the whole suite, then check adversarially and repair',
  phases: [{ title: 'Build' }, { title: 'Check' }, { title: 'Repair' }],
}
const S='$S/seams'
const C=`
Project: Streets of Prague, Terrain V3. Worktree READ ONLY (no writes, commits, pushes, stashes): B:/streets-of-prague/.claude/worktrees/terrain-v3-street-faults-a1af8c, HEAD d20026251. S = ${S}. Read S/next/PLAN.md, S/next/s1b-classes/REPORT.md with K/code (expect_all.py), S/next/s1b-check/REPORT.md, S/next/s1b-rails/REPORT.md, S/next/s1b-parity/REPORT.md. Other workflows build steps 2 and 3 in S/next/s2*, s3*: don't write there.
Owner's rules: no location-specific fixes; no V2 heights; no city build or deployment; no commits. LiDAR is a very bad source for tunnels, bridges and subways and is not read under cover. The checker may only change where it is wrong: a real fault must never be hidden, and fixing the checker must be shown not to lose planted faults.
NOT DECIDED by the owner, so don't build as if they were: accepting undrawn deep walks (O1) or metro (O2) as a class, and letting the photo mesh decide on open streets (O3). An undrawn walk is told once, with its metres, and stays in the count.
Environment: S/build/gate/tools (env.sh, py.sh, suite.sh); tree from git archive HEAD; patches must apply on HEAD with core.autocrlf=true; verdict.py keeps its bytes. At most 2 worker processes. Never follow or copy through directory junctions. Leave no process running; leave the running dev server alone. Plain full sentences; mark estimates; say what was not done.`
phase('Build')
const b=await agent(`${C}
BUILD in S/next/s1c. As separate patches on HEAD, in order:
1. rails.patch and parity.patch (from s1b-rails, s1b-parity), unchanged; run the whole suite on them. In parity also refuse or report a line that carries two verdicts in one tile, and count a least judged length, as the check asked.
2. Checker rules, one patch per rule or closely tied group, each with unit tests that fail before: A (told once, still counted), B, C, F, S+T, L, an absent way never blames what crosses it, ask the underpass solve before saying "no height" and check the floor at the mouth, a tram way closed to vehicles is asked the tram's headroom (its value from an existing constant or a cited source in the repo, not from the place). Find why the new checker said nothing when the 60_62 walkways were 0.9 m too low (w431095197, w1295991727) and mend it first, with a test.
3. Planted faults over at least 12 varied tiles in and beyond the nine: floors removed, 0.6, 0.9 and 1.6 m up and down, for walks, streets, tracks and underpasses, open and covered. Every plant HEAD reports must still be reported.
4. Judge G again with the new checker on the nine tiles, all 96 region and 300 census tiles (kept meshes; no solve): clusters by kind before and after, per rule; a seeded sample of 30 vanished clusters judged real or not; every new cluster on track and streets listed.
5. The gate must refuse to compare runs judged by different checkers; say how the reference is judged again.
Write REPORT.md with proposed commit messages.`,{label:'build',phase:'Build'})
const C10=C.replace('At most 2 worker processes.','At most 10 worker processes (raised by the owner; earlier runners in S/next/s1c may still be told 2: give 10).')
if(C10===C)throw new Error('worker limit not replaced')
phase('Check')
const k=await agent(`${C10}
ADVERSARIAL CHECK in S/next/s1c-check. Report: ${b}
With your own code and seed: plant at least 60 faults on tiles the builder did not use and compare HEAD's checker with the new one; judge 25 vanished clusters outside the station, blind where possible; write 15 mutants; apply the patches on a fresh archive and run the suites; look for place-specific rules. List blocking defects with a concrete case. Write REPORT.md.`,{label:'check',phase:'Check'})
phase('Repair')
const r=await agent(`${C10}
REPAIR in S/next/s1c. Check: ${k}
Fix blocking defects and cheap others with tests that fail first; drop a rule that can't be made safe and say so. Rerun suites, plants and the count on all tiles for what changed. Return the final patches, counts before and after on station, regions and census, what is open, and which patches are ready to commit.`,{label:'repair',phase:'Repair'})
return {build:b,check:k,repair:r}