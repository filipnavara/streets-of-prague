# Game fixes: items 1, 2, 4, 5, 6 and 8

All six are finished as patches, each with a proposed commit message beside it (`*.msg.txt`). They apply one after another on 26a5f83ee and on a43d0caa2, which the worktree's HEAD had moved to by the end. `tsc`, `check-solved-terrain` and the new sign test pass after every patch. "Before" below is 26a5f83ee; the map is map-new, which now has 47 solved tiles.

Files:
- Report: $S/codex/game-fixes/REPORT.md
- Patches and messages: $S/codex/game-fixes/patches/

| Patch, in order | Item | Result |
|---|---|---|
| 01-item1-height-before-a-tile-loads | 1 | The player is no longer stuck after a jump or a tile swap |
| 02-item5-load-time | 5 | Solved places load in 3-10 s instead of 15-24 s, cells identical |
| 03-item2-stop-shelters-solid | 2 | Shelters are solid, break, and are free afterwards |
| 04-item8-stop-sign-knocked-over | 8 | The sign falls; the cause was a stale height, not solved ground |
| 05-item4-drive-through-scenario | 4 | The scenario judges by heights, on both kinds of ground |
| 06-item6-passage-lining | 6 | Lining, floor and doorways sit on the solved floor |

**Still failing:** `drive-through` on solved ground, because the southbound car on Wilsonova stops at 50.08266, 14.4343. The earlier report traces that to a pit in the solver's ground (its patch 3). I did not touch it.

## Item 1: height before a tile loads
I rewrote the fix. The height is asked for again whenever a tile has loaded, gone or been swapped, and someone put on unloaded ground is placed anew once it loads.
- **Developer jump:** before, the player could not move at 6 of 7 places on foot. After, they walked at 9 of 10. By car, 3 of 3 worked both before and after.
- **Base tile swapped for a solved one:** in the game both use the solved heights, so they do not normally differ. I forced it by making the base tiles without solved ground, which changed the height by 1.9 to 4.5 m at four places. Before, all four were stuck. After, all four had the right height, and the player walked 14.6 m.
- **Resumed game:** I used the real start screen, a saved game and a page reload. After the patch, 4 of 4 worked. Before, the three that ran worked too; the browser crashed on the fourth.
- **Not fixed:** the tenth jump place (local -2550.1, 2126.3) has the right height, but the player lands in a strip about half a metre wide beside a 3 m step. About 0.5 % of random spots on solved ground (41 of some 9,000) lead to such a pocket. A height test in `nearestWalkable` barely helped (41 to 40), so I dropped it. A real fix would check that there is room to walk away.

## Item 2: stop shelters
The earlier patch used the map's raw shelter mark, which would also have made a bus station's hall solid all over. The new one asks `shelterOf`, the rule that decides what is drawn and broken as a shelter.
- **Test:** a new unit test runs the tile's worker. It fails without either half of the fix.
- **Solidity:** the nine shelters in the solved tiles seen are 81-100 % solid. Before, six were 0-2 % solid.
- **Breaking:** I drove a car at 50 km/h at seven. Five were intact and broke; two had already been broken by the run at their neighbour. Afterwards 0-11 % of their cells were still blocked, as on the old ground. Before, three stayed solid after breaking. Two of the nine were not hit.
- **People and traffic:** none of the 752 footway points and 311 lane points within 10 m of a shelter is blocked.
- **Roofs:** the station hall's roof is as open as before (11 % blocked), and so are the platform roofs (0 %).
- **Not settled:** 79 of the 246 marked shelters on the whole map are not flagged as missing from IPR's model. If IPR's outlines include them, they stay solid after breaking. I did not check.
- **Another finding, not patched:** a few real buildings that IPR's model lacks can be walked through because they stand on paving: way/923139371, relation/12301750 and half of way/31777522.

## Item 5: load time
Seconds from the jump until everything is swapped in, three runs each, on a quiet machine, with all six patches in "after":

