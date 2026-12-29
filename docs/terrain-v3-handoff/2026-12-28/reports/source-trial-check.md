ADVERSARIAL CHECK OF THE SOURCE TRIAL

**Verdict: the recommendation stands. Do not take (a), (b) or (c).** The trial's numbers reproduce. Three things in the report are incomplete or need correcting:
- The first form of (a), the one it prefers, has a second real step defect that the report does not describe.
- Bridges and covered streets do move, by up to 0.26 m. The report only speaks of Jiráskův most.
- In 10 of the 58 clusters there is a partner edge across the street. The checker drops it because of its own 10 m rule.

Every place is unverified: I opened no Google Maps, Street View or 3D view.

## What I confirmed

- **Code.** I exported a43d0caa2 afresh and applied the patch. The result equals the trial's code except for line endings. I rebuilt form 1 from `yields-first.py`, and it gives the trial's exact meshes on 3 tiles.
- **Switch off equals H**, same mesh digest: 58_60, 57_55, 62_59, 55_78, 54_59 and 39_70 with the final code, and 58_60 and 57_55 with form 1.
- **Changed tiles solved again**, all equal to the trial's digests. That is 8 solves over 6 different tiles:
  - (a) form 2: 58_60, 55_78, 57_55
  - (a) form 1: 58_60, 39_70, 62_59
  - (c) form 2: 62_59
  - (b) form 2: 60_63
- **Cluster totals** recounted from the reports are exactly the report's, for H and all six runs. My own matching of cured and made clusters differs by at most one. The figure "41 of 43 are 0.40 m or less off" is right.
- **Jiráskův most does not move.** In 54_59 only Náplavní (up to 0.26 m), Dittrichova (up to 0.19 m) and footways move.
- **Tracks.** No rail profile moves by more than 0.05 m. Tram profiles move by at most 0.1 m, over 11 m.
- **No rule is tuned to a place.** The trial code has no coordinates, tile names or way names. Form 2 was, as the report says, designed after seeing form 1's results on the same tiles.
- **Spots 5, 6 and 9 stay for good reasons.** At 5 and 6 LiDAR is not steady (spread 2.8 m and 1.5 m). At 9 no edge gives way, and the photo mesh (191.26) is near the survey (191.43), not LiDAR (190.45).

## 30 moved stretches, judged blind

I drew five per run with my own seed, four in the regions and one outside, with the floors labelled A and B by lot. I decided "nearer" by measured medians with a 0.05 m margin. I also looked at the cross-sections before opening the key.

| Judge | New floor nearer | H nearer | Same | Silent |
|---|---|---|---|---|
| Survey | 1 | 22 | 1 | 6 |
| Open LiDAR | 26 | 3 | 1 | 0 |
| Photo mesh | 22 | 1 | 1 | 6 |

- The new floors do match the 2023 surface better. The mesh and LiDAR are both from 2023, so they are not two independent witnesses.
- The one stretch the mesh gives to H is Smíchovská náplavka in 53_56, (b) form 1.
- The claim that the mesh never sides with the survey holds. Of 1,710 edge points that gave way in the regions, 12 came out nearer the survey. Those I listed have the mesh from 0.4 to 11 m above both heights, so it is probably seeing something overhead.

**A fact the owner should have.** Of the 719 edges that give way in (a) form 2, 602 (84 %) were last changed in the survey's records before 2023, so before the LiDAR. 467 of them date from 2013 or earlier, and 90 (13 %) from 2024 or later. The 22 December decision describes the survey as November 2026 against LiDAR of 2023. For most of these lines the record itself is older. An old date does not prove that a line is wrong.

## What the report missed or got wrong

**1. A second real step, in (a) form 1.** At 64_63 (-1145, 2853), in the mouth of a side street, the floor drops from 226.50 to 225.74 m within about 0.6 m. In H, LiDAR and the photo mesh the ground slopes smoothly there. The gate lists it only as a new footpath fault (w1523974817). It is absent in (a) form 2 and in (c) form 1, and my search found no such step in (b).
- The defect at 58_60 is confirmed, in (a) and (c), both forms.
- A new corner patch at 63_63 (-1356, 2891), with steps of about 0.55 m, is in (a) and (c), both forms.
- My 0.5 m grid also flags spots in 60_62, 60_63, 61_64, 73_58 and 39_70. In the pictures most of these look like existing jagged edges that shifted. I did not settle each one.
- To be fair, more step cells go than come in every run. In (a) form 1, 375 come and 560 go.

**2. Bridges and covered streets move by knock-on.** No edge gives way on a bridge way or in a building. LiDAR is not read there, but the fit carries the change along the street.

