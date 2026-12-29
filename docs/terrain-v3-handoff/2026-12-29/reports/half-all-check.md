# Check of the trial "half, all lines"

29 December 2026, own clone of dbe93c04a with the lane's patch. I opened no imagery: **every place is unverified by me**. Nothing was repaired. LiDAR and photo mesh are both of 2023, so their agreement is not independent proof.

(This file was meant for `r9/half-all-check/report.md` on B:. A session guard refused it there. All other files are in that folder.)

## Result

**The owner should not turn it on as it is.** The lane's numbers hold and I found no breach of the rules. Its main argument against, the ledges, is told one-sidedly: about as many ledges go as come. What decides it for me is that the gain rests on LiDAR being taken as right, by the survey alone it gets slightly worse, and a few streets change by 0.5 to 1 m with visible steps.

## Confirmed

| Claim | What I found |
|---|---|
| Patch | Applies to a clean dbe93c04a |
| Same as the lane and as PALL | All 163 units solved again: same triangles, faults and disputed metres as both |
| Off = baseline N | 8 of 8, other tiles than the lane's: 51_17, 56_46, 68_76, 52_55, 60_61, 61_64, 64_65, 65_62 |
| Clusters | Street 246 -> 218, track 93, footpath 855 -> 851, platform edge 6. My own count leaves out labels without points: street 231 -> 203, also 28 fewer; 41 gone (18 of 1 to 3 points), 12 new |
| Survey alone | 319 -> 324 (319 is the earlier checker's run) |
| Photo mesh decides disputes | 303 (N's 316 not repeated) |
| Gate | FAIL, 31 pass, 3 fail, 6 open, 24 told; the failing names are the lane's |
| Tests | 1,049 terrain3 tests pass, 2 expected failures. The rest of the pipeline's tests were not run |
| Jiraskuv most | Deck surface moves at most 0.002 m |

**The survey's own word, my way** (at each halved line's own place, 300,444 readings, overlaps between tiles included): 4,070 readings see the street move by over 0.1 m; 709 of them come nearer the line, 3,289 go further. Readings over 0.35 m off: 2,736 -> 3,277.

## No LiDAR leak found

- I replaced all LiDAR in the solver's no-LiDAR zone (buildings, decks, covers) by noise of -8 to +12 m, in all 161 tiles, and compared what every corridor has to go on. **The switch makes nothing new depend on it.** 25 corridors react with and without the switch: I take these to be streets on roofs, which may read their own.
- With a wider zone of my own (2 m around every mapped bridge) 25 more react. The spots I looked at lie beside footbridges, by a proposed railway or over an underpass, outside the solver's zone. I don't count that as a breach.
- The switch changes only one thing in the evidence: the uncertainty of level-0 lines on streets, 0.05 -> 0.10 m, at 302,261 readings.

## Refuted, or told one-sidedly

1. **"The real harm is ledges" leaves out half.** I measured on the floor grid instead of along outlines, and scaled the lengths to the lane's (divided by 3.7).

   | Street edge, step of 0.3 m or more, changed by 0.2 m | New | Gone |
   |---|---|---|
   | Street stands over its side | 116 m, 21 places | 110 m, 21 |
   | Street lies **under** its side | 120 m, 29 places | 132 m, 39 |

   - The lane counted new ledges of the first kind only (106.5 m). That 118.5 m go is in its report but not in its summary. **On balance ledges don't grow.**
   - It missed the sunk edges. Largest: 58_60 (50.078118, 14.429375), about 25 m, 0.43 -> 1.23 m; 55_58 (50.072883, 14.419076), about 18 m, 0.15 -> 1.23 m. The mesh has 0.12 and 0.14 m there.
   - Ledges that go: 62_64 (50.086167, 14.442021) 28 m, 0.60 -> 0; 62_59 (50.076728, 14.442710) 28 m, 1.03 -> 0.21; 58_60 (50.078155, 14.429330) 31 m, 0.91 -> 0.06.
2. **"The photo mesh has none of these steps" says too much.** It can judge only 29 m of my 236 m of new ledges: 27 m are nearer the old step, 2 m the new. Of the ledges that go it can judge 69 m, and is nearer the new step on 66 m.
3. **"Other guards cover" for the six mutants is wrong for two.** On the real tiles, taking out one guard at a time would halve more readings: decks 307 (34 tiles), covers 30 (8 tiles). For support and own roof it is 0. The code is right today, but its tests would not notice if the deck or cover guard were lost.
4. **55_58 w1530757206 is told one-sidedly.** True: at its upper end the street was within 0.08 m of three survey lines, two of August 2023, and is now 0.34 to 0.72 m under them. Left out: over the next 20 m or so there is no survey line, and there the old street hung 0.7 to 1.2 m over LiDAR; now it is about 0.1 to 0.4 m over.
5. **"No deck moves by more than 0.047 m" holds** (of the deck surfaces, 0.3 m2 move by over 0.05 m), **but floors beside bridges move far more.** 12 m2 of floor within 3 m of a mapped road bridge move by over 0.2 m. 60_63 w133626208 (50.084346, 14.434442): about 8 m2 rise by up to 1.2 m beside bridge w348878558; the report does not name it. 83_63 w149864336 (50.084716, 14.516812): about 6 m2 rise by up to 0.48 m at Niederleho most.

## Parked cars, my own way: no harm

I did not use parking tags. On 12,087 blocks of 10 m along street edges in the region tiles I took the share of cells where the photo mesh is 0.8 to 2.6 m over LiDAR (something car high; hedges count too).

| Car-high share | Blocks | LiDAR less survey edge, median | Mean shift | Blocks with the floor over 0.1 m above the mesh |
|---|---|---|---|---|
| under 2 % | 6,635 | -0.005 m | -0.5 mm | 6.7 -> 5.0 % |
| 35 to 60 % | 1,112 | +0.003 m | -0.6 mm | 9.1 -> 6.3 % |
| over 60 % | 251 | +0.004 m | -1.7 mm | 8.0 -> 6.0 % |

- LiDAR under such cells is 1 to 2 cm higher than on clear cells of the same block. This helps with the lane's gap that only 23 of 171 km carry a tag, for the region tiles.
- Roadworks, and streets rebuilt since 2023, still can't be seen with these sources.

## Made-up cases

- **Parked cars** that lift LiDAR 0.03 to 0.35 m between two good edges: the street rises 1 to 4 cm (0 to 1 before). At 1.2 m the survey is thrown out with and without the switch.
- **Retaining wall** of 3 m up or down at one edge, the line at the wall 0.3 m wrong: axis 0.14 -> 0.12 m, wrong edge 0.25 in both. The lane's side effect (the wrong edge gets stronger) does not show here; that does not disprove it for the real places.
- **Rebuilt street**, both edges surveyed anew 0.15 to 0.6 m over the old LiDAR: the street keeps to the survey within 1 to 4 cm. With one new and one old edge 0.38 m apart: 0.18 -> 0.15 m.
- **Deck** between open streets: does not move.
- So where lines agree the rule hardly acts. The large moves most likely come where a fit was already balanced between two heights and tips. That is hard to predict.

## My mutants

10 of 21 caught. Two of the 11 that pass change nothing in practice. Among the others: heights nudged by 1 cm, the steadiness limit at 0.4 or 1.6 m, the line's place 1 m off, and the rule on deck, traced or blank stretches.

## Was the draw of places blind?

**Drawn fairly, but not blind for whoever looks.**

- The draw repeats exactly: ranks 15, 16, 18, 25, 26 and 34 of a pool of 36. The lane's own log shows one draw and no other seed.
- The lane had printed the ranked list before it set the seed and the cut, and says so.
- The pool is taken from the 40 places that move most, of 110. In 16 of the 36 the mesh is nearer the new street, in none the old; 20 are silent or even. It can show whether big moves are right, not whether the rule is right on average.
- Each question gives the heights before and after, the mesh and the survey. For a blind look, give only the place and the two candidate heights, unlabelled.
- b1 to b6 are picked by hand, as told.

## What the owner would accept if he took it

The 29 names in the gate, and above all:

- 58_60 (50.078247, 14.429402): street edge up to 0.8 m proud, and close by (50.078118, 14.429375) up to 1.2 m sunk.
- 55_58 (50.072741, 14.419063): street 0.4 to 0.8 m lower, 1.2 m under its side for about 18 m.
- 60_62 (50.082099, 14.434245): a lump of 2.3 m on 3.4 m2.
- 60_63 (50.084346, 14.434442): a rise of up to 1.2 m on about 8 m2.
- 62_91 (50.148624, 14.441543): a ledge at a wall, 0.38 -> 0.84 m, 21 m long.

## Not done

- No place compared with Google Maps or Street View. No held-back tile solved or looked at.
- The lump in 60_62 and the rise in 60_63 were not traced to a cause.
- The lane's scans for pits and hollows, its gradient figures and its causes for each gate name were not repeated.
- For short spells one or two small jobs ran beside 9 workers, so slightly over the limit of 10.

## Files

In `$BIG/r9/half-all-check`: `runs/` (ALL, OFF, survey-ALL, photo-ALL), `out/` (gate, leak, leak2, guards, edge, cars, deck, lines, same), `tools/ck_*.py` (my own scripts), `tests/made_up.py`, `logs/`. I wrote the scripts there from the shell, before I met the guard. The tree is unlinked.