| Place | Before | After | `?nosolved` |
|---|---|---|---|
| Můstek | 19.6 / 24.1 / 20.2 | 3.2 / 3.3 / 2.8 | 2.1 / 1.8 / 1.7 |
| 50.0838, 14.4349 | 22.5 / 22.8 / 19.4 | 10.0 / 9.9 / 8.9 | 6.2 / 6.2 / 5.8 |
| 50.0755, 14.4310 | 18.3 / 19.0 / 15.1 | 4.0 / 4.4 / 3.6 | 2.9 / 2.7 / 2.5 |

- **Main thread:** the longest single task falls from 2.6-3.7 s to 0.26-0.57 s. No single task takes over 2 s any more. In an earlier profile the largest sums over all tiles of a place were `block` (0.9-1.9 s) and `clip` (0.2-1.8 s).
- **Cells:** with patches 1 and 5, all 28 tiles loaded in both versions (22 solved) were identical. With all patches only 57_61 and 60_59 differ, the two with shelters.

## Item 4: drive-through scenario
I tightened the earlier patch: at least three of the four samples must have the access road underneath. These checks pass on both grounds, and the whole scenario passes with `?nosolved`.

## Item 8: stop sign
The sign remembered the ground height from when it was first put up, which can be 0. The blow was then worked out from tens of metres away and threw the sign 27-400 m up. It happens with `?nosolved` too. The source files involved are the same in main, so main should have it (not run there). The fix is one expression. The new `check-stop-sign-knock.mjs` fails before it and passes after.

## Item 6: covered passage
The workers that line passages and open the walls now get the solved floor near the passages. In U Nováků the lining's floor is 4 cm above the ground one walks on, as on the old ground. At eye height the patterned floor and the full marble base are visible again. Only this passage was looked at, and not from above.

## Scenarios

| Scenario | Solved | `?nosolved` |
|---|---|---|
| covered-passage | passes, see below | passes, see below |
| drive-through | fails (southbound, above) | passes |
| furniture-knock | passes; nine kinds skipped, none found | the same |
| shelter-glass, tree-snap, street-walking | pass | pass |
| sign-knock | passes; sign posts and chalkboard skipped, none found | the same |

- **Cold starts:** `covered-passage` and `lamp-knock` sometimes fail just after the game starts. The unpatched game with `?nosolved` does the same.
- **bus-stop-waiting** (an extra) failed once in three runs ("0 got on") and passed in its one run before the patches. I did not find out why.
- **WebGPU errors:** one long session reported shader binding errors from `furniture-knock` onwards, so the runner counted those scenarios as failed although their own checks passed. A fresh `furniture-knock` had none. I have no equally long run of the old code to compare.
- Sixteen other scenarios (trams, bridges, falls, helicopter, gateways) passed their own checks.

## The ten failing scripts, compared with main

| Script | main | HEAD and patched |
|---|---|---|
| streaming, furniture-browser, tree-pool | fail only for want of a dev server; pass with one | the same; tree-pool with a server was not finished on HEAD |
| boat-access | passes | passes; it needs about 50 s |
| step-edges | fails: Windows path, then no `ujezd_now` map | the same |
| bridge-decks | fails: Windows path; with that corrected, 4 bridges over the limits | the same 4 bridges |
| path-bridges | fails: the map has no pathBridges data | the same |
| taxi-controls, crowd-threats | fail with a TypeError | the same TypeError |
| stair-mesh | the script does not exist | only prints its usage; needs an overlay |

None of the ten is a new failure. `check-scenario-start` also fails in all three, with the same TypeError.

## Not done
- No place was compared with Google Maps, Street View or the photo mesh, so all places are unverified against reality.
- No full build and no gate run. Frame rate and GPU memory were not compared.
- Load time has no unit test.

My servers are stopped, my junctions are unlinked, and I wrote nothing in the worktree. The patched source is in $S/codex/game-fixes/new.
