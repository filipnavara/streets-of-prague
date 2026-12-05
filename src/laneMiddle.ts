// Where the cars drive across a street: how wide its carriageway is and where its middle
// lies, in metres from the edge's OSM centre line (positive to the right, the way the edge
// runs). One rule for the traffic lanes (network.ts, laneOffset) and the lane paint
// (ground.ts, roadPaint and turnArrows), so the cars keep to the lanes painted for them.
//
// OSM's line is often not in the middle of the street: at Na Petynce it runs 2.3 m from
// the middle, and the cars drove with their wheels on the pavement. Where the survey has
// the kerbs (pipeline/kerbs.py, `kerb`: [right, left]), the carriageway lies between them,
// less the room the cars OSM says park along them take (`park`). A one-way street of
// several lanes keeps its lanes against the right kerb instead, so one that OSM splits
// where it gains a lane on the left keeps its lines (Sokolská: three lanes, then four).
//
// A middle further than LANE_SHIFT from OSM's line, or kerbs much further apart than the
// street is wide, are not this street's kerbs (a lay-by, a square or a car park beside it,
// a service road measured against a main road's kerbs): there OSM's line stays the
// middle, as it does where the survey is missing a kerb.

export const PARKED: Record<string, number> = { parallel: 2, diagonal: 5, perpendicular: 5 }; // m (pipeline/kerbs.py)
export const LANE_SHIFT = 2.5; // m
const WIDER = 2 * LANE_SHIFT; // m: kerbs at most this much further apart than the street is wide

export interface CarriagewayEdge {
  width: number;
  lanes?: number | null;
  oneway?: boolean;
  kerb?: [number | null, number | null];
  park?: [string | null, string | null];
}

// The driving width: OSM's, or less where the surveyed kerbs stand closer together than
// that (Pod křížkem is mapped 8 m wide between kerbs 5 m apart). Kerbs further apart than
// OSM's width take in a parking lane or a bay, so they don't widen it.
export function carriagewayWidth(e: CarriagewayEdge) {
  const [right, left] = e.kerb ?? [null, null];
  return right != null && left != null ? Math.min(e.width, right + left) : e.width;
}

// The middle of the carriageway from OSM's line, positive to the right. Both directions
// of a two-way street take the same one, from their kerbs together (`twin`: the edge the
// other way): each has the kerbs measured along its own line, and they differ a little,
// now and then by a metre or more.
export function carriagewayMiddle(e: CarriagewayEdge, twin?: CarriagewayEdge | null) {
  const own = middleOf(e);
  return twin && !e.oneway && !twin.oneway ? (own - middleOf(twin)) / 2 : own;
}

// Each edge's twin among `edges`: the one from its end back to its start, on a two-way street.
export function twinsOf<T extends CarriagewayEdge & { u: string; v: string }>(edges: T[]) {
  const by = new Map<string, T>();
  for (const e of edges) if (!e.oneway) by.set(`${e.u}>${e.v}`, e);
  return (e: T) => (e.oneway ? null : by.get(`${e.v}>${e.u}`) ?? null);
}

function middleOf(e: CarriagewayEdge) {
  const W = carriagewayWidth(e), kerb = e.kerb;
  if (kerb?.[0] == null) return 0;
  const right = kerb[0] - (PARKED[e.park?.[0] ?? ''] ?? 0);
  if (e.oneway && (e.lanes ?? 1) >= 2) {
    const middle = right - W / 2;
    return Math.abs(middle) <= LANE_SHIFT ? middle : 0;
  }
  if (kerb[1] == null) return 0;
  const left = kerb[1] - (PARKED[e.park?.[1] ?? ''] ?? 0), middle = (right - left) / 2;
  return Math.abs(middle) <= LANE_SHIFT && right + left <= W + WIDER ? middle : 0;
}
