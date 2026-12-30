# Check of lane "leak"

Own clone of dbe93c04a, both patches applied cleanly; the code is the lane's, byte for byte. No place was looked at in imagery: every place is **unverified**. Known limits of this check are at the end.

## Verdict
- **Patch 1: ready if its named faults are accepted.** They are three, not two. Its claim must say that the first pass still reads LiDAR under plan-made decks.
- **Patches 1+2: not ready.** The gate fails on two small items, the lists of harm are incomplete, and the claim "one place moves" is wrong.

## What holds
- All 163 units solved again with each patch: triangles and owners identical to the lane's. 10 tiles differ from N with patch 1, 63 with both.
- Gate outputs identical: patch 1 OPEN (32 pass, 0 fail, 3 open), both FAIL (35, 2, 3).
- Counts by my recount script (adapted from the lane's): N 93/246/855/6, patch 1 the same, both 93/246/854/6; on steps 206, over 1 m 106 in all. Fallback 922.5 m by the gate.
- All 29 terrain3 test modules pass with patch 1 alone (the lane ran 16) and with both.
- Kept places: 74_71 moves by at most 2.3 cm within 20 m, 53_56 not at all, 62_66 0.4 cm. No tile of them has 10 cm anywhere.
- Edges between neighbouring tiles: nowhere over 10 cm worse (120 pairs).
- No ids or coordinates, V2 heights or photo mesh in the solver; the checker is untouched; E1 is not narrowed as a rule, but see 60_61.

## Refuted
1. **"White noise moves one place, 10.5 m2 in 61_64."** My zone was made from the records and the drawn decks; only squares the solver itself hides or draws a deck over are counted here. With other noise three tiles move, all because the first pass decides from that LiDAR whether a deck is drawn:

| Tile | Moves over 10 cm | Noise |
|---|---|---|
| 50_36 (50.023333, 14.401805) | up to 79 m2, up to 5.13 m: the whole 27 m2 street deck over the track goes, and the track moves 8 cm, the street 16 cm | LiDAR 6 m up (as if it had kept the deck), and 1 of 5 block seeds |
| 61_64 (50.086010, 14.438065) | 10 to 54 m2, 5.5 to 7.6 m, a rail deck of 130 m2 not drawn | 6 of 10 variants |
| 62_65 (50.089495, 14.443464) | 2.5 m2, 6.45 m | 3 of 3 with each square 150 to 420 m |

   Both patches leave all three; patch 1 alone too. The other 158 tiles did not move (2 variants each, 8 in the 12 tiles with a plan-made deck). In 80 made-up towns 26 leak on the baseline and **11 still leak with both patches**, all a track over a trench on a bridge the survey lacks; up to 1,214 m2.
2. **"Nothing is read under a mapped deck."** A disused or abandoned railway bridge counts as a footpath's deck, 3 m wide. LiDAR under the edges of the real deck is read. On the Negrelli viaduct in 62_65 (50.089953, 14.442067) it moves 80 m2 of land, median 0.5 m, with a floor lost; 62_66 (50.090646, 14.442374) 2 m2 by 0.2 m. On the baseline as well; the lane missed it.
3. **Slots between decks:** the lane had 341 m2 of land with smooth noise and did not run white. White gives 882 and 708 m2 of land over 10 cm, 36 and 33 m2 of street (16 tiles at most): 60_63 (50.084221, 14.435287) 236 m2, 61_63 (50.085898, 14.437494) 166 m2, 74_71 (50.102465, 14.484784) 151 m2, 52_54 (50.065412, 14.408371) 125 m2, 57_55 (50.067798, 14.426202) 44 m2.
4. **61_63 is patch 1's, not patch 2's.** With patch 1 alone footway w1228821295 loses its lower level for half a metre.
5. **51_17 "as far from LiDAR as before"** is true only of the average, smears included. On the 11 m2 of open ground with clean LiDAR it goes from 0.04 to 0.84 m off: ground that was right is now too low.
6. The new test does not hold the rules: 7 of 14 mutants survive it (no rerun after the plan, no rerun after the surfaces, `lows` reading the strip, strip 1.0 m, `drawn` replaced, no steepness asked of an unseen wall, any short piece of wall). The first two back each other up, so either alone may be harmless. I ran the mutants against that module only.

## Open ground against the photo mesh (both patches, moves over 5 cm)
Land: 395 m2 nearer, 205 m2 further. Streets and paths: 7 nearer, 6 further. So not worse as a whole. Worse in places: 63_65, 62_65, 60_63 below.

## To accept
"Seen" is what the numbers imply, not what a picture showed.

Patch 1
- 60_61 (50.081412, 14.433648 and 50.081434, 14.433613): 3.8 m2 beside the bridge filled from 205.9 to 209.8 m, over underpass w1246114630. Seen: part of the open well is paved over; worst fault of that way 0.59 -> 2.12 m, now one of headroom. The photo mesh has 209.9 m there, LiDAR 205.9.
- 61_63 (50.085871, 14.437247): w1228821295, 3 m2 of ground 0.3 to 0.4 m higher, 0.4 m2 without 2 m of headroom, way broken for 0.5 m. **Not named by the lane for this patch.**
- 50_36 (50.023335, 14.401808): street w766560340, one point 0.53 m low, grown by under 0.05 m.

Patch 2, named by the lane and confirmed
- 59_61 (50.081045, 14.432705): hole of 1.1 m2, 3.5 m deep, in link road w27375394 over the underpass. It comes from hiding the strip, not from the smear or wall rule. The worst single harm.
- 61_64 (50.086900, 14.440019): 305 m2 0.25 to 1.22 m higher under and between railway bridges; 18 m2 lose 2 m of headroom or move over 1 m.
- 51_17 (49.981854, 14.404351): 61 m2 0.3 to 1.4 m lower, a step of 0.9 m that also cuts two planned ways (49.981851, 14.404421; 49.981842, 14.404280).
- 62_65 (50.089010, 14.440535): 42 m2 by covered footway w905100049, down to 1.8 m lower, a step of 1 m for 1.75 m. Nearer LiDAR, further from the photo mesh (2.2 -> 2.9 m). From the half-smear rule alone, whose limit was tuned.
- 63_65 (50.088348, 14.445933): 24 m2 0.25 to 1.5 m lower.
- 65_65 (50.089129, 14.453747): 12 m2 up to 1.0 m higher by cycleway w27437426; the gate's failure.
- Short breaks: 57_55 steps w159135179 (50.067336, 14.425819), 65_65 w151553300 (50.089071, 14.453215), 60_63 (50.085355, 14.436378), 85_54 (50.065583, 14.521534); 60_73 hole of 0.25 to 0.4 m2 (50.107945, 14.435860).

Patch 2, **not named by the lane**
- 60_63 (50.085323, 14.436593 and 50.085325, 14.436552): 4.5 m2 of street w349580754 0.2 to 0.9 m lower, further from the photo mesh (1.8 -> 2.2 and 1.1 -> 1.6 m). From the half-smear rule alone. Seen: a dip in the lower street.
- 61_63 (50.085759, 14.437117): 1.4 m2 of street w128346359 up to 0.66 m lower.
- 63_65 (50.088308, 14.445196): 12 m2 of land 0.3 m lower within 57 m2 by 0.17 m; photo mesh 0.7 -> 1.0 m off.
- 65_65 (50.089165, 14.453691): 2.9 m2 of street w4882905 0.15 to 0.3 m higher; nearer the photo mesh.
- 75_45 (50.045520, 14.486908): 15 m2 0.25 to 0.84 m lower; nearer LiDAR, so probably better.

Most worth looking at: 59_61, 60_61, 51_17, 60_63, 61_64, and for the leak 50_36.

## A street's own roof
Both patches: 5,510 squares; 4,253 m2 of street (allowed) and 807 m2 of land over 10 cm. The lane had 890 m2 of land on the baseline. Not changed by the patches.

## Limits of this check
- The scan, harm, follow, fill and recount tools are partly copies of the lane's; the noise test, the movement scan, the towns, the mutants and the edge test are mine.
- My first zone also had squares that are open ground (beside roofs of buildings, beside planned railways); what moved there is not counted as a leak.
- The noise test was not run on the baseline's real tiles, only on its towns.
- Speed was not measured. In 12 tiles the stages run more than once.

Files: `out/gate-p1.txt`, `out/gate-both.txt`, `out/myscan-*.txt`, `out/harm-*.txt`, `out/follow-both.txt`, `out/z0*`, `out/zd`, `out/leakC`; runs `runs/p1`, `runs/both`.
