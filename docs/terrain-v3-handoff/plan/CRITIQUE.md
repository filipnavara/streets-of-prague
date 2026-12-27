# Attack on the plan's logic (PLAN.draft.md), 27 December 2026

I read the draft, its sources and the code at d20026251 (the worktree has moved on from f1d9c829a, see N0). I made two small measurements on grids and records other lanes had kept (`tools/nums.py`, `tools/blind.py`; output in `nums.txt`, `blind.txt`). I solved nothing and opened no imagery, so every place named here is **unverified**. Line references are to the draft's sections.

## Verdict

**Go with changes.** The direction (walls judged on the line, then owned values) is supported. As written the plan cannot reach its goal: step 6 asks for something only step 8 can give, its gate would stay open even for a good result, most evidence-free ground falls outside its bounded rule, and nothing in it leads to the bar. Twelve defects block; all have a correction that keeps the route.

## Blocking

**B1. Step 6 requires what step 8 delivers, so part B never starts.**
- Step 6 asks for 0 m of mismatch in parity (b), which is floor count, level, owner kind and surface. Part B starts only "when step 6 passes". But those depend on transport decisions, still taken per tile until step 8.
- CAUSES names the ownership plan as main cause on 55 m (26.25 m over 0.3 m, worst 6.24 m). Five of the edges are inside the nine station tiles: 59_63/60_63, 60_61/60_62, 60_62/60_63, 60_63/61_63, 61_62/61_63. The three witness edges show 0 only because they are not among them.
- *Correction:* step 6 requires (a), walls, at 0 m. (b) and (c) are told there and become the go of step 8.

**B2. Between "walls are local" and "seams are exact" a set of decisions has no step.**
- CAUSES C: one shared Faces plus fixed values still leaves 148.75 m over 1 cm (26.5 m over 0.3 m, worst 6.15 m). With all decisions shared it is 26.5 m (1.5 m). The difference is support class, ownership polygons, surface members, levels and names, and platforms, subways and flights.
- Step 8 shares only "routes, groups, levels, weights". The table in 3.4 has no row for the rest.
- *Correction:* step 8 makes one decision record for the nine tiles: chains, stations, cuts, support, groups, ownership polygons, surface members, levels, names, fallback status and weights. Its go is parity (b) and (c) at 0 m on all 12 edges, before any value is fixed.

**B3. The summary's reason for exact seams is not true.**
- Section 1 says the second half "was already rehearsed (PLAN.md layers L4 to L6) and failed only because decisions differed". L4 to L6 were never built; AUDIT section 7 says "No seam code was built". What was rehearsed is transport coefficients on a shared plan, and fixed values with forced decisions, which still left 26.5 m until edge vertices are stored as values.
- *Correction:* say that, and count step 9 as new, unproven work in cost and risk.

