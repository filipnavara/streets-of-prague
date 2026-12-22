# Terrain V3 review and MVP handoff

Independently review [the solver proposal](terrain-v3-solver.md), then implement phases 0 and 1 alongside Terrain V2. The proposal describes a design. The full rollout is out of scope.

## Set up an isolated experiment

- Start from `terrain-v3-plan` in a separate worktree. The V2 parent is `e381af01`. From a checkout containing that branch, run `git worktree add -b codex/terrain-v3-mvp ../streets-v3-mvp terrain-v3-plan`. Leave the original checkout and active tests alone.
- Read [AGENTS.md](../AGENTS.md), the [terrain workflow](../.agents/skills/terrain-steps/SKILL.md) and [scene testing](../.agents/skills/scene-testing/SKILL.md). Use a cloned map, small connected windows and private server ports. Keep the existing game default and V2 pipeline intact.
- Download [terrain-v3-review.zip](https://github.com/filipnavara/streets-of-prague/releases/download/terrain-v3-review-35b7d536/terrain-v3-review.zip) from the fork. Verify SHA-256 `6515209a805a8b766b4e30c6e0a7101f2fa44801c5388cac864cbfa8dd766721`, then extract it into an empty evidence directory outside the checkout. Open its copy of `docs/terrain-v3-solver.md` for relative links to the local images, traces and old experimental sources. Use the checkout for actual source and tests. The archive omits the built map and survey inputs. Inventory those separately and record their provenance, projection, datum and coverage.
- Treat the earlier experiment labelled V3 as a control. It perturbs finished V2 heights and adds some walls. Its 30 sites are known development cases. Do not initialize the new solver from those outputs.

## Review before coding

Write a short critique with evidence and corrections. Check what V2 already solves in [the road pipeline](terrain-v2.md#what-the-generator-decides), then identify where rail profiles, slab geometry, tunnel intervals and runtime overrides can disagree. Trace at least one route from raw sources to a rendered and collidable surface. Identify inferred or repaired inputs. Challenge the proposed ordering, clearance model and numerical method. State how an independent test could falsify each major assumption. Record unresolved questions.

## Smallest useful implementation

1. **Build the tests first.** Freeze a V2 baseline and write an independent geometry checker. Include a lower rail cutting transitioning to a covered section beside upper tracks, an overhead road crossing an embedded tramway and a wall with a pedestrian opening. Inject a protruding cap between stations, a swapped level, a visually sealed opening with working physics and a missing input run. Each must fail. Include legitimate support contacts that must pass.
2. **Solve the railway first.** Centre the window at 50.105183, 14.480077. Trace all adjacent tracks through the southern approach. Locate the suspected upper-track intrusion by owner, triangle and distance along the track. Verify the roof interval from imagery and source data. The screenshot alone does not prove a collision. Distinguish an actual intrusion from rendering or camera artefacts.
3. **Prove transfer to a different crossing.** At 50.104429, 14.481640 reconstruct the upper roadway and the lower road and tram corridor. Use the same solver with mode-specific data. Coordinates and case IDs belong only in fixtures. Solve shared transport profiles, support, openings and clearance before filling residual terrain. Preserve route identities through changes of support.
4. **Compile and inspect.** Derive rendered surfaces, collision and level queries from the solved geometry. Run without V2 height samples or runtime fitting callbacks inside the test core. Keep a separate comparator. If the solve is infeasible, emit the conflict and witnesses. Never count an omitted corridor or fallback as a pass.

## Acceptance and return package

- Show that both negative fixtures and positive controls behave as expected. Check all intended routes, joins, swept volumes and the final clipped render and collision meshes. Report minimum clearance, witness coordinates, tolerance and the source of each envelope. Check a larger window against the same interior.
- Compare against V2 and IPR at normal overhead zoom, eye height and track height, facing south and in reverse. Walk and drive applicable routes in both directions. Use track sweeps where live rail traversal is unavailable and label that limitation. Report anything obscured or unverified. Include the longitudinal profile and cross-sections at the tightest points.
- Recheck the Výstavní portal failure class with the synthetic opening. The prior experiment rendered solid masonry over a passage that still passed both walking directions. Route arrival alone cannot certify clearance.
- Return the critique, changes, exact reproduction commands, input manifest, tests, paired views, performance figures and remaining failures. Give a go or no-go recommendation for expanding to the next phase. No city build, deployment, location-specific exceptions or migration in this MVP.
