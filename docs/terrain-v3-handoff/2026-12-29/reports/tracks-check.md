# Check of lane "tracks" (patches 1 to 4 on dbe93c04a)

**Verdict: ready if the points below are accepted.** The lane's numbers hold. Patches 1 to 3 can go in
(1 and 2 together). Patch 4 waits for an owner decision, and has a small defect to repair.
All places are unverified: no web imagery was available.

## Confirmed

- The four patches apply in order on a clean dbe93c04a, and give the lane's files byte for byte.
  expect.py and oracle.py are unchanged. I found no ids or coordinates in the solver.
- 20 tiles solved again: all 20 mesh digests and all 20 reports equal the lane's.
- Totals in the reports, 161 tiles: track 93 to 79, street 246 to 244, footpath 855 to 854. My own grouping
  of the listed points (which has no labels) gives 4 track clusters gone with a measured fault, and none new.
- 29 test modules, 1052 tests, all pass.
- No floor was lost and I found no new pit. Changes of gradient over 0.04 on streets: 139 to 141 m. Trams and rail: no change.
- Fault places over the gate's limits: none.

## Wrong or not said

1. **"0 m2 further from the photo mesh" holds only at the gate's threshold.** Counting every move over 5 cm,
   about 130 m2 in 54_59 (median 0.03 to 0.10 m off) and 91 m2 in 62_59 (0.07 to 0.13 m) move away from it.
   Small, but these are most of what moved in those two tiles.
2. **"None grew" is not exact.** Three grew by one point and at most 0.02 m: 54_55 DI/1000429512550,
   58_65 DI/1000428538948, 61_63 w1500866889. All are under the gate's limits.
3. **Patch 4 takes away more tram heights than it adds.** Inside the tiles, each height once: 299 set aside, 177 of
   which N used as readings; F3 uses 25 that N did not. The survey gains only because LiDAR is shifted to the heights that stand.
4. **"LiDAR has no say" is not true of the result.** Where two tracks contradict each other, both are set aside and the floor
   follows LiDAR. In the tiles it ends on one of the two surveyed heights nearly every time (once outside both), so
   LiDAR picks the winner. In a made-up case, two tracks 0.31 m apart with LiDAR 0.5 m under the lower one: all 22 heights
   are set aside and both tracks go to LiDAR, below both surveys. At 0.29 m apart both stay at their survey.
5. **The footpath cluster not traced (61_63 w30761383) is patch 1's.** So is the land that moved in 60_63 (about 21 m2, 0.4 m or more down)
   and 61_63 (about 12 m2, up). It comes with patch 1 alone; the planned railway tunnels w1370356196 and w1370356197 run in those tiles.
   The photo mesh is 7 m below the floor in 60_63, so it cannot judge there.
6. In 87_73 a street gets 3 m more that is steeper than 9 % (6 to 9 m), beside a tram raised by 0.25 m.

## Defects and weak points

- **Patch 4, defect:** a yard track that is cut into pieces is compared with its own uncut parent, which always bears it out.
  Made-up case: a height 2 m wrong is set aside on running track, but kept on the same track tagged as a yard.
  A cut track can also vote twice against its neighbour (read from the code, not tried). No effect in the tuning tiles: those pieces have no heights.
- **Patch 4:** the 9 % rule never acts in the tuning tiles. Only made-up tests cover it.
- **Patch 2** decides "on the deck or under it" from open LiDAR just beside the deck. That is close to the owner's open question 2.
  Made-up case: a siding really on a viaduct, whose mapped line strays 3 m off the outline for 10 m, drops
  15 m to the ground for its whole length. The old code broke only the middle. In the tuning tiles only one siding changes.
- **Patch 3:** the 49 m rule holds up. On about 4,000 open tram stretches of 49 m, none lay over 0.3 m from the curve told by
  both ends and their slopes. `lone` uses heights without slopes; there the bound is 0.58 m, not 0.3, and 0.8 % of stretches
  are over 0.3 m. The heights came from fitted tracks, which are smooth, so this is a mild test.
- Patch 3 ends labels. The plan says a fallback "never passes as clean", so the owner should agree that these are none.
  In 69_78 no surveyed height lies in the 42 m under the deck. In 54_58 the metres told fall from 251.5 to 32.9.
- **Mutants:** 18 of mine, run against the new test file only: 8 killed, 10 alive. Alive among others: LiDAR smear ignored in patch 2, the reach
  of 11 m, the minimum length of known height in patch 3, and set-aside heights of blind tracks not listed.

## To accept

- 13 census tiles that moved with no photo mesh: 26_66, 51_17, 52_66, 55_51, 57_55, 60_73, 64_80, 69_78, 71_65,
  74_71, 76_71, 82_71, 87_73. Largest: 55_51 (382 m2 of street and track about 0.25 m up) and 26_66 (95 m2). In 26_66 other
  surveyed edges within 6 m back the new height; in 55_51 there are none that near, and LiDAR backs the old one.
- The three small growths above, and 54_59 and 62_59 slightly further from the photo mesh.

## Not done

- I did not run the gate or the full 163 units again; I read the lane's gate file and kept runs.
- I did not run patch 4 without the others, and did not trace the street in 87_73.
- The mutants were not run against the older test modules, so some of the 10 may be caught there.

Files: logs/ (recount-F3, prof, floor, built, tests), tools/, runs/K (20 tiles), runs/P1 (patch 1), runs/P3 (patches 1 to 3).
The trees are unlinked. W was not edited.
