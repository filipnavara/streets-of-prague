# Narrow streets along their length

read_when: changing how wide the game thinks a street is (`stretchesOf` in
`src/laneMiddle.ts`, `stretchLanes` in `src/network.ts`), how cars take turns on narrow
streets (`src/narrowRuns.ts`), or when cars wait a long time, give up waiting or drive
into each other on narrow two-way streets.

## The problem

Cars on a two-way street need to know how much room there is between the kerbs, less
the parked cars. The game uses that width three ways: where each lane runs, how fast to
drive, and whether two cars coming towards each other can pass or have to take turns
(under about 4.3 m for two cars, 5 m for a bus and a car; `src/narrowRuns.ts`).

Until December 2026 each street (each piece of street between two junctions) had one
width, the middle value of the survey's measurements along it. Many Prague streets
change width along the way, though: parking starts on one side halfway along, a house
stands forward of its neighbours, a hillside street pinches between two walls. With
one width, a street that is 6 m wide for most of its length but 3.8 m wide for 40 m
counts as wide. Cars meet in the pinch and drive through each other, and their lanes
run where the parked cars are.

## How often it matters

Measured over the whole map (29,218 two-way streets with a survey, 2,526 km), by
cutting each street wherever its width moves into another class (pass freely 5.6 m
and up; squeeze past slowly; take turns) for 12 m or more:

- 2,242 streets (7.7 %) have such a stretch judged differently from the street as a
  whole.
- 777 streets that count as wide enough to pass hide a stretch where cars would have to
  take turns: 874 stretches, 31 km, mostly 12 to 50 m long. On the 374 of them that
  count as passing freely, the pinch gets down to 2.9 m, 3.8 m and 4.1 m (10th, 50th and
  90th percentile).
- It goes the other way too: 435 streets that count as take-turns have a stretch of
  12 m or more where two cars would fit (16 km).

So it is common enough to be seen in any neighbourhood with hills or parking on one side,
but the stretches are short.

## First attempt: everything stretch by stretch

`stretchesOf` (`src/laneMiddle.ts`) cuts each two-way street into stretches from the
measured carriageway: a place under 5.6 m (`MEET_WIDTH`) for 12 m or more is narrow,
gaps under 20 m inside it are filled in, and it is cut into pieces whose widths lie
within 0.4 m of each other. A narrow piece is as wide as its narrowest point, a wide one
takes its middle value. One-way streets aren't cut. Some 2,900 streets get stretches.

Lanes, speed and taking turns then all went by stretch:

- **Lanes.** Each point of the lane takes its own stretch's offset, eased so the lane
  moves at most 0.1 m sideways for each metre along (`stretchLanes` in
  `src/network.ts`). The lane leaves the kerb before a pinch and keeps to the middle
  through it.
- **Speed.** Each stretch has its own speed (`narrowSpeed`); the street's single speed,
  which the directions use, is the average over the time it takes to drive.
- **Taking turns.** Each narrow stretch, with the metres where the lane eases in and out,
  was its own place to take turns. A car waited for an oncoming one before the
  stretch, in the wide part of the same street when that was 30 m or longer, and claimed
  narrow stretches only as far as the next place it could wait.

On a single street with a pinch (`node scripts/check-narrow-meeting.mjs`, a 200 m
street with a 40 m pinch) this works well: the second car waits just before the pinch,
and both drive the wide parts at the usual speed.

## Why taking turns by stretch was dropped

Taking turns stretch by stretch went wrong in a grid of narrow streets. 46 cars were
left to drive for three minutes of game time around Košíře (V Ostružiní, Na Šmukýřce, Pod
Šmukýřkou) and Braník (Na staré vinici, Za Pruhy) and counted:

- times two oncoming cars were caught overlapping (each sample is a quarter of a
  second),
- times a car gave up waiting after 20 s and went in anyway (`Traffic.narrowEscapes`),
- the time cars spent waiting, added up over all of them, and the longest wait.

Cars waiting in the middle of a street created new ways to lock up:

- Two cars each waiting partway along a street, each for the stretch beyond the other.
  Neither is at a junction, so neither can turn down another street instead.
- A car waiting partway along a street holds up the queue behind it, and the queue
  reaches back into the narrow stretch before, where an oncoming car is now stuck.
- Short dead ends and loops (V Ostružiní) where a car that has gone in meets one that is
  waiting at a stretch further in.

With the waits in the middle of the street taken out again, but each stretch still a
place of its own, the queues still spilled back. Making waiting cars go strictly in the
order they came (rather than letting cars going the same way follow each other in) made
it worse: 27 overlaps.

Soak results, three minutes of game time each, December 2026. Each cell is the median
over the runs, with the total for cars giving up:

