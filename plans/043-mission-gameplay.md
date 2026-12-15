# Missions you can recognise with the dialogue muted

The original campaign is preserved on `codex/praha-je-mala` at `598eb755`.
Develop one playable change at a time on `codex/mission-gameplay`. Keep the
mission IDs, story choices and existing saves. Leave The First Snow alone.
Its route, tyres and weather change how the player uses the controls.

For each revision, play it twice. What did you learn on the first attempt?
What can you deliberately do differently next time? Give the player useful
feedback while there's still time to act, a quick recovery from a mistake
and a reason to try a more ambitious approach. Test with normal controls.

## First cut — Accidental Extra

A driver wanders into a film shoot. The director wants the whole manoeuvre
in one take. The player chooses a stretch of street with enough run-up,
a bend and space to stop. Hold the tracking speed, sweep through either
turn and brake on a distance cue. The camera cares about continuous forward
motion. An impact, a broken turn or a missed stop earns a specific direction
and a local retake. A precise stop earns extra pay. No reset of the world.

## Second cut — Parking Inspector

An inspector approaches the blue hatch on Na Bělidle. The player chooses
among gaps built from the parked cars on the loaded streets. The lines show
the available space after reserving bumper clearance. Allow a forward or
reverse park. Reward a tighter fit and undamaged bodywork separately.

For live checks run `node scripts/scene.mjs run job-film-take job-parking`.
The film test stages the approach speed. The parking test positions the
car in the lane, then uses reverse, steering, braking and a forward correction.

## Candidates for the next playtests

- **Red Light Rival.** Stage side by side at a real light. Let the player read
  the cross traffic. A jump loses the heat. Let an actual rival choose a
  longer clear street or a shorter congested one and judge finish order.
- **Lost Tourist.** Give the player a photo from a Prague street corner.
  Identify the view by lining up two landmarks. The passenger offers more
  clues for a smaller tip. Supply text directions for accessible play.
- **The Passenger.** Let the player identify the tail by checking which car
  repeats their last two turns. A route through a tram crossing can split
  the cars. Give the passenger different lines based on what happened.