| Where | Largest move | Runs |
|---|---|---|
| Bridge w27124955/w27124956, 60_62 | 0.26 m | form 1 of all three |
| Bridge w27124962, 60_63 | 0.23 to 0.26 m | (a), both forms |
| Covered street w1286070461, 64_63 | 0.23 to 0.24 m | (a), both forms |
| Covered street w25842887, 61_64 | 0.17 to 0.21 m | all six |

In (a) form 1, 34 m of bridge street and 39 m of covered street move by more than 0.1 m, and none by more than 0.35 m. In (b) and (c) form 2 no bridge moves. The owner's rule on reading LiDAR is kept, but "never on bridges" is not true of the result.

**3. Part 1, rechecked in detail on 12 clusters and by rule on all 58.** The main finding holds: at the worst point 50 of the 58 are judged by LiDAR alone, against the report's 49. The reasons need correcting:

| Why no edge is tied at the worst point (my test) | Clusters |
|---|---|
| Edge on one side only and over 2 m off, or the two over 12 m apart | 24 |
| Point in no surveyed road area | 18 |
| Both edges are there, but one is over 10 m from its line's own vertices | 10 |
| No in-scope edge at the cross-section | 3 |
| Tied, or the two edges disagree | 3 |

- The report files several of the 10 under "no partner across the street". A partner exists, for example Trojská in 55_78, where both edges are at 191.03 m.
- With that 10 m limit raised to 30 m, 12 of the 58 are tied and 11 of those are within 0.35 m of the survey. I tested this at the 58 points only, not on the whole set. The limit exists because a long line's height between vertices is a guess, so raising it is a decision and not a free fix.

**4. The report's suggestion is risky as worded.** It would call a street disputed wherever an edge "the solver reads" is present. The checker deliberately takes nothing from the solver. If it did, it would excuse the solver's own choices. Any such rule must come from the survey records alone. It would also hide real differences: at the region clusters of this kind the earlier baseline check found the mesh nearer the checker in 29 of 31.

## What the owner gains and loses

| Variant | Gain | Loss |
|---|---|---|
| **(a) LiDAR wins wherever it is steady** | Form 1: 13 fewer street clusters (269 to 256). Most moved streets sit closer to the 2023 surface. | 17 more footpath clusters, 20 clusters to settle by name, and about 770 m of street moved over 0.35 m. Real steps at 58_60 and 64_63, two bridges moved by up to 0.26 m, and the 22 December decision reversed. Form 2 is worse on count (275). |
| **(b) only where other survey records agree with LiDAR** | The most cautious one, and it keeps most survey heights. I found no clear new step in form 2. | Almost nothing is gained: 267 street clusters in form 1, 276 in form 2. 7 more footpath clusters. One bridge still moves in form 1. |
| **(c) as (b), or a lone record** | Form 1: 10 fewer street clusters (259). | 7 more footpath clusters, 17 clusters to settle by name, and the 58_60 defect. The rule is also harder to explain. |

## My recommendation

1. **Keep H and the 22 December decision for now.** None of the variants is ready, and none passes the gate.
2. **Look at the checker first**, using the survey records only. Start with the 10 clusters where a pair of edges exists, and test any change on all 161 tiles with planted faults.
3. **Ask the owner one question before any new solver trial:** should a survey line last changed before 2023 still beat the 2023 LiDAR on open, steady ground? The trial never tested a rule based on the record's own date. That may be a fairer rule than any of the three.
4. **If (a) is ever taken up again**, it must first fix 58_60, 64_63 and 63_63, and hold bridges and covered streets still.

## Not done

- I did not run the gate, the full judging or the test suite again. I read the trial's kept reports and gate files.
- I did not re-solve all 163 units, and I did not touch the fresh draw.
- Six of the 30 blind stretches have no photo mesh.
- I did not recheck the table's photo-mesh areas (m2).

Nothing in the worktree was changed by me. My junctions are unlinked and none of my processes is running.

## Files

- $S/seams/next/source-trial-check/tools (my code)
- $S/seams/next/source-trial-check/out/onstruct.txt (movement on bridges and under cover, and the step groups)
- $S/seams/next/source-trial-check/out/blind.json and $S/seams/next/source-trial-check/out/blind-key.json
- $S/seams/next/source-trial-check/pics/steps-1.png (64_63 is the second row)
- $S/seams/next/source-trial-check/pics/steps-2.png (63_63 is the second row, 58_60 the last)
- $S/seams/next/source-trial-check/pics/blind-0.png, and blind-1.png and blind-2.png in the same folder
- $BIG/source-trial-check (code copies and my solves)
