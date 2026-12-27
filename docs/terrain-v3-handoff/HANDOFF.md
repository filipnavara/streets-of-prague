# Terrain V3: handoff, 27 December 2026

The computer was restarted while three jobs were running. This folder holds what they and the
rounds before them left. **The patches here are not applied to the branch**, except the
fixes for the Codex review, which are committed beside this folder.

Work is **paused**. The owner wants the file corruption below solved before anything continues.

## First: this computer writes wrong file contents

- With several programs writing at once, about 1 file of 1 MB in 2,000 gets wrong 4 KB pages.
  Nothing reports an error, and reading again gives the same wrong bytes.
- It was seen on all three drives tested, which are on two different SSDs. Only ordinary writes,
  which go through the Windows file cache, are affected: 0 of 112,000 were wrong in tests that
  bypassed the cache for the write. With one process at a time, 0 of 16,000 were wrong.
- The cause isn't known. The machine's details and the retest are kept on the machine, not here.
- `file-corruption/` has the first two test scripts.
- **Until it is solved:** compare every kept solve with its stored digest before judging it, and
  repeat a failed test once before tracing it. "Bad CRC-32" in a gate test is this fault.

`SHA256SUMS` covers every file here except itself, this one and `.gitattributes`:
`cd docs/terrain-v3-handoff && sha256sum -c SHA256SUMS`.

## Where each piece stands

| Piece | State | Next |
|---|---|---|
| Fixes for the five Codex findings | Committed. 731 tests pass. The pipeline check found nothing blocking. **The game check was cut off before its verdict.** | Finish the game check; the minor points below |
| Car park paving (60_63) | **Not ready.** The car park is flat at both levels, but both checks found blocking defects. The repair had only begun. | Repair, check again, full gate |
| Checker corrections | The repair of patch 05 is written, but its suites and its report were not finished. | Finish the checks, then commit the checker before other work is judged |
| Walls on the surveyed line (stage 2) | **Go**, not wired in | Five conditions, `stages-2-3/REVIEW.md` section 3 |
| Seam weld (stage 3) | Sound, but misses two targets; two names need the owner's yes | Judge again with the new checker |
| Land grid on tile metres (3b), one land interpolation | **Stop** | Keep the grid switch, off: stages 4 and 5 need it |

## Codex fixes

What they do is in the commit message. Open points:

- **Two scenes fail on solved ground with the new collision check on and off**, and pass (or
  mostly pass) with `?nosolved`, so that check is probably not the cause. They ran on the 13 solved
  tiles round the main station:
  - `covered-passage`: one can't walk in under U Nováků (0.0 m against 12.8 m). Its ceiling and
    side-wall checks fail with `?nosolved` too.
  - `drive-through`: a car southbound on Wilsonova stops at 50.0827, 14.4343, and the full width
    of the carriageways over the lower access road has no height.
- Seen in the unfinished check: 9 of 9 shelters' glass still breaks, 4 of 4 sheds are solid,
  people and traffic keep moving. The check is about 4 % slower per cell (266 against 255 ns).
- From `codex-fixes/check-pipeline.md`, not done: `census.py`, `area.py` and `measures.py` still
  judge one mesh as both drawn and stood on, which hides 19 drawn railings in 2 of 14 tiles; no
  test guards `build.main`'s half of the verifier fix; `verify` can't see a floor missing from
  one tile's file, because it joins all tiles.

## Car park paving

`car-park/patches` (1 then 2, on 442c021e2). On 60_63 the lower paving near the wall goes from
1.08 to 0.07 m off the photo mesh (median), the upper level's 95th percentile from 3.40 to
0.28 m. The gate still fails on two new footpath faults. What blocks it:

1. A passage at ground level under a deck or square is filled solid. In 60_62 about 174 m² of
   lower floor is lost. The gate doesn't show this, as it counts only the top floor.
2. Flat lower paving is bent up where the raised surface is set back from the building's front or
   goes on past it: the owner's original complaint, in new places.
3. A subway can come out on top of the roof if its way has a point before the wall.
4. Rule 2 closes a real underpass under a bridge that stands on a survey building.
5. 13 of 17 deliberate breakages pass the new tests.

Rule 2 narrows the owner's rule E1 and needs a yes from the owner. `1-roof-edges.on-s3-fix.patch`
is patch 1 for a tree that has the stage 3 patches.

## Checker corrections

- `checker/patches-checked`: as the check judged them. It found one blocking defect, in 05: some
  undrawn deep walks are called clean and drop out of the count (76_39, w170323681).
- `checker/patches-being-repaired`: the repaired set of 22:47. They apply on 442c021e2 without 01,
  which is already committed as 7447c3955. In its last output 500 planted faults were judged and
  none was lost. Its suites had just been started.
- 14 (rule C) is held back: the owner has to choose.
- Still to write: walks two storeys down and the metro listed with metres and not counted; the photo
  mesh as the judge where survey and LiDAR disagree on open streets, in the checker only.

## Decisions waiting for the owner

1. The weld, with street 68_76 w537653024 and footpath 62_65 w851815920.
2. Rule 2 of the car park patches.
3. Whether the noise allowance may include moving the grid. Its place alone gives 33 street and
   track faults over 0.5 m.
4. Whether the cap of 4 m² growth stands: the grid's place alone moves 15 to 66 m² a set.
5. Only 3 R1 and 2 R2 blocks are unused, where the plan wanted 6 and 3.
6. Checker rule C (patch 14).

## Going on

1. Solve and retest the file corruption.
2. Finish the game check, the checker repair and the car park repair. `workflows/` has the scripts
   with the full instructions. They can be resumed only by the session that ran them; anyone
   else starts them anew.
3. Commit the checker, then judge the kept runs again (no new solves).
4. Meet the five conditions for the walls, then stages 4 and 5 of `plan/PLAN.md`.

The rules stay: no fixes for single places, no V2 heights in the solver, no city build or
deployment. The held-back tiles in `plan/tiles.json` must not be solved or looked at.

**No place in these reports was compared with Google Maps or Street View** unless the report says so.

## What isn't here

In the paths, `$S` is the session's scratch folder and `$HOME` the user's folder; the tools need
them set right. The kept solves (many GB), logs and pictures made from IPR's photo mesh are only on
the computer: in the scratch folder, with a copy in the main checkout under
`pipeline/.cache/terrain-v3-handoff-2026-12-27`.

## Folders

`plan` the plan, its critique, the tile sets · `stage-1` the parity tool and fault classes ·
`stages-2-3` walls, weld, grid and the review · `underpass` the committed underpass rule ·
`car-park`, `checker`, `codex-fixes` as above · `gate-tools` how the gate was run.
