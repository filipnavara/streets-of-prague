import type { Scenario } from '../src/testkit.ts';

// The places the owner found broken on 4 December 2026 (scripts/road-places.json), driven
// through in a sedan: Sekaninova's pit over the deck the map lost, the creased junction of
// Sokolská and Legerova over the underpass, and the trunk links at Mozartova down to the
// Mrázovka tunnel. Each ride records `bend` (the sharpest change of grade per metre driven,
// which doesn't grow with the speed) and checks the car got there.
// Lines along the streets' own edges in the map (the flagged edge and its neighbours).
export const LINES: Record<string, [number, number][]> = {
  "Sekaninova westbound over the deck": [[50.065902, 14.424602], [50.065614, 14.423978], [50.065597, 14.423936], [50.065591, 14.423907], [50.065584, 14.423848], [50.065583, 14.423781], [50.065587, 14.423731], [50.065593, 14.423684], [50.0656, 14.423649], [50.065609, 14.423603], [50.065618, 14.423568], [50.065633, 14.423526], [50.065678, 14.42342], [50.065685, 14.423404], [50.065698, 14.423372], [50.065732, 14.423293], [50.065758, 14.423226], [50.0658, 14.42317]],
  "Sokolská over the underpass": [[50.06972, 14.429517], [50.069601, 14.429531], [50.069528, 14.429546], [50.069467, 14.429559], [50.069404, 14.429582], [50.069325, 14.42961], [50.069245, 14.429646], [50.069167, 14.429687], [50.068973, 14.429812], [50.068824, 14.429912], [50.068727, 14.429976], [50.068708, 14.429988], [50.068624, 14.430041], [50.068558, 14.430078], [50.068499, 14.430111], [50.068438, 14.430139], [50.068366, 14.430169], [50.068312, 14.430186], [50.068247, 14.430205]],
  "Legerova over the underpass": [[50.068253, 14.43042], [50.06836, 14.430443], [50.068421, 14.430458], [50.068486, 14.430481], [50.068556, 14.43051], [50.068632, 14.430545], [50.068798, 14.430635], [50.068953, 14.430718], [50.06903, 14.430756], [50.069105, 14.430786], [50.069208, 14.430823], [50.069295, 14.430854], [50.069376, 14.430873], [50.069452, 14.430888], [50.069488, 14.430893], [50.069539, 14.430893], [50.069699, 14.430884], [50.07015, 14.43083]],
  "Mozartova, the link to Radlická": [[50.071491, 14.39774], [50.071509, 14.397543], [50.071535, 14.397402], [50.071558, 14.397318], [50.07159, 14.397258], [50.071614, 14.397233], [50.071642, 14.397217], [50.071698, 14.397203], [50.071748, 14.397202], [50.071774, 14.397212], [50.071797, 14.397228], [50.071869, 14.397318]],
  "Mozartova, the link from Mrázovka": [[50.072596, 14.398794], [50.07262, 14.398715], [50.072644, 14.398653], [50.072709, 14.398523], [50.072779, 14.3984], [50.072855, 14.398284], [50.072936, 14.398168]],
};
const RIDES: { name: string; line?: [number, number][]; a?: [number, number]; b?: [number, number]; kmh: number }[] = [
  ...Object.entries(LINES).map(([name, line]) => ({ name, line, kmh: 40 })),
  // Healthy streets to compare with: a climb (Italská) and a wide flat one (Vinohradská).
  { name: 'Italská (healthy)', a: [50.08060, 14.43860], b: [50.07700, 14.43700], kmh: 40 },
  { name: 'Vinohradská (healthy)', a: [50.07760, 14.44200], b: [50.07700, 14.44900], kmh: 50 },
];
// A change of grade sharper than this per metre (over 3 m) is a dip or a crest a car takes
// badly at town speed. The healthy streets above measure about 0.01; on the map of
// 2 December 2026 Sekaninova measured 0.13-0.16, the link from Mrázovka 0.22.
const BEND = 0.03;

// The compass heading from one point to the next.
export const heading = (p: [number, number], q: [number, number]) =>
  (450 - Math.atan2((q[0] - p[0]) * 111320, (q[1] - p[1]) * 71500) * 180 / Math.PI) % 360;

export default {
  title: 'The streets the owner found broken on 4 December 2026 drive smoothly',
  async run(t) {
    t.time('11:00');
    t.weather('clear');
    for (const ride of RIDES) {
      let way: { line: [number, number][] };
      if (ride.line) way = { line: ride.line };
      else {
        // The way the traffic goes: whichever direction has a direct route.
        const [a, b] = [ride.a!, ride.b!];
        await t.go(a);
        const straight = Math.hypot((b[0] - a[0]) * 111320, (b[1] - a[1]) * 71500);
        const ways = [t.route(a, b), t.route(b, a)].filter((w) => w && w.length < straight * 4);
        if (!t.check(`${ride.name}: a direct way`, ways.length > 0, `none within four times ${Math.round(straight)} m`)) continue;
        way = ways.sort((p, q) => p!.length - q!.length)[0]!;
      }
      await t.go(way.line[0], { heading: heading(way.line[0], way.line[Math.min(2, way.line.length - 1)]) });
      t.empty();
      try {
        await t.drive('sedan');
      } catch (e) {
        t.check(`${ride.name}: gets there`, false, String(e instanceof Error ? e.message : e));
        continue;
      }
      const got = await t.follow(way.line, ride.kmh);
      t.check(`${ride.name}: gets there`, got.arrived && got.strayed < 6, JSON.stringify(got));
      t.check(`${ride.name}: no dip or crest`, got.bend < BEND, `bend ${got.bend.toFixed(3)} /m at ${got.bendAt}, kink ${got.kink.toFixed(2)} m at ${got.kinkAt}`);
    }
  },
} satisfies Scenario;