| | Runs | Overlaps | Gave up (total) | Waiting, car-seconds | Longest wait |
|---|---|---|---|---|---|
| **Košíře** | | | | | |
| One width per street (fcb83d42) | 6 | 18.5 | 12 | 662 | 60 s |
| Everything by stretch | 2 | 27 | 13 | 1,311 | 159 s |
| Lanes by stretch, turns by street (a37348b3) | 12 | 24 | 54 | 789 | 81 s |
| The same, claims 400 m ahead | 6 | 9.5 | 19 | 979 | 82 s |
| The same, no turning down another street | 6 | 38.5 | 33 | 1,427 | 136 s |
| a37348b3, no car starts on a narrow street (now) | 12 | 9 | 28 | 572 | 144 s |
| **Braník** | | | | | |
| One width per street (fcb83d42) | 5 | 12 | 4 | 151 | 58 s |
| Everything by stretch | 1 | 38 | 2 | 727 | 57 s |
| Lanes by stretch, turns by street (a37348b3) | 9 | 4 | 8 | 468 | 54 s |
| The same, claims 400 m ahead | 3 | 3 | 2 | 501 | 45 s |
| The same, no turning down another street | 4 | 2 | 11 | 845 | 46 s |
| a37348b3, no car starts on a narrow street (now) | 8 | 3.5 | 2 | 393 | 54 s |

Runs differ a lot from one to the next: one width per street gave 2 to 38 overlaps in
Košíře, and one run of the 400 m version had 184, nearly all from two cars facing each
other on U Vojanky. The code the game has now gave 9 and 19 cars giving up in two
batches of six runs in Košíře. A single run of each, as first compared, made one width
per street look perfect (no overlaps, no one giving up).

## What the game does now

A mix, chosen in December 2026:

- **Lanes and speed go by stretch.** These are about where a car drives and how fast,
  and need nothing from other cars. A wide street with a pinch has its lanes by the
  kerbs where it is wide and towards the middle through the pinch, and full speed
  outside it.
- **Taking turns goes by street.** A street that is narrow anywhere (a narrow stretch of
  12 m or more) is taken in turns as a whole, as narrow as its narrowest stretch. Cars
  wait only at a street's end, where the claims, the dead-end rule and turning down
  another street were built for (AI council topic 9).
- **No car starts on a narrow street.** New cars appear only on streets wide all along
  (`Traffic.spawn`), and come into the narrow ones from their ends, claiming them
  first. Narrow streets fill up from their ends rather than at once.

Lanes and speed by stretch are a clear gain: from above and in first person, cars keep
by the kerb where there is room and come together only where the street narrows.
Taking turns by street, rated by the narrowest stretch, is a trade rather than a gain:

- Hidden pinches no longer count as wide, so cars no longer meet in them. In Braník,
  where that was most of the trouble, overlaps fell from 12 to 4.
- About 106 km of streets are now taken in turns as a whole, of which only the 31 km
  of narrow stretches would need it. A car waits at the end of a 200 m street for an
  oncoming car to clear a 40 m pinch in it. Waiting in Braník tripled (151 to 478
  car-seconds).
- In a grid of narrow streets (Košíře) the chains of streets taken in turns grow longer,
  and cars gave up waiting more often (12 to 29 in six runs), mostly where two narrow
  streets meet head-on. A car claims at most 150 m ahead (`RUN_AHEAD`), and a car that
  started partway along a narrow street (a claim marked `on`) held it without having
  claimed anything beyond. Two such cars could stand face to face where two narrow
  streets join, each holding the street the other wanted, until one squeezed past after
  20 s. Since no car starts on a narrow street, that happens about half as often (54 to
  28 cars giving up in twelve runs), cars overlap less (a median of 24 samples to 9) and
  wait less (789 to 572 car-seconds), and in Braník only 2 cars gave up in eight runs.
  It still happens now and then where a car has turned down a narrow street to get out
  of the way and then waits at its end.

Tried and dropped:

- Claiming 400 m ahead instead of 150 m: fewer cars gave up, but waiting grew longer.
- Not turning down another street to get out of the way: everything got worse.
- Keeping new cars off only the streets where two cars must take turns, and letting
  them start on streets where two cars squeeze past each other slowly: 19 gave up in
  five runs in Košíře, and Braník had more overlaps. A car that a bus or a lorry
  couldn't pass held such a street as well.

Everything by stretch was worse on all three counts, so it isn't used.

## Checking it

- `node scripts/check-narrow-meeting.mjs`: two vehicles meeting on streets from 2.9 to
  5.4 m, a 200 m street with a 40 m pinch (the second car waits before the street,
  the first keeps its speed outside the pinch), a dead end, and 300 new cars on a
  street map with a narrow street, none of which may start on it.
- `node scripts/check-lane-middle.mjs` and `node scripts/check-narrow-lanes.mjs`: the
  lanes keep inside the carriageway.
- A soak like the ones above runs in the game through `node scripts/scene.mjs eval
  --once --stdin`: put 46 cars round a place at 16:30, wait three minutes of game time in
  quarter seconds, and each quarter second count the pairs of oncoming cars on the same
  street within 12 m that overlap, and the cars with `runWait` set. Read
  `Traffic.narrowEscapes` before and after. Runs differ a lot from one to the next, so
  compare several of each.

## What could help next

Not tried yet:

- Letting two cars locked head-on at a junction sort it out at once: the one with a
  street to turn into, or else the one that came second, reverses out of the way.
- Turning down another street to get out of the way only where the car could then go
  on without waiting while it holds that street.

For taking turns stretch by stretch:

- Waiting partway along a street only where nothing can queue back into a narrow place:
  the wide part long enough for the whole queue, not only the first car.
- Claiming a street's stretches together while any car waits partway along it, so a
  second car can't wait at the next stretch.
- Pulling into a gap between the parked cars or a driveway to let someone by, which is
  what drivers in Košíře actually do.
