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
- **The First Snow** — Deliver a rear-wheel-drive car on summer tyres from Strahov to the river.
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