**B4. The rule for evidence-free areas misses most of them, its own witness included.**
- M is 60 m (est.). The witness building is 146 x 72 m, so it goes to the "wide job". Step 5 would then pass because one job made one answer, and prove nothing about the bounded rule.
- Measured on the three witness pairs (evidence = readable LiDAR and level-0 transport edges and walls; the solver's own transport edges and pins are left out, so sizes are upper estimates): areas spanning over 60 m hold **96, 97 and 85 %** of the evidence-free ground. Of 20 areas that cross a tile edge, 15 are over 60 m (pairs overlap, some counted twice). There are 10, 6 and 5 such areas per pair, so the draft's own alarm ("over 2 a tile") goes off at once.
- Raising M to hold the witness needs about 170 m past the edge, against records to 90 m.
- "Every tile runs the same job on the same inputs" is also false in part A: the ring holds transport edges, which each tile still solves for itself.
- *Correction:* make the once-only job the rule, not the stand-in, for every evidence-free area that crosses a tile edge. Its record is written once and only read by tiles. It takes its transport heights from step 8, so the final run belongs after step 8; step 5 is a rehearsal. Drop the bounded variant unless the census shows it covers most areas. Add a check for a crease where the job's nodes meet the tile's own fit (`seams.py` (e), 0.10 m per m).

**B5. Under the reading the draft recommends in D2, the weighed part stays open even for AF.**
- D2 keeps an item open when unjudged ground that moved over 0.5 m exceeds the margin. Measured for G to AF, the run this route rests on, with D2's plain reading of "further":

  | | Margin nearer less further, m2 | Unjudged, moved over 0.5 m, m2 | Result |
  |---|---:|---:|---|
  | footpath | 2,272 | 3,663 | open |
  | land | 2,058 | 12,340 | open |

- The census cannot pass either: it has almost no photo mesh, and question 7 keeps such tiles open. The draft names neither outcome.
- *Correction:* state now what happens to an open item. For example, a blind sample of the unjudged ground, seeded and weighted by area, with LiDAR as witness on open land only, brought to the owner as an open item. Do not let step 7 depend on a pass that cannot come.

**B6. The held-out tiles are neither separate nor used once.**
- *The count is wrong.* The nine station tiles touch **four** of R1's 16 blocks, not one. Nine tiles plus 7 other blocks plus 8 held-out blocks makes 19. With whole blocks, tuning takes 11 blocks and 5 are left.
- *They are used early.* Step 3 runs, and may be reworked, on "all 396". Step 6c runs on "tuning, then all" before step 7.
- *They are used more than once.* The stop rule allows "two repairs of N" after names are counted in step 7. Each repair is tuned on the held-out tiles.
- *They are already known.* AF was traced and judged on all 396, and two bars, PIN and the sliver weld came from that. The known losses step 6 must cure may lie in the held-out half.
- *Correction:* tuning is the four station blocks plus 4 other R1 blocks and 4 R2 blocks; held out is 8 R1 and 4 R2 blocks. Steps 3 and 6c stay on tuning tiles. Repairs happen in step 6 only. Call the held-out set "not used for thresholds", and add a small fresh draw that no lane has solved. If a repair is needed after step 7, a new draw judges it.

**B7. "Held out must agree in sign for each class" is decided by noise.**
- I drew 8 + 4 blocks at random 20,000 times on AF's real figures, where AF is better overall. The sign differs from the rest in 56 % of draws for decks and 7.5 % for streets; track has about 1 m2 decided and cannot agree at all. Some class other than track disagrees in **61 %** of draws, so the draft would usually stop a sound design.
- *Correction:* judge footpath and land by sign (0.3 % and 0 % false alarms). For streets use the range over blocks and stop only if it lies wholly below one half. Track and decks: direct comparison with G and named places, no sign rule.

**B8. Tile metres come after the full gate, so the gate is thrown away.**
- L3's grid is parked to step 9 "because the grid then moves once". It moves every land node and 2.5 m line after step 7 has judged N. Moving a grid re-draws small faults both ways, and the strict part names each. In 3.2 the grid is the map's whole metres, on which tile edges do not lie (x = -2063.84), so "land node on a tile edge" in 3.4 has nothing to refer to.
- *Correction:* go to tile metres before the new walls and land: a run of its own after step 3, judged with a second grid phase as PLAN section 6 (F1, F2) says. N is then built and gated once on the final grid.

**B9. Step 10 cannot pass while rails, steps and shading are parked.**
- It asks two reviewers to see "no band, step or grid line". L7 is parked and "reviewers are told that rails and shading still break". The bar needs (a) to (g) exact, and (f) is exactly this. Step 9 leaves (f) out without saying so.
- *Correction:* bring L7 into part B as a step before 10. It is contained and needs only the decision record. Otherwise call step 10 "exact floors" and do not claim the goal.

**B10. No step leads to the bar.**
- The goal is a prototype that meets the bar: 0 unexplained street and track faults, at most 1 footpath cluster per km, decks within 0.5 m. Every gate in the draft is relative to G. Today the two blocks have 26 and 46 street clusters and 2 and 3 track clusters (PLAN section 2; they share 60_62). All could remain and the plan would report success.
- *Correction:* in step 1 write a ledger of every absolute fault in the nine tiles with its cause. Update it after steps 6 and 10. Say plainly which part of the bar this round will not meet, and what comes next for it.

**B11. The noise tests look where the noise no longer is.**
- AF already had 0 m of wall changed between windows and still failed, because its *arbitrary choice* (the lattice) moved 22 % of wall. Kill tests 2 (a) and (b) and run N' again vary the window. A design that is window-free by construction passes them easily.
- The new arbitrary choices are where stations fall on a piece and where the land grid lies. Nothing tests the first.
- N' also changes window and record reach together, against ev-review ("one at a time from now on"). Reach alone moves G by 384 m2 over 0.5 m.
- *Correction:* add a run with all stations moved by half a spacing. Proposed limit: under 5 % of wall length, to be frozen before the run. Repeat it at the solve in step 6. Split N' in two. Keep (a) and (b) as correctness tests, not as evidence of quality.

**B12. Step 3's go condition contradicts itself.**
- It accepts that up to 20 % of 1-3 point holes remain and asks for "0 new street or track fault". The draft's own fact 7 says any change moves the holes that remain. The nearest trial, FILL, gave 23 new clusters on the traced tiles.
- *Correction:* for track and street, every new fault is fixed or named, as the owner's rule says. The 80 % figure is a progress measure only.

## Not blocking

| # | Defect | Correction |
|---|---|---|
| N0 | **Step 0 and D1 are out of date.** The worktree's HEAD is d20026251: all six patches were committed on 27 December at 12:40, and its `pipeline` tree equals the reviewed stack (06-gate) exactly. I did not find who asked for it. `faces.py` and `ground.py` are unchanged, so the line references hold | Rebase the plan on d20026251, drop step 0 and D1, and confirm that the owner gave the word |
| N1 | The third witness, 61_62 / 62_62 (0.34 m step, 0.14 m crack), lies outside the nine tiles (i 59-61). Part B never closes it | Add 62_61 to 62_63 to the station plan, or choose an inner edge with blind ground: 59_63/60_63 has 79.75 m blind and 38.25 m over 0.3 m |
| N2 | Step 2 (d) measures walls with `ruler.py`, which reads the same LiDAR, at the same bar, as the new rule. ev-faces says it shows consistency, "not the truth". It can hardly fail | Keep it as a bug check. Let the photo mesh decide, with its number written down first; today none is given |
| N3 | Step 2 (d) goes at AF's 668 m missed and stops at "worse than G" (890 m). Between them nothing is said | Say that between the two one retune is allowed, then a decision |
| N4 | Rule 4 calls any 0.7 m difference across up to 12 m a wall. AF also asked for over 0.6 m a metre (`EVEN`), and the draft drops this silently. Measured on strips 3 to 12 m wide at the three pairs: 117 of 1,294 m over 0.7 m (9 %) are gentler than that | Keep the steepness condition |
| N5 | "More than about 20 names" as a stop has no basis. AF had 27, 10 of them cracks; moving only the lattice gave 3 to 10 new street clusters on 96 tiles | Set it from the B11 noise run, before N is judged |
| N6 | Judging only step to step lets a fault grow 0.04 m each time, listed and never failed | Also judge G to N and G to B once |
| N7 | 6c fails covered footpaths "as a street or track fault". The owner put footpaths in the weighed part. Stricter is allowed, but it can trigger the stop rule | Tell the owner; count these names apart from the 20 |
| N8 | Fact 6 leaves out fx-check's caution: "10 to 0" counts only the fault points; around one of them AF is nearer on 60 m2 against 27 | Quote it with the caution |
| N9 | D4 cites fx-check as support but not that its photo result "does not carry over" to a lattice-free design | Add it to the owner's text |
| N10 | The open point about whole pieces can be closed: `records.read_box` picks features that touch the box and keeps their full geometry, so vertices do not move with the box | State it as read in code; keep one test |

## Owner questions

- **Really his:** the route (D4), which PLAN section 13 leaves open; the 4 m2 floor, the only relaxation in D2; and "within 5 m is the same fault", which asks for less than his words.
- **Ours to settle and tell him:** counting "further" where both floors are off, leaving thin evidence open, failing until named, judging sets and classes apart. All are stricter than or equal to his decision.
- D2 puts a relaxation inside a bundle with "Yes to all three". Ask it alone.
- **Missing:** what he wants when the weighed part stays open for lack of evidence (B5). This is the question most likely to stop the round.

## What could be dropped

- The bounded evidence-free job, if B4's census confirms the sizes.
- The 240 m record read in step 2: 90 against 140 m answers the same question.
- The second wall witness (top and foot lines) in the first pass. Add it only if step 2 shows missed walls it would catch.

## Repeats of what already failed

None of the main steps repeats a failed approach. Two come close: per-tile decisions with fixed values (left 225 m open), if step 9 starts before B2 is met; and a fixed halo for blind ground (failed at 20 and 50 m), if the bounded job is kept at 60 m.

## Order I propose

(0 is done;) 1 parity tool, area census, fault ledger; 2 walls with the station-shift test; 3 slivers; 3b tile metres with its noise pair; 4 land; 5 blind job rehearsed; 6 N on tuning tiles, with 6c and all repairs; 7 full gate; 8 full decision record; 9 owned values, final blind jobs and edges; 9b rails, steps and shading; 10 station map, gate and ledger.

## Limits of this critique

- The area census covers three tile pairs near the station, not the city. It leaves out the solver's own transport edges and pins, which would make some areas smaller.
- The strip count uses the first readable cell on each side, not the draft's `plane` fit.
- The draws in B7 use AF's figures; N's will differ.
- Two single-process scripts ran one after the other; nothing is left running. The worktree was only read.
