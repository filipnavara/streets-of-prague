# Round 9: 29 December 2026

What was tried on the faults left in the baseline, and where it stopped. **Nothing of it is on the branch.** The
patches are in `patches/`, the lanes' reports and their checks in `reports/`. Where a check disagrees with
the report it checks, the check holds.

Counts are fault clusters on the 161 tuning tiles. All runs were judged by the baseline's checker.

| | Track | Streets | Footpaths | On mapped steps | Gate | State |
|---|---|---|---|---|---|---|
| Baseline N | 93 | 246 | 855 | 206 | | on the branch |
| Smaller set (`set-1` to `set-8`) | 72, or 64 with new labels | 236 | 854 | | 37 pass, 1 fail, 2 open | without `set-5` it is the one to finish first |
| Staircases (`stairs`) | 93 | 245 | 729 | 139 | 32 pass, 4 fail, 4 open | works; its named faults wait for the owner |
| Survey at half weight | 93 | 218 to 226 | 851 with all lines | | fail | **dropped by the owner** |

The two sets were never solved together. The bar is still far off: 0 on tracks and streets, 1 footpath cluster per km (now 3.43).

## The smaller set

Rims of decks at the window's edge, tracks as wide as their vehicles, level crossings, one floor into a tunnel, ways not
built yet, a siding under a viaduct, two tests, and labels that say where a height is missing (these move no height).
Fallback goes from 922.5 to 568.3 m with the labels. The check solved all 163 units again and got the same.

**Leave `set-5-ways-not-there` out.** It lets a planned way no longer open the space under a deck. The owner decided that rule E1
isn't narrowed, and it fills three rooms:

| Place | Fill | What is there |
|---|---|---|
| 62_64 (50.087941, 14.442628) | 86 m² | Street View: open ground under a tall viaduct. Wrong |
| 62_66 (50.090937, 14.442333) | 52 m² | Open arches with parking, says the owner. Wrong |
| 61_63 (50.085829, 14.438759) | 29 m² | Street View: a tiled wall. Probably right |

Without it: two more track clusters and two more street clusters, by 53 tiles only. **That set still needs a full solve, the gate
and a check.** `set-6` and `set-8` were made on top of `set-5` and don't apply without it: take 5 back after applying
all, or merge by hand.

Named faults to accept or fix, the full lists being in `reports/small-set-check.md`:

- 60_61 street w159313982 (50.081178, 14.435425), new, 0.28 m. The gate's one failure; the floor moved by 1 cm.
- 83_63 street w375720064 (50.084736, 14.516963), 7.06 to 7.11 m.
- 60_62 steps w52722884 (50.081681, 14.434160), a step of 0.45 m, and the tunnel mouth (50.082079, 14.434353), 1.9 m² of upper floor gone. Both `set-4`.
- 43_68 path w44807910 (50.096942, 14.376219), a hole 0.4 m deep. `set-3`.
- 60_61 platform (50.081317, 14.435208), a notch of 0.56 m; 53_55 (50.066371, 14.409736), 1.1 m² of fill.

For the owner: `set-6` reads LiDAR as near as 1.65 m beside a deck, for the siding's own height.

## Staircases

A flight beside a wall is narrower than the land can tell, so it was laid on the ground above or below. The patch gives
the open flights of a tile and the paths at their ends one net of heights. A first version broke paths that
join stairs (`reports/stairs-check.md`). In the repaired one a path stays where LiDAR or the survey bears the land out, and
the flight meets it. The check solved all 163 units again: identical.

- Against the photo mesh, flights: median error 0.77 to 0.42 m, 3,057 samples nearer and 1,182 further. Joined paths: 672 nearer, 300 further.
- Over 1 m off on mapped steps: 106 to 74.
- The staircase at the quay w270463981 (50.068964, 14.411345) is drawn from 188.6 to 192.2 m.

**Not ready as it is:**

- The gate names 28 faults, and the check adds more harm it doesn't ask for: 44 new holes in the floor (11.6 m²; 51 old ones, 29.7 m², closed) and
  22 grown or new footpath faults. Lists with coordinates: `reports/stairs2.md` and `reports/stairs2-check.md`.
- **LiDAR under decks still reaches some stairs and paths through the land they lie on**, up to 0.91 m on a path (57_55,
  50.067407, 14.425814) and 0.22 m on a drawn flight. The leak is in the land's own code, on the branch too. It breaks the owner's rule and comes first.
- On paths LiDAR in effect beats the survey in places, as on the branch. So the last sentence of `stairs.commit.txt` on survey
  lines says too much: change it before a commit.
- Flights that turn back 2.4 to 2.6 m apart leave holes (made-up cases).
- 47 faults on subway stairs, escalators and passages through buildings were not touched.

The patch applies to dbe93c04a, alone or on top of the whole smaller set.

## Survey at half weight

LiDAR of 2023 against survey lines of before 2023, or against all lines, at half weight. Streets fell to 226 and 218, but by the survey alone they
rise from 319 to 329 and 324, and the photo mesh, of 2023 too, is no independent witness. **The owner keeps the survey first.** Don't propose
it again without new evidence. These stay as known street faults: Krásova in 63_63, Řehořova in 62_64, and a service road in 58_60.

## Seen in Street View

Dates matter, and some pictures are old. What isn't listed is unverified.

| Place | Seen | So |
|---|---|---|
| 63_63, 62_64 and 58_60, the streets above | The street is where LiDAR has it | known faults |
| 59_60, a lower footway | A ramp down into an underpass; the photo mesh sees its cover | lower is better |
| 65_64 w919143234 (50.087839, 14.453094) | October 2009: a path going down into an underpass beside a higher one | lower than the mesh is plausible; the depth isn't settled |
| 55_58 w1428765654 (50.073290, 14.417245) | April 2014: a wall with an arched door at street level, near the spot | a stairwell behind it is possible, not shown |
| 59_60 w1350786540 (50.078748, 14.432557) | October 2021: only a lobby near by, with a longer indoor staircase | not settled |
| 53_61 w250682926 (50.081239, 14.410039) | A broad stone flight | the checker's 6.6 to 7.2 m isn't real: it takes the ground below |
| 62_66 viaduct (50.090937, 14.442333) | September 2025: open arches; one about 17 m south is walled up, substation TS2857 | see below |

**Negrelli viaduct** (owner): largely rebuilt from 2017 to 2020, with arches taken down and temporary structures in place. Nothing from before
2020 counts there, survey lines included; their dates were not looked up. Some arches became shops later. OpenStreetMap
tags it `bridge:structure=arch`: an idea for a rule that arches are open below unless something says they are closed. Not tried.

## Next, once the owner says so

1. The smaller set without `set-5`: full solve, gate, check, then its named faults to the owner.
2. The LiDAR leak through the land beside decks.
3. Staircases: the new holes, flights turning back, then the names. Solve them together with the smaller set.
4. Stairs below ground (47 faults), and the general cause of misleading survey lines.
