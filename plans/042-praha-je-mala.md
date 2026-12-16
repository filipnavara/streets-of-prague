# 042 · Praha je malá (Prague is a small town)

Campaign roadmap for the [mission and faction system](004-missions-and-factions.md).
The running joke is that everybody knows everybody. A favour worth 500 Kč can end
with a stolen dustcart, three stars and somebody else's wedding cake. Let the
player choose the route and improvise the escape. Give the next job to someone
who remembers how the last one ended. Use fictional organisations and people.

## Implementation status

The 28 named missions, three buyer-specific follow-ups, ten optional phone
encounters and repeatable jobs have playable scripts. See the [chapter IDs,
controls and unlocks](../docs/handbook.md#praha-je-malá). The mission list
lives in `src/jobs.ts`. Shared steps are in `src/storySteps.ts`, with faction
arcs in `src/campaign.ts`, the live interception in `src/tramHeist.ts`,
set pieces in `src/setPieces.ts` and other work in `src/sideJobs.ts`.

Chapter and encounter briefings use a miniature 3D street set with an
articulated cast. In the playable city, mission vehicles use fitted versions
of the fleet models, and waiting passengers wear role-specific colours.
Most meeting points are generated. The opening jobs are available in parallel. Decisions are
saved in `jobs.choices`. The garage is a reward where the player can pick
a car. The district map and seven purchasable sites save control, upgrades
and recurring income. Press I or tap the wallet. The encounter hooks are phone invitations.
Interior searches and loading cargo are represented by interactions, stops
and dialogue. The film truck meets the convoy on the road.

## Story

1. **Just a Favour.** Broke, you collect a friend's car for a Žižkov pub.
   Meet the Regulars, taxi drivers and Fofr through small jobs that go wrong.
2. **Everybody Knows Somebody.** The same names keep appearing on receipts
   and city contracts. All three groups answer to the same developers. Open
   garages, safehouses and businesses as places to spend earnings.
3. **The City Is Yours.** A property deal threatens whole neighbourhoods,
   including Jarka's pub. Take over the network, sell everyone out for cash
   or back your friends against the developers. Earlier loyalties should
   change who helps, who pursues you and who controls each district.

## Build in playable increments

The order below is for development. Keep individual chapters testable by ID.
For each, write both languages, check the normal offer, failure, retry and
reward, and add a scene regression. Keep odd jobs repeatable. Use saved job
completions for story unlocks until a choice needs its own saved state.

1. **The Wrong Škoda** (first implementation, `wrong-skoda`). A phone offer
   from Jarka available from the beginning. Bring a silver car to the pub,
   learn whose it is, lose two stars and put it back. Reward careful driving.
   Completing it retires the offer. Use the existing sedan fleet for now.
2. **The Tram Heist.** Someone left the cash on a tram. Identify it by line
   and direction, intercept, board, beat a rival to the case, escape by any
   means. First prototype tracking one active service and recovering when
   the player misses a stop or the vehicle reaches its terminus.
3. **Gone in 60 Czech Seconds.** Start with three requested cars and a yard.
   Expand to ten before sunrise, including the boss's, an officer's and one
   already being stolen. Reuse the list for a chop shop and personal garage.
4. **Quiet on Set!** Stunt driving for a foreign film crew. Follow the
   director's route until the director says those police cars are real.
   Switch from filming objectives to a free escape.
5. **The Last Delivery.** Three factions bid for one briefcase. Pick the
   recipient by driving there. Save the choice, change standing and open a
   different follow-up. Verify save upgrades before adding district control.

## Writers' room

### Žižkov Regulars

- **Just One Beer** — Five pubs, five friends, each demanding another stop.
- **Where's My Škoda?** — Reconstruct last night from unreliable parking clues.
- **The Wrong Škoda** — Same description, much more dangerous owner.
- **Keg Almighty** — Supply pubs in a stolen beer truck. Rivals chase, collisions spill beer.
- **The Great Pub Robbery** — The crew emerges with a slot machine too big for the getaway car.

### The Rank

- **Welcome to Prague** — Stretch an airport fare without raising suspicion.
- **Five Stars** — Five perfect fares while rivals sabotage your rating.
- **Surge Pricing** — Stir up a traffic jam outside a concert.
- **The Passenger** — New destinations keep coming. The same car keeps following.
- **Airport Wars** — Settle control of the terminal between taxis and app drivers.

### Fofr

- **Do Not Open** — Halfway across town the parcel starts ringing.
- **Cash on Delivery** — Three collections. The last customer drives off with the money.
- **Thirty Minutes or Free** — Beat a rush-hour delivery guarantee.
- **Return to Sender** — Deliver stolen goods back to their owners.
- **The Last Delivery** — The briefcase decision above.

### The Developers

- **Affordable Housing** — Escort a developer pursued by angry tenants.
- **Historical Accident** — Retrieve documents before a municipal inspection.
- **Public Consultation** — Shuttle paid supporters between simultaneous hearings.
- **The Missing Billion** — Follow an official through increasingly absurd meetings.
- **Luxury Living** — Decide what happens when the boss targets Jarka's pub.

### Other set pieces

- **The Italian Job, Czech Edition** — Three tiny colourful cars, courtyard shortcuts and a moving freight truck rendezvous.
- **Mind the Gap** — Three stars and a suitcase. Cross town on public transport.
- **The First Snow** — Deliver a rear-wheel-drive car on summer tyres from the Strahov parking lot (50.082325, 14.385073) to the river.
- **The Presidential Treatment** — Hold convoy formation while criminal friends keep calling.
- **Moving Day** — Recover fallen furniture or endure the owner's increasingly furious calls.

## Between chapters

Random encounters should be optional and quick to read. A runaway bride jumps
in, a suitcase is abandoned at a stop, a driver revs at the lights, a pedestrian
needs the last tram, an inspector approaches your parked car, a double commits
crimes in a matching car, a drunk billionaire offers a fortune for a favour,
a film crew recruits you, a tourist needs directions, or someone you betrayed
recognises you.

Repeatable work includes a chop shop, hill climbs and night races, getaway
driving, fragile contraband, repossessions, outrageous sightseeing shortcuts,
a scrapyard demolition derby, risky courier contracts, business defence and
rival deliveries. Give collectors a garage to display rare vehicles.

| District | Fictional activity |
| --- | --- |
| Žižkov | Pub gangs and stolen cars |
| Smíchov | Clubs, street races and protection rackets |
| Karlín | Startup fraud and corporate espionage |
| Old Town | Tourist scams and luxury theft |
| Malá Strana | Diplomats, scandals and discreet deliveries |
| Holešovice | Warehouses, smugglers and underground parties |
| Vinohrady | Wealthy clients, blackmail and private investigators |
| Dejvice | Government contracts and embassy contacts |
| Chodov | Shopping-centre heists and parking garage races |
| Industrial outskirts | Chop shops, truck theft and organised crime |

## Mission playtest log

One accelerated run per job on the streamed Prague map. The figures below
are samples collected during development. They show the sum of straight-line
distances to new objectives in kilometres and the observed payment in Kč.
Routes change on each offer. The film convoy and five-drop courier samples
predate the shorter route generation. The ten-car sample is the retest
after shortening the initial 26.08 km route. That run completed and paid
while the browser reported connection resets loading some map assets.

These checks skip travel between objectives, stage pursuit spacing and
derby damage and clear police heat. They can test boarding, progression
and payment. They cannot establish typical driving times, human difficulty
or the odds of escaping the police. Metered fares are low and time bonuses
are often high. Use the [handbook](../docs/handbook.md#praha-je-malá)
for the repeatable checks and assumptions behind the route estimates.

| Mission | km | Kč | Balance decision or check |
| --- | ---: | ---: | --- |
| `just-one-beer` | 3.66 | 1449 | Five pickups make a longer opening run. Only the final leg penalises dents. |
| `wheres-my-skoda` | 1.68 | 1047 | Two false leads precede the real hatchback. Keep the vehicle timer off the search. |
| `keg-almighty` | 1.81 | 2098 | Three deliveries share one truck. Keep the damage penalty cumulative. |
| `pub-robbery` | 3.49 | 2498 | Allow the vehicle change before the passenger and chase. |
| `welcome-to-prague` | 22.52 | 3000 | Resolve the airport pickup to a kerb. Raise minimum pay and meter ceiling for the two long legs. |
| `five-stars` | 6.50 | 2798 | Five fares justify the higher local taxi rate. Check damage across consecutive fares. |
| `surge-pricing` | 1.71 | 1544 | Require two stopped drivers. Keep a third approaching car available for sparse streets. |
| `the-passenger` | 2.33 | 2098 | Keep the same tail through both instructions and release it before the escape. |
| `airport-wars` | 20.98 | 6000 | Use both terminal kerbs. Raise pay for the return distance and time only the contest between ranks. |
| `do-not-open` | 1.57 | 1050 | Start the clock after the interruption so the first collection stays approachable. |
| `cash-on-delivery` | 2.09 | 1640 | Hold close for four seconds. The short intercept suits a first tail. |
| `thirty-minutes` | 2.81 | 1750 | Cap normal stop spacing at 470 m so all five drops fit the advertised time. |
| `return-to-sender` | 2.28 | 1800 | Leave the final return untimed after the one-star escape. |
| `last-delivery` | 0.73 | 2200 | Record the pub sale here. Test the other buyers and their follow-ups in job-campaign. |
| `keep-the-change` | 0.94 | 1500 | Retain the passenger fare as the shortest low-pressure branch. |
| `off-the-meter` | 0.96 | 1832 | Allow a longer tail with a wider radius than Cash on Delivery. |
| `paper-trail` | 0.98 | 1750 | Keep the short handoff under the 150-second limit. |
| `affordable-housing` | 1.48 | 1850 | Two pursuing cars raise the risk of a short ride. |
| `historical-accident` | 1.51 | 2100 | Bring file stops within a 575 m search ring to protect the inspection deadline. |
| `public-consultation` | 1.96 | 2200 | Reuse the same kerb for applause and reboarding at each hearing. |
| `missing-billion` | 1.37 | 2539 | Three short tails split up the longer investigation. |
| `luxury-living` | 1.03 | 5000 | Record the friends outcome. The other endings trade district control for more cash. |
| `gone-in-60` | 14.13 | 8200 | Choose each collection from the yard radius. Extend distant pickups and suppress late offers. |
| `quiet-on-set` | 1.84 | 2650 | Scale the camera clock with the three driving legs. End it before the chase. |
| `italian-job` | 9.22 | 3899 | Plan each mini collection from the yard after the long initial sample. |
| `mind-the-gap` | 2.16 | 2200 | Count travel by metro and finish on foot. The test used Můstek to Florenc. |
| `first-snow` | 2.77 | 2300 | No approach timer for the fixed hilltop start. Keep the damage threshold on descent. |
| `presidential-treatment` | 1.93 | 2890 | Two sustained escorts justify higher pay than ordinary surveillance. |
| `moving-day` | 0.98 | 1800 | Keep lost furniture recoverable before the deduction applies. |
| `chop-shop` | 3.98 | 2600 | Use the same yard rule as the ten-car job with three returns. |
| `garage` | 0.36 | 0 | The selected car is the reward. No cash should change hands. |
| `hill-climb` | 2.21 | 1250 | Start the clock at the river so travel from another district costs no race time. |
| `night-race` | 2.05 | 1700 | Scale all four gates together. Refuse starts too close to dawn. |
| `contraband` | 0.74 | 1600 | A lower failure threshold distinguishes fragile freight from ordinary cargo. |
| `repo` | 1.09 | 1500 | Retain pursuit through the short pickup return. |
| `shortcuts` | 4.18 | 1500 | Budget the three sights and the trip back to the visitor’s kerb. |
| `derby` | 0.30 | 1600 | Three damage thresholds and five minutes. Damage was staged in this check. |
| `hot-parcel` | 1.03 | 1900 | Share the clock between losing heat and delivering. |
| `business-defence` | 1.37 | 1700 | Check the short escort separately from the district swing in empire. |
| `rival-delivery` | 0.83 | 1596 | A short first tail precedes a timed delivery under pursuit. |
| `runaway-bride` | 0.80 | 800 | The pursuit starts after boarding. The single drop stays untimed. |
| `suitcase` | 0.98 | 500 | Record the return option. Selling pays more. |
| `red-light` | 1.04 | 650 | Derive the sprint time from the gap between gates. |
| `last-tram` | 0.59 | 850 | Require live service and a passenger drop before departure. |
| `parking-inspector` | 0.81 | 800 | Budget the approach on foot separately from the drive. |
| `imposter` | 0.97 | 1297 | Use a short identification window before the heat escalates. |
| `billionaire` | 0.36 | 2000 | Keep the high fare as a rare windfall for a deliberately short ride. |
| `film-crew` | 1.03 | 700 | Scale the second camera mark to the route length. |
| `lost-tourist` | 1.03 | 500 | Leave this introductory local ride untimed. |
| `old-acquaintance` | 0.78 | 1200 | Gate the returning rivals on the earlier buyer decision. |

The other two chapters have dedicated live scenarios. `job-wrong-skoda`
checks timeout, retry, the return drive and reputation. `job-tram-heist`
and `job-tram-missed` check boarding, exit, recovery and handoff. The
original jobs use `job-courier`, `job-taxi`, `job-ambulance`, `job-tram`,
`job-fire` and `job-regulars` (tour, fetch, wreck and getaway).

## The Prague Marathon · Pražský maraton

Standalone chapter `prague-marathon`. No prerequisite. A new client is
paying for punctuality. The city is the obstacle. No mistaken cargo or
hidden criminal twist.

1. **An Easy Sunday.** Sunday 08:00–11:59 only. Wait for free at the marked
   Holešovice hotel without accruing idle business income. Collect the client
   in his black executive sedan. The city remains open until pickup.
2. **The Starting Gun.** A skippable race start reveals waves of runners,
   spectators and barriers. Start an 18-minute clock.
3. **The City Shuts Down.** Show closures on the map, redirect traffic and
   recalculate directions. “I paid for the best driver in Prague.”
   “You should have paid for a helicopter.”
4. **Whatever It Takes.** Keep the passenger with you through changes of
   vehicle, public transport, boat trips, running and improvised shortcuts.
   Count skipped travel time. Collisions, abrupt driving, delays and
   separation affect his composure.
5. **The Final Kilometre.** Leave vehicles outside the finish perimeter
   and cross the crowded finish straight together on foot in Smíchov.
6. **The Meeting.** He straightens his jacket, pays and walks inside. Later
   comes a text offering more difficult work next week.

Pay 6,000 Kč plus 500 Kč each for no damage, 600 m on public transport,
more than three minutes remaining, composure above 75%, and the unofficial
shortcut. Retry failures and cancellations. Retire a completed chapter.
Restore normal city conditions on every exit and when loading a save.

Build in commits covering availability, temporary routing and barriers,
race visuals and sound, companion transfers, scoring, bilingual cinematics
and live tests. Test driving, transit and mixed routes, missed timing,
companion recovery, cleanup, two camera heights and crowd budgets. Keep
the race reusable for future events. A competitive race is separate work.

### Playable chapter

The live event uses three stretches of street at Strojnická, Masarykovo
nábřeží and Na Bělidle. The race field is local to the nearest stretch,
with 48–156 animated people according to the crowd setting. The final
approach requires 75 metres together on foot. The shortcut is the west
end of Palackého most. See [the controls and scoring](../docs/handbook.md)
and `scenarios/job-marathon.ts`.

The regression scenario exercises Monday, the hotel wait, a stale offer
at noon, pickup, a barrier, cancellation, progress restoration, separation
and recovery, metro skip, timeout, retry, the meeting and retirement. It
stages the inter-district drive and foot positions. A complete unassisted
journey and every possible transfer combination still need playtesting.

## Beer Run · Pivní šňůra

Standalone side job from Jarka, available from the beginning. Six fictional
Žižkov pubs, six beers and six new friends. Jarka has entered a team of seven
in the pub quiz. So far the player is the entire team.

Walk from Kostnické náměstí through Štítného and Chlumova to Sudoměřská.
Share a beer at each marked pub. Each new regular joins the walk. At the
last table the question comes from the first conversation. Remember the
tram stop where Olda met his wife for a 300 Kč bonus. A wrong answer gets
a friendly correction and everyone stays. No countdown. Finish for 900 Kč
and six points with the Regulars. Keep Just One Beer as the separate van job.
