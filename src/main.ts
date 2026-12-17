import { Towing } from './towing.ts';
import { TowView } from './towView.ts';
import { BayMarker } from './bayMarker.ts';
import { pubSign } from './pubSign.ts';
// (First: it sets every texture's filtering, so it must come before any texture is made.)
import './textureQuality.ts';
import { MissionRack } from './missionModels.ts';
import { StartPreparation, StartupTiming } from './startup.ts';
import { HOSPITALS, STATION, PRISON } from './recovery.ts';
import { DriverExit } from './driverExit.ts';
import { ROOFTOP } from './roofSurface.ts';
import { headingUpOn } from './headingup.ts';
import { policeDebugOn, policeCollision } from './policeDebug.ts';
import { FollowCamera } from './followCamera.ts';
import { CrashCam, crashSlowMoOn } from './crashCam.ts';
import { DATA_FORMAT, dataUrl, mapData } from './data.ts';
import { ANYWHERE, anywhereIndex } from './countrysideTiles.ts';
import { STATIONS } from './radio.ts';
import { stationAllowed, onRadioPreferencesChange } from './radio-preferences.ts';
import * as THREE from 'three';
import { renderMirror, renderRiverMirror, RIVER_MIRROR, RIVER_MODEL_LAYER } from './mirror.ts';
import { renderProbe } from './probe.ts';
import { OTHERS, POST, drawPost, motionBlurFull, motionBlurOn, postTarget } from './post.ts';
import { setupPhoto } from './photo.ts';
import { FramePhotos, captureFrame, png, thumbnail } from './frameCapture.ts';
import { streetSurfaceView } from './streetSurface.ts';
import { riverBanks } from './riverReflection.ts';
import { CastleHorizon } from './castleHorizon.ts';
import { wantCloudBank } from './cloudBank.ts';
import { DOME_NODE } from './sky.ts';
import { Streaks } from './streaks.ts';
import proj4 from 'proj4';
import { Funicular } from './funicular.ts';
import { Ferries } from './ferries.ts';
import { parseRiver } from './river.ts';
import { busTimetableShard, parseBusLines, scheduledBuses } from './buses.ts';
import type { BusDepartures } from './buses.ts';
import { BusPilot } from './busPilot.ts';
import type { BusPilotData } from './busPilot.ts';
import { DriveGraph, WalkGraph, StreetNames, SpatialHash, clamp, streetShare } from './network.ts';
import { BLOWS, DENT_SHAPE, Car, TYPES, CarPool, VR_CAB, VR_GLASS, VR_SEAT, collideBodies, contact, loadCars, ordinaryCarBodies, useKit, variantName } from './car.ts';
import type { Fall } from './twoWheel.ts';
import { CarOutline } from './carOutline.ts';
import { RestingCars } from './restingCars.ts';
import { loadKit, FIGURE_SIZE, SCALE, WARDROBE, PEOPLE_SHADOWS, CAST_LAYER } from './figures.ts';
import { Culler } from './occlusion.ts';
import { LifeSize } from './lifesize.ts';
import { BuildingDepth } from './buildingDepth.ts';
import { CompileQueue, type ModelCompiler } from './modelWarmup.ts';
import { Traffic, trafficWanted, roadLoad, type TrafficAgent } from './traffic.ts';
import { MarketCustomers } from './marketCustomers.ts';
import { StopWaiting, busStanding, tramStanding, funicularStops, funicularStanding, type WaitStop } from './stopWaiting.ts';
import { Tours } from './tours.ts';
import { roadHint } from './roadLevels.ts';
import { preparePeople, pickPerson } from './spawn.ts';
import { PavementDrivers } from './pavement.ts';
import { Bags } from './bags.ts';
import { Crowd, Walker, nearestWalkable } from './people.ts';
import { carriageways } from './carriageway.ts';
import type { Pedestrian } from './people.ts';
import { GetIn } from './getin.ts';
import { Arrest } from './arrest.ts';
import { BUILT_UP_BUSY, loadFootfall } from './footfall.ts';
import { Trams, cabEye, frontOf, loadTrams, pushOutOfTram } from './trams.ts';
import { TramRide, FAST } from './ride.ts';
import { TrackNet } from './tracks.ts';
import { Passengers } from './passengers.ts';
import { Taxis } from './taxi.ts';
import { Clock } from './clock.ts';
import { Sky } from './sky.ts';
import { Weather, WeatherFx, KINDS, automaticWeather, LIVE_EVERY } from './weather.ts';
import { updateChimneySmoke } from './chimneySmoke.ts';
import { SPRITE_LIGHT, SPRITE_PIXELS } from './particles.ts';
import { Debris } from './debris.ts';
import { MIST_MODE } from './localmist.ts';
import type { Kind } from './weather.ts';
import { Lamps, type Flashing, floodlightsAt, PERSON_HALF } from './lamps.ts';
import { bridgeLamp } from './statues.ts';
import { Signals } from './signals.ts';
import { Skids } from './skids.ts';
import { SteerGuide, aimSteer, type Held } from './steerGuide.ts';
import { Spray } from './spray.ts';
import { Water } from './water.ts';
import { Beacons, ownBeacon } from './beacons.ts';
import { Cannon, TANK, HOSE } from './cannon.ts';
import { Graphics, savedChoice, ABOVE_HEIGHT, type Choice, MOST_FACTOR } from './graphics.ts';
import { createGameRenderer, retryStart } from './renderer.ts';
import { setupVR } from './vr.ts';
import { StopBoard } from './board.ts';
import { BusStops, BusRide, busStopZones } from './busstops.ts';
import { Metro } from './metro.ts';
import { TramStops } from './tramstops.ts';
import { Districts } from './districts.ts';
import { kindAt, loadStrips, setCentre } from './reflections.ts';
import { TileWorld } from './tiles.ts';
import { parkAtKerb } from './missionParking.ts';
import { tramHalts } from './tramStopPaint.ts';
import { streetFacadeSample } from './streetFacades.ts';
import { facadeFinishes, loadFacadeFinishes } from './facadeFinishes.ts';
import { loadFacadeAtlas } from './facades.ts';
import { groundSamples, groundDepthView, tunnelEarthView, retainTilePrograms } from './surface.ts';
import { CUTAWAY, DIG, WEATHER_DETAIL, TREE_SWAY } from './shading.ts';
import { streetHedges } from './streetHedges.ts';
import { fences } from './fences.ts';
import { looseFurniture } from './looseFurniture.ts';
import { treeFalls } from './treeFalls.ts';
import { shelterGlass } from './shelterGlass.ts';
import { posts } from './posts.ts';
import { streetGrass, type GrassGround } from './streetGrass.ts';
import type { LitterGround } from './streetLitter.ts';
import { setupDev, watchTransitWhileWaiting } from './dev.ts';
import { setupSettings } from './settings.ts';
import { setScreenshot } from './feedback.ts';
import { graphicsLost, usingWebGPU } from './devicereport.ts';
import { readSave, writeSave, clearSave, listSaves, newSlot, unreadable, describe } from './save.ts';
import type { Slot, SaveData } from './save.ts';
import { dressLoading, Dialog } from './portraits.ts';
import { startScreen } from './startscreen.ts';
import { savedCharacter, saveCharacter, type Character } from './characters.ts';
import { LoadProgress, type Stage as LoadStage } from './loadProgress.ts';
import { liveWeather } from './liveweather.ts';
import { Season, parseDay } from './season.ts';
import { LaneAssist, turnOf, project } from './assist.ts';
import { snowFooting } from './map/footing.ts';
import { Sound, surfaceOf } from './audio.ts';
import { roadNoise, ROAD_FAR } from './soundmix.ts';
import { crash, onCrash } from './impacts.ts';
import type { Surface, HornKind, Rotor } from './audio.ts';
import { tunnelFinishesView } from './tunnelFinish.ts';
import { StreetIronwork } from './streetIronwork.ts';
import { StreetPlates } from './streetPlates.ts';
import { carHandling, eyesFor, firstPersonOptions, initialView, inStreetCone, savePlayerView, vrSupported, WalkingGait, type Eyes, type PlayerView } from './streetView.ts';
import { setupTouch } from './touch.ts';
import { setupGamepad, padLabels, usingPad } from './gamepad.ts';
import './credits.ts';
import { Police } from './police.ts';
import type { Officer } from './police.ts';
import { Brigade } from './brigade.ts';
import { Ambulances } from './ambulance.ts';
import { Refuse } from './refuse.ts';
import { Tracers, Health, MAX_HEALTH } from './guns.ts';
import { trace, strike, assist as aimAssist, DAMAGE, PACE, gunOn, setGun } from './pistol.ts';
import { keyHelp, type HelpMode } from './keyhelp.ts';
import type { Hit } from './pistol.ts';
import { BURNING, Fires } from './fire.ts';
import { Chopper, loadHelicopters } from './helicopter.ts';
import { HELIPADS } from './helipads.ts';
import { Boats } from './boats.ts';
import { isMapIndex } from './contracts.ts';
import type { MapIndex } from './contracts.ts';
import type { RawTramLine, TramBody } from './trams.ts';
import type { MetroLine, MetroTransfer } from './metro.ts';
import { BikeShare, canParkTwoWheeler } from './bikeshare.ts';
import { rentalCost } from './pricing.ts';
import { Wallet, PidRide, TICKET, TICKETS, validity, FINE, CHECK_STOP, CHECK_METRO, kc } from './money.ts';
import { Inspector } from './inspector.ts';
import type { DriveEdge, WalkEdge } from './network.ts';
import type { Point2 } from './map/geo.ts';
import type { Tracked } from './tiles.ts';
import { getLang, onLang, t, tHtml, tn, translatePage } from './i18n.ts';
// Behind the city, where the view from above never reaches the sky.
const BACKDROP = '#2a2622';
const VEHICLE_NAMES: Record<string, string> = {
  van: 'Van', taxi: 'Taxi', police: 'Police car', bike: 'Bicycle', moto: 'Motorbike',
  truck: 'Lorry', recovery: 'Recovery truck', artic: 'Articulated lorry', bus: 'Bus', minibus: 'Minibus', fire: 'Fire engine', garbage: 'Dustcart',
};
import { haptic, hapticCrash, hapticBlast } from './haptics.ts';
import { tunnelHole } from './tunnelView.ts';
import { hideIdleCursor } from './cursor.ts';
import { setupTestkit, PLACES } from './testkit.ts';
import { courierWalk } from './footCourier.ts';
import type { Footpaths } from './walkingDirections.ts';
import { hotel, meeting, marathonCourse, marathonId, site, sundayMorning, waitForSunday, type Marathon } from './marathon.ts';
import { marathonJob } from './marathonJob.ts';
import { StreetEvent } from './streetEvent.ts';
import { Missions } from './missions.ts';
import type { Spot } from './missions.ts';
import { JOBS, SIGHTS } from './jobs.ts';
import { Empire, type Property } from './empire.ts';
import { portfolio } from './portfolio.ts';
import { Standing } from './factions.ts';
import { Marker } from './marker.ts';
import { Satnav } from './satnav.ts';
import { mapOpen, pickSpot } from './startmap.ts';
import { Blinkers } from './blinkers.ts';
import { Minimap, minimapOn } from './minimap.ts';
import { PLACES as NAMED_PLACES } from './taxi.ts';
import * as telemetry from './telemetry.ts';
import { Birds, BIRDS } from './birds.ts';
import { FarmersMarkets } from './farmersMarkets.ts';
import { Terraces } from './terraces.ts';
import { STREET_QUALITY } from './streetQuality.ts';
import { Hitches } from './hitches.ts';
import { frameBegan, frameEnded, frameGpu, level as frameLevel } from './framelog.ts';
import { benchPause } from './benchpause.ts';
import type { Testkit } from './testkit.ts';

// (`key`: what it is part of, when it's not a car: a piece of furniture lying loose.)
interface Obstacle { x: number; y: number; z?: number; r: number; vx: number; vy: number; kind: string; car?: Car; key?: object }
type InputKey = 'up' | 'down' | 'left' | 'right' | 'run' | 'brake' | 'jump';
interface Controls { move: number; turn: number; run: boolean; brake: boolean; jump: boolean; aim: { h: number; mag: number } | null }

declare global { interface Window { __drive?: unknown; __test?: Testkit } }

const params = new URLSearchParams(location.search);
// ?at=lat,lon (the developer tools' jump to a place far from Prague): a world centred
// there, all of it countryside read live, with no built map.
const AT = params.get('at')?.split(',').map(Number).filter(Number.isFinite) ?? [];
const anywhere = AT.length === 2 ? (AT as [number, number]) : null;
const AREA = anywhere ? ANYWHERE : params.get('area') || 'praha';
// The dashes showing where the stick will take the car (src/steerGuide.ts); hidden while a gamepad is in use, and ?guide=off hides them everywhere.
const guideOn = params.get('guide') !== 'off';
// Where a new game can begin: lon, lat of a spot on a street with room for a car at the kerb.
const STARTS: [string, number, number][] = [
  ['Újezd', 14.40455, 50.08105],
  ['Malostranské náměstí', 14.4030, 50.0883],
  ['Pařížská', 14.4196, 50.0886],
  ['Masarykovo nábřeží', 14.4139, 50.0779],
  ['Václavské náměstí', 14.4283, 50.0803],
  ['Karlovo náměstí', 14.4185, 50.0760],
  ['Náměstí Míru', 14.4378, 50.0754],
  ['Anděl', 14.4036, 50.0712],
  ['Letenské náměstí', 14.4250, 50.0998],
  ['Náměstí Jiřího z Poděbrad', 14.4486, 50.0776],
];
const wallet = new Wallet(params);
const pid = new PidRide(wallet);
const $ = (id: string): HTMLElement => {
  const el = document.getElementById(id);
  if (!el) throw new Error(`Missing interface element: ${id}`);
  return el;
};
let statusText = '';
const status = (text: string) => { statusText = text; $('loading-text').textContent = text ? t(text) : ''; };

// Parts of the game load on demand under names that change with every release, so a
// page opened just as a new version goes online asks for files that are gone. Reload
// once to pick up the new version; the time kept in sessionStorage stops a real outage
// from reloading over and over.
let reloading = false, outdated = false;
window.addEventListener('vite:preloadError', () => {
  outdated = true;
  let last = 0;
  try {
    last = Number(sessionStorage.getItem('reloaded-for-update'));
    sessionStorage.setItem('reloaded-for-update', String(Date.now()));
  } catch { return; } // no storage to remember the reload in, so don't risk a loop
  if (Date.now() - last < 60_000) return;
  reloading = true;
  location.reload();
});

const BUSES = 3; // of the traffic, on the main roads
const PEOPLE = 1200; // at most, round the Old Town Square; fewer where it's quieter (src/footfall.ts)
const CROWD_FLOOR = 150; // people round you that graphics.crowd leaves as they are (peopleWanted)
const FEW_PEOPLE = 40; // on the quietest edge of town
const VILLAGE_BUILT = 0.08; // the share of a village's ground that buildings stand on
const CROWD = 1; // people a metre of footpath that draws people fully (Footfall.pull)
const PARKED_TWO = 10; // bikes and motorbikes parked around you
const SHOVE = 1.2; // m/s a tram pushes a car aside, off its track
const LIFE_RADIUS = 330; // traffic and people are kept within this distance of the player
const WALK_CAMERA_HEIGHT = 90, CAR_CAMERA_HEIGHT = 94; // top-down heights at default zoom, in metres
const CAR_CAMERA_SPEED_LIFT = 1.65, CAR_CAMERA_MAX_LIFT = 42;

const startup = new StartupTiming((fields) => telemetry.startup(fields));
(window as { __startupLog?: unknown }).__startupLog = startup.log;
window.addEventListener('pagehide', () => startup.left());

async function main() {
  dressLoading($('loading'));
  translatePage();
  await benchPause.clear();
  // The pad works from the start screen on; what it does in the game is hooked up further down.
  const padHooks = { settings: () => {}, menu: () => false, eyes: (): Eyes | null => null, zoomBy: (_factor: number) => {} };
  const pad = setupGamepad({ eyes: () => padHooks.eyes(), settings: () => padHooks.settings(), menu: () => padHooks.menu(), zoomBy: (f) => padHooks.zoomBy(f) });
  onLang(() => status(statusText));
  // Rolled now, so the start screen can say what the game will begin with.
  const clock = new Clock(params);
  const season = new Season(params);
  const weather = new Weather(params, clock.t, season);
  let savedSound = '';
  try { savedSound = localStorage.getItem('sound') ?? ''; } catch {}
  // The game saved by itself last time, unless it's a test run (?go).
  const saved = params.has('go') || anywhere ? null : readSave('auto', AREA);
  const startParts = params.get('start')?.split(',').map((part) => part.trim()) ?? [];
  const [startLon, startLat] = startParts.map(Number);
  // ?spot=lat,lon,heading (a situation's link, the developer panel's "Copy this situation"):
  // the map loads there as for ?start, and once the game has begun the testkit puts you
  // exactly on it (fromLink, testkit.ts).
  const [spotLat, spotLon] = params.get('spot')?.split(',').map(Number) ?? [];
  const spot: [number, number] | null = Math.abs(spotLat) <= 90 && Math.abs(spotLon) <= 180 ? [spotLon, spotLat] : null;
  const linkedStart: [number, number] | null = startParts.length === 2 && startParts.every(Boolean)
    && Math.abs(startLon) <= 180 && Math.abs(startLat) <= 90 ? [startLon, startLat] : spot;
  const dateLinked = parseDay(params.get('date')) !== null || parseDay(params.get('season')) !== null;
  let startSources: telemetry.StartSources = {
    weatherSource: weather.fixed ? 'link' : 'default',
    monthSource: dateLinked ? 'link' : 'default',
    hourSource: clock.linkedTime ? 'link' : 'default',
  };
  // The view the game begins in: the one picked last time (or ?fps, ?tps), until the start screen's View says otherwise.
  let startView: PlayerView = initialView(params);
  // (A View picked on the start screen, once the game below can act on it; the same for
  // the graphics, kept until there's a Graphics to set.)
  let locationPicked = () => {};
  let viewPicked = (_view: PlayerView) => {};
  let graphicsPicked: Choice | null = null;
  let pickGraphics = (choice: Choice) => { graphicsPicked = choice; };
  // Who you are in the street (the start screen's Character, remembered): one of the
  // avatars, or null for someone new each game. Told on to your avatar below, once there is one.
  let character: Character = savedCharacter();
  let pickCharacter = (c: Character) => { character = c; };
  const start = params.has('go') ? null : startScreen($('loading'), { onView: (v) => viewPicked(v), onLocation: () => locationPicked(), onStart: () => startup.clicked(), graphics: { choice: savedChoice(params), pick: (c) => pickGraphics(c) }, character: { current: character, pick: (c) => { saveCharacter(c); pickCharacter(c); } }, now: Clock.nowLabel(), linkedStart, season: season.day, dateLinked, timeLinked: clock.linkedTime, weather: weather.kind, weatherFixed: weather.fixed,
    view: startView,
    vr: { mode: initialView(params) === 'vr', supported: vrSupported(), pick: () => { savePlayerView('vr'); location.reload(); } },
    sound: savedSound !== 'off', saved: saved && (() => describe(saved)), savedLook: saved ? { clock: saved.clock, weather: saved.weather.fixed ? saved.weather.kind : automaticWeather(saved.weather.kind), season: saved.season } : undefined, lost: !saved && !params.has('go') && unreadable('auto', AREA) });
  // The weather in Prague now, for the start screen (the URL's ?weather wins).
  if (start && !params.has('weather')) void liveWeather().then((k) => { if (k) start.live(k); });
  // ?menu stops here, at the start screen with nothing loaded under it, for working on
  // the screen and on what opens from it. The button shows the beta note every time.
  if (start && params.has('menu')) {
    status('');
    for (;;) await start.ready(true);
  }
  // How far loading has got, on the start screen's button (loadProgress.ts). `loading` is
  // the run under way, if any: the map before the start screen's button, and after it,
  // moving to the start spot and bringing in the people.
  let loading: LoadProgress | null = start ? new LoadProgress(['map', 'graphics', 'models', 'streets', 'setup', 'view'], (share, left) => start.progress(share, left)) : null;
  const loadStage = (stage: LoadStage) => { startup.stage = stage; loading?.begin(stage); };
  // (How long each stage took, for the start report.)
  const loadTimes: Partial<Record<LoadStage, number>> = {};
  const loadEnd = () => { loading?.finish(); Object.assign(loadTimes, loading?.times); loading = null; };
  loadStage('map');
  status('Loading the map…');
  // Download early; installation still completes before compiling the scene.
  const facadeLoad = loadFacadeAtlas();
  void facadeLoad.catch(() => {}); // handled at the required await below
  const kitLoad = loadKit();
  const carsLoad = loadCars();
  const tramsLoad = loadTrams();
  const helisLoad = loadHelicopters();
  const footfallLoad = loadFootfall(AREA);
  const indexValue: unknown = anywhere ? anywhereIndex(...anywhere) : await fetch(dataUrl(AREA, 'index.json')).then((r) => {
    if (!r.ok) throw new Error(`Map index could not be loaded (${r.status})`);
    return r.json();
  });
  if (!isMapIndex(indexValue)) throw new Error('The map index has invalid data');
  const index: MapIndex = indexValue;
  // The map and the game are made for each other (DATA_FORMAT): stop here rather than
  // misread the tiles.
  const format = index.format ?? 1;
  if (format > DATA_FORMAT) throw new Error('The map is newer than this version of the game. Reload the page to get the latest version.');
  if (format < DATA_FORMAT) throw new Error('This version of the game needs a newer map, which isn\'t available yet. Please try again later.');
  mapData.built = index.built ?? '';
  // Tram lines (pipeline/build_lines.py); without them there are no trams.
  const lines: Promise<{ lines: RawTramLine[] }> = fetch(dataUrl(AREA, 'lines.json'))
    .then(async (r) => r.ok ? parseTramLines(await r.json()) : { lines: [] })
    .catch(() => ({ lines: [] }));
  // Bus lines (pipeline/build_buses.py); without them buses wander the main roads.
  const busLines = fetch(dataUrl(AREA, 'buses.json'))
    .then(async (r) => {
      const data = r.ok ? await r.json() : null;
      return { lines: parseBusLines(data), timetables: new Set<number>(data?.timetables), pilot: data?.pilot227 as BusPilotData | undefined };
    })
    .catch(() => ({ lines: [], timetables: new Set<number>(), pilot: undefined }));
  // The metro (pipeline/build_metro.py); without it there are no entrances.
  const metroData: Promise<{ lines: MetroLine[] }> = fetch(dataUrl(AREA, 'metro.json'))
    .then(async (r) => r.ok ? parseMetroLines(await r.json()) : { lines: [] })
    .catch(() => ({ lines: [] }));
  // The trains on the inner ring (pipeline/build_trains.py), ridden from the same
  // screen as the metro; without the file there are none.
  const trainData: Promise<{ lines: MetroLine[]; transfers: MetroTransfer[] }> = fetch(dataUrl(AREA, 'trains.json'))
    .then(async (r) => r.ok ? parseTrainLines(await r.json()) : { lines: [], transfers: [] })
    .catch(() => ({ lines: [], transfers: [] }));
  // The river's fairway and PID's ferries (pipeline/build_river.py); without them the
  // cruise boats wander and there are no ferries.
  const riverData = fetch(dataUrl(AREA, 'river.json'))
    .then(async (r) => parseRiver(r.ok ? await r.json() : null))
    .catch(() => parseRiver(null));
  const seeded = (() => { let s = 11; return () => ((s = (s * 16807) % 2147483647) / 2147483647); })();

  // (Its pixel ratio comes from the graphics setting, see Graphics. The stencil is for
  // shading each pixel of the ground once, see surface.ts.)
  // (three.js's WebGPURenderer, see webgpu.ts. The old WebGLRenderer is no longer kept up to
  // date: it is for ?renderer=webgl and for browsers with no WebGPU.)
  loadStage('graphics');
  status('Preparing graphics…');
  const renderer = await createGameRenderer(params);
  if (renderer instanceof THREE.WebGLRenderer) (await import('./streetFacadeGL.ts')).configureStreetFacadeGL();
  renderer.setSize(innerWidth, innerHeight);
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = THREE.PCFShadowMap;
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  // Asking the driver whether each shader compiled stalls the frame it's first used in;
  // only the developer panel's ?dev needs the errors.
  renderer.debug.checkShaderErrors = params.has('dev');
  $('app').appendChild(renderer.domElement);
  // The graphics card giving up mid-game, for the statistics (src/telemetry.ts).
  const gpuBackend = (renderer as unknown as { backend?: { isWebGPUBackend?: boolean; device?: { lost?: Promise<{ reason?: string; message?: string }> } } }).backend;
  usingWebGPU(gpuBackend?.isWebGPUBackend === true);
  void gpuBackend?.device?.lost?.then((info) => {
    telemetry.error('graphics lost', info.message || info.reason || 'WebGPU device lost');
    graphicsLost(`WebGPU device lost${info.reason ? ` (${info.reason})` : ''}${info.message ? `: ${info.message}` : ''}`);
  });
  renderer.domElement.addEventListener('webglcontextlost', () => { telemetry.error('graphics lost', 'WebGL context lost'); graphicsLost('WebGL context lost'); });

  const scene = new THREE.Scene();
  // First person: life-size people near you (lifesize.ts, rocketbox.ts), loaded the first time it's on.
  const lifeSize = new LifeSize(scene, renderer);
  const buildingDepth = new BuildingDepth(scene, renderer, gpuBackend?.isWebGPUBackend === true);
  const compilation = new CompileQueue();
  const compileModel: ModelCompiler = (o, collect) => compilation.run(() => {
    const was = renderer.getRenderTarget(), into = postTarget();
    try {
      if (into) renderer.setRenderTarget(into as THREE.WebGLRenderTarget);
      const compile = () => renderer.compileAsync(o, camera, scene);
      return collect ? collect(compile) : compile();
    } finally { renderer.setRenderTarget(was); }
  });
  lifeSize.compile = compileModel;
  // (?rocketbox=0 keeps the usual figures, to compare.)
  lifeSize.enabled = params.get('rocketbox') !== '0';
  // Who you are in the street, picked now so your avatar can load with the map (the Walker
  // takes it below): the one chosen on the start screen, or someone new each game.
  const anyone = Math.floor(Math.random() * 0x100000000);
  lifeSize.playerSeed = character ?? anyone;
  pickCharacter = (c) => { character = c; lifeSize.playerSeed = c ?? anyone; };
  scene.background = new THREE.Color(BACKDROP);
  const camera = new THREE.PerspectiveCamera(38, innerWidth / innerHeight, 1, 6000);
  camera.up.set(0, 0, -1);
  // VR in a phone headset (vr.ts), when the page was opened for it (the VR camera view, or
  // ?vr): the first-person view, turned by your head. It stays the chosen view (with Play in
  // VR on screen outside the headset) until another is picked.
  const vr = setupVR(params, renderer, camera, (code) => {
    for (const type of ['keydown', 'keyup']) window.dispatchEvent(new KeyboardEvent(type, { code, bubbles: true, cancelable: true }));
  }, () => cameraChoice.set('overhead'));
  let vrView = !!vr;
  // A game opening in first or third person starts on the life-size people while the map
  // loads: your avatar and their clips at once, the crowd once the map is in (mapIn).
  let mapLoaded = () => {};
  const mapIn = new Promise<void>((done) => { mapLoaded = done; });
  // Once, from above, a few seconds after the map is in: the street level's shaders compiled
  // ahead, so stepping into the street doesn't build them all in its first frames (17
  // shaders and 24 pipelines, frames of 270 and 300 ms on an RTX 5060 Ti). What's drawn
  // only from the street (world.furnitureCamera) is shown for it, nothing is culled, and
  // it's for the target the scene is drawn into (post.ts). compileAsync takes its list of
  // what to draw at once, so all that is put back straight after. Street trees, shadows, the
  // sky seen from the street and what's only made there still come on the first step.
  let streetWarmAt = Infinity;
  const warmStreetView = () => {
    const dp = (renderer as unknown as { drawingPipeline?: { isCulled: (o: THREE.Object3D, c: THREE.Camera) => boolean } }).drawingPipeline;
    if (!gpuBackend || !dp) return;
    const done = compileModel(scene, compile => {
      const culled = dp.isCulled, x = camera.position.x, z = camera.position.z;
      world.furnitureCamera(true, x, z);
      dp.isCulled = () => false;
      try { return compile(); }
      finally { dp.isCulled = culled; world.furnitureCamera(false, x, z); }
    });
    done.catch((e) => console.warn('Street view warm-up', e));
  };
  const streetPeople = (view: PlayerView) => { if (view === 'first' || view === 'third') void lifeSize.preload(mapIn); };
  if (!vr) { streetPeople(start ? start.view() : startView); viewPicked = streetPeople; }
  // Before the game opens in a street view: your avatar in, its shaders compiled. A slow
  // connection doesn't keep the game shut for long: the crowd's stand-ins fill in meanwhile.
  const streetPeopleReady = async () => {
    status('Bringing in the people…');
    const ready = lifeSize.preload(mapIn).then(() => lifeSize.warm());
    await Promise.race([ready, new Promise((done) => setTimeout(done, 15_000))]);
    status('');
  };
  // (Only the legacy renderer drops a program with its last material; ?gl2 is the WebGPU one.)
  const tilePrograms = vr && !gpuBackend ? retainTilePrograms(renderer) : null;
  // Where straight ahead is in a vehicle, turned from its nose, and which vehicle that is.
  let vrSeat: { h: number } | null = null, vrSeatTurn = 0, vrWas = false;

  // The sun and the sky's light follow the clock (see Sky).
  const sky = new Sky(scene, renderer);
  const castleHorizon = new CastleHorizon(scene,index.bbox_wgs84,index.iprRef ?? 180);
  sky.hemi.layers.enable(RIVER_MODEL_LAYER); sky.sun.layers.enable(RIVER_MODEL_LAYER);
  const sun = sky.sun;
  // How sharp the picture is and whether the costlier looks are on; Auto adapts.
  const graphics = new Graphics(renderer, sky, params, telemetry.gpuName());
  if (graphicsPicked) graphics.set(graphicsPicked);
  pickGraphics = (choice) => graphics.set(choice);
  start?.autoTier(graphics.autoTier);
  const streetStart = () => !vr && gpuBackend?.isWebGPUBackend && ['first', 'third'].includes(start ? start.view() : startView);
  if (streetStart() && graphics.tier !== 'lowest') loadFacadeFinishes();
  sun.castShadow = true;
  sun.shadow.bias = -0.0004;
  sun.shadow.normalBias = 0.4;
  // The sun's shadow map is drawn once SHADOW_MS have passed since the last time, the
  // frames between keeping it: every other frame at 60 fps, every third at 120 Hz, and
  // every frame at 40 fps and below, where a map kept for a frame would trail a car at
  // 50 km/h by half a metre and step. (Custom can draw it every frame: graphics.ts,
  // sunEveryFrame.) The pass was about 15% of the main thread standing on the Old Town
  // Square, on a fast machine and with the CPU slowed 4× alike, the static casters only a
  // fifth of it; every other frame saved 7–9%. A jump of the camera (a teleport, a new
  // view) draws it at once. (`__drive.shadowMs` overrides the wait, for tests: 0 for
  // every frame, Infinity for never.)
  sun.shadow.autoUpdate = false;
  const SHADOW_MS = 24;
  let shadowMsTest: number | null = null, shadowAt = -Infinity;
  const shadowFrom = new THREE.Vector3();
  // The people's stand-ins in the shadow map (PEOPLE_SHADOWS, figures.ts) are on a layer of
  // their own that only the sun's shadow camera sees, and only for the game's own view: for
  // any other (the cars' probe, the mirror) three.js gives it that camera's layers, as before.
  scene.onBeforeRender = (_renderer, _scene, by) => {
    if (by !== sun.shadow.camera) sun.shadow.camera.layers.mask = by === camera || (vr?.active && by === vr.xrCamera) ? 1 | (1 << CAST_LAYER) : 1;
  };

  // The street graphs grow as tiles load (each tile carries the edges that touch it).
  const drive = new DriveGraph();
  const walk = new WalkGraph();
  const names = new StreetNames(drive.edges, walk.edges);
  // The part of town you're in, as a title when it changes (pipeline/build_districts.py).
  const districts = new Districts(AREA, $('district'));
  const time = { value: 0 };
  // People and two-wheelers (parked motorbikes come with the tiles, so load it first).
  loadStage('models');
  status('Loading people and vehicles…');
  const kit = await kitLoad;
  useKit(kit);
  await carsLoad;
  await tramsLoad;
  await helisLoad;
  if (params.get('mist') === 'volume') MIST_MODE.value = 'volume';
  const weatherFx = new WeatherFx(scene);
  scene.add(streetHedges.group);
  scene.add(streetGrass.group);
  const world = new TileWorld({ area: AREA, index, scene, drive, walk, time, night: params.has('night') || clock.night, osmBuildings: params.has('osm'), ortho: params.has('ortho'), countryside: anywhere || params.get('countryside') === 'live' ? 'live' : params.has('countryside') });
  if (streetStart()) world.trees.loadStreetShapes();
  world.tramHalts = lines.then((d) => tramHalts(d.lines));
  // Leaving out what the buildings hide in the street views (docs/occlusion-culling.md);
  // ?cull=0 draws everything.
  const culler = params.get('cull') !== '0' ? new Culler(scene, world) : null;
  // The furniture a car knocks loose falls on the ground of the level it was hit on, and
  // bounces off the walls in the collision grid (looseFurniture.ts).
  looseFurniture.world = {
    ground: (x, y, level) => world.surfaceAt(x, y, level),
    grid: (x, y) => world.tileAt(x, y)?.grid,
    cars: (x, y, r, out) => carsNear(x, y, r, out),
  };
  // Where the street view's blades of grass stand (streetGrass.ts): on what sounds like
  // grass underfoot, in the open, and not inside a hedge.
  const grassGround: GrassGround = {
    grass: (x, y) => world.footSurface(x, y) === 'grass' && !world.lowestBridge(x, y) && world.tileAt(x, y)?.grid.at(x, y) !== 255 && !fences.blocks(x, y, 0.1, 0),
    height: (x, y) => world.heightAt(x, y),
  };
  const litterGround: LitterGround = {
    // Root collars include occupied trunk cells, unlike scattered blades.
    grass: (x, y) => world.footSurface(x, y) === 'grass' && !world.lowestBridge(x, y) && !world.waterAt(x, y),
    open: (x, y) => { const tile = world.tileAt(x, y); return !!tile && tile.grid.at(x, y) !== 255 && !world.waterAt(x, y); },
    height: grassGround.height,
  };
  const ironwork = new StreetIronwork(scene, world);
  // Past the city's parts, the town or village from the countryside's map.
  if (world.country) districts.elsewhere = (x, y) => world.country!.placeAt(x, y);
  const grid = world.grid;
  // Height of the ground at a point; with `who` (a car, a person), of whatever they're
  // on there: the ground, or a bridge deck (see TileWorld.track).
  const ground = (x: number, y: number, who?: Tracked | null) => (who ? world.groundFor(who, x, y) : world.heightAt(x, y));
  // A tram's: one that comes into view takes the level the map gives its track there, so
  // a tram already on a high deck isn't put on the street under it; then as anyone else.
  // Coming into view again further on (each third of a tram keeps its own tracker, and
  // it isn't moved while the tram is out of sight) or before its track's tile had come,
  // it looks again: the trackers of Palackého most's trams had them on the quay 10 m
  // under the deck, the front third on the deck and the rear two below.
  const tramGround = (x: number, y: number, who: Tracked & { onRails?: boolean }) => {
    const jumped = who._tx !== undefined && who._ty !== undefined && Math.abs(who.x - who._tx) + Math.abs(who.y - who._ty) > 12;
    if (who.level === undefined || jumped || !who.onRails) {
      const level = world.railLevelAt(who.x, who.y);
      who.onRails = level !== undefined;
      if (level !== undefined) who.hint = level;
    }
    return world.groundFor(who, x, y);
  };
  const mistGround = (x: number, z: number) => world.terrainAt(x, -z);
  const rainSurface = (x: number, z: number) => Math.max(world.rooftopAt(x, -z), world.below(x, -z, Infinity).h);
  const mistWater = (x: number, z: number) => world.waterAt(x, -z) ? world.terrainAt(x, -z, true) : null;
  let crowd: Crowd | null = null;
  // The deck of a bridge at a point, or within a few metres of it (a lamp on the parapet is just off it).
  // Not a railway's: a street lamp by a railway bridge lights the street under it (at 50.10566,
  // 14.48000 the lamps along the street stood up on the tracks' decks).
  const deckAt = (x: number, y: number, within: number) => {
    for (let r = 0; r <= within; r += 2) {
      for (let a = 0; a < (r ? 8 : 1); a++) {
        const px = x + Math.cos(a * Math.PI / 4) * r, py = y + Math.sin(a * Math.PI / 4) * r;
        const b = world.lowestBridge(px, py);
        if (b && !world.railDeckAt(px, py, b.level)) return b.h;
      }
    }
    return null;
  };
  const lamps = new Lamps(scene, renderer, AREA, (x, y) => world.terrainAt(x, y), deckAt);
  lamps.support = (x, y, level) => world.levelAt(x, y, level, false);
  lamps.place = (x, y, flood) => bridgeLamp(world.charles, x, y, flood);
  lamps.wallMount = (x, y) => world.wallMount(x, y);
  world.onBridgeRails = (key, rails) => lamps.alignBridgeRails(key, rails);
  const signals = new Signals(scene, AREA, () => clock.t, (x, y, bridge) => (bridge ? world.heightAt(x, y) : world.terrainAt(x, y)), (x, y) => world.onRoad(x, y));
  const streaks = new Streaks(scene);
  if (params.has('ipr')) void import('./iprdebug.ts').then((m) => m.iprOverlay(scene, AREA, (x, y) => world.terrainAt(x, y)));
  world.onEdges = (d, w, b, key, paths, tracks) => { names.add(d); names.add(w); crowd?.index(w); lamps.fill(key, d, b, paths, tracks); signals.add(d); };

  // Parked cars come and go with their tiles; wrecks and abandoned cars are loose too.
  const loose: Car[] = [];
  const tileCars = new Set<Car>();
  // Only suspend map parking, never a vehicle the player left here.
  const suspended = new Set<Car>();
  let closure: StreetEvent | undefined;
  let snowExit: ((x: number, y: number) => boolean) | undefined;
  const clearBay = (c:Car) => (snowExit?.(c.x,c.y) || closure?.course.some(s => s.distance(c.x,c.y)<s.width/2+3.1))
    && c.settled && !c.damage && !c.level;
  function refreshParking() {
    for (const c of suspended) {
      if (clearBay(c)) continue;
      loose.push(c);
      suspended.delete(c);
    }
    if (closure || snowExit) {
      for (let i = loose.length - 1; i >= 0; i--) {
        const c = loose[i];
        if (tileCars.has(c) && clearBay(c)) { suspended.add(c); loose.splice(i, 1); }
      }
    }
    restingStale = true;
  }
  const standing = new Map<Car, number>(); // loose wrecks and left cars out of sight: seconds so far
  const TOW_AFTER = 60; // s
  let restingStale = true; // see syncResting
  // (The map's parked cars stand clear of each other: no need to look them over.)
  let towing:Towing;
  world.onCars = (cars) => { for (const c of cars) { if(towing?.reserved(c)) continue; c.settled = true; if(clearBay(c)) suspended.add(c); else loose.push(c); tileCars.add(c); } restingStale = true; };
  world.onDrop = (tile) => {
    const gone = new Set(tile.cars.filter((c) => c.mode === 'loose'));
    if (suspended.size) for(const c of gone) if(suspended.delete(c)) tileCars.delete(c);
    for (let i = loose.length - 1; i >= 0; i--) if (gone.has(loose[i])) { tileCars.delete(loose[i]); loose.splice(i, 1); }
    restingStale = true;
  };

  // A new game begins at one of STARTS, picked at random (or at ?start=lon,lat, or
  // ?place= one of the test places in testkit.ts); in the middle if none is in the area.
  const [w0, s0, e0, n0] = index.bbox_wgs84, lon0 = (w0 + e0) / 2, lat0 = (s0 + n0) / 2;
  const inside = (lon: number, lat: number) => lon > w0 && lon < e0 && lat > s0 && lat < n0;
  const named = PLACES[params.get('place') ?? ''];
  const starts = STARTS.filter(([, lon, lat]) => inside(lon, lat));
  const random = starts.length ? starts[Math.floor(Math.random() * starts.length)] : null;
  const randomStart: [number, number] = random ? [random[1], random[2]] : [lon0, lat0];
  const namedStart: [number, number] | null = named ? [named.at[1], named.at[0]] : null;
  // (With a saved game, the map loads round where it was left, so Continue, the start
  // screen's first choice, opens at once; a new game then goes to a random street.)
  const savedStart: [number, number] | null = start && saved && !namedStart ? [saved.lon, saved.lat] : null;
  const selection = start?.location();
  const initialStart = start ? selection?.resume ? namedStart ?? savedStart ?? randomStart : selection?.at ?? namedStart ?? randomStart
    : namedStart ?? linkedStart ?? randomStart;
  const [slon, slat] = initialStart;
  // The pipeline's local metres: a transverse Mercator centred on the area.
  // (Past the map's edge too, where the countryside is made: once its file is open.)
  await world.country?.opened;
  const there = proj4('EPSG:4326', `+proj=tmerc +lat_0=${lat0} +lon_0=${lon0} +k=1 +x_0=0 +y_0=0 +ellps=WGS84 +units=m`, [slon, slat]);
  const [sx, sy] = inside(slon, slat) || world.hasAt(there[0], there[1]) ? there : [0, 0];
  // (Nobody parks at a bus stop: known before the first tiles park their cars.)
  world.noParking = busStopZones((await busLines).lines);
  // (Nor on the pavement where a café puts its tables out.)
  const terraces = new Terraces(scene, AREA);
  await terraces.loaded;
  world.terrace = (x, y) => terraces.near(x, y);
  loadStage('streets');
  status('Building the streets…');
  // (The view at the start is about 85 m across; what's beyond is loaded but not yet drawn.)
  await world.loadNow(sx, sy, 380, 85 + world.drawBeyond, (done, total) => loading?.count(done, total));
  loadStage('setup');
  // You stand at the spot on a street nearest to that point (a named street, if one is close).
  const streetNear = (sx: number, sy: number) => {
    let edge = drive.edges[0], at = 0, best = Infinity;
    for (const e of drive.edges) {
      for (let d = 0; d <= e.path.length; d += 3) {
        const p = e.path.at(d), far = Math.hypot(p.x - sx, p.y - sy) + (e.name ? 0 : 60);
        if (far < best) { edge = e; at = d; best = far; }
      }
    }
    return { edge, q: edge.path.at(at) };
  };

  // Up Petřín and down again (E at a station).
  const funicular = new Funicular(index.rails, scene, {
    clock,
    terrain: (x, y) => (world.loaded.has(world.keyAt(x, y)) ? world.terrainAt(x, y) : null),
    toLocal: (lon, lat) => (lon > w0 && lon < e0 && lat > s0 && lat < n0 ? proj4('EPSG:4326', `+proj=tmerc +lat_0=${lat0} +lon_0=${lon0} +k=1 +x_0=0 +y_0=0 +ellps=WGS84 +units=m`, [lon, lat]) as [number, number] : null),
  });
  // Across the river by ferry (E at a landing while the boat is in).
  const river = await riverData;
  const ferries = new Ferries(river.ferries, scene, {
    clock, day: () => season.day,
    water: (x, y) => (world.loaded.has(world.keyAt(x, y)) ? world.terrainAt(x, y, true) : null),
    ground: (x, y) => (world.loaded.has(world.keyAt(x, y)) ? world.terrainAt(x, y) : null),
  });
  const tramLines = (await lines).lines;
  const halts = await world.tramHalts;
  const trams = new Trams(tramLines, scene, { clock, rng: seeded });
  if (gpuBackend?.isWebGPUBackend) {
    trams.compileKey = () => `${graphics.describe()}/${postTarget()?.texture.uuid ?? 'canvas'}`;
    trams.compile = model => compileModel(model, compile => {
      const pipeline = (renderer as unknown as { drawingPipeline: { isCulled: (object: THREE.Object3D, camera: THREE.Camera) => boolean } }).drawingPipeline;
      const culled = pipeline.isCulled;
      pipeline.isCulled = () => false;
      try { return compile(); }
      finally { pipeline.isCulled = culled; }
    });
  }
  const ride = new TramRide(trams, world, $('ride'), new TrackNet(tramLines));
  const board = new StopBoard(trams, $('board'));
  // (On the pavement or the platform beside the track, once that tile has loaded.)
  const tramStops = new TramStops(trams, scene, {
    loaded: (x, y) => world.loaded.has(world.keyAt(x, y)), onRoad: (x, y) => !!crowd?.road?.(x, y), solid: (x, y) => grid.at(x, y) === 255,
  });
  // Down into the metro and up again at the station you picked (the police lose you),
  // or by train round the inner ring (they don't: the trains run in the open).
  const [metroLines, trainLines] = await Promise.all([metroData, trainData]);
  let railMetres = 0;
  const metro = new Metro({ lines: [...metroLines.lines, ...trainLines.lines], transfers: trainLines.transfers }, scene, $('metro'), {
    clock,
    inMap: (x, y) => world.available.has(world.keyAt(x, y)),
    ready: (x, y) => { const k = world.keyAt(x, y); return !world.available.has(k) || world.loaded.has(k); },
    terrain: (x, y) => world.terrainAt(x, y),
    surface: (who, x, y) => world.railGroundFor(who, x, y),
    standAt: (x, y) => nearestWalkable(grid, x, y, 30),
    onArrive: async (x, y, name, byTrain) => {
      railMetres += Math.hypot(walker.x - x, walker.y - y);
      await teleportTo(x, y);
      if (!byTrain) police.forgive();
      police.seen = false;
      telemetry.did(byTrain ? 'travelled by train' : 'travelled by metro');
      walker.mesh.visible = true;
      showBanner(name);
      if (metro.dodging && Math.random() < CHECK_METRO) inspector.start('street', walker.x, walker.y);
      metro.dodging = false;
    },
    onStation: (name) => showBanner(name),
    fares: { valid: () => wallet.hasTicket(clock.t), afford: (k) => wallet.has(k.price), buy: (k) => wallet.buyTicket(clock.t, k) },
  });
  const footfall = await footfallLoad;
  Object.assign(WARDROBE, { cold: season.cold, warm: season.shares().summer });
  // The crowd's buffers have room for at least double the usual crowd, or the saved Custom
  // crowd where that's more (up to MOST_FACTOR); past that the settings ask for a reload.
  graphics.crowdRoom = Math.max(2, Math.min(MOST_FACTOR, Math.ceil(graphics.custom?.crowd ?? 1)));
  crowd = new Crowd(walk, grid, scene, seeded, PEOPLE * graphics.crowdRoom, kit);
  crowd.footfall = footfall;
  // The carriageways, parking bays and the trams' own bed: walkers keep to the pavement
  // beside a street they walk along.
  crowd.road = carriageways((x, y) => world.tileAt(x, y), (tile) => ({ box: tile.box,
    polys: [...tile.roads, ...(tile.source.t.areas.parking ?? []), ...(tile.source.t.roads.trambed ?? [])] }));
  // Past the map's edge nobody counted the people: a little busier where houses stand.
  footfall.beyond = (x, y) => (world.builtUp.get(world.keyAt(x, y)) ?? 0) * BUILT_UP_BUSY;
  ride.passengers = new Passengers(trams, () => crowd, seeded);
  ride.passengers.waitFor = (v) => stopWaiting.boarding(v);
  const traffic = new Traffic(drive, scene, seeded, trafficWanted(clock.t));
  traffic.signals = signals;
  const busData = await busLines;
  traffic.busLines = busData.lines;
  const busPilot = new BusPilot(busData.pilot);
  traffic.scheduled227 = busPilot.trips.length > 0;
  const pavementDrivers = new PavementDrivers(traffic, seeded);
  const carPool = new CarPool(scene);
  const bayMarker = new BayMarker(scene,ground);
  const missionRack = new MissionRack(scene);
  const carOutline = new CarOutline(scene);
  // What the cars mirror (plan 037): the street of their kind of area, the riverbank where
  // there's water near (reflections.ts).
  const square = proj4('EPSG:4326', `+proj=tmerc +lat_0=${lat0} +lon_0=${lon0} +k=1 +x_0=0 +y_0=0 +ellps=WGS84 +units=m`, [14.4206, 50.0873]) as [number, number];
  setCentre(square[0], square[1]);
  const NEAR_WATER: [number, number][] = [[0, 0], [40, 0], [-40, 0], [0, 40], [0, -40]];
  carPool.area = (x, y) => kindAt(x, y, districts.at(x, y)?.name ?? null, NEAR_WATER.some(([dx, dy]) => !!world.waterAt(x + dx, y + dy)));
  loadStrips();
  const skids = new Skids(scene);
  const steerGuide = new SteerGuide(scene);
  let held: Held | null = null; // the heading the stick asks of your car, for the guide
  const spray = new Spray(scene, weatherFx.tint);
  const water = new Water(scene, weatherFx.tint);
  const beacons = new Beacons(scene);
  const birds = new Birds(scene);
  const localProjection = `+proj=tmerc +lat_0=${lat0} +lon_0=${lon0} +k=1 +x_0=0 +y_0=0 +ellps=WGS84 +units=m`;
  const farmersMarkets = anywhere ? null : new FarmersMarkets(scene, (lon, lat) =>
    proj4('EPSG:4326', localProjection, [lon, lat]) as [number, number], world);
  const birdsView = {
    x: 0, y: 0, radius: 0, height: 0, dark: 0, rain: 0, snow: 0,
    ground: (x: number, y: number) => world.heightAt(x, y), water: (x: number, y: number) => !!world.waterAt(x, y),
    open: (x: number, y: number) => grid.at(x, y) === 0 && !world.onRoad(x, y) && !world.waterAt(x, y),
    // What pigeons on the ground fly up from: you, and any car on the move.
    threat: (x: number, y: number): { x: number; y: number } | null => {
      const me = inCar || walker;
      if (!inHeli && Math.hypot(me.x - x, me.y - y) < (inCar ? BIRDS.car : BIRDS.shy)) return me;
      for (const c of carsNear(x, y, BIRDS.car)) if (Math.hypot(c.vx, c.vy) > 1.5) return c;
      return null;
    },
  };
  const terraceView = { x: 0, y: 0, radius: 0, day: 0, loaded: (x: number, y: number) => !!world.tileAt(x, y), open: birdsView.open, ground: birdsView.ground };
  // The emergency vehicles with their lights going, and what the lamps need each frame
  // besides the cars (the people in view stand in their light too, with a person's shape:
  // a negative half width, PERSON_SHAPED in lamps.ts).
  const flashing: Flashing<Car>[] = [];
  const lookAhead = new THREE.Vector3();
  const lightOpt: Parameters<Lamps['update']>[8] & object = {
    flashing, eye: camera.position,
    blocks: (put) => {
      const person = (p: { x: number; y: number; h: number; gz?: number; state?: string; down?: number }) => {
        if (offscreen(p.x, p.y)) return;
        const lying = p.state === 'down' || (p.down ?? 0) > 0;
        put(p.x, p.y, p.h, lying ? 0.8 : PERSON_HALF[0], lying ? -0.25 : -PERSON_HALF[1], p.gz ?? ground(p.x, p.y), lying ? 0.3 : 1.75);
      };
      crowd.people.forEach(person);
      police.officers.forEach(person);
      brigade.crew.forEach(person);
      refuse.walking.forEach(person);
      if (!inCar && !inHeli && !ride.on && !passenger()) person(walker);
    },
  };
  const cannon = new Cannon();
  let cannonHeld = false;
  // Boats on the river; the pedal boats round Slovanský ostrov, if it's in the area.
  const [ilon, ilat] = [14.4135, 50.0787];
  const islands = ilon > w0 && ilon < e0 && ilat > s0 && ilat < n0
    ? proj4('EPSG:4326', `+proj=tmerc +lat_0=${lat0} +lon_0=${lon0} +k=1 +x_0=0 +y_0=0 +ellps=WGS84 +units=m`, [ilon, ilat]) as [number, number]
    : null;
  const boats = new Boats(scene, world, islands, undefined, river.fairway);

  // ---- Player ------------------------------------------------------------
  const walker = new Walker(grid, kit, world, (helicopter) => showBanner(t(helicopter ? 'Back on dry land' : 'Back where you jumped after a splash')), (points) => hurt(points));
  walker.fig.avatarSeed = lifeSize.playerSeed;
  pickCharacter = (c) => { character = c; walker.fig.avatarSeed = lifeSize.playerSeed = c ?? anyone; };
  carPool.playerRider = walker.fig;
  lifeSize.footGround = (x,z) => walker.flight || walker.perch>.02 || walker.z>.02 || walker.down>0
    ? NaN : world.levelAt(x,-z,walker.level ?? 0);
  scene.add(walker.mesh);
  // A courier's bag you've picked up rides on your back.
  const bags = new Bags(scene, (x, y) => ground(x, y));
  walker.body.add(bags.back);
  // On the pavement beside that street, with a car waiting at the kerb and a bike ahead.
  const standAtStart = (sx: number, sy: number) => {
    const { edge, q } = streetNear(sx, sy);
    const side = (edge.kerb?.[0] ?? edge.width / 2) + 1.2;
    const [x, y] = nearestWalkable(grid, q.x + Math.sin(q.ang) * side, q.y - Math.cos(q.ang) * side);
    Object.assign(walker, { x, y, h: q.ang });
    walker.sync();
    // A car waiting at the kerb right next to the start.
    const car = new Car('hatch', seeded, q.x + Math.sin(q.ang) * (side - 2.3), q.y - Math.cos(q.ang) * (side - 2.3), q.ang);
    if (car.worldSamples().every(([x, y]) => grid.at(x, y) === 0)) {
      for (let i = loose.length - 1; i >= 0; i--) if (Math.hypot(loose[i].x - car.x, loose[i].y - car.y) < 6) loose.splice(i, 1);
      car.mode = 'loose';
      loose.push(car);
    }
    // And a bike a few steps ahead of you.
    const bike = new Car('bike', seeded, x + Math.cos(q.ang) * 3, y + Math.sin(q.ang) * 3, q.ang);
    if (bike.worldSamples().every(([x, y]) => grid.at(x, y) === 0)) loose.push(bike);
  };
  standAtStart(sx, sy);
  let inCar: Car | null = null, inHeli: Chopper | null = null;
  const choppers: Chopper[] = []; // helicopters you can fly
  let height = WALK_CAMERA_HEIGHT;
  let heightWanted = height; // where the camera is heading (zooming out, speeding up)
  const camPos = new THREE.Vector3(walker.x, 0, -walker.y);
  let camGround = ground(walker.x, walker.y, walker);
  const gait = new WalkingGait();
  const reduceMotion = matchMedia('(prefers-reduced-motion: reduce)');
  let gaitActive = false;
  let eyeAhead = .30; // metres in front of the player; comes in close to a wall
  let eyeH = 0; // the first-person view's height (developer panel), smoothed over kerbs
  // Where the vehicle was when you last turned the view: it swings back behind the vehicle
  // only once that has moved a couple of metres, so a view turned while standing stays put.
  let lookedFrom: { v: object; x: number; y: number } | null = null;
  // A tram you ride or drive, as the third-person camera follows it (main loop).
  const tramFollowed = { x: 0, y: 0, h: 0, vx: 0, vy: 0 };
  // The vehicle that view follows from behind, and the heading it looks along (lagging the vehicle's).
  let chased: { h: number } | null = null, chaseH = 0;
  // The chase camera and third person's camera over your shoulder (followCamera.ts); the
  // headset keeps the simpler chase above, as its view from a helicopter rides on it.
  const follow = new FollowCamera();
  // The big moments of your driving in slow motion, from the side (crashCam.ts).
  const crashCam = new CrashCam();
  const cinema = document.getElementById('cinema');
  let cutR = 0; // radius of the hole above a passage, under a bridge or down into a tunnel (see CUTAWAY)

  // First person: how far the city is loaded and drawn, and which way the view looks.
  const aboveAt = new THREE.Vector3();
  const STEP5 = THREE.MathUtils.degToRad(5), looking = new THREE.Vector3(), view = { h: 0, spread: 1 };
  const viewRadius = (h = height) => h * Math.tan(THREE.MathUtils.degToRad(camera.fov / 2)) * Math.hypot(1, camera.aspect) + 15;
  // The sun's shadow map covers only what is on screen: the view's rectangle from a
  // little below the lowest ground in it to 40 m above the highest (the roofs), as the
  // sun sees it. Its sides follow the screen's, and a low sun no longer spreads it over
  // ground far past the screen's top or bottom. Rounded out to 4 m so small changes
  // don't move it.
  const sunX = new THREE.Vector3(), sunY = new THREE.Vector3(), sunZ = new THREE.Vector3(), corner = new THREE.Vector3();
  // Heading-up camera (headingup.ts): which way the top of the screen points, as a ground vector
  // in three.js's axes (north-up is 0, 0, -1), eased so the map turns smoothly.
  let spin = Math.PI / 2; // (the vehicle's heading the top of the screen follows; π/2 is north)
  const screenUp = new THREE.Vector3(0, 0, -1);
  const fitShadow = () => {
    const sc = sun.shadow.camera;
    const sux = screenUp.x, suz = screenUp.z; // (and the screen's right is -suz, sux)
    sunZ.copy(sky.offset).normalize();
    sunX.set(1, 0, 0).addScaledVector(sunZ, -sunZ.x).normalize();
    sunY.crossVectors(sunZ, sunX);
    sc.up.copy(sunY); // (three.js aims the shadow camera at the target with this up)
    const tan = Math.tan(THREE.MathUtils.degToRad(camera.fov / 2));
    const hx = height * tan * camera.aspect, hz = height * tan;
    let low = Infinity, high = -Infinity;
    for (const sx of [-1, 0, 1]) for (const sz of [-1, 0, 1]) {
      const h = world.terrainAt(camPos.x + sx * hx * -suz + sz * hz * sux, -(camPos.z + sx * hx * sux + sz * hz * suz)) - camGround;
      low = Math.min(low, h); high = Math.max(high, h);
    }
    let l = Infinity, r = -Infinity, b = Infinity, t = -Infinity;
    for (const dy of [Math.min(0, low) - 5, Math.max(0, high) + 40]) {
      const d = Math.max(0, height - dy);
      for (const sx of [-1, 1]) for (const sz of [-1, 1]) {
        const cw = sx * d * tan * camera.aspect, ch = sz * d * tan;
        corner.set(cw * -suz + ch * sux, dy, cw * sux + ch * suz);
        const u = corner.dot(sunX), v = corner.dot(sunY);
        l = Math.min(l, u); r = Math.max(r, u); b = Math.min(b, v); t = Math.max(t, v);
      }
    }
    const out = (x: number, dir: number) => (dir < 0 ? Math.floor(x / 4) - 1 : Math.ceil(x / 4) + 1) * 4;
    l = out(l, -1); r = out(r, 1); b = out(b, -1); t = out(t, 1);
    if (sc.left !== l || sc.right !== r || sc.bottom !== b || sc.top !== t || sc.far !== 1400) {
      sc.left = l; sc.right = r; sc.bottom = b; sc.top = t;
      sc.far = 1400;
      sc.updateProjectionMatrix();
    }
  };
  const px = () => (inCar || inHeli || walker).x, py = () => (inCar || inHeli || walker).y;
  const offscreen = (x: number, y: number) => Math.hypot(x - camPos.x, y + camPos.z) > viewRadius();
  // Past the built map the roads are few and so are the cars: the city's count for the
  // hour, by how much street there is round you (streetShare; worked out twice a second).
  const pastMap = (x: number, y: number) => x < -index.origin[0] || y < -index.origin[1] || x > index.size[0] - index.origin[0] || y > index.size[1] - index.origin[1];
  let country = 1;
  const carsWanted = () => Math.round(trafficWanted(clock.t) * country * graphics.traffic);
  const edgesNear = (x: number, y: number, rMax: number) => world.around(x, y, rMax).flatMap((k) => world.driveBy.get(k) || []);
  const walkNear = (x: number, y: number, rMax: number) => world.around(x, y, rMax).flatMap((k) => world.walkBy.get(k) || []);

  const lifeSpots = (x: number, y: number, rMin: number) => (sx: number, sy: number) => {
    const d = Math.hypot(sx - x, sy - y);
    return d > rMin && d < LIFE_RADIUS && world.grid.at(sx, sy) !== 255;
  };
  for (let i = 0; i < BUSES; i++) traffic.buses(lifeSpots(walker.x, walker.y, 25), edgesNear(walker.x, walker.y, LIFE_RADIUS), BUSES);
  // Bus stops on the pavement, and riding a bus (src/busstops.ts).
  const busStops = new BusStops(traffic.busLines, {
    scene, traffic, edgesNear, offscreen, rng: seeded,
    solid: (x, y) => grid.at(x, y) === 255,
    loaded: (x, y) => world.loaded.has(world.keyAt(x, y)), onRoad: (x, y) => !!crowd!.road?.(x, y),
    send: (line, along) => {
      if (traffic.scheduled227 && line.ref === '227') return false;
      const p = line.path.at(along);
      return traffic.sendBus(line, along, (x, y) => offscreen(x, y) && lifeSpots(px(), py(), 25)(x, y), edgesNear(p.x, p.y, 60));
    },
  });
  let busStop: ReturnType<typeof busStops.at> | null = null;
  // People waiting at the bus and tram stops and the funicular's stations near you, getting
  // on and off (src/stopWaiting.ts). Each stop is described once, as it first comes near.
  const onCarriageway = (x: number, y: number) => !!crowd!.road?.(x, y);
  const waitStops: WaitStop[] = [], busWait = new Map<object, WaitStop>(), tramWait = new Map<object, WaitStop>();
  const funicularWait = funicularStops(funicular);
  // (The signs shown are those of the last frame drawn: after a jump, until the next one,
  // they're still the old place's, so the ones now far from the view are left out.)
  const nearStops = () => {
    waitStops.length = 0;
    const cx = camPos.x, cy = -camPos.z, r = viewRadius() + 60;
    const near = (s: { x: number; y: number }) => Math.abs(s.x - cx) < r && Math.abs(s.y - cy) < r;
    for (const s of busStops.shown) {
      if (!near(s)) continue;
      let w = busWait.get(s);
      if (!w) busWait.set(s, w = { kind: 'bus', x: s.x, y: s.y, ang: s.ang, name: s.name, refs: [...new Set(s.lines.map((l) => l.line.ref))], along: [-11, 2.5], out: [0.5, 3.2] });
      waitStops.push(w);
    }
    // (A tram is some 30 m long: people stand along more of the platform.)
    for (const s of tramStops.signs) {
      if (!s.shown || !near(s)) continue;
      let w = tramWait.get(s);
      if (!w) tramWait.set(s, w = { kind: 'tram', x: s.x, y: s.y, ang: s.ang, name: s.name, refs: [...new Set(s.routes.map((r) => r.ref))], along: [-22, 3], out: [0.4, 2.6] });
      waitStops.push(w);
    }
    for (const s of funicularWait) if (near(s)) waitStops.push(s);
    return waitStops;
  };
  const stopWaiting = new StopWaiting({
    crowd: () => crowd!, stops: nearStops, offscreen, rng: seeded,
    standing: (out) => {
      for (const a of traffic.agents) {
        const run = a.bus;
        if (run && !run.lost && run.dwell > 0) out.push(busStanding(a.car, run.line.ref, run.stop >= run.line.stops.length - 1, () => { run.dwell = Math.max(run.dwell, 2); }));
      }
      const cx = camPos.x, cy = -camPos.z, r = viewRadius() + 100;
      for (const v of trams.list) {
        const mid = v.parts[1];
        if (v.dwell > 0 && !v.driven && mid && Math.abs(mid.x - cx) < r && Math.abs(mid.y - cy) < r) out.push(tramStanding(v, true, () => { v.dwell = Math.max(v.dwell, 2); }));
      }
      // (The tram you drive: src/passengers.ts lets people off it.)
      const mine = ride.passengers?.vehicle;
      if (mine) out.push(tramStanding(mine, false, null));
      for (const c of funicular.cars) {
        if (c.stop === null || !c.line.open || !c.mesh.visible) continue;
        const s = funicularStanding(c, funicularWait);
        if (s) out.push(s);
      }
    },
    driving: () => inCar,
    // (Counted with those getting on the tram you drive, for its panel.)
    boarded: (key) => { if (ride.passengers && key === ride.passengers.vehicle) ride.passengers.on++; },
    busy: (x, y) => footfall.at(x, y), road: onCarriageway,
    // (The roads' busy hours stand in for the buses'.)
    demand: () => 0.15 + 0.85 * Math.sqrt(roadLoad(clock.t)),
  });
  // Guided tour groups round the sights (src/tours.ts), from about nine till seven, fewer
  // in heavy rain, and as many fewer as the crowd is on lower graphics settings.
  const tours = new Tours({
    crowd: () => crowd!, walk, offscreen, road: onCarriageway, far: LIFE_RADIUS, rng: seeded,
    toLocal: (lon, lat) => proj4('EPSG:4326', `+proj=tmerc +lat_0=${lat0} +lon_0=${lon0} +k=1 +x_0=0 +y_0=0 +ellps=WGS84 +units=m`, [lon, lat]) as [number, number],
    player: () => ({ x: px(), y: py() }),
    share: () => {
      const h = (clock.t % 86400) / 3600;
      return clamp((h - 8.5) / 1.5, 0, 1) * clamp((20 - h) / 1.5, 0, 1) * (weather.now.rain > 0.5 ? 0.4 : 1) * graphics.crowd;
    },
  });
  // Customers at the Christmas markets' stalls (src/marketCustomers.ts): in the festive
  // weeks, from ten till ten, fewer in heavy rain and on lower graphics settings.
  const marketCustomers = new MarketCustomers({
    crowd: () => crowd!, markets: () => world.christmasTrees, offscreen, rng: seeded,
    near: (x, y) => Math.hypot(x - camPos.x, y + camPos.z) < viewRadius() + 60,
    share: () => {
      const h = (clock.t % 86400) / 3600;
      return season.festive * clamp((h - 9.5) / 1, 0, 1) * clamp((22 - h) / 1, 0, 1) * (weather.now.rain > 0.5 ? 0.5 : 1) * graphics.crowd;
    },
  });
  const busTimetables = new Map<number, BusDepartures | null>();
  const timetable = (platform: string | undefined) => {
    if (!platform) return undefined;
    const shard = busTimetableShard(platform);
    if (!busData.timetables.has(shard)) return undefined;
    if (!busTimetables.has(shard)) {
      busTimetables.set(shard, null);
      void fetch(dataUrl(AREA, `bus-timetable-${shard}.json`))
        .then(async (r) => {
          if (!r.ok) throw new Error(`Bus timetable request failed: ${r.status}`);
          busTimetables.set(shard, await r.json());
        })
        .catch(() => window.setTimeout(() => busTimetables.delete(shard), 30_000));
    }
    return busTimetables.get(shard) ?? undefined;
  };
  board.buses = (x, y, dt) => {
    const s = busStop = busStops.at(x, y, busStop);
    if (!s) return null;
    const { line, i } = s.lines[0];
    const platform = line.stops[i][2];
    return { name: s.name, rows: busStops.due(s, dt, clock.t), scheduled: scheduledBuses(timetable(platform), platform, clock.t) };
  };
  const busRide = new BusRide(traffic, world, $('busride'), FAST);
  // On a bus or in a taxi, a passenger.
  const passenger = () => taxi.riding || busRide.on;
  // (Getting off while the inspector waits for your answer is running from them.)
  const leaveBus = () => {
    busRide.leave(walker, (x, y) => nearestWalkable(grid, x, y));
    pid.leave();
    if (inspector.phase === 'decide') inspector.run(walker.x, walker.y, walker.h);
  };
  const firstTrafficEdges = edgesNear(walker.x, walker.y, LIFE_RADIUS);
  const firstTrafficSampler = traffic.prepareSpawn(firstTrafficEdges);
  for (let i = Math.round(trafficWanted(clock.t) * graphics.traffic); i > 0; i--) traffic.spawn(lifeSpots(walker.x, walker.y, 25), firstTrafficEdges, null, firstTrafficSampler);
  // How many people are about: CROWD a metre along each footpath around you, times
  // how strongly it draws people, so a busy street adds its own crowd (Karlův most,
  // Anděl) rather than sharing out a fixed number. At most PEOPLE. The graphics' crowd (half
  // on Lowest, a quarter to double on Custom) scales only what's beyond CROWD_FLOOR: a
  // quiet street keeps its few people, who cost little (about 3.5 µs each a frame), and the
  // busy places, where the cost is, thin out or fill up.
  const peopleWanted = () => {
    let draw = 0;
    for (const e of walkNear(px(), py(), LIFE_RADIUS)) {
      const [x, y] = e.pts[e.pts.length >> 1];
      if (Math.hypot(x - px(), y - py()) < LIFE_RADIUS) draw += e.path.length * footfall.pull(e);
    }
    // Past the map the few who are about anyway are a village's: all of them where a
    // twelfth of the ground is built on, a tenth of them among fields and woods.
    let few = FEW_PEOPLE;
    if (pastMap(px(), py())) {
      const tiles = world.around(px(), py(), LIFE_RADIUS);
      few *= clamp(tiles.reduce((sum, k) => sum + (world.builtUp.get(k) ?? 0), 0) / (tiles.length || 1) / VILLAGE_BUILT, 0.1, 1);
    }
    const usual = Math.min(PEOPLE, few + CROWD * draw);
    return Math.round(Math.min(usual, CROWD_FLOOR) + Math.max(0, usual - CROWD_FLOOR) * Math.min(graphics.crowd, graphics.crowdRoom));
  };
  const spawnWork = { peoplePasses: 0, peopleWeights: 0, peoplePicks: 0, peoplePrepareMs: 0 };
  // People who wander too far are moved to just outside the view, so they walk into it.
  // Where it's getting quieter some go home, out of sight; where it's getting busier
  // more turn up. `onlyFar` false: everyone at once, anywhere around you.
  const scatterPeople = (onlyFar: boolean) => {
    const edges = walkNear(px(), py(), onlyFar ? Math.min(LIFE_RADIUS, viewRadius() + 90) : LIFE_RADIUS * 0.6);
    if (!edges.length) return;
    const prepareStart = performance.now();
    const sampler = preparePeople(edges, (e) => e.path.length * footfall.pull(e));
    spawnWork.peoplePasses++;
    spawnWork.peopleWeights += edges.length;
    spawnWork.peoplePrepareMs += performance.now() - prepareStart;
    const ok = onlyFar ? offscreen : null, most = onlyFar ? 20 : Infinity, want = peopleWanted();
    for (let k = crowd.people.length - 1, n = 0; k >= 0 && crowd.people.length > want && n < most; k--) {
      const p = crowd.people[k];
      if (p.state === 'walk' && !p.kept && (!onlyFar || offscreen(p.x, p.y))) { crowd.retire(p); n++; }
    }
    for (const p of crowd.people) {
      // (Not those waiting at a bus stop or with a tour group round you, even when everyone
      // else is put out afresh.)
      if (p.kept || ((onlyFar || p.state === 'hold') && Math.hypot(p.x - px(), p.y - py()) < LIFE_RADIUS)) continue;
      spawnWork.peoplePicks++;
      const at = pickPerson(sampler, seeded, ok);
      if (!at) continue;
      Object.assign(p, { ...at, state: 'walk', vx: 0, vy: 0 });
      crowd.place(p);
    }
    for (let n = 0; crowd.people.length < want && n < most; n++) {
      spawnWork.peoplePicks++;
      const at = pickPerson(sampler, seeded, ok);
      if (!at) break;
      crowd.add(at);
    }
  };
  scatterPeople(false);

  // Shared bikes at their stations (src/bikeshare.ts), stood there as you come near.
  const bikeShare = new BikeShare(AREA);
  const bikeWorld = {
    loose, seeded, walkNear, free: (x: number, y: number) => grid.at(x, y) === 0, loaded: (x: number, y: number) => grid.at(x, y) !== 255,
    onRoad: (x: number, y: number) => world.onRoad(x, y),
    standAt: (x: number, y: number) => nearestWalkable(grid, x, y, 20),
  };

  // Bikes and motorbikes left on the pavements around you, topped up out of sight as you
  // move (far ones go with the rest of the loose cars).
  const parkTwoWheelers = (onlyOffscreen: boolean) => {
    let n = loose.filter((c) => c.two && Math.hypot(c.x - px(), c.y - py()) < LIFE_RADIUS).length;
    const edges = n < PARKED_TWO ? walkNear(px(), py(), LIFE_RADIUS * 0.8) : [];
    for (let t = 0; t < 30 && n < PARKED_TWO && edges.length; t++) {
      const e = edges[Math.floor(seeded() * edges.length)], q = e.path.at(seeded() * e.path.length);
      const off = (e.side || 1.4) * (seeded() < 0.5 ? 1 : -1);
      const x = q.x + Math.sin(q.ang) * off, y = q.y - Math.cos(q.ang) * off;
      if (onlyOffscreen && !offscreen(x, y)) continue;
      if (loose.some((c) => Math.abs(c.x - x) < 4 && Math.abs(c.y - y) < 4)) continue;
      const c = new Car(seeded() < 0.6 ? 'bike' : 'moto', seeded, x, y, q.ang + (seeded() < 0.5 ? Math.PI : 0));
      if (!canParkTwoWheeler(c, bikeWorld)) continue;
      loose.push(c);
      n++;
    }
  };
  parkTwoWheelers(false);

  // Busted: out of the car (the police keep it), and a moment before you can move again.
  const stats = { knocked: 0, wrecked: 0, busted: 0, wasted: 0 };
  let frozen = 0;
  // (`tackled`: brought down on foot by an officer's dive, src/police.ts.)
  const busted = (by?: Officer, tackled = false) => {
    if (frozen > 0 || testkit?.unarrested) return;
    missions.onBusted();
    getIn.cancel();
    if (inHeli) enterOrExit();
    // Out of a car through its door, an officer's hand on your collar; off a bike at once.
    let car: Car | null = null;
    if (inCar) {
      kept = inCar;
      if (inCar.two) enterOrExit();
      else {
        car = inCar;
        Object.assign(walker, { x: car.x, y: car.y, _tx: car.x, _ty: car.y, level: world.track(car), gz: car.gz });
      }
    }
    inspector.reset();
    let text = t('Busted');
    if (inspector.owed) {
      text = t('Busted · fine for riding without a ticket: {fine}', { fine: kc(wallet.take(inspector.owed, 'fine')) });
      inspector.owed = 0;
    }
    stats.busted++;
    telemetry.did('arrested');
    // Not a jump: the banner comes up as the handcuffs go on, you're walked to the police
    // car, the screen fades out, you're taken to the station, and it fades back in.
    frozen = Infinity;
    arrest.begin(by ?? null, car, tackled && !car);
    showBanner(text, true);
  };
  // What you were driving when you were caught: gone when you come out.
  let kept: Car | null = null;
  const arrest = new Arrest({
    walker,
    hold: (on) => { police.arresting = on; },
    leave: (car, at) => leaveCar(car, at),
    fade: (on) => $('fade').classList.toggle('on', on),
    taken: () => {
      // Three stars or more: the prison in Pankrác (if the map reaches that far), else the station in Bartolomějská.
      const cell = police.stars >= 3 && inMap(PRISON.lon, PRISON.lat) ? PRISON : STATION;
      // You come out of the cell on foot, whatever you got into on the way (the move
      // below would take it along).
      getIn.cancel();
      if (inCar || inHeli) enterOrExit();
      if (kept && loose.includes(kept)) loose.splice(loose.indexOf(kept), 1);
      kept = null;
      police.forgive();
      clock.advance((3 + seeded() * 5) * 3600); // hours in a cell
      if (inMap(cell.lon, cell.lat)) moved = releaseAt(cell);
    },
    done: () => { frozen = 0.3; },
  });
  const stepArrest = (dt: number) => arrest.update(dt);
  // Wasted: you drop where you are, and a few seconds later you come round outside the
  // nearest hospital, patched up and no longer wanted.
  const health = new Health(), tracers = new Tracers(scene);
  const releaseAt = async (exit: typeof STATION) => {
    await teleportTo(...dev.toLocal(exit.lon, exit.lat));
    walker.h = (90 - exit.heading) * Math.PI / 180;
    walker.sync();
  };
  let wastedT = 0;
  // The last move to a hospital or a cell (the test kit waits for it to finish).
  let moved: Promise<void> = Promise.resolve();
  const wasted = () => {
    missions.onWasted();
    if (funicular.me) { funicular.leave(); pid.leave(); }
    if (ferries.me) { ferries.leave(); pid.leave(); }
    if (busRide.on) leaveBus();
    boats.me = null;
    if (inHeli) {
      Object.assign(walker, { x: inHeli.x, y: inHeli.y, level: inHeli.level, gz: inHeli.z, _tx: inHeli.x, _ty: inHeli.y });
      inHeli = null;
      walker.sync();
    }
    if (inCar) enterOrExit();
    walker.mesh.visible = true;
    walker.knock((seeded() - 0.5) * 2, (seeded() - 0.5) * 2);
    walker.down = 99; // until you come round
    inspector.reset();
    inspector.owed = 0;
    police.forgive();
    stats.wasted++;
    telemetry.did('killed');
    frozen = 3.2;
    wastedT = 3;
    showBanner(t('Wasted'), true);
  };
  const comeRound = () => {
    const distance = (site: Spot) => Math.hypot(site.x - px(), site.y - py());
    const near = hospitals.slice().sort((a, b) => distance(a) - distance(b))[0];
    health.reset();
    clock.advance((4 + seeded() * 8) * 3600); // a night or a day in hospital
    walker.down = 0;
    walker.anim.play('idle', true);
    if (near) moved = releaseAt(near);
  };
  let testkit: Testkit | null = null;
  let photo: ReturnType<typeof setupPhoto> | null = null;
  const hurt = (points: number) => { if (!testkit?.unhurt && wastedT <= 0 && health.hurt(points)) wasted(); };
  const police = new Police({
    scene, drive, traffic, grid, height: ground, rng: seeded, edgesNear, walk, walkNear, offscreen, onBusted: busted, kit,
    trackNear: (x, y, r) => trams.trackNear(x, y, r),
    // Victims still know what happened after being knocked down or pulled from a car.
    // The normal phone delay gives them time to get their bearings before reporting it.
    onlookers: (x, y, r) => crowd.people.filter((p) => Math.abs(p.x - x) < r && Math.abs(p.y - y) < r).map((p) => [p.x, p.y] as [number, number]),
    // A shot is heard, seen and sends people running; one that hits you in a car mostly
    // hits the car.
    onShot: (from, to, hit) => {
      tracers.fire(from, to);
      // A stray bullet can hit someone on the pavement along its path.
      for (const p of crowd.people) {
        if (p.state === 'down') continue;
        const dx = to[0] - from[0], dy = to[1] - from[1], len2 = dx * dx + dy * dy || 1;
        const k = clamp(((p.x - from[0]) * dx + (p.y - from[1]) * dy) / len2, 0, 1);
        if (Math.hypot(from[0] + dx * k - p.x, from[1] + dy * k - p.y) < 0.8) crowd.knock(p, dx * 0.01, dy * 0.01, 2);
      }
      sound.shot(Math.hypot(from[0] - px(), from[1] - py()), from[0] - px(), from[1] - py());
      crowd.scare(from[0], from[1], 35);
      if (!hit) return;
      telemetry.did('shot by the police');
      // Carrying a pistol on foot, they shoot to kill: a hit does twice the harm.
      if (inCar) { inCar.damage += 6; hurt(inCar.two ? 10 : 3); } else { inHeli?.hit(6); hurt(inHeli ? 3 : gunOn() ? 22 : 10); }
      shake = Math.max(shake, 0.3);
    },
    // Officers on foot go round cars and trams (see obstacles below).
    bodyAt: (x, y, r, skip) => {
      for (const o of obstacles(x, y, r + 3)) {
        if (o.kind !== 'tram' && o.kind !== 'piece' && (!o.car || o.car === skip)) continue;
        if (Math.hypot(o.x - x, o.y - y) < o.r + r) return true;
      }
      return false;
    },
  });

  const inspector = new Inspector({
    scene, kit, grid, rng: seeded, wallet, bodyAt: (x, y, r, skip) => police.bodyAt(x, y, r, skip), offscreen,
    crime: (x, y) => police.crime('fareDodge', x, y),
    fined: (paid) => showBanner(paid < FINE
      ? t('Ticket inspection! You had no ticket, so they took all your money ({paid})', { paid: kc(paid) })
      : t('Ticket inspection! Fine for riding without a ticket: {fine}', { fine: kc(paid) }), true),
    banner: (text) => showBanner(text),
  });
  const allCars = () => [...loose, ...traffic.agents.map((a) => a.car), ...police.cars.map((p) => p.car), ...brigade.engines.map((e) => e.car), ...ambulances.rigs.map((r) => r.car)];
  // Your pistol (pistol.ts): the mouse button held over the map shoots where it points,
  // F (on foot) or the touch button straight ahead, at the nearest car roughly that way.
  // Nobody is ever hit; cars, trams and walls stop the bullets. Only with the pistol
  // handed out in the developer panel.
  let aimAt: { x: number; y: number } | null = null; // the mouse button is held, pointing here
  let lastAim: { x: number; y: number } | null = null; // where a click pointed that was let go before it fired
  let fireHeld = false;
  let pulled = false; // pressed since the last step: a click shorter than a frame still fires
  let gunCool = 0;
  setGun(gunOn(), false);
  const canShoot = () => gunOn() && wastedT <= 0 && frozen <= 0 && !arrest.active && !getIn.active && walker.down <= 0 && !inHeli && !ride.on
    && !boats.me && !funicular.me && !ferries.me && !passenger() && !metro.active && !dialog.active;
  const shoot = (h?: number): Hit | null => {
    const me = inCar || walker, cars = allCars();
    if (h === undefined) h = aimAt ? Math.atan2(aimAt.y - me.y, aimAt.x - me.x) : aimAssist(me.x, me.y, me.h, cars, inCar);
    if (!inCar) walker.h = h;
    const lx = Math.cos(h), ly = Math.sin(h);
    // From the hand on foot, out of the window in a car.
    const off = inCar ? inCar.spec.W / 2 + 0.2 : 0.5, sx = me.x + lx * off, sy = me.y + ly * off;
    const base = ground(me.x, me.y, inCar || walker), z = base + (inCar ? inCar.spec.H * 0.8 : 1.3);
    const hit = trace(sx, sy, h, { wall: (x, y) => !inCar && walker.onRoof ? world.rooftopAt(x, y) > z : grid.at(x, y) === 255, cars, helicopters: choppers, z, trams: trams.bodies(me.x, me.y, 80).flatMap((b) => b.circles.map(([x, y]) => ({ x, y, r: 1.25 }))), skip: inCar });
    tracers.fire([sx, sy, z], [hit.x, hit.y, hit.car ? base + hit.car.spec.H * 0.6 : z - 0.2]);
    sound.shot(0, 0);
    crowd.scare(sx, sy, 45);
    crowd.scare(hit.x, hit.y, 12);
    police.crime('gunfire', sx, sy);
    telemetry.did('fired a gun');
    hit.heli?.hit(DAMAGE);
    const c = hit.car;
    if (c) {
      strike(c, hit.x, hit.y);
      fires.blame(c);
      fires.check(c);
      if (c.type === 'police' || c.mode === 'police') police.crime('hitCop', c.x, c.y, c);
    }
    return hit;
  };
  const shootStep = (dt: number) => {
    gunCool = Math.max(0, gunCool - dt);
    const want = pulled || aimAt || (fireHeld && !inCar);
    if (!want || gunCool > 0) return;
    pulled = false;
    if (!canShoot()) return;
    gunCool = PACE;
    shoot(aimAt || !lastAim ? undefined : Math.atan2(lastAim.y - (inCar || walker).y, lastAim.x - (inCar || walker).x));
    lastAim = null;
  };
  const drawn: Car[] = []; // the cars drawn this frame
  // Getting out of something that's moving (the player's own doing) leaves you on the
  // ground, hurt in proportion to its speed.
  const JUMP_OUT = 4; // m/s: slower than this you step out
  const fallOut = (vx: number, vy: number) => {
    const speed = Math.hypot(vx, vy);
    if (speed < JUMP_OUT) return;
    telemetry.did('jumped from a moving vehicle');
    walker.knock(vx * 0.6, vy * 0.6);
    hurt(speed * 1.2);
    shake = Math.max(shake, 0.6);
  };
  // Off the tram onto the pavement beside it.
  const getOff = (jump = false) => {
    const v = ride.driving ? ride.v : null, sp = v ? v.speed : 0;
    const [x, y, h] = ride.leave();
    pid.leave();
    [walker.x, walker.y] = nearestWalkable(grid, x, y);
    Object.assign(walker, { h, vx: 0, vy: 0 });
    walker.mesh.visible = true;
    walker.sync();
    if (jump) fallOut(Math.cos(h) * sp, Math.sin(h) * sp);
    if (inspector.phase === 'decide') inspector.run(walker.x, walker.y, h);
  };
  // The same ticket before boarding at a machine, or during a ride.
  const buyTicket = (kind = TICKET) => {
    const aboard = pid.state === 'grace' || pid.state === 'dodging';
    if (!aboard && !canBuyAtMachine()) return;
    const price = kc(kind.price);
    const bought = aboard ? pid.buy(clock.t, kind) : wallet.buyTicket(clock.t, kind);
    if (bought) telemetry.count('tickets');
    showBanner(bought ? t('Ticket for {validity}: {price}', { validity: validity(kind.minutes), price }) : t('Not enough money for a ticket ({price})', { price }));
  };
  // Take the tram you're on: the driver gets out of the way and it's yours.
  const stealTram = () => {
    if (busRide.on && inspector.phase !== 'decide') {
      const c = busRide.a!.car;
      leaveBus();
      only = c;
      try { enterOrExit(); } finally { only = null; }
      return;
    }
    if (!ride.on || ride.driving || inspector.phase === 'decide') return;
    const p = ride.v!.parts[1], cab = ride.v!.parts[0], speed = ride.v!.speed;
    if (!ride.steal()) return;
    // The driver is out of the front door (the other side if there's a wall there) and
    // runs: off their feet first, if the tram was going.
    let ox = Math.sin(cab.ang), oy = -Math.cos(cab.ang);
    if (walker.blocked(cab.x + ox * 1.8, cab.y + oy * 1.8)) { ox = -ox; oy = -oy; }
    const driver = crowd.spawnAt(cab.x + ox * 1.8, cab.y + oy * 1.8, { shirt: '#9fb7cf', trousers: '#1f2a3d', skin: '#e3b99a', hair: '#3a2b20', sleeves: false });
    if (speed > 2) {
      crowd.knock(driver, Math.cos(cab.ang) * speed * 0.6 + ox * 2, Math.sin(cab.ang) * speed * 0.6 + oy * 2);
      driver.then = [ox * 5, oy * 5];
    } else Object.assign(driver, { state: 'flee', t: 3, vx: ox * 5, vy: oy * 5 });
    pid.leave(); // no fare, no inspector: you're the driver now
    police.crime('stealTram', p.x, p.y);
    showBanner(t('You took over the tram'));
  };
  // The horn (and a tram's bell), for as long as the key is down: people ahead step aside.
  let hornHeld = false, hornT = 0;
  const hornKind = (c: Car): HornKind => (c.two === 'bike' ? 'bike' : c.two === 'moto' ? 'moto' : c.spec.heavy ? 'heavy' : 'car');
  // Drivers held up by you toot at you.
  Car.onShut = (c) => sound.doorShut(Math.hypot(c.x - px(), c.y - py()), c.x - px(), c.y - py());
  // Crashes (src/impacts.ts: cars into walls, posts, fences, each other, trams, people).
  onCrash((e) => sound.crash(e, Math.hypot(e.x - px(), e.y - py()), e.x - px(), e.y - py(), !!inCar && (e.a === inCar || e.b === inCar)));
  traffic.onHonk = (c, long) => sound.toot(Math.hypot(c.x - px(), c.y - py()), c.x - px(), hornKind(c), long, c.y - py());
  const honk = (on: boolean) => {
    if (ride.driving) {
      if (on) { ride.drive!.ring(); hornT = 0; hornHeld = true; } else hornHeld = false;
      return;
    }
    if (inCar && !inHeli) {
      hornHeld = on;
      hornT = 0;
      sound.horn(on, hornKind(inCar));
      if (on) haptic('tick');
      return;
    }
    hornHeld = false;
    sound.horn(false);
  };
  // Whoever is walking about in front of you (of the car, or along the track) hurries off.
  const scareAhead = () => {
    const f = ride.driving ? ride.v!.parts[0] : inCar;
    if (!f) return;
    const h = 'ang' in f ? f.ang : f.h, reach = ride.driving ? 14 : 8;
    crowd.scare(f.x + Math.cos(h) * reach, f.y + Math.sin(h) * reach, ride.driving ? 10 : 8);
  };
  const pressB = () => { if (inspector.phase === 'decide') inspector.pay(); else buyTicket(); };
  // Out of the car you're driving, to `at` (or beside it, wherever there's room).
  const leaveCar = (c: Car, at?: Point2) => {
    const lx = -Math.sin(c.h), ly = Math.cos(c.h);
    Object.assign(walker, { x: c.x, y: c.y, _tx: c.x, _ty: c.y, level: world.track(c), gz: c.gz });
    let spot = at ?? null;
    for (const s of spot ? [] : [1, -1]) {
      const x = c.x + lx * s * (c.spec.W / 2 + 0.8), y = c.y + ly * s * (c.spec.W / 2 + 0.8);
      if (!walker.blocked(x, y)) { spot = [x, y]; break; }
    }
    [walker.x, walker.y] = spot || (walker.level ? [c.x, c.y] : nearestWalkable(grid, c.x, c.y));
    walker.h = c.h;
    c.mode = 'loose';
    c.suspension = undefined;
    c.treeEscape = undefined;
    c.rider = null;
    c.setBox(); // (the bag you carry goes back on your back)
    loose.push(c);
    if (c.share) {
      bikeShare.charge(clock.t, (n) => wallet.take(n, 'shared bike'));
      const done = bikeShare.leave(c, clock.t);
      if (done) showBanner(t('{name}: returned after {minutes} min, {price} in all', { name: done.system.name, minutes: String(Math.max(1, Math.round(done.seconds / 60))), price: kc(done.paid) }));
    }
    inCar = null;
    walker.mesh.visible = true;
    walker.sync();
  };
  // Into the seat: the car is yours to drive.
  const takeSeat = (best: Car) => {
    if (loose.includes(best)) {
      loose.splice(loose.indexOf(best), 1);
      tileCars.delete(best); // it's yours now: it stays when its tile unloads
    }
    best.mode = 'player';
    if (best.tipped) {
      best.tipped = undefined;
      best.lean = 0;
    }
    // (A car taken from its driver also counts as the crime, in police.ts.)
    telemetry.did(`drove: ${VEHICLE_NAMES[best.type]?.toLowerCase() ?? 'car'}`);
    if (best.share) telemetry.did('rented a shared bike');
    inCar = best;
    if (best.variant) showBanner(variantName(best.variant), false, true); // always the small card, so it sits the same under a district title
    walker.perch = 0;
    walker.mesh.visible = false;
  };
  // Whoever was driving the car you're taking, waiting for the door to open on them.
  let evicting: ((pulled: boolean) => boolean) | null = null;
  const getIn = new GetIn({
    walker,
    evict: (_car, pulled) => { const shared = evicting?.(pulled); evicting = null; return shared; },
    seated: (car) => { evicting?.(false); evicting = null; takeSeat(car); },
    left: (car, at) => leaveCar(car, at),
  });
  // `quick`: at once, as the game's own moves and the tests want it. The player's key
  // (`interact`) goes through the car's door instead, when there is one to use.
  // (`only`, for the test kit: into this car and nothing else that E could mean here.)
  let only: Car | null = null;
  const handlingFurniture = () => missions.run?.moving?.held;
  const enterOrExit = (quick = true) => {
    if (handlingFurniture()) return;
    if (walker.flight) return;
    if (getIn.active) {
      if (!quick && getIn.walking) getIn.cancel();
      if (!quick) return;
      getIn.cancel();
    }
    // In a taxi: out here, and into the one waiting for you.
    if (taxi.riding) { taxi.leave(); return; }
    // On a bus: off now while it stands at a stop, else at the next one. Onto one standing at a stop.
    if (busRide.on) { if (busRide.canLeave()) leaveBus(); else busRide.off = true; return; }
    const bus = !only && !inCar && !inHeli && !ride.on && !boats.me && !funicular.me && !ferries.me ? busRide.boardable(walker.x, walker.y) : null;
    if (bus && !walker.onRoof) { busRide.board(bus, walker); pid.board(clock.t); return; }
    if (!only && !inCar && !inHeli && !ride.on && !boats.me && !funicular.me && !ferries.me && !walker.onRoof && taxi.enter()) return;
    // On the funicular: off beside it, when it stands at a station.
    if (funicular.me) {
      const c = funicular.me;
      if (c.stop === null) return;
      const lx = -Math.sin(c.h), ly = Math.cos(c.h);
      const side = [1, -1].map((k) => [c.x + lx * k * 2.8, c.y + ly * k * 2.8] as [number, number]).find(([x, y]) => !walker.blocked(x, y));
      const [x, y] = side || nearestWalkable(grid, c.x, c.y);
      funicular.leave();
      pid.leave();
      street = null; // the street here, not the line's name
      $('street').textContent = '';
      Object.assign(walker, { x, y, h: c.h, vx: 0, vy: 0 });
      walker.mesh.visible = true;
      walker.sync();
      if (inspector.phase === 'decide') inspector.run(x, y, c.h);
      return;
    }
    // On a ferry: off onto the bank, when it lies at a landing.
    if (ferries.me) {
      const f = ferries.me, landing = ferries.landing(f);
      if (!landing) return;
      const [x, y] = ferries.ashore(landing, (ax, ay) => nearestWalkable(grid, ax, ay, 30));
      ferries.leave();
      pid.leave();
      Object.assign(walker, { x, y, h: f.h, vx: 0, vy: 0, level: 0, gz: world.terrainAt(x, y) });
      walker.mesh.visible = true;
      walker.sync();
      if (inspector.phase === 'decide') inspector.run(x, y, f.h);
      return;
    }
    // On a tram: off at this stop (or here, if it's stuck), or at the next one.
    if (ride.on) {
      if (ride.canLeave()) getOff(true);
      else ride.requestStop();
      return;
    }
    // Out of a pedal boat onto the bank, when it's beside one.
    if (boats.me) {
      const b = boats.me, bank = boats.landing(b);
      if (!bank) return;
      const [x, y] = bank;
      boats.me = null;
      Object.assign(walker, { x, y, h: b.h, vx: 0, vy: 0, level: 0, gz: world.terrainAt(x, y) });
      walker.mesh.visible = true;
      walker.sync();
      return;
    }
    if (inHeli) {
      const c = inHeli;
      if (!c.landed) {
        if (c.canBailOut) {
          walker.jumpFromHelicopter(c);
          inHeli = null;
        }
        return;
      }
      // Out onto what it landed on (a bridge's deck, not the ground under it).
      const level = c.level, lx = -Math.sin(c.h), ly = Math.cos(c.h);
      Object.assign(walker, { x: c.x, y: c.y, _tx: c.x, _ty: c.y, level, gz: c.z });
      const side = [1, -1].map((k) => [c.x + lx * k * 3, c.y + ly * k * 3] as [number, number]).find(([x, y]) => !walker.blocked(x, y));
      [walker.x, walker.y] = side || (level ? [c.x, c.y] : nearestWalkable(grid, c.x + lx * 3, c.y + ly * 3));
      walker.h = c.h;
      inHeli = null;
      walker.mesh.visible = true;
      walker.sync();
      return;
    }
    if (!inCar) {
      const heli = only ? undefined : choppers.find((c) => Math.hypot(c.x - walker.x, c.y - walker.y) < 4 && Math.abs(c.z - walker.mesh.position.y) < 2.5 && c.landed);
      if (heli) {
        inHeli = heli;
        telemetry.did('flew a helicopter');
        walker.mesh.visible = false;
        return;
      }
    }
    if (inCar) {
      const c = inCar;
      // Out onto what the car is on (a bridge's deck, not the ground under it).
      Object.assign(walker, { x: c.x, y: c.y, _tx: c.x, _ty: c.y, level: world.track(c), gz: c.gz });
      // Through the door (leaveCar follows, once it's open), or straight out.
      // (Out of one on its side or roof you climb, with no door to open.)
      if (!quick && !c.overturned && getIn.exit(c)) return;
      const vx = c.vx, vy = c.vy;
      leaveCar(c);
      if (!quick) fallOut(vx, vy);
      return;
    }
    if (walker.onRoof) return;
    const boat = only ? null : boats.near(walker.x, walker.y, world.groundFor(walker, walker.x, walker.y) + walker.z + walker.perch);
    if (boat) {
      boats.me = boat;
      telemetry.did('took a pedal boat');
      walker.mesh.visible = false;
      return;
    }
    const cabin = only ? null : funicular.near(walker.x, walker.y);
    if (cabin) {
      funicular.board(cabin);
      telemetry.did('rode the funicular');
      if (cabin.line.spec.ticket) pid.board(clock.t);
      walker.mesh.visible = false;
      return;
    }
    const ferry = only ? null : ferries.near(walker.x, walker.y);
    if (ferry) {
      ferries.board(ferry);
      telemetry.did('took a ferry');
      pid.board(clock.t);
      walker.mesh.visible = false;
      return;
    }
    const tram = only ? null : ride.boardable(walker.x, walker.y);
    if (tram) {
      ride.board(tram);
      telemetry.did('rode a tram');
      pid.board(clock.t);
      walker.mesh.visible = false;
      return;
    }
    const station = only ? null : metro.near(walker.x, walker.y);
    if (station) {
      metro.open(station);
      telemetry.did('went down into the metro');
      return;
    }
    let best = null, bestD = Infinity;
    for (const c of allCars()) {
      if (c.burnt || c.overturned || towing.isWreck(c) || apartOnFoot(c) || (only && c !== only)) continue;
      const d = c.gap(walker.x, walker.y);
      if (d < bestD) { bestD = d; best = c; }
    }
    // A bag lying within reach is picked up (unless a vehicle is closer); with one on your
    // back and nothing to get into, E puts it down. A bike or moped is measured to its
    // middle here: the bag its rider left lies right beside it, nearer than its side.
    const lying = !only && !bags.carried && bags.near(walker.x, walker.y);
    const toBest = best?.two ? Math.hypot(best.x - walker.x, best.y - walker.y) : bestD;
    if (lying && (!best || bestD > 1.8 || lying.d <= toBest)) {
      bags.take(lying.bag);
      telemetry.did("picked up a courier's bag");
      return;
    }
    if (!best || bestD > 1.8) {
      if (bags.carried) {
        bags.putDown(walker.x + Math.cos(walker.h) * 0.7, walker.y + Math.sin(walker.h) * 0.7, walker.h);
        telemetry.did("put down a courier's bag");
      }
      return;
    }
    if (best.share && !bikeShare.rent(best, clock.t, (n) => wallet.has(n))) {
      const sys = bikeShare.systems[best.share.system];
      showBanner(t('Not enough money for a bike ({price})', { price: kc(rentalCost(sys && bikeShare.planOf(sys), 0)) }));
      return;
    }
    if (best.share) bikeShare.charge(clock.t, (n) => wallet.take(n, 'shared bike'));
    const agent = traffic.agents.find((a) => a.car === best);
    const box = best.courier;
    // A car is got into through a door, when you can get to one.
    const door = quick || best.two ? null : getIn.door(best);
    // A police car: the officer in it gets out and comes after you.
    const cop = best.type === 'police';
    if (cop) police.take(best);
    const engine = brigade.take(best) || ambulances.take(best);
    refuse.take(best); // (its crew on the steps stay there)
    if (engine) police.crime('carjack', best.x, best.y);
    if (agent) traffic.release(agent);
    // The driver leaves the car and runs off: pulled out through their door by you (and
    // left on the ground beside it for a moment), or out by themselves. A rider is pushed
    // off on the side away from you (the other side if there's a wall there), knocked
    // down if the bike was going, and runs off once up again.
    const evict = (pulled: boolean) => {
      const car = best!, own = car.doors[0];
      car.entryDriver = false;
      let lx = -Math.sin(car.h), ly = Math.cos(car.h), off = 1.6, back = 0;
      if (car.two) {
        off = car.spec.W / 2 + 0.5;
        if ((walker.x - car.x) * lx + (walker.y - car.y) * ly > 0) { lx = -lx; ly = -ly; }
        if (walker.blocked(car.x + lx * off, car.y + ly * off)) { lx = -lx; ly = -ly; }
      } else if (door && own) {
        // Out of the driver's door: behind you if you pulled them, where you'd stand otherwise.
        off = car.spec.W / 2 + (pulled ? 1.25 : 0.6);
        back = (own.front + own.back) / 2 - (pulled ? 1.3 : 0.25);
      }
      const fx = Math.cos(car.h), fy = Math.sin(car.h);
      // The driver's side can be walled in or hemmed in by other things (you came in by the
      // passenger's door because of it, perhaps): then out on the other side, a little
      // behind where you stand, rather than inside a wall.
      if (!car.two && walker.blocked(car.x + lx * off + fx * back, car.y + ly * off + fy * back)) {
        lx = -lx;
        ly = -ly;
        if (door) back -= 1.1;
      }
      const p = crowd.spawnAt(car.x + lx * off + fx * back, car.y + ly * off + fy * back, car.rider || undefined);
      const held = door && getIn.active && !car.two ? carPool.driverAtDoor(car) : null;
      const side=lx*(-Math.sin(car.h))+ly*Math.cos(car.h)>0 ? 1 : -1;
      if (held) {
        const opening=car.doors.find(d=>d.n<=2 && d.side===side) ?? door!;
        const [x,y]=car.beside(opening,.06);
        p.anim.driverDonor=held.donor;
        p.anim.driverExit=new DriverExit(held.seat,x,y,pulled);
      }
      // A courier leaves the bag behind, on the ground by the bike.
      if (box) bags.drop(car.x + lx * (car.spec.W / 2 + 0.35) - fx * 0.4, car.y + ly * (car.spec.W / 2 + 0.35) - fy * 0.4, box, car.h);
      if (car.two && car.speed > 2) {
        crowd.knock(p, car.vx * 0.7 + lx * 2, car.vy * 0.7 + ly * 2);
        p.then = [lx * 5, ly * 5];
      } else if (pulled) {
        crowd.knock(p, lx * 2.2 - fx * 1.6, ly * 2.2 - fy * 1.6);
        p.then = [lx * 4 - fx * 3, ly * 4 - fy * 3];
      } else Object.assign(p, { state: 'flee', t: 2, vx: lx * 5, vy: ly * 5 });
      police.crime('carjack', car.x, car.y);
      return door?.side===side;
    };
    const driver = (!!agent || best.entryDriver) && !cop;
    if (door) {
      // The car waits where it is (its driver still in it) until you're at the door.
      if (!loose.includes(best)) loose.push(best);
      best.mode = 'loose';
      evicting = driver ? evict : null;
      getIn.enter(best, door, driver);
      return;
    }
    if (driver) evict(false);
    if (best.two) {
      best.rider = walker.look;
      // A box already on it (a parked courier's bike): its bag is yours now. Carrying one, it rides the bike.
      if (box && !agent && !bags.carried) bags.carry(box);
      best.setBox(bags.carried ?? undefined);
    }
    takeSeat(best);
  };
  // Not while you're being arrested (or still coming round): your hands are up or cuffed.
  const interact = () => { if (!arrest.active && frozen <= 0 && !missions.exchange()) enterOrExit(false); };

  // Keep a knocked-down bike on its side until someone picks it up.
  const tipBike = (c: Car, dx: number, dy: number) => {
    if (!c.two || c.tipped) return;
    const across = dy * Math.cos(c.h) - dx * Math.sin(c.h);
    c.tipped = (Math.abs(across) > 0.01 ? across : c.lean) < 0 ? -1 : 1;
  };

  // A hard knock on a bike or motorbike throws you off it; so does riding it badly
  // (twoWheel.ts): sliding out in a bend or on a kerb's edge, where you slide along the
  // road beside it, or braking over the bars, where you fly on over the front.
  const throwOff = (fall?: Fall) => {
    const c = inCar;
    if (!c) return;
    // (Fallen, the bike has already slowed: you go on at the speed you had.)
    const k = fall === 'over' ? 5 : fall ? 1.25 : 1, vx = c.vx * k, vy = c.vy * k;
    c.fell = undefined;
    telemetry.did(fall === 'over' ? 'went over the handlebars' : fall ? 'fell off a bike' : 'thrown off a bike');
    enterOrExit();
    if (inCar !== c) tipBike(c, vx, vy);
    hurt(Math.hypot(vx, vy) * (fall === 'slide' || fall === 'kerb' ? 0.8 : 1.5));
    walker.knock(vx * (fall === 'over' ? 0.8 : 0.6), vy * (fall === 'over' ? 0.8 : 0.6));
    if (!fall) { c.vx *= 0.4; c.vy *= 0.4; }
    shake = 0.8;
  };

  // Whoever rides a bike or moped that's been hit hard goes over the handlebars, to the side
  // away from the blow, and runs once up again; a courier leaves the bag on the ground.
  const throwRider = (c: Car, vx: number, vy: number, hurt = 0) => {
    if (!c.two) return;
    tipBike(c, vx, vy);
    if (!c.rider) return;
    const off = c.spec.W / 2 + 0.5;
    let lx = -Math.sin(c.h), ly = Math.cos(c.h);
    if (vx * lx + vy * ly < 0) { lx = -lx; ly = -ly; }
    if (walker.blocked(c.x + lx * off, c.y + ly * off)) { lx = -lx; ly = -ly; }
    const p = crowd.spawnAt(c.x + lx * off, c.y + ly * off, c.rider);
    crowd.knock(p, vx * 0.7 + lx * 2, vy * 0.7 + ly * 2, hurt);
    p.then = [lx * 5, ly * 5];
    if (c.courier) bags.drop(c.x + lx * (c.spec.W / 2 + 0.35) - Math.cos(c.h) * 0.4, c.y + ly * (c.spec.W / 2 + 0.35) - Math.sin(c.h) * 0.4, c.courier, c.h);
    c.setBox();
    c.rider = null;
  };

  const backOnRoad = () => {
    if (!inCar) return;
    let best = null, bestD = Infinity, onto = null, station = 0;
    for (const e of edgesNear(inCar.x, inCar.y, 150)) {
      for (let s = 0; s < e.path.length; s += 3) {
        const p = e.path.at(s), d = Math.hypot(p.x - inCar.x, p.y - inCar.y);
        if (d < bestD) { bestD = d; best = p; onto = e; station = s; }
      }
    }
    if (!best || !onto) return;
    // The selected stretch can be on a different level from the rest of its road.
    Object.assign(inCar, { x: best.x, y: best.y, h: best.ang, vx: 0, vy: 0, w: 0, level: undefined, hint: roadHint(onto, station) });
  };

  // Jump anywhere in the area: load the tiles there first, then land on a pavement
  // (or on the road, if you're driving) and bring the traffic and people along.
  const teleportTo = async (x: number, y: number) => {
    walker.endFlight();
    walker.level = undefined; walker._tx = undefined;
    inspector.reset();
    if (ride.on) getOff();
    const who = inCar || inHeli || walker;
    Object.assign(who, { x, y, vx: 0, vy: 0 });
    if (inHeli) inHeli.z = Math.max(inHeli.z, ground(x, y) + 60);
    if (inCar) inCar.w = 0;
    camPos.set(x, 0, -y);
    await world.loadNow(x, y, 300, viewRadius() + world.drawBeyond, (done, total) => loading?.count(done, total));
    if (inCar) backOnRoad();
    else if (!inHeli) { [walker.x, walker.y] = nearestWalkable(grid, x, y, 150); walker.sync(); }
    for (const a of [...traffic.agents]) traffic.release(a);
    police.reset();
    brigade.reset();
    ambulances.reset();
    refuse.reset();
    fires.reset();
    scatterPeople(false);
    camPos.set(px(), 0, -py());
    camGround = ground(px(), py(), inHeli ? null : inCar || walker);
    street = null; // show the new street's name, not the old one
    $('street').textContent = '';
  };
  const taxi = new Taxis({
    scene, traffic, drive, world, el: $('taxi'), walker, edgesNear, offscreen, standAt: (x, y) => nearestWalkable(grid, x, y), banner: (t) => showBanner(t), wallet,
    toLocal: (lon, lat) => (lon > w0 && lon < e0 && lat > s0 && lat < n0 ? proj4('EPSG:4326', `+proj=tmerc +lat_0=${lat0} +lon_0=${lon0} +k=1 +x_0=0 +y_0=0 +ellps=WGS84 +units=m`, [lon, lat]) as [number, number] : null),
  });
  const assist = new LaneAssist(drive, (x, y, r) => edgesNear(x, y, r));
  let assisted = false;
  // Developer tools: a helicopter on the nearest open ground, facing the way you do.
  const heliSurface = (x: number, y: number, z: number) => {
    const surface = world.landingAt(x, y, z);
    if (!surface.level && world.waterAt(x, y)) return { ...surface, water: true, h: world.terrainAt(x, y, true) };
    return surface;
  };
  const addChopper = () => {
    const who = inCar || inHeli || walker;
    for (let r = 8; r < 80; r += 2) for (let a = 0; a < 12; a++) {
      const x = who.x + Math.cos(who.h + (a * Math.PI) / 6) * r, y = who.y + Math.sin(who.h + (a * Math.PI) / 6) * r;
      let open = true;
      for (let dx = -5; dx <= 5 && open; dx += 1) for (let dy = -5; dy <= 5 && open; dy += 1) open = grid.at(x + dx, y + dy) === 0;
      if (!open) continue;
      choppers.push(new Chopper(scene, grid, heliSurface, (x, y) => world.rooftopAt(x, y), x, y, who.h, inHeli ? inHeli.z : ground(who.x, who.y, who) + 1));
      return true;
    }
    return false;
  };
  // Developer tools: the nearest person on the pavement is left lying hurt (the ambulance comes).
  const hurtNearest = (grave = true) => {
    let best: Pedestrian | null = null, bestD = 80;
    for (const p of crowd.people) {
      const d = Math.hypot(p.x - px(), p.y - py());
      if (p.state !== 'walk' || d >= bestD) continue;
      best = p;
      bestD = d;
    }
    if (best) crowd.knock(best, 0.4, 0, grave ? 2 : 1);
    return best;
  };
  // Developer tools: the nearest car (not yours) is set on fire.
  const setFire = () => {
    let best: Car | null = null, bestD = 80;
    for (const c of allCars()) {
      const d = Math.hypot(c.x - px(), c.y - py());
      if (c === inCar || c.burnt || c.two === 'bike' || c.type === 'fire' || c.type === 'ambulance' || d >= bestD) continue;
      best = c;
      bestD = d;
    }
    if (!best) return false;
    const ag = traffic.agents.find((a) => a.car === best);
    if (ag) { traffic.release(ag); best.mode = 'loose'; loose.push(best); }
    best.damage = 100;
    fires.check(best);
    return true;
  };
  const sound = new Sound();
  const earRight = new THREE.Vector3();
  const roomSample = { x: Infinity, y: Infinity, revision: -1, amount: 0, altitude: Infinity };
  const passageSound = () => {
    const { x, y } = walker, head = walker.mesh.position.y + 1.75;
    if (world.joined === roomSample.revision && Math.abs(head-roomSample.altitude) < .6 &&
        Math.hypot(x-roomSample.x, y-roomSample.y) < .65) return roomSample.amount;
    Object.assign(roomSample, { x, y, altitude: head, revision: world.joined, amount: 0 });
    if (world.passageAt(x,y) && world.rooftopAt(x,y) > head+.25) {
      let enclosed = 0;
      for (const [dx,dy] of [[3,0],[-3,0],[0,3],[0,-3]]) if (world.rooftopAt(x+dx,y+dy) > head+.25) enclosed++;
      roomSample.amount = .5 + enclosed * .125;
    }
    return roomSample.amount;
  };
  benchPause.onChange((paused) => sound.hold(paused));
  // What the ground under a car is made of, for its tyres: the OSM surface of the street
  // it's on, or the pavement off the streets.
  let surface: Surface = 'asphalt', surfaceT = 0;
  let busy = 0.5, road = 0, busyT = 0; // how busy the streets around you are and how near a big road, for the city's sound
  const surfaceUnder = (x: number, y: number): Surface => {
    let best: DriveEdge | null = null, bestD = Infinity;
    for (const e of edgesNear(x, y, 20)) {
      const d = project(e.path, x, y).d - e.width / 2 - Math.abs(e.laneOffset - e.middle);
      if (d < bestD) { bestD = d; best = e; }
    }
    return best && bestD < 1 ? surfaceOf(best.surface) : 'pavement';
  };
  const dev = setupDev({ area: AREA, index, teleport: teleportTo, position: () => [px(), py()], helicopter: addChopper, setFire, setHurt: () => !!hurtNearest(), backOnRoad,
    timeOfDay: () => clock.t % 86400, setTimeOfDay: (sec) => clock.advance(sec - clock.t % 86400), graphics,
    season: { day: () => season.day, set: (day) => season.set(day), label: () => season.label() },
    weather: { kinds: KINDS, get: () => (weather.fixed ? weather.kind : 'auto'), set: (k: Kind | 'auto') => { if (k === 'auto') weather.fixed = false; else weather.set(k, true); }, label: () => weather.name },
    reach: () => world.country?.box ?? null });
  world.facades.plates = new StreetPlates(names, (x, y) => districts.at(x, y)?.name ?? null,
    (x, y) => world.terrainAt(x, y), dev.toLonLat);
  const helipads = HELIPADS.flatMap(({ at: [lat, lon], roof }) => {
    const pos = dev.toLocal(lon, lat);
    return pos ? [{ pos, roof, waiting: null as Chopper | null, served: false }] : [];
  });
  const parkHelicopters = () => {
    for (const pad of helipads) {
      const [x, y] = pad.pos;
      if (pad.waiting && (pad.waiting === inHeli || pad.waiting.wrecked)) pad.waiting = null;
      // Unused aircraft stream in with their pads. Aircraft the player takes
      // stay where they were left until the world needs to clear them away.
      if (!world.tileAt(x, y)) {
        if (pad.waiting && offscreen(x, y)) {
          choppers.splice(choppers.indexOf(pad.waiting), 1)[0].remove(scene);
          pad.waiting = null;
        }
        pad.served = false;
        continue;
      }
      if (pad.waiting || (pad.served && !offscreen(x, y))) continue;
      const z = pad.roof ? world.rooftopAt(x, y) : world.terrainAt(x, y);
      if (!Number.isFinite(z) || (!pad.roof && (grid.at(x, y) !== 0 || world.waterAt(x, y)))) continue;
      const near = (c: Chopper, radius: number) => Math.hypot(c.x - x, c.y - y) < radius && Math.abs(c.z - z) < 4;
      if (choppers.some((c) => !c.wrecked && near(c, 30))) continue;
      const wreck = choppers.findIndex((c) => c.wrecked && c !== inHeli && near(c, 6));
      if (wreck >= 0) choppers.splice(wreck, 1)[0].remove(scene);
      pad.waiting = new Chopper(scene, grid, heliSurface, (x, y) => world.rooftopAt(x, y), x, y, Math.PI / 2, z);
      choppers.push(pad.waiting);
      pad.served = true;
    }
    const isWaiting = (c: Chopper) => helipads.some((pad) => pad.waiting === c);
    if (choppers.filter((c) => !isWaiting(c)).length > 4) {
      const old = choppers.findIndex((c) => c !== inHeli && offscreen(c.x, c.y) && !isWaiting(c));
      if (old >= 0) choppers.splice(old, 1)[0].remove(scene);
    }
  };
  // ---- Saved games (save.ts) ---------------------------------------------
  // The game saves itself into the "auto" slot every few seconds and when the page is
  // left; a refresh then offers to continue from there (see `resume`). Test runs (?go)
  // never save, so they can't overwrite a real game.
  let playing = false; // set once the start screen is done
  let saving = !anywhere; // off while the page restarts into another game, and away from Prague (?at=)
  let saveT = 0;
  // Temporary weather used by The First Snow is not a change to the saved forecast.
  let forecast: SaveData['weather'] | null = null;
  const capture = (): SaveData => {
    const c = inCar && !inCar.burnt ? inCar : null, who = c || walker;
    const [lon, lat] = dev.toLonLat(who.x, who.y);
    return {
      v: 2, area: AREA, at: Date.now(), lat, lon, heading: ((((90 - (who.h * 180) / Math.PI) % 360) + 360) % 360), street,
      car: c ? { towHome: towing.yards.find(y=>y.car===c)?.street, type: c.type, paint: c.paint, box: c.courier, variant: c.modelName, damage: c.damage, radio: c.radio, broken: c.broken, blows: c.blows.map((b) => ({ ...b })), ram: c.ram } : null,
      money: wallet.balance, ticket: wallet.held, health: health.value, heat: police.heat,
      clock: clock.t, season: season.day, weather: forecast ?? { kind: weather.kind, fixed: weather.fixed },
      jobs: structuredClone(missions.progress), rep: repute.saved, empire: structuredClone(empire.data),
    };
  };
  // Not while you're wasted, arrested, dead or flying (you're hidden where you boarded):
  // a save then would bring you back out of it.
  const settled = () => wastedT <= 0 && !arrest.active && !health.dead && !inHeli;
  const autosave = () => {
    if (playing && saving && settled()) return writeSave('auto', capture());
  };
  window.addEventListener('pagehide', autosave);
  document.addEventListener('visibilitychange', () => { if (document.hidden) autosave(); });
  // Back into a saved game: the map is already loaded, so this is a teleport with your
  // belongings, and into your car if you were driving.
  // A new game at the spot picked on the start screen's map, beside the street nearest it.
  const startAt = async (lon: number, lat: number) => {
    const [x, y] = dev.toLocal(lon, lat);
    await teleportTo(x, y);
    standAtStart(x, y);
    camPos.set(walker.x, 0, -walker.y);
    camGround = ground(walker.x, walker.y, walker);
  };
  const resume = async (s: SaveData) => {
    messageIn = 0;
    missions.restore(structuredClone(s.jobs));
    clock.t = s.clock;
    world.night = clock.night;
    if (s.season) season.set(s.season);
    weather.begin(s.weather.fixed ? s.weather.kind : automaticWeather(s.weather.kind), clock.t);
    weather.fixed = s.weather.fixed;
    wallet.balance = Math.max(0, Math.floor(s.money));
    wallet.held = s.ticket;
    health.value = Math.max(1, Math.min(100, s.health));
    repute.saved = s.rep;
    empire.restore(s.empire);
    let [x, y] = dev.toLocal(s.lon, s.lat);
    const h = ((90 - s.heading) * Math.PI) / 180;
    // A game saved out in the countryside, opened where there is none (without
    // ?countryside, or its file can't be read): back at the nearest edge of the map.
    await world.country?.opened;
    if (!world.hasAt(x, y)) {
      x = clamp(x, -index.origin[0] + 40, index.size[0] - index.origin[0] - 40);
      y = clamp(y, -index.origin[1] + 40, index.size[1] - index.origin[1] - 40);
    }
    await teleportTo(x, y);
    police.heat = Math.max(0, Math.min(40, s.heat));
    if (!s.car || !Object.hasOwn(TYPES, s.car.type)) return;
    const car = new Car(s.car.type, seeded, x, y, h, s.car.paint, s.car.box);
    towing.restore(car,s.car.towHome);
    if (s.car.variant) car.setVariant(s.car.variant);
    car.damage = s.car.damage;
    car.radio = s.car.radio;
    if (s.car.ram) car.armour();
    car.broken = s.car.broken ?? 0;
    if (s.car.blows) { car.blows = s.car.blows.slice(0, BLOWS).map((b) => ({ ...b, y: b.y ?? 0.5, dy: b.dy ?? 0, depth: Math.max(0, Math.min(b.landed ? DENT_SHAPE.most : DENT_SHAPE.side + (DENT_SHAPE.most - DENT_SHAPE.side) * b.dx * b.dx, b.depth)) })); car.dentVersion++; }
    else if (s.car.crush) car.uncrush(s.car.crush);
    for (let i = loose.length - 1; i >= 0; i--) if (Math.hypot(loose[i].x - car.x, loose[i].y - car.y) < 5) loose.splice(i, 1);
    car.mode = 'loose';
    loose.push(car);
    restingStale = true;
    const side = car.spec.W / 2 + 0.6;
    Object.assign(walker, { x: car.x - Math.sin(car.h) * side, y: car.y + Math.cos(car.h) * side, h: car.h, vx: 0, vy: 0 });
    walker.sync();
    enterOrExit();
  };
  const restart = () => { saving = false; location.reload(); };
  const saves = {
    list: () => listSaves(AREA),
    // 'busy' when the game can't be saved just now (settled).
    save: (): boolean | 'busy' => {
      if (anywhere) return false;
      if (!settled()) return 'busy';
      if (!writeSave(newSlot(), capture())) return false;
      telemetry.count('saves'); telemetry.did('saved the game by hand');
      return true;
    },
    // Loading restarts the page into that game (it becomes the auto save, and the start screen offers it).
    load: (slot: Slot) => {
      const s = readSave(slot, AREA);
      if (!s || !writeSave('auto', s)) return false;
      telemetry.did('loaded a saved game'); restart();
      return true;
    },
    remove: (slot: Slot) => clearSave(slot),
    newGame: () => {
      if (!clearSave('auto')) return false;
      telemetry.did('started a new game from the settings'); restart();
      return true;
    },
    // Back to the start screen, which offers to continue from this save.
    exit: () => {
      if (autosave() === false) return false;
      telemetry.did('went back to the main menu'); restart();
      return true;
    },
  };
  const cameraChoice = {
    get: (): PlayerView => vrView ? 'vr' : testkit?.cam || !testkit?.eyes ? 'overhead' : testkit.eyes.third ? 'third' : 'first',
    set: (choice: PlayerView) => {
      if (!testkit) return;
      savePlayerView(choice);
      // VR needs the page drawn with WebGL, which only a fresh start gives (the game is
      // saved as the page goes and picked up again from the start screen).
      if (choice === 'vr' && !vr) { location.reload(); return; }
      if (choice === 'vr' && vr) void vr.enter().catch((e) => console.warn('VR', e));
      // (Leaving VR keeps WebGL until the next start: no reload needed.)
      if (choice !== 'vr' && vrView) vr?.exit();
      vrView = choice === 'vr';
      vr?.offer(vrView);
      testkit.cam = null;
      testkit.eyes = eyesFor(choice);
    },
  };
  const settingsPanel = setupSettings({ cameraChoice, sound, graphics, weather: { kinds: KINDS, get: () => (weather.fixed ? weather.kind : 'auto'), set: (k: Kind | 'auto') => { if (k === 'auto') weather.fixed = false; else weather.set(k); } }, saves });
  hideIdleCursor(renderer.domElement, () => settingsPanel.open || mapOpen());

  // ---- Input -------------------------------------------------------------
  const input: Record<InputKey, boolean> = { up: false, down: false, left: false, right: false, run: false, brake: false, jump: false };
  const keymap: Record<string, InputKey> = { KeyW: 'up', ArrowUp: 'up', KeyS: 'down', ArrowDown: 'down', KeyA: 'left', ArrowLeft: 'left', KeyD: 'right', ArrowRight: 'right', Space: 'brake' };
  const dialog = new Dialog(world);
  // ---- Work (missions.ts, jobs.ts) and the factions (factions.ts) ---------------
  const repute = new Standing();
  // Places a job can send you to wherever the loaded tiles are: the tram stops and the taxi's named places.
  let jobPlaces: Spot[] | null = null, jobSights: Spot[] | null = null;
  const inMap = (lon: number, lat: number) => lon > w0 && lon < e0 && lat > s0 && lat < n0;
  const spotAt = (name: string, lon: number, lat: number): Spot => { const [x, y] = dev.toLocal(lon, lat); return { name, x, y }; };
  const sitePosition = (p: Property) => spotAt(p.name, p.lon, p.lat);
  const localDistrict = () => districts.at(px(), py())?.name ?? null;
  const empire = new Empire(wallet, p => {
    const at = sitePosition(p);
    return inMap(p.lon, p.lat) ? districts.at(at.x, at.y)?.name ?? null : null;
  });
  const hospitals = HOSPITALS.filter(h => inMap(h.lon, h.lat)).map(h => ({ ...h, ...spotAt(h.name, h.lon, h.lat) }));
  const footpaths: Footpaths = { graph: walk, near: walkNear, accessible: (a, b, level) => world.walkAccess(a, b, level) };
  const onFootAtStreetLevel = () => !inCar && !inHeli && !ride.on && !passenger() && !metro.active && !boats.me && !funicular.me && !ferries.me &&
    !walker.flight && !walker.onRoof && !walker.level && walker.down <= 0 && walker.z + walker.perch < 1 && inspector.phase !== 'decide' && !getIn.active && !dialog.active && !arrest.active && wastedT <= 0;
  const canBuyAtMachine = () => onFootAtStreetLevel() && !wallet.hasTicket(clock.t) && world.atTicketMachine(walker.x, walker.y);
  towing = new Towing((lon,lat)=>dev.toLocal(lon,lat),inMap(14.447886,50.115384),loose,()=>{restingStale=true;},
    (x,y)=>grid.at(x,y)===0 && !world.waterAt(x,y),()=>satnav.pick(null));
  const event = new StreetEvent(marathonCourse((lon,lat) => dev.toLocal(lon,lat)),drive,traffic);
  const hotelAt = site(hotel,(lon,lat) => dev.toLocal(lon,lat));
  const inPrague = inMap(hotel.lon,hotel.lat) && inMap(meeting.lon,meeting.lat);
  const race: Marathon = {
    clock, event, elapsed:0, guest:null, open: () => inPrague,
    riding: () => !!(inCar || inHeli || ride.on || passenger() || boats.me || funicular.me || ferries.me),
    clearRoute: () => satnav.pick(null),
    set(on) {
      if (event.active===on) return;
      event.set(on);
      race.elapsed=0;
      closure = on ? event : undefined;
      refreshParking();
      minimap.course = on ? event.course : undefined;
      satnav.invalidate();
    },
  };
  let raceView: import('./raceView.ts').RaceView | undefined;
  let loadingRace = false;
  let messageIn = 0;
  const missions = new Missions({
    race,
    pubSign: (at,h) => pubSign(scene,at,ground(at.x,at.y),h),
    courierWalk: () => (testkit ? cameraChoice.get() : initialView(params)) === 'first' && onFootAtStreetLevel()
      ? courierWalk(footpaths, walker, (x, y) => names.at(x, y, 35), seeded) : null,
    canReachContact: s => {
      if (!onFootAtStreetLevel()) return false;
      // In first person the action belongs to the person in front of you.
      const dx = s.x - walker.x, dy = s.y - walker.y;
      if (cameraChoice.get() === 'first' && Math.hypot(dx, dy) > .55 &&
          dx * Math.cos(walker.h) + dy * Math.sin(walker.h) < .35 * Math.hypot(dx, dy)) return false;
      return world.walkAccess([walker.x, walker.y], [s.x, s.y], 0);
    },
    parcel: on => bags.carryParcel(on),
    passengerKerb: (x, y) => taxi.meetingPoint(x,y),
    me: () => inCar || inHeli || walker,
    car: () => inCar,
    location: (name, lon, lat) => inMap(lon, lat) ? spotAt(name, lon, lat) : null,
    traffic: () => traffic.agents,
    send: (type, at) => {
      const clear = lifeSpots(px(), py(), 22);
      return traffic.spawn((x, y) => Math.hypot(x - at.x, y - at.y) < 120 && clear(x, y)
        && !loose.some(c => Math.abs(c.x - x) < 6 && Math.abs(c.y - y) < 6), edgesNear(at.x, at.y, 120), type);
    },
    route: (agent, to) => taxi.routeGuest(agent, to),
    night: () => clock.night,
    untilDawn: () => (6 * 3600 - clock.t % 86400 + 86400) % 86400,
    railMetres: () => railMetres,
    transit: () => (ride.on && !ride.driving) || busRide.on || !!funicular.me || !!ferries.me,
    snow: (clear) => {
      snowExit = clear;
      refreshParking();
      const { kind, fixed } = weather;
      forecast = { kind, fixed };
      weather.set('snow', true);
      return () => { snowExit = undefined; refreshParking(); forecast = null; if (weather.kind === 'snow') { weather.set(kind, true); weather.fixed = fixed; } };
    },
    trams: () => trams.list,
    riding: () => ride.v,
    inspecting: () => inspector.phase === 'decide',
    onFoot: onFootAtStreetLevel,
    inMap: s => world.available.has(world.keyAt(s.x, s.y)),
    tram: () => (ride.driving && ride.passengers ? { doors: ride.passengers.doors, at: ride.atName, next: ride.next, on: ride.passengers.on, off: ride.passengers.off } : null),
    busy: () => dialog.active || arrest.active || wastedT > 0 || frozen > 0 || metro.active || taxi.busy || !!boats.me || !!funicular.me || !!inHeli || (ride.on && !ride.driving),
    loaded: (x, y) => grid.at(x, y) !== 255,
    free: (x, y) => grid.at(x, y) === 0,
    standAt: (x, y) => nearestWalkable(grid, x, y, 20),
    crowd: () => crowd,
    parkAtKerb(c,at,radius) { return parkAtKerb(this,world,halts,c,at,tileCars,radius); },
    parked: (x, y, r) => loose.filter((c) => Math.abs(c.x - x) < r && Math.abs(c.y - y) < r && Math.hypot(c.x - x, c.y - y) < r),
    addCar: (c) => { loose.push(c); restingStale = true; },
    removeCar: (c) => { const i = loose.indexOf(c); if (i >= 0) { loose.splice(i, 1); restingStale = true; } },
    offscreen,
    carry: (colour) => bags.carry(colour),
    stars: () => police.stars,
    wanted: (n) => { police.heat = Math.max(police.heat, n * n + 0.5); },
    sights: () => (jobSights ??= SIGHTS.flatMap(([name, lon, lat]) => (inMap(lon, lat) ? [spotAt(name, lon, lat)] : []))),
    places: () => (jobPlaces ??= [
      ...(ride.passengers?.stops ?? []).map((s) => ({ name: s.name, x: s.x, y: s.y })),
      ...NAMED_PLACES.flatMap(([name, lon, lat]) => (inMap(lon, lat) ? [spotAt(name, lon, lat)] : [])),
    ]),
    hospitals: () => hospitals,
    get fires() { return fires; },
    wallet, dialog, banner: (text, alert) => showBanner(text, alert), rng: seeded,
  }, [...JOBS,towing.job]);
  metro.onTravelTime = seconds => {
    const run = missions.run;
    if (event.active) race.elapsed+=seconds;
    if (run?.def.id === marathonId && run.deadline !== undefined && (run.deadline -= seconds)<=0)
      missions.fail(['You ran out of time']);
  };
  const reception = document.createElement('button');
  reception.id = 'hotel-wait';
  reception.style.cssText = 'position:fixed;bottom:22%;left:50%;transform:translateX(-50%);z-index:12;padding:10px 18px;font:bold 16px system-ui;color:#192034;background:#ffd276;border:2px solid #192034;border-radius:6px;cursor:pointer';
  reception.hidden = true;
  document.body.append(reception);
  const hotelOpen = () => race.open() && !missions.progress.done[marathonId];
  const atHotel = () => hotelOpen() && missions.state==='idle' && !police.stars && onFootAtStreetLevel()
    && !mapOpen() && Math.hypot(walker.x-hotelAt.x,walker.y-hotelAt.y)<55;
  reception.onclick = () => {
    if (!atHotel()) return;
    waitForSunday(clock,wallet);
    missions.propose(marathonJob);
    reception.hidden = true;
  };
  missions.auto = !params.has('go'); // test runs get no offers they didn't ask for
  missions.allowed = (d) => !(d.once && missions.progress.done[d.id])
    && (!d.after || d.after.every(id => missions.progress.done[id]))
    && (!d.requiresChoice || missions.progress.choices?.[d.requiresChoice[0]] === d.requiresChoice[1])
    && (!d.faction || d.minRep === undefined || repute.of(d.faction) >= d.minRep);
  missions.onDone = (d) => {
    if (d.id === marathonId) messageIn = 120;
    if (d.faction && d.rep) repute.add(d.faction, d.rep);
    const choice = missions.progress.choices?.[d.id];
    if (d.id !== marathonId) empire.result(localDistrict(), d.id, d.faction, choice, true, !!d.once);
    if (d.id === 'luxury-living' && choice) {
      for (const id of ['pubs', 'taxis', 'couriers']) repute.add(id, choice === 'cash' ? -40 : choice === 'friends' ? 25 : 10);
    }
    if (d.id === 'last-delivery' && choice) {
      for (const id of ['pubs', 'taxis', 'couriers']) repute.add(id, choice === id ? 18 : -6);
    }
    telemetry.did('finished a job');
  };
  missions.onFail = d => {
    if (d.id !== marathonId) empire.result(localDistrict(), d.id, d.faction, undefined, false, !!d.once);
    telemetry.did('failed or gave up a job');
  };
  for (const id of ['job', 'offer']) $(id).addEventListener('click', (e) => { missions.key((e.target as Element).closest('.job-no') ? 'KeyK' : 'KeyJ'); });
  const marker = new Marker(scene, camera, $('mark'), (x, y) => ground(x, y));
  // Directions: to a spot picked on the map, or else to the job's (src/satnav.ts).
  const satnav = new Satnav(scene, drive, (x, y, r) => edgesNear(x, y, r), (x, y, level) => world.surfaceAt(x, y, level),
    new Marker(scene, camera, $('navmark'), (x, y) => ground(x, y), '#6cc4ff'), (text) => showBanner(text), footpaths);
  for(let i=loose.length-1;i>=0;i--) if(tileCars.has(loose[i]) && towing.reserved(loose[i])) loose.splice(i,1);
  const towView = new TowView(scene,(x,y)=>ground(x,y),towing);
  const towButton = $('tow-action') as HTMLButtonElement;
  const towKey = towButton.querySelector('b')!;
  const towText = towButton.querySelector('span')!;
  const canTow = () => missions.run?.def===towing.job && missions.run.cargo===inCar
    && !mapOpen() && !settingsPanel.open && !dialog.active && !arrest.active && frozen<=0;
  const towAction = () => { if(canTow()) towing.action(inCar,true); };
  towButton.onclick=towAction;
  const register = portfolio(empire, wallet, districts, () => ({ x: px(), y: py() }), sitePosition, goal => satnav.pick(goal), p => {
    const cs = getLang() === 'cs', at = sitePosition(p);
    if (!empire.level(p) || Math.hypot(px() - at.x, py() - at.y) >= 70 || missions.run || police.stars)
      return cs ? 'Přijď po práci bez policie.' : 'Return between jobs without the police.';
    if (p.id === 'flat' && onFootAtStreetLevel()) {
      health.value = MAX_HEALTH;
      return cs ? 'Zdraví obnoveno.' : 'Health restored.';
    }
    if (p.id === 'garage' && inCar && !inCar.burnt && !fires.blazes.has(inCar) && inCar.speed < 1) {
      inCar.damage = inCar.broken = 0;
      inCar.blows.length = 0;
      inCar.dentVersion++;
      return cs ? 'Auto opraveno.' : 'Car repaired.';
    }
    return cs ? 'Do úkrytu pěšky, do garáže se zastaveným autem.' : 'Walk into the flat or stop your car at the garage.';
  });
  const openRegister = () => {
    if (settingsPanel.open || mapOpen() || dialog.active || metro.active || register.box.open || arrest.active || wastedT > 0) return;
    releaseInput();
    register.show();
  };
  $('money').addEventListener('click', openRegister);
  const labelRegister = () => { $('money').title = getLang() === 'cs' ? 'Podniky a čtvrti (I)' : 'Properties and districts (I)'; };
  labelRegister();
  onLang(labelRegister);
  assist.prefer = (e) => satnav.next(e);
  const blinkers = new Blinkers(scene); // the indicators before the directions' turns
  // The map of where to drive; the game waits while it's up.
  const openMap = async () => {
    if (mapOpen() || metro.active || dialog.active) return;
    releaseInput();
    telemetry.did('opened the map');
    const goal = satnav.goal, at = goal ? dev.toLonLat(goal.x, goal.y) : null;
    const walking = !!streetEyes()?.onFoot;
    const spot = await pickSpot(document.body, {
      wrecks: towing.isTruck(inCar) && !missions.run ? towing.available().map(w=>{
        const {x,y}=w.car??w;
        const [lon,lat]=dev.toLonLat(x,y);
        return {lon,lat,name:w.street+' · '+kc(w.fee),fee:w.fee,street:w.street};
      }) : undefined,
      yards: towing.yards.map(y=>{
        const [lon,lat]=dev.toLonLat(y.x,y.y);
        return {lon,lat,name:towing.yardName(y),equipment:towing.equipment(y)};
      }),
      hotel: hotelOpen() ? hotel : undefined,
      course: event.active ? event.course.map(s => [dev.toLonLat(...s.a),dev.toLonLat(...s.b)]) : undefined,
      title: t(walking ? 'Where do you want to walk?' : 'Where do you want to drive?'), go: t(walking ? 'Walk here' : 'Drive here'),
      hint: t(walking ? 'Click or tap where you want to walk.' : 'Click or tap a street where you want to go.'),
      current: goal && at ? { lon: at[0], lat: at[1], name: goal.name } : null,
      here: dev.toLonLat(px(), py()), stop: satnav.target ? t('Stop navigating') : null,
    });
    if (spot === 'stop') satnav.pick(null);
    else if (spot) {
      const [x, y] = dev.toLocal(spot.lon, spot.lat);
      const goal = { x, y, name: spot.name };
      if ('street' in spot && typeof spot.street==='string') {
        const plan=towing.plan(inCar,spot.street);
        if(plan) missions.propose(towing.job,false,plan);
        return;
      }
      satnav.pick(goal);
      telemetry.did(walking ? 'picked a place to walk to' : 'picked a place to drive to');
    }
  };
  const mapButton = document.createElement('button');
  mapButton.type = 'button';
  mapButton.className = 'corner-btn';
  mapButton.innerHTML = '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linejoin="round" aria-hidden="true"><path d="M3 6l6-2 6 2 6-2v14l-6 2-6-2-6 2z"/><path d="M9 4v14M15 6v14"/></svg>';
  const labelMap = () => { mapButton.title = mapButton.ariaLabel = t('Map and directions (N)'); };
  labelMap();
  onLang(labelMap);
  mapButton.addEventListener('click', () => { mapButton.blur(); void openMap(); });
  const cornerBox = document.querySelector('.corner');
  cornerBox?.insertBefore(mapButton, cornerBox.querySelector('.corner-btn:not(.corner-feedback):not(.corner-test)'));
  $('nav').addEventListener('click', () => { void openMap(); });
  // The small map in the corner; a click opens the big one.
  const minimap = new Minimap($('minimap') as HTMLCanvasElement, drive, (x, y, r) => edgesNear(x, y, r));
  const labelMinimap = () => { $('minimap').title = t('Map and directions (N)'); };
  labelMinimap();
  onLang(labelMinimap);
  $('minimap').addEventListener('click', () => { void openMap(); });
  window.addEventListener('keydown', (e) => {
    if (register.box.open) {
      if (e.code === 'KeyI' && !e.repeat) register.box.close();
      return;
    }
    if (e.code === 'KeyI' && !e.repeat) { openRegister(); return; }
    if (mapOpen()) return; // (it takes Escape itself)
    // The metro screen takes the keys while it's up. A conversation (a job's briefing,
    // on the phone) takes E, Enter and Space to go on, and leaves you the keys that
    // walk and drive: the world doesn't stop for it.
    if (metro.active) {
      metro.key(e.code, e.repeat);
      e.preventDefault();
      return;
    }
    if (dialog.active) {
      if (!e.repeat) dialog.key(e.code);
      if (keymap[e.code] && e.code !== 'Space') input[keymap[e.code]] = true;
      if (e.shiftKey) input.run = true;
      e.preventDefault();
      return;
    }
    // Photo mode (photo.ts) takes the keys while it is on, and C starts it.
    if (photo?.key(e.code)) { e.preventDefault(); return; }
    if (e.code === 'KeyC' && !e.repeat && photo?.toggle()) { e.preventDefault(); return; }
    // Escape pauses the game by opening the settings, which also hold the saves.
    if (e.code === 'Escape') { if (!e.repeat && !settingsPanel.open) settingsPanel.show(); e.preventDefault(); return; }
    if (e.code === 'KeyN' && !e.repeat) { void openMap(); e.preventDefault(); return; }
    if (taxi.key(e.code, !inCar && !inHeli && !ride.on && !boats.me && !funicular.me && !ferries.me)) { e.preventDefault(); return; }
    if (!e.repeat && e.code === 'KeyY' && towing.isTruck(inCar)) { towAction(); e.preventDefault(); return; }
    if (!e.repeat && e.code === 'KeyY' && atHotel()) { reception.click(); e.preventDefault(); return; }
    if (!e.repeat && taxi.state !== 'menu' && missions.key(e.code)) { e.preventDefault(); return; }
    if (keymap[e.code]) { input[keymap[e.code]] = true; e.preventDefault(); }
    if (e.shiftKey) input.run = true;
    if ((e.code === 'KeyE' || e.code === 'Enter') && !e.repeat) interact();
    if (e.code === 'KeyB' && !e.repeat) pressB();
    const pick = /^Digit([1-4])$/.exec(e.code);
    if (pick && !e.repeat && inspector.phase !== 'decide') buyTicket(TICKETS[Number(pick[1]) - 1]);
        if (e.code === 'KeyF') { cannonHeld = true; fireHeld = true; if (!e.repeat) { pulled = !inCar; stealTram(); } }
    if (e.code === 'KeyX' && !e.repeat) {
      if (inCar && !inCar.burnt && ['police', 'fire', 'ambulance'].includes(inCar.type)) switchBeacon(inCar);
      else if (inCar) busDoorKey();
      else { if (ride.driving) telemetry.did('opened the tram doors'); ride.doors(); }
    }
    if (e.code === 'KeyQ' && !e.repeat) honk(true);
    // Space jumps, except at a tram stop, where holding it waits for a tram.
    if (e.code === 'Space' && !e.repeat && !inCar && !inHeli && !ride.on && (walker.flight || (!board.shown && taxi.state !== 'coming'))) { input.jump = true; telemetry.did('jumped'); }
    if (e.code === 'KeyM' && !e.repeat) sound.toggle();
    if (e.code === 'KeyR' && !e.repeat && inCar && !inCar.two && sound.radio) {
      const station = sound.radio.next();
      telemetry.did('changed the radio station');
      showBanner(station ? station.name : t('Radio off'));
    }
    if (e.code === 'KeyV' && !e.repeat && !e.metaKey && !e.ctrlKey && !e.altKey && testkit && !testkit.cam && testkit.where().mode === 'foot') {
      const view = cameraChoice.get(), next = view === 'overhead' ? 'first' : view === 'first' ? 'third' : 'overhead';
      cameraChoice.set(next);
      telemetry.setting('Camera view', next);
    }
    if (e.code === 'KeyG' && !e.repeat) { graphics.cycle(); showBanner(graphics.label()); telemetry.setting('Graphics', graphics.choice); }
    if (e.code === 'KeyP' && !e.repeat) { weather.cycle(); showBanner(weather.label()); telemetry.setting('Weather', weather.kind); }
    if (e.code === 'KeyH' && !e.repeat) foldHelp(!$('help').classList.contains('folded'));
    // On a tram, W and S move your pick along the stops ahead.
    if (ride.on && ['KeyW', 'ArrowUp'].includes(e.code)) ride.pick(-1);
    if (ride.on && ['KeyS', 'ArrowDown'].includes(e.code)) ride.pick(1);
    if (busRide.on && ['KeyW', 'ArrowUp'].includes(e.code)) busRide.pick(-1);
    if (busRide.on && ['KeyS', 'ArrowDown'].includes(e.code)) busRide.pick(1);
  });
  // The controls card remembers whether you folded it away, with H or its buttons.
  const foldHelp = (folded: boolean) => {
    $('help').classList.toggle('folded', folded);
    try { localStorage.setItem('help-folded', folded ? '1' : ''); } catch {}
  };
  try { foldHelp(localStorage.getItem('help-folded') === '1'); } catch {}
  const drawHelp = keyHelp($('help'));
  for (const [sel, folded] of [['.fold', true], ['.unfold', false]] as const) {
    const button = $('help').querySelector<HTMLButtonElement>(sel)!;
    // Let go of the focus, so Space jumps again rather than pressing the button.
    button.addEventListener('click', () => { foldHelp(folded); button.blur(); });
  }
  window.addEventListener('keyup', (e) => {
    if (keymap[e.code]) input[keymap[e.code]] = false;
    if (!e.shiftKey) input.run = false;
    if (e.code === 'KeyQ') honk(false);
    if (e.code === 'KeyF') { cannonHeld = false; fireHeld = false; }
  }, { capture: true }); // release even when a focused developer field stops bubbling
  // A key released in another window never sends us keyup. Clear held actions
  // immediately so returning to the game cannot leave the throttle or horn on.
  const releaseInput = () => {
    for (const key of Object.keys(input) as InputKey[]) input[key] = false;
    honk(false);
    cannonHeld = false;
    fireHeld = false;
    aimAt = null;
  };
  window.addEventListener('blur', releaseInput);
  document.addEventListener('visibilitychange', () => { if (document.hidden) releaseInput(); });
  let zoom = 1;
  const zoomBy = (f: number) => { zoom = clamp(zoom * f, 0.5, 4); };
  // Scroll over the map to zoom; menus and other overlays keep their own scrolling.
  renderer.domElement.addEventListener('wheel', (e) => {
    const f = Math.exp(e.deltaY * 0.0012);
    if (testkit?.cam) testkit.cam.height = clamp(testkit.cam.height * f, 5, 1500);
    else zoomBy(f);
  }, { passive: true });
  // The mouse over the map aims the pistol, the main button fires it (held, again and again).
  const ray = new THREE.Raycaster(), floor = new THREE.Plane(new THREE.Vector3(0, 1, 0)), pointed = new THREE.Vector3();
  const pointAt = (e: PointerEvent) => {
    const me = inCar || walker;
    floor.constant = -(ground(me.x, me.y, inCar || walker) + 1);
    ray.setFromCamera(new THREE.Vector2((e.clientX / innerWidth) * 2 - 1, -(e.clientY / innerHeight) * 2 + 1), camera);
    if (!ray.ray.intersectPlane(floor, pointed)) return null;
    return { x: pointed.x, y: -pointed.z };
  };
  renderer.domElement.addEventListener('pointerdown', (e) => {
    if (e.pointerType !== 'mouse' || e.button !== 0 || settingsPanel.open) return;
    aimAt = lastAim = pointAt(e);
    pulled = !!aimAt;
  });
  window.addEventListener('pointermove', (e) => { if (aimAt && e.pointerType === 'mouse') aimAt = pointAt(e) ?? aimAt; }, { passive: true });
  window.addEventListener('pointerup', (e) => { if (e.button === 0) aimAt = null; });
  $('t-ticket').addEventListener('click', pressB);
  const streetEyes = () => testkit?.eyes && !testkit.cam && !settingsPanel.open && !mapOpen() && !metro.active ? testkit.eyes : null;
  const touch = setupTouch({ eyes: streetEyes, beacon: () => { if (inCar && !inCar.burnt && ['police', 'fire', 'ambulance'].includes(inCar.type)) switchBeacon(inCar); }, action: interact, backOnRoad, zoomBy, horn: honk, steal: stealTram, cannon: (on) => { cannonHeld = on; }, shoot: (on) => { fireHeld = on; if (on) pulled = true; }, doors: () => { if (inCar) busDoorKey(); else ride.doors(); }, jump: () => {
    if (!inCar && !inHeli && !ride.on && !metro.active && !dialog.active && !boats.me && !funicular.me && !ferries.me && !passenger()) { input.jump = true; telemetry.did('jumped'); }
  }, force: params.has('touch') });
  Object.assign(padHooks, { eyes: streetEyes, settings: () => settingsPanel.show(), menu: () => metro.active, zoomBy }); // (a conversation leaves the stick steering)
  window.addEventListener('resize', () => {
    camera.aspect = innerWidth / innerHeight;
    camera.updateProjectionMatrix();
    renderer.setSize(innerWidth, innerHeight);
  });

  // ---- Loop --------------------------------------------------------------
  const look = new THREE.Vector3();
  let last = performance.now(), shake = 0;
  // The car you're standing on, and where it was last step (to carry you with it).
  let onCar: { c: Car; x: number; y: number; h: number } | null = null;
  // A car blowing up knocks down and hurts whoever is near, shoves the cars round about
  // and damages them (close by, enough to set them going too), and kills you if you're
  // still inside. Setting it going yourself is a crime.
  const BLAST = 9;
  const BLAST_IGNITION_GAP = 2; // metres between vehicle bodies
  const FLAME_GAP = 1.5;
  // Include the ends of long vehicles, with room for the other car's collision radius.
  const fireSearch = (c: Car, gap: number) => c.spec.L / 2 + gap + 2;
  const withinFireReach = (c: Car, source: ReturnType<Car['circles']>, b: Car, gap: number) => {
    if (b.burnt || b.two === 'bike') return false;
    const reach = c.r + b.r + gap;
    return b.circles().some(([bx, by]) =>
      source.some(([sx, sy]) => (sx - bx) ** 2 + (sy - by) ** 2 <= reach ** 2));
  };
  const HURTS = 9; // m/s: a car going faster than this leaves the person it hits lying hurt, and one faster than half as much again has them taken away
  const fires: Fires = new Fires({
    scene, height: ground, rng: seeded,
    onIgnite: (c) => {
      if (c === inCar) telemetry.did('own car caught fire');
      if (c === inCar) showBanner(t('Your car is on fire!'), true);
      if (!missions.owns(c)) brigade.call(c); // (a fire that is your job is yours alone)
      // A driver from the traffic gets out of a car that's on fire and runs, leaving it where it stands.
      const agent = traffic.agents.find((k) => k.car === c);
      if ((agent || c.entryDriver) && c !== inCar) {
        if (agent) traffic.release(agent);
        c.entryDriver = false;
        c.mode = 'loose';
        if (!loose.includes(c)) loose.push(c);
        const lx = -Math.sin(c.h), ly = Math.cos(c.h), off = 1.6;
        const p = crowd.spawnAt(c.x + lx * off, c.y + ly * off, c.rider || undefined);
        Object.assign(p, { state: 'flee', t: 3, vx: lx * 5, vy: ly * 5 });
      }
    },
    onSpread: (c, blamed) => {
      const source = c.circles();
      for (const b of carsNear(c.x, c.y, fireSearch(c, FLAME_GAP))) {
        if (b === c || b.damage >= BURNING || apart(c, b) || !withinFireReach(c, source, b, FLAME_GAP)) continue;
        b.damage = BURNING;
        if (blamed) fires.blame(b);
        fires.check(b);
      }
    },
    awaited: (c) => brigade.awaited(c),
    onBlast: (c, blamed) => {
      if (!blamed) telemetry.did('a car blew up nearby'); // (one you set off is a crime, counted in police.ts)
      const { x, y } = c, near = (p: { x: number; y: number }) => 1 - Math.hypot(p.x - x, p.y - y) / BLAST;
      const away = (p: { x: number; y: number }, v: number) => {
        const d = Math.hypot(p.x - x, p.y - y) || 1;
        return [((p.x - x) / d) * v, ((p.y - y) / d) * v] as const;
      };
      const altitude = ground(x, y, c);
      for (const heli of choppers) heli.hit(120 * Math.max(0, 1 - Math.hypot(heli.x - x, heli.y - y, heli.z - altitude) / BLAST));
      const d = Math.hypot(x - px(), y - py());
      sound.boom(d, x - px(), y - py());
      hapticBlast(d);
      shake = Math.min(1.6, shake + (1.4 * 30) / (30 + d));
      if (c === inCar) hurt(MAX_HEALTH);
      else if (inCar) hurt(25 * Math.max(0, near(inCar)));
      else if (!inHeli && !ride.on && !passenger() && !boats.me && !funicular.me && !ferries.me && near(walker) > 0) {
        const k = near(walker);
        if (walker.down <= 0) walker.knock(...away(walker, 3 + 7 * k));
        hurt(95 * k);
      }
      for (const p of crowd.people) if (near(p) > 0 && p.state !== 'down') crowd.knock(p, ...away(p, 3 + 7 * near(p)), near(p) > 0.6 ? 2 : near(p) > 0.35 ? 1 : 0);
      for (const m of ambulances.crew) if (near(m) > 0 && m.down <= 0) ambulances.knock(m, ...away(m, 3 + 7 * near(m)));
      crowd.scare(x, y, 45);
      for (const o of police.officers) if (near(o) > 0 && o.down <= 0) police.knock(o, ...away(o, 3 + 7 * near(o)));
      for (const f of brigade.crew) if (near(f) > 0 && f.down <= 0) brigade.knock(f, ...away(f, 3 + 7 * near(f)));
      brigade.call(c);
      if (inspector.person && near(inspector.person) > 0 && inspector.person.down <= 0) inspector.knock(...away(inspector.person, 3 + 7 * near(inspector.person)));
      const source = c.circles();
      const search = Math.max(BLAST, fireSearch(c, BLAST_IGNITION_GAP));
      for (const b of carsNear(x, y, search)) {
        if (b === c || apart(c, b)) continue;
        const k = near(b);
        const ignites = withinFireReach(c, source, b, BLAST_IGNITION_GAP);
        if (k <= 0 && !ignites) continue;
        if (k > 0) {
          const ag = traffic.agents.find((a) => a.car === b);
          if (ag) { traffic.release(ag); b.mode = 'loose'; loose.push(b); }
          const [vx, vy] = away(b, (8 * k * 1500) / b.mass);
          b.vx += vx;
          b.vy += vy;
          b.w += (seeded() - 0.5) * 3 * k;
          b.damage += 120 * k;
        }
        if (ignites) b.damage = Math.max(b.damage, BURNING);
        if (blamed) fires.blame(b);
        fires.check(b);
      }
      if (blamed) police.crime(c.type === 'police' ? 'blowUpCop' : 'blowUp', x, y);
    },
  });
  // Sparks, glass and bits thrown off in crashes near the camera (src/debris.ts).
  onCrash((e) => {
    const near = Math.hypot(e.x - camPos.x, e.y + camPos.z) < Debris.NEAR;
    if (!near) return;
    const a = e.a instanceof Car ? e.a : null;
    fires.debris.hit(e, ground(e.x, e.y, a) + (a ? Math.min(0.9, a.spec.H * 0.38) : 0.6), (x, y) => ground(x, y, a));
  });
  // A knocked bin's rubbish and a glass bell's bottles, near the camera (looseFurniture.ts).
  looseFurniture.onSpill = (e) => {
    if (Math.hypot(e.x - camPos.x, e.y + camPos.z) < Debris.NEAR) fires.debris.spill(e.what, e.x, e.y, e.z, e.vx, e.vy, e.n, (x, y) => ground(x, y, null));
  };
  // A stop shelter's glass, shattered: its crumbs (shelterGlass.ts).
  shelterGlass.onShatter = (e) => {
    if (Math.hypot(e.x - camPos.x, e.y + camPos.z) < Debris.NEAR) fires.debris.spill('glass', e.x, e.y, ground(e.x, e.y, null), e.vx, e.vy, e.n, (x, y) => ground(x, y, null));
  };
  const brigade: Brigade = new Brigade({
    scene, police, grid, fires, kit, height: ground, rng: seeded, edgesNear, offscreen, viewRadius,
    bodyAt: (x, y, r, skip) => police.bodyAt(x, y, r, skip),
    reserved: (c) => missions.owns(c) || towing.owns(c),
  });
  const ambulances: Ambulances = new Ambulances({
    scene, police, grid, kit, height: ground, rng: seeded, edgesNear, offscreen, viewRadius,
    bodyAt: (x, y, r, skip) => police.bodyAt(x, y, r, skip),
    people: () => crowd.people, revive: (p) => crowd.revive(p),
    take: (p) => { if (crowd.people.includes(p)) crowd.retire(p); },
  });
  const refuse: Refuse = new Refuse({
    scene, traffic, grid, kit, height: ground, rng: seeded, offscreen, edgesNear,
    spot: (x, y) => lifeSpots(px(), py(), 40)(x, y),
    bodyAt: (x, y, r, skip) => police.bodyAt(x, y, r, skip),
    tramNear: (x, y, r) => trams.trackNear(x, y, r),
    hour: () => clock.hour, quiet: () => !!testkit?.quiet,
  });
  // Streets far behind you leave the graphs, and what is indexed from them, unless one
  // of these is still out there (see TileWorld.forget).
  world.anchors = () => {
    const out: { x: number; y: number }[] = [{ x: px(), y: py() }];
    for (const c of police.cars) out.push(c.car);
    for (const e of brigade.engines) out.push(e.car, e.target);
    for (const r of ambulances.rigs) out.push(r.car, r.patient);
    if (taxi.agent) out.push(taxi.agent.car);
    return out;
  };
  world.onForget = (d, w, keys) => {
    lamps.forget(keys);
    names.remove(d);
    names.remove(w);
    crowd.forget(w);
    signals.forget(d);
    police.forget(d);
    police.forget(w);
  };
  let waitScale = 1, clockShown = '';
  let waitingViewTiles: ReadonlySet<string> | undefined;
  let ticketWas = false;
  let rideAt: boolean | null = null, busAt: boolean | null = null, funiAt: number | null | undefined, ferryAt: number | null | undefined;
  let street: string | null = null, bannerT = 0, lifeT = 0;
  // The HUD is only written when what it says changes: every write makes the browser
  // lay the page out again.
  const shown: Record<string, string | number> = {};
  let radioShown = '';
  let carShown = '';
  const stationList = $('radio').querySelector('select')!;
  for (const [i, label] of [[-1, t('Radio off')], ...STATIONS.map((s, i) => [i, s.name] as const)] as [number, string][]) stationList.add(new Option(label, String(i)));
  const refreshStations = () => {
    for (const option of stationList.options) {
      const station = STATIONS[Number(option.value)];
      option.disabled = option.hidden = !!station && !stationAllowed(station.id);
    }
  };
  refreshStations();
  onRadioPreferencesChange(refreshStations);
  stationList.addEventListener('change', () => { sound.radio?.pick(Number(stationList.value)); stationList.blur(); });
  $('radio').addEventListener('click', (e) => {
    const radio = sound.radio, what = (e.target as HTMLElement).closest('button')?.dataset.radio;
    if (!radio || !what) return;
    if (what === 'prev') radio.prev(); else if (what === 'next') radio.next(); else radio.set(!radio.station);
    telemetry.did('changed the radio station');
    (document.activeElement as HTMLElement | null)?.blur();
  });
  const show = (id: string, value: string | number, how: 'text' | 'html' | 'opacity' = 'text') => {
    const key = `${id}/${how}`;
    if (shown[key] === value) return;
    shown[key] = value;
    const el = $(id);
    if (how === 'html') el.innerHTML = String(value);
    else if (how === 'opacity') el.style.opacity = String(value);
    else el.textContent = String(value);
  };
  sound.onRadioFail = (station) => showBanner(t('{name} isn’t playing right now').replace('{name}', station.name), true);
  // A short word (Wasted, a station's name) goes up big; a sentence or a setting (a fee,
  // a fare, "Weather: rain") goes in a card, so it doesn't stretch across the screen.
  // "Busted · fine…" gives both: the word big and the rest in the card under it.
  // X in a bus you drive: open the doors at a stop's sign (people get on and off, see
  // src/stopWaiting.ts), or shut them again.
  const isBus = (c: Car | null): c is Car => !!c && !c.burnt && (c.type === 'bus' || c.type === 'minibus');
  const busAtStop = (c: Car | null) => isBus(c) && c.speed < 1 && !!stopWaiting.stopBy(c);
  const busDoorKey = () => {
    if (!isBus(inCar)) return;
    if (stopWaiting.doorsOpen(inCar)) { stopWaiting.closeDoors(); return; }
    const stop = stopWaiting.stopBy(inCar);
    if (!stop) { showBanner(t('Pull up by a bus stop’s sign to open the doors')); return; }
    if (inCar.speed > 0.3) { showBanner(t('Stop the bus to open the doors')); return; }
    if (stopWaiting.openDoors(inCar)) { telemetry.did('opened the bus doors'); showBanner(t('Doors open at {name}', { name: stop.name })); }
  };
  // X in a police car, fire engine or ambulance: lights, then lights and siren, then off.
  const switchBeacon = (car: Car) => {
    const next = { lights: 'siren', siren: 'off', off: 'lights' } as const;
    car.beacon = next[car.beacon ?? 'lights'];
    showBanner(t(car.beacon === 'siren' ? 'Lights and siren on' : car.beacon === 'lights' ? 'Lights on, siren off' : 'Lights and siren off'));
    telemetry.did(`beacon: ${car.beacon}`);
  };
  const showBanner = (text: string, alert = false, card = false) => {
    const [head, ...rest] = text.split(' · ');
    const big = !card && head.length <= 22 && !head.includes(':') ? head : '';
    const note = big ? rest.join(' · ') : text;
    const el = $('banner');
    el.replaceChildren();
    if (big) el.appendChild(Object.assign(document.createElement('div'), { className: 'big', textContent: big }));
    if (note) el.appendChild(Object.assign(document.createElement('div'), { className: 'note', textContent: note }));
    el.classList.toggle('alert', alert);
    bannerT = alert ? 3.5 : 2.6;
  };
  // Everything that moves or blocks, made again every step; parked and abandoned cars
  // that stand still (thousands of them across the loaded tiles) have a hash of their
  // own, made again only when one of them moves, comes or goes.
  const hash = new SpatialHash<Obstacle>(10), restingWhole = new SpatialHash<Obstacle>(10);
  // Plan 012 Part B: the same index kept up to date car by car instead of made again
  // whenever one changes. Off unless ?resting=incremental: it measured no quicker.
  const restingByCar = new RestingCars(10);
  let incremental = params.get('resting') === 'incremental';
  let resting: { near: (x: number, y: number, r: number, out?: Obstacle[]) => Obstacle[] } = incremental ? restingByCar : restingWhole;
  // (For comparing the two in one page: each starts again from nothing.)
  const restingIndex = (byCar: boolean) => {
    incremental = byCar;
    resting = byCar ? restingByCar : restingWhole;
    restingByCar.reset();
    for (const c of loose) c.resting = false;
    restingStale = true;
  };
  // The moving cars alone, again: carsNear, run for every person near you, needn't wade through the crowd in `hash`.
  const carHash = new SpatialHash<Obstacle>(10);
  // (The list is reused: it holds until the next call, and no caller looks up more
  // obstacles while it goes through one list.)
  const found: Obstacle[] = [];
  const obstacles = (x: number, y: number, rr: number) => {
    found.length = 0;
    hash.near(x, y, rr, found);
    return resting.near(x, y, rr, found);
  };
  const near = (a: { x: number; y: number }, b: { x: number; y: number }, d: number) => Math.abs(a.x - b.x) < d && Math.abs(a.y - b.y) < d;
  // The cars within rr of (x, y), each once, into `out` (reused, to spare the garbage).
  let stamp = 0;
  const carsNear = (x: number, y: number, rr: number, out: Car[] = []) => {
    stamp++;
    out.length = 0;
    found.length = 0;
    carHash.near(x, y, rr, found);
    resting.near(x, y, rr, found);
    for (const o of found) if (o.car && o.car.stamp !== stamp) { o.car.stamp = stamp; out.push(o.car); }
    return out;
  };
  const nearA: Car[] = [], nearB: Car[] = [];
  // The cars (moving and resting) near a spot, as obstacles: what a walker steps round.
  const carsOnly = (x: number, y: number, rr: number) => {
    found.length = 0;
    carHash.near(x, y, rr, found);
    return resting.near(x, y, rr, found);
  };
  // What goes into `hash` (and `carHash`) is taken from a pool and filled in again each
  // step, sparing a few thousand objects a step. Nothing keeps one past the step that
  // made it: traffic, trams, the crowd and the officers' `bodyAt` look at them and keep
  // the car at most. (`restingWhole`'s, kept from one rebuild to the next, are its own.)
  const pool: Obstacle[] = [];
  let pooled = 0;
  const obstacle = (x: number, y: number, z: number | undefined, r: number, vx: number, vy: number, kind: string, car?: Car) => {
    const o = pool[pooled++];
    if (!o) { const n: Obstacle = { x, y, z, r, vx, vy, kind, car }; pool.push(n); return n; }
    o.x = x; o.y = y; o.z = z; o.r = r; o.vx = vx; o.vy = vy; o.kind = kind; o.car = car; o.key = undefined;
    return o;
  };
  // A piece of furniture lying loose: in the way of the traffic and the people on foot.
  const pieceObstacle = (x: number, y: number, z: number, r: number, vx: number, vy: number, key: object) => {
    const o = obstacle(x, y, z, r, vx, vy, 'piece');
    o.key = key;
    hash.add(o);
    carHash.add(o);
  };
  const kickBack: [number, number] = [0, 0];
  const person = (p: { x: number; y: number; gz?: number; vx: number; vy: number }) => hash.add(obstacle(p.x, p.y, p.gz, 0.4, p.vx, p.vy, 'person'));
  // (The car's circles as `circles()` places them, without making the list.)
  const pushCar = (h: SpatialHash<Obstacle>, c: Car) => {
    const cs = Math.cos(c.h), sn = Math.sin(c.h), kind = c.mode === 'player' ? 'player' : 'car', offsets = c.offsets;
    for (let i = 0; i < offsets.length; i++) {
      const x = c.x + cs * offsets[i], y = c.y + sn * offsets[i];
      if (h === hash) {
        const o = obstacle(x, y, c.gz, c.r, c.vx, c.vy, kind, c);
        h.add(o);
        carHash.add(o);
      } else h.add({ x, y, z: c.gz, r: c.r, vx: c.vx, vy: c.vy, kind, car: c });
    }
  };
  // On a bridge and under it: two things that don't meet.
  const apart = (a: { gz?: number }, b: { gz?: number }) => a.gz !== undefined && b.gz !== undefined && Math.abs(a.gz - b.gz) > 3;
  // A car on the road above a tunnel you walk in (or under your bridge) is out of reach.
  const apartOnFoot = (c: Car) => { world.track(c); world.track(walker); return apart(c, walker); };
  const moving = (c: Car) => c.mode === 'player' || !!c.physics || c.vx * c.vx + c.vy * c.vy > 0.0025 || Math.abs(c.w) > 0.01; // over 5 cm/s (or still tumbling: physicalHandling.ts)
  let restingCount = -1;
  const syncResting = () => {
    if (incremental) { restingByCar.sync(loose, moving); return; }
    let n = 0, stale = restingStale;
    for (const c of loose) {
      if (moving(c)) { stale ||= !!c.resting; continue; }
      n++;
      stale ||= !c.resting || !c.restAt || c.restAt[0] !== c.x || c.restAt[1] !== c.y || c.restAt[2] !== c.h;
    }
    if (!stale && n === restingCount) return;
    restingWhole.clear();
    for (const c of loose) {
      c.resting = !moving(c);
      if (!c.resting) continue;
      pushCar(restingWhole, c);
      c.restAt = [c.x, c.y, c.h];
    }
    restingCount = n;
    restingStale = false;
  };
  let spawnT = 0;

  // The lists a step makes, kept for the next one (each is filled afresh where it's used).
  const trafficHits: { ag: TrafficAgent; b: Car; pen: number; closing: number }[] = [], standingNear: Obstacle[] = [];
  const moverList: Car[] = [], copList: Car[] = [], threatList: Car[] = [], activeList: Car[] = [], doneSet = new Set<Car>(), tramList: TramBody[] = [];

  // One step of everything that moves (several per frame while a tram ride is sped up).
  let jolt = 0; // the hardest hit your own vehicle took this step
  const simulate = (dt: number, ctl: Controls) => {
    const raceCar = event.active ? inCar : null;
    const beforeX = raceCar?.x ?? 0, beforeY = raceCar?.y ?? 0;
    jolt = 0;
    clock.advance(dt);
    if (frozen > 0) {
      frozen -= dt;
      Object.assign(ctl, { move: 0, turn: 0, aim: null, run: false, brake: true });
    }
    stepArrest(dt);
    health.update(dt);
    if (wastedT > 0 && (wastedT -= dt) <= 0) comeRound();
    assisted = false;
    // Getting in or out through a door: the figure is moved for you, the car held still.
    const scripted = getIn.active;
    if (scripted) {
      Object.assign(ctl, { move: 0, turn: 0, aim: null, run: false, brake: true });
      if (walker.down > 0) getIn.cancel();
      else getIn.update(dt);
    }
    const footView = !testkit?.cam && !!testkit?.eyes && !scripted && !arrest.active &&
      !inCar && !inHeli && !ride.on && !boats.me && !funicular.me && !ferries.me && !passenger() && walker.down <= 0;
    if (!footView && gaitActive) gait.reset();
    gaitActive = footView;
    if (inCar) {
      // Falling off or being hurt can clear inCar during this step. Finish handling
      // the vehicle we updated even after the player has left it.
      const car = inCar;
      // (Each view has its own handling: carHandling.)
      const handling = carHandling[cameraChoice.get()];
      let steer = ctl.aim ? steerToward(inCar, ctl.aim.h, ctl.move) : ctl.turn;
      if (ctl.run) {
        const a = assist.steer(inCar, steer, handling !== 'classic' ? inCar.physics ?? inCar.suspension : undefined);
        if (a !== null) { steer = a; assisted = true; }
      } else assist.reset();
      held = ctl.aim && !assisted ? { h: ctl.aim.h, throttle: ctl.move, handbrake: ctl.brake } : null;
      // Keeping to the lane, you keep to the speed limit too.
      const cap = assisted ? (assist.limit ?? 50) / 3.6 : null;
      inCar.touchDriving = touch.active;
      const upright = !car.roll && !car.physics?.tipped;
      // (A bus stands still while its doors are open, and until they've shut.)
      const doorsOpen = towing.locked(inCar) || stopWaiting.doorsOpen(inCar) || (isBus(inCar) && !!inCar.door && inCar.door[2] + inCar.door[3] > 0.02);
      const hit = car.update(dt, { throttle: doorsOpen ? 0 : ctl.move, steer, handbrake: doorsOpen || ctl.brake, cap }, grid, handling);
      // Rolling over (rollover.ts, or physicalHandling.ts): each landing on a new corner
      // knocks you about.
      if (car.roll || car.physics?.tipped) {
        if (upright) telemetry.did('rolled a car over');
        if ((car.roll?.moving || car.physics?.tumbling) && hit > 4) hurt(hit * 0.6);
      }
      if (hit > 6) { shake = Math.min(1.2, shake + hit * 0.04); hapticCrash(hit); }
      jolt = hit;
      if (inCar === car && car.fell) throwOff(car.fell);
      // Over a bridge's parapet (physicalHandling.ts): into the river, back on the deck; onto
      // the ground, a long drop hurts you.
      if (car.splashed) { car.splashed = false; showBanner(t('Back where you went over after a splash')); }
      if (car.dropped) {
        const hard = Math.min(1, (car.dropped - 8) / (35 - 8));
        car.dropped = 0;
        if (hard > 0) hurt(100 * hard);
      }
    } else if (!scripted && !arrest.active && !inHeli && !ride.on && !boats.me && !funicular.me && !ferries.me && !passenger()) {
      // In first person, looking round turns you: you walk the way you look.
      const eyes = !testkit?.cam && testkit?.eyes;
      // And like any first-person game, the mouse turns and A/D step sideways.
      if (eyes && eyes.yaw && walker.down <= 0) { walker.h += THREE.MathUtils.degToRad(eyes.yaw); eyes.yaw = 0; }
      // In the headset you walk the way your head faces.
      if (vr?.active && walker.down <= 0) walker.h = vr.headH;
      const x = walker.x, y = walker.y;
      walker.update(dt, eyes ? { ...ctl, strafe: true } : ctl);
      // Into a bin at a run, a container walking, a piece lying loose: kicked along, and a
      // heavy one holds you back.
      if (walker.down <= 0 && !walker.flight && walker.z < 0.5) {
        const [bx, by] = looseFurniture.kick(walker, walker.level ?? 0, kickBack);
        // A café's chalkboard run into goes over (signFalls.ts: the lightest of the posts).
        const pace = Math.hypot(walker.vx, walker.vy);
        if (pace > 2.5) for (const p of posts.near(walker.x, walker.y, 0.35)) {
          if (p.tough < 1.5 && (p.x - walker.x) * walker.vx + (p.y - walker.y) * walker.vy > 0) posts.knock(p, Math.atan2(walker.vy, walker.vx), pace);
        }
        if (bx && !walker.blocked(walker.x + bx, walker.y)) walker.x += bx;
        if (by && !walker.blocked(walker.x, walker.y + by)) walker.y += by;
      }
      if (footView) {
        const contact = gait.advance(dt, Math.hypot(walker.x - x, walker.y - y), walker.jumping || !!walker.flight);
        if (contact && sound.on) {
          const footing = walker.perch > .25 ? 'hard' : world.footSurface(walker.x, walker.y, walker.level);
          const snow = weather.now.cover;
          const exposed = snow > .48 && rainSurface(walker.x, -walker.y) < walker.mesh.position.y + 1;
          sound.footfall(contact, gait.strength, exposed ? snowFooting(footing, snow, weather.now.cleared) : footing, !!testkit?.eyes?.third);
        }
      }
    }
    // In the helicopter Space climbs and Shift comes down.
    const heliTurn = inHeli && ctl.aim ? clamp(turnOf(inHeli.h, ctl.aim.h) * 1.2, -1, 1) : ctl.turn;
    for (const c of choppers) {
      if (!c.update(dt, c === inHeli ? { move: ctl.move, turn: heliTurn, up: ctl.brake, down: ctl.run } : null)) continue;
      const distance = Math.hypot(c.x - px(), c.y - py(), c.z - (inHeli?.z ?? walker.flight?.height ?? ground(px(), py(), inCar || walker)));
      fires.fireball(c.x, c.y, c.z + 0.6);
      sound.boom(distance, c.x - px(), c.y - py());
      hapticBlast(distance);
      shake = Math.max(shake, 1.4 * 30 / (30 + distance));
      if (c === inHeli) {
        Object.assign(walker, { x: c.x, y: c.y, level: c.level, gz: c.z, _tx: c.x, _ty: c.y });
        walker.mesh.visible = true;
        inHeli = null;
        walker.sync();
      }
      hurt(MAX_HEALTH * Math.max(0, 1 - distance / BLAST));
      for (const other of choppers) if (other !== c) {
        const d = Math.hypot(other.x - c.x, other.y - c.y, other.z - c.z);
        other.hit(120 * Math.max(0, 1 - d / BLAST));
      }
      for (const car of carsNear(c.x, c.y, BLAST)) {
        const d = Math.hypot(car.x - c.x, car.y - c.y, ground(car.x, car.y, car) - c.z);
        car.damage += 120 * Math.max(0, 1 - d / BLAST);
        fires.check(car);
      }
    }

    towing.update(dt,inCar || inHeli || walker,inCar);
    const movers = moverList;
    movers.length = 0;
    // A car that has just stopped, or was just put down, takes one more step (out of any
    // wall it stands in) and its turn in the collisions below; pushed, it takes another.
    for (const c of loose) {
      if (moving(c)) { movers.push(c); c.settled = false; } else if (!c.settled) { movers.push(c); c.settled = true; }
    }
    for (const c of movers) c.update(dt, null, grid);
    const me = inCar || inHeli || walker;
    police.update(dt, { x: me.x, y: me.y, z: inHeli ? inHeli.z : ground(me.x, me.y, inCar || walker), level: inHeli ? 0 : world.track(inCar || walker), vx: me.vx, vy: me.vy, speed: Math.hypot(me.vx, me.vy), car: inCar, air: !!walker.flight || (!inHeli && walker.onRoof) || (!!inHeli && !inHeli.landed) || ride.on || passenger(), riding: ride.on || passenger(), duty: inCar?.type === 'fire' || inCar?.type === 'ambulance', armed: gunOn() });
    inspector.update(dt, { x: me.x, y: me.y, h: inCar ? inCar.h : walker.h, onFoot: !inCar && !inHeli && !ride.on && !passenger() && !boats.me && !funicular.me && !ferries.me, inVehicle: !!inCar || !!inHeli || passenger() || !!boats.me });
    brigade.update(dt, me);
    ambulances.update(dt, me);
    refuse.update(dt, me);
    cannon.update(dt, inCar, cannonHeld, (x, y) => ground(x, y));
    if (cannon.jet && inCar) {
      // The water puts out burning cars and knocks people (and officers) over, gently.
      const car = inCar, { x: dx, y: dy } = cannon.dir;
      for (const c of allCars()) if (c !== car && fires.onFire(c) && cannon.hit(car, c.x, c.y, 2 + c.spec.L / 2) >= 0) fires.douse(c, dt * HOSE);
      for (const p of crowd.people) {
        if (p.state === 'down' || cannon.hit(car, p.x, p.y, 1.8) < 0) continue;
        crowd.knock(p, dx * 3, dy * 3);
        stats.knocked++;
        police.crime('knock', p.x, p.y);
      }
      for (const o of police.officers) {
        if (o.down > 0 || cannon.hit(car, o.x, o.y, 1.8) < 0) continue;
        police.knock(o, dx * 3, dy * 3);
        police.crime('hitCop', o.x, o.y);
      }
      for (const f of brigade.crew) if (f.down <= 0 && cannon.hit(car, f.x, f.y, 1.8) >= 0) brigade.knock(f, dx * 3, dy * 3);
    }
    const cops = copList;
    cops.length = 0;
    for (const p of police.cars) cops.push(p.car);
    for (const e of brigade.engines) cops.push(e.car);
    for (const r of ambulances.rigs) cops.push(r.car);

    // Everything the traffic, trams and people need to look out for.
    hash.clear();
    carHash.clear();
    pooled = 0;
    for (const a of traffic.agents) pushCar(hash, a.car);
    for (const c of movers) pushCar(hash, c);
    syncResting();
    for (const c of cops) pushCar(hash, c);
    if (inCar) pushCar(hash, inCar);
    else if (!inHeli && !ride.on && !passenger()) hash.add(obstacle(walker.x, walker.y, walker.flight?.height ?? walker.gz, 0.5, walker.vx, walker.vy, 'player'));
    // (People walking along the pavement only where a car is driving along it too.)
    traffic.gatherPavementCars();
    // (Someone standing at a bus stop or with a tour group: where they stand in the street.)
    for (const p of crowd.people) {
      if (p.state === 'hold' ? onCarriageway(p.x, p.y) || traffic.pavementNear(p.x, p.y, 12)
        : p.state !== 'walk' || p.e.side === 0 || traffic.pavementNear(p.x, p.y, 12)) person(p);
    }
    for (const o of police.officers) person(o);
    for (const o of brigade.crew) person(o);
    for (const o of ambulances.crew) person(o);
    for (const o of refuse.walking) hash.add(obstacle(o.x, o.y, undefined, 0.4, o.vx, o.vy, 'person')); // (wherever they stand: no height)
    if (inspector.person) person(inspector.person);
    const tramBodies = trams.bodies(px(), py(), LIFE_RADIUS + 100, tramList);
    for (const t of tramBodies) for (const [x, y] of t.circles) hash.add(obstacle(x, y, undefined, 1.25, t.vx, t.vy, 'tram'));
    // At a stop without an island the passengers step off into the lane beside the tram:
    // the cars stop behind it until it goes (tramStopPaint.ts).
    for (const t of tramBodies) {
      if (t.v.speed > 0.5) continue;
      for (const l of world.tramLanes.values()) {
        if (Math.abs(l.x - t.x) > 40 || Math.abs(l.y - t.y) > 40) continue;
        const fx = Math.cos(l.ang), fy = Math.sin(l.ang);
        // Standing at this stop, on its track: its front by the halt, its body in line with the lane.
        let back = 0, front = -Infinity, onTrack = true;
        for (const [x, y] of t.circles) {
          const s = (x - l.x) * fx + (y - l.y) * fy, d = (x - l.x) * fy - (y - l.y) * fx;
          if (Math.abs(d) > 1 || s > 6) { onTrack = false; break; }
          back = Math.min(back, s); front = Math.max(front, s);
        }
        if (!onTrack || back > -5 || front < -8) continue;
        const r = Math.min(1.25, (l.far - l.near) / 2), mid = (l.near + l.far) / 2;
        for (let s = -l.from; s > Math.max(-l.to, back - 2); s -= 2) hash.add(obstacle(l.x + fx * s + fy * mid, l.y + fy * s - fx * mid, undefined, r, 0, 0, 'stop'));
      }
    }
    const funiBodies = funicular.bodies(px(), py(), LIFE_RADIUS + 100);
    for (const f of funiBodies) for (const [x, y] of f.circles) hash.add(obstacle(x, y, f.gz, f.line.spec.w / 2, f.vx, f.vy, 'tram'));
    looseFurniture.each(pieceObstacle);

    traffic.emergency = [...police.chasing, ...brigade.engines.filter((e) => e.phase === 'go' && !e.wrecked), ...ambulances.rigs.filter((r) => r.phase === 'go' && !r.wrecked)].map((e) => e.car);
    // Yours too, with the siren on.
    if (ownBeacon(inCar) === 'siren') traffic.emergency.push(inCar!);
    traffic.update(dt, obstacles, clock.t);
    // (What lies loose where a car does drive is shoved aside, a tram's too.)
    if (looseFurniture.any) {
      for (const a of traffic.agents) looseFurniture.brush(a.car);
      for (const t of tramBodies) for (const [x, y] of t.circles) looseFurniture.sweep(t, x, y, undefined, 1.25, t.vx, t.vy, Infinity, kickBack);
    }
    // In view or not, each car keeps track of whether it's on a bridge or under it.
    for (const a of traffic.agents) world.track(a.car);

    // Trams stop for whatever is on the track in front of them; one waiting to move
    // across to the other track at a terminus with no loop does it out of sight.
    if (ride.driving) {
      ride.drives(dt, ctl);
      const hit = ride.drive!.hit;
      ride.drive!.hit = 0;
      if (hit > 0) { shake = Math.min(1.2, shake + hit * 0.06); hapticCrash(hit); }
    }
    ride.coast(dt);
    trams.update(dt, { near: obstacles, x: px(), y: py(), r: LIFE_RADIUS + 100, seen: (x, y) => !offscreen(x, y) });
    if (ride.on) ride.seat(walker);
    taxi.seat();
    busRide.seat(walker);
    funicular.update();
    if (funicular.me) funicular.seat(walker);
    ferries.update(dt);
    if (ferries.me) ferries.seat(walker);
    boats.update(dt, px(), py(), ctl);
    if (boats.me) { walker.x = boats.me.x; walker.y = boats.me.y; walker.h = boats.me.h; walker.vx = walker.vy = 0; }

    const threats = threatList;
    threats.length = 0;
    if (inCar) threats.push(inCar);
    for (const c of movers) if (c.speed > 5) threats.push(c);
    for (const c of cops) if (c.speed > 5) threats.push(c);
    stopWaiting.update(dt);
    marketCustomers.update(dt);
    tours.update(dt);
    crowd.update(dt, threats, carsOnly, (x, y) => !offscreen(x, y),
      gaitActive && !testkit?.eyes?.third && !walker.flight && walker.z < .5 && walker.perch < .4 ? walker : undefined);
    bags.update(dt, px(), py());
    if (raceCar && raceCar===inCar && event.block(raceCar,beforeX,beforeY)) showBanner(t('Marathon · Road closed'));
    if (messageIn>0 && !dialog.active && (messageIn-=dt)<=0)
      showBanner(t('Vorel · Same time next week? I have a harder job for you.'));
    if (event.active) race.elapsed+=dt;
    missions.update(dt);
    empire.tick(dt);
    shootStep(dt);

    // ---- Collisions ------------------------------------------------------
    // Two cars that have just met: the lamps the blow landed on break.
    const smash = (a: Car, b: Car, hit: number) => {
      a.knock(contact.x, contact.y, hit, -contact.nx, -contact.ny); b.knock(contact.x, contact.y, hit, contact.nx, contact.ny);
      if (hit < 1) return;
      if (a.mode === 'loose') tipBike(a, a.x - contact.x, a.y - contact.y);
      if (b.mode === 'loose') tipBike(b, b.x - contact.x, b.y - contact.y);
    };
    const active = activeList;
    active.length = 0;
    if (inCar) active.push(inCar);
    for (const c of movers) active.push(c);
    for (const c of cops) active.push(c);
    // A car a tram is pushing off its track, even while it still stands.
    for (const c of trams.shoved()) if (!active.includes(c)) active.push(c);
    for (const heli of choppers) {
      if (heli.wrecked || Math.hypot(heli.x - me.x, heli.y - me.y) > LIFE_RADIUS) continue;
      for (const car of carsNear(heli.x, heli.y, 8, nearA)) {
        const dz = heli.z - (car.gz ?? ground(car.x, car.y, car));
        if (dz > car.spec.H || dz < -3 || car.gap(heli.x, heli.y) > 1.3) continue;
        const dx = heli.x - car.x, dy = heli.y - car.y, d = Math.hypot(dx, dy) || 1;
        const closing = ((car.vx - heli.vx) * dx + (car.vy - heli.vy) * dy) / d;
        if (closing <= 5) continue;
        heli.impact(closing);
        car.takeImpactDamage(Math.max(0, closing - 8));
        car.vx -= closing * dx / d;
        car.vy -= closing * dy / d;
      }
    }
    const done = doneSet;
    done.clear();
    for (const a of active) {
      done.add(a);
      const ca = a.circles();
      for (const b of carsNear(a.x, a.y, 8, nearA)) {
        if (b === a || done.has(b) || !near(a, b, 7) || apart(a, b)) continue;
        const cb = b.circles();
        if (b.mode === 'traffic') {
          if (!touching(ca, cb, a.r + b.r)) continue;
          const d = Math.hypot(b.x - a.x, b.y - a.y) || 1;
          const closing = ((a.vx - b.vx) * (b.x - a.x) + (a.vy - b.vy) * (b.y - a.y)) / d;
          const ag = traffic.agents.find((x) => x.car === b);
          if (policeDebugOn && a === inCar) policeCollision(b, {
            otherVehicle: b.type, otherMode: b.mode, x: b.x, y: b.y,
            closingKmh: +(closing * 3.6).toFixed(1), thresholdKmh: 12.6,
            crime: closing > 3.5 && ag ? (b.type === 'police' ? 'hitCop' : 'wreck') : 'none from the traffic-crash rule: closing speed too low or no traffic driver',
          });
          if (closing > 3.5 && ag) {
            traffic.release(ag, true);
            b.mode = 'loose';
            loose.push(b);
            throwRider(b, a.vx, a.vy, closing > HURTS ? 1 : 0);
            if (a.mode !== 'police') stats.wrecked++;
            if (a === inCar) police.crime(b.type === 'police' ? 'hitCop' : 'wreck', b.x, b.y, b);
            const hit = collideBodies(a, ca, a.r, 1 / a.mass, b, cb, b.r, 1 / b.mass);
            smash(a, b, hit);
            if (a === inCar) jolt = Math.max(jolt, hit);
            if (hit > 8) { a.takeImpactDamage(hit - 8); b.takeImpactDamage(hit - 8); }
            if (a === inCar) fires.blame(b);
          } else {
            const hit = collideBodies(a, ca, a.r, 1 / a.mass, b, cb, b.r, 0);
            if (hit) a.settled = false;
            smash(a, b, hit);
            if (a === inCar) jolt = Math.max(jolt, hit);
            if (a === inCar && b.type === 'police' && (a.vx * (b.x - a.x) + a.vy * (b.y - a.y)) / d > 3) police.crime('hitCop', b.x, b.y, b);
          }
          continue;
        }
        const player = a === inCar ? a : b === inCar ? b : null;
        const other = player === a ? b : a;
        // Before the collision changes velocities: don't blame a stopped player for
        // another car driving into them. Use the moving-traffic crash threshold.
        const towardOther = player ? (player.vx * (other.x - player.x) + player.vy * (other.y - player.y)) / (Math.hypot(other.x - player.x, other.y - player.y) || 1) : 0;
        const hit = collideBodies(a, ca, a.r, 1 / a.mass, b, cb, b.r, 1 / b.mass);
        const wreckCrime = !!player && other.type !== 'police' && other.mode !== 'police' && hit > 3.5 && towardOther > 3;
        if (wreckCrime) police.crime('wreck', other.x, other.y, other);
        if (policeDebugOn && hit > 0 && (a === inCar || b === inCar)) {
          policeCollision(other, { otherVehicle: other.type, otherMode: other.mode, x: other.x, y: other.y,
            impactKmh: +(hit * 3.6).toFixed(1), playerApproachKmh: +(towardOther * 3.6).toFixed(1),
            crime: wreckCrime ? 'wreck' : 'no ordinary wreck crime: light impact, player not driving into the other car, or police-car impact checked separately',
          });
        }
        if (hit) a.settled = b.settled = false;
        smash(a, b, hit);
        if (a === inCar || b === inCar) jolt = Math.max(jolt, hit);
        if (hit > 8) { a.takeImpactDamage(hit - 8); b.takeImpactDamage(hit - 8); }
        if (hit > 8 && a === inCar) fires.blame(b);
        else if (hit > 8 && b === inCar) fires.blame(a);
        if (hit > 6 && (a === inCar || b === inCar)) { shake = Math.min(1.2, shake + hit * 0.04); hapticCrash(hit); }
        // Driving into a police car (not them into you).
        if (a === inCar && b.mode === 'police' && hit > 2) {
          const d = Math.hypot(b.x - a.x, b.y - a.y) || 1;
          if ((a.vx * (b.x - a.x) + a.vy * (b.y - a.y)) / d > 3) police.crime('hitCop', b.x, b.y, b);
        }
      }
    }
    // Cars in traffic against the cars standing still (parked, left, wrecked), which the
    // loop above never pairs: one that drives into a standing car crashes into it and
    // leaves the traffic; one that noses deep into it, squeezing past, shoves it aside.
    const hits = trafficHits;
    hits.length = 0;
    for (const ag of traffic.agents) {
      const a = ag.car;
      if (a.speed < 0.3) continue;
      standingNear.length = 0;
      resting.near(a.x, a.y, 8, standingNear);
      // (Each of the standing cars' circles against the line through this car's, as
      // wide as they are: no lists made for the many parked cars beside the lane.)
      const fx = Math.cos(a.h), fy = Math.sin(a.h), end = a.spec.L / 2 - a.r;
      for (const o of standingNear) {
        const b = o.car;
        if (!b || b === a || b.mode === 'traffic') continue;
        const along = clamp((o.x - a.x) * fx + (o.y - a.y) * fy, -end, end);
        const dx = o.x - a.x - fx * along, dy = o.y - a.y - fy * along, rr = a.r + o.r;
        if (dx * dx + dy * dy >= rr * rr || apart(a, b)) continue;
        // How deep, and how fast it closes in across the contact: brushing past a parked
        // car is neither a crash nor a shove.
        const d = Math.sqrt(dx * dx + dy * dy) || 1, pen = rr - d, closing = (a.vx * dx + a.vy * dy) / d;
        const h = hits.find((h) => h.b === b && h.ag === ag);
        if (!h) hits.push({ ag, b, pen, closing });
        else if (pen > h.pen) { h.pen = pen; h.closing = closing; }
      }
    }
    for (const { ag, b, pen, closing } of hits) {
      const a = ag.car;
      if (!traffic.agents.includes(ag) || (closing <= 3.5 && pen < 0.25)) continue;
      const ca = a.circles(), cb = b.circles();
      if (closing > 3.5) {
        traffic.release(ag, true);
        a.mode = 'loose';
        loose.push(a);
        throwRider(a, a.vx, a.vy, closing > HURTS ? 1 : 0);
        const hit = collideBodies(a, ca, a.r, 1 / a.mass, b, cb, b.r, 1 / b.mass);
        smash(a, b, hit);
        if (hit > 8) { a.takeImpactDamage(hit - 8); b.takeImpactDamage(hit - 8); }
      } else collideBodies(a, ca, a.r, 0, b, cb, b.r, 1 / b.mass);
      b.settled = false;
    }
    // Trams: nothing moves one, and it shoves aside any car in its way, parked or
    // driving, instead of running over it. A car in traffic it hits leaves the traffic.
    for (const t of tramBodies) {
      const tz = { gz: t.v.levels?.[1]?.gz };
      for (const a of carsNear(t.x, t.y, 20, nearA)) {
        if (!near(a, t, 22) || apart(a, tz)) continue;
        const ca = a.circles();
        if (a.mode === 'traffic') {
          if (!touching(t.circles, ca, 1.25 + a.r)) continue;
          const d = Math.hypot(a.x - t.x, a.y - t.y) || 1;
          const closing = ((t.vx - a.vx) * (a.x - t.x) + (t.vy - a.vy) * (a.y - t.y)) / d;
          const ag = traffic.agents.find((x) => x.car === a);
          if ((closing < 1 && !t.v.shove.includes(a)) || !ag) continue; // only just touching: the car is braking for the tram
          traffic.release(ag, true);
          a.mode = 'loose';
          loose.push(a);
          throwRider(a, t.vx, t.vy);
          if (t.v.driven && t.v.rider) { stats.wrecked++; police.crime('wreck', a.x, a.y, a); }
        }
        const hit = collideBodies(t, t.circles, 1.25, 0, a, ca, a.r, 1 / a.mass);
        if (hit >= 1 && a.mode === 'loose') tipBike(a, a.x - contact.x, a.y - contact.y);
        // Pushing a car off the track: ahead, and to the right, away from the other track.
        if (hit && t.v.shove.includes(a)) {
          const ang = t.v.parts[2].ang, rx = Math.sin(ang), ry = -Math.cos(ang);
          const lat = a.vx * rx + a.vy * ry;
          if (lat < SHOVE) { a.vx += rx * (SHOVE - lat); a.vy += ry * (SHOVE - lat); }
        }
        if (hit > 6 && a === inCar) { shake = Math.min(1.2, shake + hit * 0.04); hapticCrash(hit); }
        if (a === inCar) jolt = Math.max(jolt, hit);
      }
    }
    // Funicular cars: nothing moves one either.
    for (const f of funiBodies) {
      const r = f.line.spec.w / 2;
      for (const a of carsNear(f.x, f.y, f.line.spec.len / 2 + 5, nearA)) {
        if (apart(a, f)) continue;
        const hit = collideBodies(f, f.circles, r, 0, a, a.circles(), a.r, 1 / a.mass);
        if (hit > 6 && a === inCar) { shake = Math.min(1.2, shake + hit * 0.04); hapticCrash(hit); }
        if (a === inCar) jolt = Math.max(jolt, hit);
      }
    }
    // (A motorbike is heavier and steadier than a bicycle: it takes a harder knock, about 43 km/h into a wall, to come off.)
    if (inCar?.two && jolt > (inCar.two === 'moto' ? 12 : 7)) throwOff();

    // People and cars
    // `onHit` returns true to let `who` in over the car rather than out of it.
    const bump = (who: { x: number; y: number; gz?: number }, rad: number, onHit: (car: Car, nx: number, ny: number, d: number) => boolean | void) => {
      for (const c of carsNear(who.x, who.y, 5, nearB)) {
        if (!near(who, c, 4) || apart(who, c)) continue;
        // The car as one rounded box (the line through its circles, as wide as they
        // are), so there's no gap between the circles to slip into; out to the nearest
        // point of its outline.
        const fx = Math.cos(c.h), fy = Math.sin(c.h), end = c.spec.L / 2 - c.r, min = c.r + rad;
        const along = clamp((who.x - c.x) * fx + (who.y - c.y) * fy, -end, end);
        const cx = c.x + fx * along, cy = c.y + fy * along;
        const d = Math.hypot(who.x - cx, who.y - cy);
        if (d >= min) continue;
        const nx = d > 1e-6 ? (who.x - cx) / d : -fy, ny = d > 1e-6 ? (who.y - cy) / d : fx;
        if (onHit(c, nx, ny, d)) continue;
        if (!grid.at(cx + nx * min, cy + ny * min)) { who.x = cx + nx * min; who.y = cy + ny * min; }
      }
    };
    // Nobody walks through a tram or a funicular car: out to the nearer side (knocked over if it's moving).
    const closeTrams = tramBodies.filter((t) => near(t, { x: px(), y: py() }, 150));
    const open = (x: number, y: number) => !grid.at(x, y);
    const offTrams = (who: { x: number; y: number; gz?: number }, rad: number, free: (x: number, y: number) => boolean, onHit?: (vx: number, vy: number, driven: boolean) => void) => {
      for (const t of closeTrams) {
        if (!near(who, t, 18)) continue;
        const n = pushOutOfTram(t, who, rad, free);
        if (n && onHit && t.vx * n[0] + t.vy * n[1] > 2) onHit(t.vx + n[0] * 2, t.vy + n[1] * 2, !!t.v.driven && !!t.v.rider);
      }
      // (And out of a funicular car; knocked over if it's coming at them.)
      const f = funiBodies.length ? funicular.pushOut(who, rad, free) : null;
      if (f && onHit && f.c.vx * f.nx + f.c.vy * f.ny > 1) onHit(f.c.vx + f.nx * 2, f.c.vy + f.ny * 2, false);
    };
    for (const p of crowd.people) {
      if (!near(p, { x: px(), y: py() }, 120)) continue;
      offTrams(p, 0.3, open, (vx, vy, yours) => {
        // The tram you are driving: they leap clear.
        if (!yours || p.state === 'down') return;
        const m = Math.hypot(vx, vy) || 1;
        crowd.leap(p, -vy / m, vx / m);
      });
      bump(p, 0.3, (c, nx, ny) => {
        if (c.spec.two !== 'bike' && c.speed > 3 && p.state !== 'down' && c.mode !== 'traffic') {
          crowd.leap(p, nx, ny);
        }
      });
    }
    for (const o of police.officers) {
      offTrams(o, 0.3, open);
      bump(o, 0.3, (c, nx, ny) => {
        if (c.speed > 3 && o.down <= 0) {
          police.knock(o, c.vx * 0.9 + nx * 2, c.vy * 0.9 + ny * 2);
          crash(c, o, c.speed, 'person', o.x, o.y, c.spec.mass);
          if (c === inCar) police.crime('hitCop', o.x, o.y);
        }
      });
    }
    for (const m of ambulances.crew) {
      offTrams(m, 0.3, open);
      bump(m, 0.3, (c, nx, ny) => {
        if (c.speed > 3 && m.down <= 0) ambulances.knock(m, c.vx * 0.9 + nx * 2, c.vy * 0.9 + ny * 2);
      });
    }
    for (const m of refuse.walking) {
      offTrams(m, 0.3, open);
      bump(m, 0.3, (c, nx, ny) => {
        if (c.speed > 3 && m.down <= 0) {
          refuse.knock(m, c.vx * 0.9 + nx * 2, c.vy * 0.9 + ny * 2);
          crash(c, m, c.speed, 'person', m.x, m.y, c.spec.mass);
          if (c === inCar) police.crime('knock', m.x, m.y);
        }
      });
    }
    for (const f of brigade.crew) {
      offTrams(f, 0.3, open);
      bump(f, 0.3, (c, nx, ny) => {
        if (c.speed > 3 && f.down <= 0) brigade.knock(f, c.vx * 0.9 + nx * 2, c.vy * 0.9 + ny * 2);
      });
    }
    const ip = inspector.person;
    if (ip) {
      offTrams(ip, 0.3, open);
      bump(ip, 0.3, (c, nx, ny) => {
        if (c.speed > 3 && ip.down <= 0) {
          inspector.knock(c.vx * 0.9 + nx * 2, c.vy * 0.9 + ny * 2);
          crash(c, ip, c.speed, 'person', ip.x, ip.y, c.spec.mass);
          if (c === inCar) police.crime('knock', ip.x, ip.y);
        }
      });
    }
    if (!walker.flight && !walker.onRoof && !inCar && !inHeli && !ride.on && !getIn.active && !arrest.active) {
      offTrams(walker, 0.35, (x, y) => !walker.blocked(x, y), (vx, vy) => {
        if (walker.down <= 0) { walker.knock(vx, vy); hurt(Math.hypot(vx, vy) * 2.5); shake = 0.8; }
      });
      // Standing on a car that drives off: it carries you round with it, until it's
      // going too fast to keep your feet and throws you off to the side.
      if (onCar && walker.down <= 0 && walker.perch > 0.3) {
        const { c } = onCar, dh = c.h - onCar.h, cs = Math.cos(dh), sn = Math.sin(dh);
        const rx = walker.x - onCar.x, ry = walker.y - onCar.y;
        const x = c.x + rx * cs - ry * sn, y = c.y + rx * sn + ry * cs;
        if (!walker.blocked(x, y)) { walker.x = x; walker.y = y; }
        walker.h += dh;
        if (c.speed > 8) {
          const lx = -Math.sin(c.h), ly = Math.cos(c.h), side = (walker.x - c.x) * lx + (walker.y - c.y) * ly >= 0 ? 1 : -1;
          walker.knock(c.vx * 0.6 + side * lx * 3, c.vy * 0.6 + side * ly * 3);
          shake = 0.6;
        }
      }
      // Jump at a car that's standing still (or step across from one you're already on)
      // and you scramble up onto it, over its bonnet, roof or boot, and drop off the far
      // side. Not bikes and motorbikes, and you can't jump onto one that's moving.
      let top = 0, under: Car | null = null;
      bump(walker, 0.35, (c, nx, ny, d) => {
        if (!c.two && walker.down <= 0 && (c.speed < 2 ? walker.jumping || walker.perch > 0.3 : c === onCar?.c && walker.perch > 0.3)) {
          if (d < c.r) {
            const t = c.topAt(walker.x, walker.y);
            if (t > top) { top = t; under = c; }
          }
          return true;
        }
        if (c.speed > 4 && walker.down <= 0 && !walker.airborne) { walker.knock(c.vx + nx * 2, c.vy + ny * 2); hurt(c.speed * 2.5); shake = 0.6; crash(c, walker, c.speed, 'person', walker.x, walker.y, c.spec.mass); }
      });
      // Up quickly, down as fast as you'd drop.
      walker.perch = top > walker.perch ? walker.perch + (top - walker.perch) * Math.min(1, dt * 14) : Math.max(top, walker.perch - dt * 5);
      const u = under as Car | null;
      onCar = u && walker.down <= 0 ? { c: u, x: u.x, y: u.y, h: u.h } : null;
      walker.sync();
    } else onCar = null;

    // Furniture knocked loose, tumbling and coming to rest.
    looseFurniture.update(dt);
    // Young trees snapped by a car, coming down (treeFalls.ts).
    treeFalls.update();
    // Cars smoking, burning and blowing up (the ones that could have been hurt this step).
    fires.update(dt, active, { x: camPos.x, y: -camPos.z, r: viewRadius() + 40 });

    // Keep life around the player: traffic and people follow you, far ones are recycled.
    lifeT -= dt;
    if (lifeT < 0) {
      lifeT = 0.5;
      if (traffic.scheduled227 && !testkit?.quiet) {
        const x = px(), y = py(), clear = lifeSpots(x, y, 25);
        const active = new Set(traffic.agents.flatMap((a) => a.bus?.schedule ? [a.bus] : []));
        const atStop = !inCar && !inHeli ? busStop?.lines[0] : undefined;
        const platform = atStop?.line.stops[atStop.i][2];
        busPilot.update(clock.t, active, (sx, sy) => Math.hypot(sx - x, sy - y) < LIFE_RADIUS, platform,
          (line, along, max, schedule) => {
            const p = line.path.at(along);
            return traffic.sendScheduledBus(line, along, max, schedule,
              (sx, sy) => offscreen(sx, sy) && clear(sx, sy) && world.loaded.has(world.keyAt(sx, sy)),
              edgesNear(p.x, p.y, 190));
          });
      }
      if (pavementDrivers.update(0.5, loose, px(), py(), (x, y) => !offscreen(x, y), (x, y) => grid.at(x, y) !== 0)) restingStale = true;
      // (And cars stuck in a queue that hasn't moved for a while, and buses that have
      // left their line, where nobody sees them go.)
      for (const a of [...traffic.agents]) if (!a.hired && (a.jam > 30 || a.bus?.lost || Math.hypot(a.car.x - px(), a.car.y - py()) > LIFE_RADIUS * 1.3) && offscreen(a.car.x, a.car.y)) traffic.release(a);
      // When the roads empty (evening, time moved on), a few of the surplus cars leave
      // each round, out of sight, so the traffic thins out rather than vanishing.
      country = pastMap(px(), py()) ? streetShare(new Set(edgesNear(px(), py(), LIFE_RADIUS)), px(), py(), LIFE_RADIUS) : 1; // (a set: a street is listed by every tile it crosses)
      let surplus = Math.min(3, traffic.agents.length - carsWanted());
      for (const a of [...traffic.agents]) {
        if (surplus <= 0) break;
        if (a.hired || a.car.type === 'bus' || a.car.type === 'minibus' || a.car.type === 'police' || a.car.type === 'garbage' || !offscreen(a.car.x, a.car.y)) continue;
        traffic.release(a);
        surplus--;
      }
      for (let i = loose.length - 1; i >= 0; i--) {
        const c = loose[i];
        const d = Math.hypot(c.x - px(), c.y - py());
        if (towing.owns(c) || missions.owns(c)) continue;
        if (!tileCars.has(c) && d > 600) { loose.splice(i, 1); continue; }
        // A wreck, or a car somebody left in the street, is towed once it has stood out of
        // sight for a minute, so it doesn't block the traffic for good.
        if (c.two || c.share || c === inCar || c.speed > 0.5 || !(c.damage > 0 || !tileCars.has(c)) || d < 40 || !offscreen(c.x, c.y)) { standing.delete(c); continue; }
        const waited = (standing.get(c) ?? 0) + 0.5;
        standing.set(c, waited);
        if (waited > TOW_AFTER) { loose.splice(i, 1); tileCars.delete(c); standing.delete(c); restingStale = true; }
      }
      scatterPeople(true);
      parkTwoWheelers(true);
      bikeShare.charge(clock.t, (n) => wallet.take(n, 'shared bike'));
      bikeShare.update(px(), py(), clock.t, bikeWorld);
      for (const { rental, fee } of bikeShare.abandon(px(), py(), clock.t)) {
        showBanner(t('You left the {name} bike outside a station: fee {price}', { name: rental.system.name, price: kc(wallet.take(fee, 'shared bike left outside a station')) }), true);
      }
    }
    // New traffic out of sight, a few times a second rather than every step (finding
    // the streets around you and a spot on them takes a while).
    crashCam.notice(inCar, dt, (x, y) => ground(x, y, inCar));
    spawnT -= dt;
    const wanted = testkit?.quiet ? 0 : carsWanted();
    if (spawnT < 0 && traffic.agents.length < wanted) {
      spawnT = 0.25;
      const edges = edgesNear(px(), py(), LIFE_RADIUS), ok = lifeSpots(px(), py(), 40);
      traffic.buses((x, y) => offscreen(x, y) && ok(x, y), edges, BUSES);
      const sampler = traffic.prepareSpawn(edges);
      for (let n = 0; n < 10 && traffic.agents.length < wanted; n++) if (!traffic.spawn((x, y) => offscreen(x, y) && ok(x, y), edges, null, sampler)) break;
    }
  };

  // Every kind of ground's shader, compiled before the game starts.
  {
    const samples = groundSamples(time, gpuBackend?.isWebGPUBackend === true);
    // (And the metro's tunnels and train, for the first ride.)
    scene.add(samples.group, metro.under.group);
    // The facade pictures must be in first: on WebGPU a building that doesn't move binds
    // its textures once, so tiles compiled here would keep the black stand-in.
    loadStage('view');
    status('Preparing the view…');
    await facadeLoad;
    // Keep tree variants prepared while warming the car meshes and scene.
    let wall: ReturnType<typeof streetFacadeSample> | undefined;
    // A dense street drive used 28 shrub pages and 18 large broadleaf pages.
    const streetWarm = streetStart();
    const releaseTreeReserve = world.trees.prepare(streetWarm ? [30, 30, 24, 20] : [30, 20, 24, 12]);
    try {
      // Give the already-started optional bike feed a short chance to supply its
      // operator colours; a slow or missing feed must never hold the loading screen.
      await Promise.race([bikeShare.ready, new Promise<void>((resolve) => setTimeout(resolve, 250))]);
      carPool.prepare(ordinaryCarBodies(bikeShare.colours()));
      if (streetWarm) {
        await carPool.prepareNearby(loose, sx, sy);
        // The shader binds the actual plaster and mask textures at build time.
        // On a slow connection leave compilation to the first ready wall.
        if (graphics.tier !== 'lowest' && facadeFinishes.masks) {
          wall = streetFacadeSample();
          samples.group.add(wall.mesh);
        }
      }
      // Limit only the loading screen's wait. The compilation queue still tracks
      // the real completion, so a slow compile cannot overlap another preparation.
      await carPool.warm(async () => {
        await Promise.race([
          compileModel(scene), new Promise<void>(resolve => setTimeout(resolve, 10000)),
        ]).catch((e) => console.warn(e));
        // The post-processing scene pass uses a different render context.
        // Draw the retained instances there before their counts are restored.
        if (streetWarm) {
          const restore = world.trees.prepareStreet();
          try { if (!drawPost(scene, camera)) renderer.render(scene, camera); }
          finally { restore(); }
        }
      });
      if (!streetWarm) renderer.render(scene, camera);
    } finally { releaseTreeReserve(); }
    scene.remove(samples.group);
    metro.under.hide();
    // Disposing the last mesh for a WebGPU pipeline releases its programs
    // too. Keep this fixed set of tiny samples off-scene until shutdown so
    // a streamed tile doesn't recreate an entire family in one frame.
    if (gpuBackend?.isWebGPUBackend) {
      const dispose = renderer.dispose.bind(renderer);
      renderer.dispose = () => { wall?.dispose(); samples.dispose(); return dispose(); };
    } else samples.dispose();
  }
  const loadMs = performance.now(); // the map is ready; what follows waits for the player
  mapLoaded();
  streetWarmAt = performance.now() + 3000;
  loadEnd();
  // Only prepare after initial scene setup: loadNow changes shared tile visibility.
  // Selections made during that setup are retained and prepared before enabling Start.
  const preparation = new StartPreparation(initialStart, async ([lon, lat]) => {
    startup.stage = 'move';
    startup.checkpoint('location-preparing');
    const [x, y] = dev.toLocal(lon, lat);
    await world.loadNow(x, y, 380, 85 + world.drawBeyond, (done, total) => loading?.count(done, total));
    startup.checkpoint('location-ready');
    startup.stage = 'menu';
  });
  const selectedPoint = () => {
    if (!start) return initialStart;
    const pick = start?.location();
    return pick?.resume ? savedStart ?? initialStart : pick?.at ?? (linkedStart || savedStart ? randomStart : initialStart);
  };
  locationPicked = () => { void preparation.select(selectedPoint()).catch((e) => console.warn('Start location preparation', e)); };
  await preparation.select(selectedPoint());
  startup.menuReady();
  let resumed = false;
  // Whether the game begins where a link put it (?start, ?spot): not when the start screen
  // picked another place or the saved game.
  let atLink = !start;
  if (start) {
    status('');
    const choice = await start.ready();
    atLink = !choice.resume && !!linkedStart && choice.at === linkedStart;
    // After the button: moving to the start spot (when it isn't where the map loaded) and
    // the people in a street view, with their own progress on the button.
    const street = !vr && (choice.view === 'first' || choice.view === 'third');
    let afterStage: LoadStage | null = null;
    const afterPlay = (stage: LoadStage) => {
      startup.stage = stage;
      if (stage === afterStage) return;
      afterStage = stage;
      loading ??= new LoadProgress(stage === 'move' && street ? ['move', 'people'] : [stage], (share, left) => start.progress(share, left));
      loading.begin(stage);
    };
    // Into the headset while the tap still counts (the browser asks for one).
    if (vr && choice.vr) void vr.enter().catch((e) => console.warn('VR', e));
    else if (vr) { vrView = false; vr.offer(false); savePlayerView('overhead'); }
    // The start screen's View, kept for next time as the settings' Camera view is.
    else { startView = choice.view; savePlayerView(choice.view); }
    locationPicked = () => {};
    if (preparation.busy) afterPlay('move');
    await preparation.select(choice.resume ? savedStart ?? initialStart : choice.at ?? (linkedStart || savedStart ? randomStart : initialStart));
    if (choice.resume && saved) {
      startSources = { ...startSources, weatherSource: 'save', hourSource: 'save' };
      if (saved.season) startSources.monthSource = 'save';
      resumed = true;
      afterPlay('move');
      status('Building the streets…');
      await resume(saved);
      status('');
    } else {
      startSources = choice.sources;
      // "Now" is the time now, not the time the page was opened at.
      if (choice.time === null && !params.has('time') && !params.has('night')) clock.t = new Clock(params).t;
      else if (choice.time !== null) clock.setTime(choice.time);
      world.night = params.has('night') || clock.night;
      season.set(choice.season);
      weather.begin(choice.weather, clock.t, choice.live);
      // Beta mist can only reach this choice through an explicit selection.
      if (choice.weather === 'mist') weather.fixed = true;
      const at = choice.at ?? (linkedStart || savedStart ? randomStart : initialStart);
      if (at[0] !== slon || at[1] !== slat) {
        afterPlay('move');
        status('Building the streets…');
        await startAt(...at);
        status('');
      }
    }
    if (street) { afterPlay('people'); await streetPeopleReady(); }
    loadEnd();
    if (sound.on !== choice.sound) sound.toggle();
    playing = true;
    last = performance.now();
  }
  else if (!vr && (startView === 'first' || startView === 'third')) await streetPeopleReady();
  $('loading').classList.add('done');
  vr?.ready();
  // The real weather, when the game began with it: asked for again now and then, and the
  // game's weather follows it over a few minutes, until the player picks one by hand.
  setInterval(() => {
    if (weather.live && !weather.fixed && !document.hidden) void liveWeather().then((k) => { if (k) weather.follow(k); });
  }, LIVE_EVERY * 1000);
  // ?dialog plays a sample conversation, to see how one looks.
  if (params.has('dialog')) void dialog.play([
    { who: 'marek', name: 'Marek', text: 'Come around the back. Don’t use the main entrance. I’ll be waiting by the tram stop.', objective: 'Meet Marek behind the block' },
    { who: 'policewoman', name: 'Officer Nováková', text: 'You there. Seen a man in a green jacket come this way?' },
  ]);

  // ?mission=<id> starts a job straight away (courier, taxi, ambulance, tram, fire), for trying one out.
  const asked = JOBS.find((d) => d.id === params.get('mission'));
  if (asked && !missions.startLinked(asked)) showBanner(t('No work around here right now'));

  graphics.started(performance.now());
  // Anonymous statistics (src/telemetry.ts): what the game runs on, then once a frame
  // how long it took and what you're doing, added up there.
  telemetry.begin({
    renderer: gpuBackend ? (gpuBackend.isWebGPUBackend ? 'WebGPU' : 'WebGL 2') : 'WebGL (legacy)',
    graphics: graphics.choice, tier: graphics.tier, lang: getLang(), touch: touch.active, resumed, loadMs, stages: loadTimes,
    conditions: { ...startSources, weather: weather.kind, month: Number(season.date.slice(0, 2)), hour: clock.hour },
  });
  // (The start report has no room for more text, so the view the game began in is sent apart.)
  telemetry.setting('Camera view at start', vrView ? 'vr' : vr ? 'overhead' : startView);
  telemetry.summary(() => ({ ...stats, money: wallet.balance }));
  wallet.onSpend = telemetry.spent;
  let starsWas = 0;
  const playingAs = (): telemetry.Mode => (ride.on || busRide.on ? 'tram' : taxi.riding ? 'taxi' : inCar ? 'car' : inHeli || boats.me || funicular.me || metro.active ? 'other' : 'foot');

  const pictures = new FramePhotos();
  setScreenshot(async () => {
    const frame = await pictures.next(2000);
    try { return frame ? thumbnail(frame) : null; } catch { return null; }
  });
  let soundHeld = false;
  // What makes the frames over 100 ms long, for the statistics: shader builds are new
  // node builder states (WebGPU) or programs (WebGL).
  const hitches = new Hitches(() => {
    const r = renderer as unknown as { _nodes?: { nodeBuilderCache?: Map<unknown, unknown> }; info?: { programs?: unknown[] | null } };
    return r._nodes?.nodeBuilderCache?.size ?? r.info?.programs?.length ?? 0;
  });
  let joinedWas = 0;
  renderer.setAnimationLoop((now, xrFrame?: unknown) => {
    // In the headset, frames come from the headset. Entering VR from the start screen
    // happens before this loop is set, and setting it then restarts three.js's ordinary
    // page loop too; VR runs the page's frame requests inside its own frame, so that loop
    // would run the whole game again inside each headset frame, over and over.
    if (vr?.active && !xrFrame) return;
    if (benchPause.paused) { last = now; return; } // a benchmark elsewhere on this machine (dev only)
    if (testkit?.idle) { last = now; return; } // a scene server between commands (testkit.ts rest())
    const began = performance.now();
    hitches.begin(now - last);
    const paused = settingsPanel.open || mapOpen() || register.box.open;
    frameBegan(now - last, !paused);
    let dt = paused ? 0 : Math.min(0.05, (now - last) / 1000); // the settings and the map pause the game
    // (Filming, a frame's worth of the game's time and no more: see Testkit.frameDt.)
    if (testkit && testkit.frameDt !== undefined) { dt = testkit.frameDt; testkit.frameDt = 0; }
    // In the headset it's always the view from your eyes, straight ahead the way you faced.
    if (vr) {
      vr.frame(now, dt, pad);
      if (vr.active && !vrWas && testkit) { testkit.cam = null; vr.yaw = (inCar || inHeli || walker).h; }
      if (vr.active && testkit && (!testkit.eyes || testkit.eyes.third || testkit.eyes.yaw || testkit.eyes.pitch)) testkit.eyes = { yaw: 0, pitch: 0 };
      if (!vr.active && vrWas && testkit) testkit.eyes = null;
      vrWas = vr.active;
    if (!vr.active) VR_GLASS.box.value.w = 0;
    }
    if (paused !== soundHeld) sound.hold((soundHeld = paused)); // and the sound with it
    graphics.frame(now - last, now, world.busy);
    frameLevel(graphics.tier);
    const viewing = !testkit?.cam && testkit?.eyes;
    telemetry.tick(now - last, dt, playingAs(), px(), py(), graphics.choice, graphics.tier, vr?.active ? 'vr' : viewing ? (viewing.third ? 'third' : 'first') : 'overhead');
    telemetry.most('maxStars', police.stars);
    if (police.stars !== starsWas) { if (police.stars > starsWas) telemetry.did(`wanted: ${police.stars} ${police.stars === 1 ? 'star' : 'stars'}`); starsWas = police.stars; }
    // Things that last, counted each time they begin.
    telemetry.doing('honked', hornHeld);
    telemetry.doing('used lane assist', assisted);
    telemetry.doing('sprayed the water cannon', !!cannon.jet && !!inCar);
    telemetry.doing('took over a tram', ride.driving);
    telemetry.doing('rode in a taxi', taxi.riding);
    telemetry.doing('called a taxi', taxi.state === 'coming');
    telemetry.doing('rode without a ticket', pid.state === 'dodging' || metro.dodging);
    telemetry.doing('sped up a ride or a wait', waitScale > 1.5 || ((ride.on || (!!funicular.me || !!ferries.me) || passenger()) && (input.run || touch.fast)));
    last = now;
    time.value += dt;
    wallet.update(dt);
    if ((saveT += dt) > 5) { saveT = 0; autosave(); }
    pid.update(dt);
    // The city lives well beyond the screen; only the tiles near it are drawn.
    // (The developer panel's free camera can look far across the city: everything is drawn.)
    // Zooming out, the tiles the view is about to take in are drawn before it gets there.
    // (In first person you see along the street: 400 m of it on High, as far as the haze lets
    // you, and of that only the tiles the view looks towards are drawn. graphics.ts: view.)
    const eyes = !testkit?.cam && testkit?.eyes;
    const EYES_REACH = graphics.viewDistance;
    const eyeReach = vr?.active && firstPersonOptions.vrShortView ? Math.min(120, EYES_REACH) : EYES_REACH;
    if (eyes) {
      camera.getWorldDirection(looking);
      // (A little wider than the picture, so turning doesn't show an empty edge at once;
      // in steps of 5° so a steady view keeps the same tiles.)
      const half = Math.atan(Math.tan(THREE.MathUtils.degToRad(camera.fov / 2)) * camera.aspect) + 0.35;
      view.h = Math.round(Math.atan2(-looking.z, looking.x) / STEP5) * STEP5;
      view.spread = Math.round(half / STEP5) * STEP5;
    }
    // (A tile joins the scene just after a frame's update, so this frame draws it first.)
    const tilesFrom = performance.now(), joined = world.joined !== joinedWas;
    joinedWas = world.joined;
    world.update(camPos.x, -camPos.z, eyes ? EYES_REACH : viewRadius() + 220, testkit?.cam ? Infinity : eyes ? eyeReach : viewRadius(Math.max(height, heightWanted)) + world.drawBeyond, eyes ? view : null, waitingViewTiles);
    hitches.tiles(performance.now() - tilesFrom, joined);

    // Player: keyboard and touch controls together. In the car, Shift is lane assist:
    // it steers along your lane, and A/D picks the turn at the next junction instead.
    const ctl = {
      move: touch.move || pad.move || (input.up ? 1 : 0) - (input.down ? 1 : 0),
      turn: touch.turn || pad.turn || (input.left ? 1 : 0) - (input.right ? 1 : 0),
      run: input.run || touch.run,
      brake: input.brake || touch.brake,
      jump: input.jump,
      aim: touch.aim || pad.aim,
    };
    // In the headset, forward is where you look, not up the map.
    if (vr?.active) {
      ctl.aim = null;
      if (vr.move || vr.side) { ctl.move = vr.move; ctl.turn = vr.side; }
      ctl.run ||= vr.run;
    }
    if (eyes && ctl.aim && !inCar && !inHeli && !walker.flight && !ride.on && !passenger() && !boats.me && !funicular.me && !ferries.me) {
      // At eye height a stick points across the screen: up walks forward while
      // the other hand looks. Vehicle steering keeps its own aim convention.
      const { h, mag } = ctl.aim;
      ctl.move = Math.sin(h) * mag;
      ctl.turn = -Math.cos(h) * mag;
      ctl.run ||= mag > 0.9;
      ctl.aim = null;
    }
    // Seen from behind a vehicle (first and third person, or the map turning with the car),
    // up on the screen is wherever it points, not north, so the stick is a steering wheel:
    // across steers (touch.ts sets the gas for "Stick only"). Driving a tram, it picks the
    // way at the next junction relative to the tram's nose.
    const wheel = !!eyes || (headingUpOn() && !testkit?.cam);
    if (wheel && ctl.aim && (inCar || inHeli)) {
      ctl.turn = -Math.cos(ctl.aim.h) * ctl.aim.mag;
      ctl.aim = null;
    } else if (wheel && ctl.aim && ride.driving && ride.v) {
      ctl.aim = { h: ride.v.parts[0].ang + ctl.aim.h - Math.PI / 2, mag: ctl.aim.mag };
    }
    // On a tram, Shift speeds up the ride: the whole world runs faster, in steps short
    // enough for the physics.
    // At a tram stop, hold Space to wait: the same speed-up, until a tram is close.
    board.update(dt, walker.x, walker.y, !ride.on && !inCar && !inHeli && !walker.flight && !walker.onRoof);
    // It waits for a tram or bus to your platform, not one at the stop's other side, and
    // lets the clock run normally while you walk about. (The same waiting for a taxi on its way.)
    const waiting = (!!board.shown && board.mine > 8 || taxi.state === 'coming') && (input.brake || touch.fast) && !ctl.move;
    const watchTransit = watchTransitWhileWaiting && input.brake && !ctl.move && !ctl.turn &&
      !inCar && !inHeli && !ride.on && !passenger() && !metro.active && !boats.me &&
      !funicular.me && !ferries.me && !dialog.active && !testkit?.cam && !eyes;
    trams.waiting = waiting && !!board.shown && board.kind === 'tram';
    waitScale += ((waiting ? FAST * 2 : 1) - waitScale) * Math.min(1, dt * (waiting ? 1.5 : 4));
    if (Math.abs(waitScale - (waiting ? FAST * 2 : 1)) < 0.02) waitScale = waiting ? FAST * 2 : 1;
    taxi.update(dt);
    // Off the bus at your stop, or where it crashed or left its line.
    if (busRide.on) busRide.watch(dt);
    if (busRide.on && (busRide.lost || (busRide.arrived() && inspector.phase !== 'decide'))) {
      const lost = busRide.lost;
      leaveBus();
      if (lost) showBanner(t('The bus stopped running. You got off'));
    }
    const scale = ride.on ? ride.speedUp(dt, ctl.run || touch.fast) : funicular.me ? funicular.speedUp(dt, ctl.run || touch.fast) : ferries.me ? ferries.speedUp(dt, ctl.run || touch.fast) : taxi.riding ? taxi.speedUp(dt, ctl.run || touch.fast) : busRide.on ? busRide.speedUp(dt, ctl.run || touch.fast) : waitScale;
    // (The developer panel can pause the world or slow it down; so can a crash, in the street
    // views: crashCam.ts. Not while the panel runs the world itself.)
    crashCam.live = crashSlowMoOn() && !!eyes && !testkit?.cam && !vr?.active && !testkit?.paused && !!inCar && !arrest.active && !getIn.active;
    const run = testkit?.paused ? 0 : scale * (testkit?.speed ?? 1) * crashCam.step(dt);
    const steps = metro.active || !(dt * run > 0) ? 0 : Math.ceil(run - 1e-6); // underground, the street waits (and paused, nothing steps)
    for (let i = 0; i < steps; i++) {
      simulate((dt * run) / steps, ctl);
      ctl.jump = false;
    }
    weather.update(dt * run, clock.t, dt);
    input.jump = false;
    // A ticket that runs out while you ride gives you a moment to buy another.
    const ticketNow = wallet.hasTicket(clock.t);
    if (ticketWas && !ticketNow && ((ride.on && !ride.driving) || busRide.on || funicular.me || ferries.me)) pid.board(clock.t);
    ticketWas = ticketNow;
    if (ride.on) ride.watch(dt);
    // Ticket inspections: at a stop you've ridden to (not the one you got on at), and at
    // a funicular station. The tram waits for your answer; the funicular doesn't.
    if (ride.on) {
      const at = ride.atStop();
      if (rideAt !== null && at && !rideAt && pid.check(CHECK_STOP, Math.random())) inspector.start('tram');
      rideAt = at;
      ride.v!.hold = inspector.phase === 'decide' && inspector.where === 'tram';
    } else rideAt = null;
    // (On a bus the same, at a stop you've ridden to; it stands there until you answer.)
    if (busRide.on) {
      const at = busRide.atStop();
      if (busAt !== null && at && !busAt && pid.check(CHECK_STOP, testkit?.roll ?? Math.random())) inspector.start('tram');
      busAt = at;
      if (inspector.phase === 'decide' && inspector.where === 'tram' && busRide.run) busRide.run.dwell = Math.max(busRide.run.dwell, 0.6);
    } else busAt = null;
    if (funicular.me) {
      const stop = funicular.me.stop;
      if (funiAt !== undefined && funiAt === null && stop !== null && pid.check(CHECK_STOP, Math.random())) inspector.start('funicular');
      funiAt = stop;
      if (inspector.phase === 'decide' && inspector.where === 'funicular' && stop === null) inspector.pay();
    } else funiAt = undefined;
    // (And at a ferry's landing you've crossed to; it sails on without waiting, too.)
    if (ferries.me) {
      const stop = ferries.me.stop;
      if (ferryAt !== undefined && ferryAt === null && stop !== null && pid.check(CHECK_STOP, testkit?.roll ?? Math.random())) inspector.start('ferry');
      ferryAt = stop;
      if (inspector.phase === 'decide' && inspector.where === 'ferry' && stop === null) inspector.pay();
    } else ferryAt = undefined;
    if (ride.on && ride.arrived() && inspector.phase !== 'decide') getOff();
    if (police.stars === 0 && inspector.owed) inspector.owed = 0;
    // `eyeStreet`: the camera is at street level. `above` (Custom's street models from
    // above): the overhead view, zoomed in, draws the street's own models too, reaching
    // across the screen from the middle of the view (`near`, on the ground under it) rather
    // than from the camera high above. What only makes sense at eye height (the sky, the
    // haze, the trees made to stand under, grass, motion blur) stays with `eyeStreet`.
    const eyeStreet = !!eyes || (testkit?.cam?.tilt ?? 0) > 35;
    const above = !eyeStreet && !testkit?.cam && !vr?.active && graphics.above && height <= ABOVE_HEIGHT;
    graphics.overhead(above ? viewRadius() : null);
    const fromStreet = eyeStreet || above;
    const near = above ? aboveAt.set(camPos.x, camGround + 1.7, camPos.z) : camera.position;
    const stereoCone = vr?.active && Math.abs(vr.headPitch) < .7;
    const head = vr?.headH ?? 0, forwardX = Math.cos(head), forwardY = Math.sin(head);
    // The XR projection describes the combined eyes. The canvas aspect ratio
    // describes both viewports side by side and greatly overestimates the view.
    const eyeProjection = vr?.active ? renderer.xr.getCamera().projectionMatrix.elements : null;
    const coneHalf = Math.min(Math.PI / 2, eyeProjection && eyeProjection[0] ? Math.atan((1 + Math.abs(eyeProjection[8])) / Math.abs(eyeProjection[0])) + .35 + STEP5 : view.spread + STEP5);
    const sinHalf = Math.sin(coneHalf), cosHalf = Math.cos(coneHalf);
    const shadowSlope = Math.hypot(sky.offset.x, sky.offset.z) / Math.max(1, sky.offset.y);
    const peopleMargin = Math.max(45, 11 * shadowSlope), actorReach = eyeReach + peopleMargin;
    trams.sync(camPos.x, -camPos.z, viewRadius() + 150, tramGround, fromStreet, dt, ride.passengers?.doors ? ride.v : null);
    metro.update(dt);
    metro.sync(camPos.x, -camPos.z, viewRadius() + 60, ground, fromStreet);
    tramStops.sync(camPos.x, -camPos.z, viewRadius() + 60, ground, fromStreet);
    busStops.sync(camPos.x, -camPos.z, viewRadius() + 60, ground, fromStreet);
    crowd.umbrellas.wet = weather.now.rain;
    crowd.render(ground, (x, y, p) => !offscreen(x, y) && (!vr?.active || p.gz === undefined || p.z > 3 || p.e.bridge || p.e.tunnel || !!p.e.level || Math.abs(p.gz - camGround) >= 5 ||
      ((x - camPos.x) ** 2 + (y + camPos.z) ** 2 <= actorReach ** 2 && (!stereoCone ||
        inStreetCone(x - camPos.x, y + camPos.z, forwardX, forwardY, sinHalf, cosHalf, peopleMargin)))),
    eyes && weather.now.rain > .01 ? weatherFx.sheltered : undefined);
    birds.update(dt, Object.assign(birdsView, { x: camPos.x, y: -camPos.z, radius: viewRadius(), height: eyes ? 1000 : height, dark: sky.dark, rain: weather.now.rain, snow: weather.now.snow }),
      fromStreet ? near : undefined);
    farmersMarkets?.update(dt, clock.day, clock.hour, season.day, fromStreet);
    terraces.update(dt, Object.assign(terraceView, { x: camPos.x, y: -camPos.z, radius: viewRadius(), day: season.day }),
      fromStreet ? STREET_QUALITY.carReach : 0);
    police.render(ground, time.value, fromStreet ? near : undefined);
    {
      const chasing = police.lit, engines = brigade.lit, rescue = ambulances.lit, carts = refuse.lit;
      // The one you're driving, as you've set its lights.
      if (ownBeacon(inCar)) (inCar!.type === 'fire' ? engines : inCar!.type === 'ambulance' ? rescue : chasing).push(inCar!);
      flashing.length = 0;
      for (const car of chasing) flashing.push({ car, reach: 19, rate: 1.4 });
      for (const car of engines) flashing.push({ car, reach: 24, rate: 1.2 });
      for (const car of rescue) flashing.push({ car, reach: 18, rate: 1.6, redLeft: true });
      for (const car of carts) flashing.push({ car, reach: 14, rate: 1, amber: true });
    }
    brigade.render();
    ambulances.render();
    inspector.render(ground);
    tracers.update(dt);
    // Only the cars in view (and a little round it, for their shadows) are drawn.
    drawn.length = 0;
    {
      const cx = camPos.x, cy = -camPos.z, r = viewRadius() + 12;
      // Car pages cannot cull individual instances. In stereo, keep only the
      // broad head-facing cone plus enough space for shadows and headlights.
      // Different elevations/levels stay conservative, as do steep head tilts.
      // Not the cars on the street over the tunnel you're in (or on the bridge over
      // you), where the hole looks down past it: the ground and the houses there are cut
      // away too (see CUTAWAY).
      const [hx, hz, hy, hr] = [CUTAWAY.value.x, CUTAWAY.value.y, -CUTAWAY.value.z, CUTAWAY.value.w];
      const see = (c: Car) => {
        if (hr > 0 && Math.hypot(c.x - hx, c.y - hy) < hr && (c.gz ?? world.terrainAt(c.x, c.y)) > hz) { c.lastH = undefined; return; }
        if (vr?.active && c !== inCar && !c.level && c.gz !== undefined && Math.abs(c.gz - camGround) < 5) {
          const margin = Math.max(45, c.spec.L + (c.spec.H + Math.abs(c.gz - camGround) + 4) * shadowSlope);
          if ((c.x - cx) ** 2 + (c.y - cy) ** 2 > (eyeReach + margin) ** 2 ||
            (stereoCone && !inStreetCone(c.x - cx, c.y - cy, forwardX, forwardY, sinHalf, cosHalf, margin))) { c.lastH = undefined; return; }
        }
        if (Math.abs(c.x - cx) < r && Math.abs(c.y - cy) < r) drawn.push(c);
        else c.lastH = undefined; // so a bike coming back into view doesn't lean at once
      };
      if (inCar) drawn.push(inCar);
      loose.forEach(see);
      for (const a of traffic.agents) see(a.car);
      for (const p of police.cars) see(p.car);
      for (const e of brigade.engines) see(e.car);
      for (const r of ambulances.rigs) see(r.car);
    }
    VR_SEAT.car = vr?.active ? inCar : null; VR_SEAT.frames++;
    if(towing.load?.car && towing.truck && drawn.includes(towing.truck)) drawn.push(towing.load.car);
    if ((race.guest || event.active) && !loadingRace) {
      loadingRace = true;
      void import('./raceView.ts').then(({RaceView}) => { raceView = new RaceView(scene,kit,ground,sound); });
    }
    raceView?.update(race,px(),py(),dt,graphics.crowd);
    carPool.render(drawn, ground, dt, world.terrainRevision, fromStreet, near,
      missions.run?.moving?.doors ? missions.run.cargo : null);
    towView.update(carPool,px(),py(),world.terrainRevision);
    refuse.render(carPool);
    missionRack.update(missions.run, carPool, walker);
    bayMarker.update(missions.run?.steps[missions.run.i].bay?.());
    blinkers.update(dt, inCar, !eyeStreet && inCar ? satnav.signal(inCar.speed) : null, carPool);
    skids.update(dt * scale, drawn, ground);
    steerGuide.update(dt, inCar, inCar && guideOn && !usingPad() ? held : null, (x, y) => ground(x, y, inCar), clamp(height / 120, 1, 3));
    spray.update(dt * scale, drawn, ground, renderer.domElement.height);
    water.update(dt * scale, cannon.jet ? [...brigade.jets, cannon.jet] : brigade.jets, renderer.domElement.height);
    surfaceT -= dt;
    if (inCar && surfaceT < 0) { surfaceT = 0.2; surface = surfaceUnder(inCar.x, inCar.y); }
    busyT -= dt;
    if (busyT < 0) {
      busyT = 0.5;
      parkHelicopters();
      busy = clamp(footfall.around(px(), py(), 150) / 0.2, 0, 1);
      road = roadNoise(edgesNear(px(), py(), ROAD_FAR), px(), py());
    }
    for (const c of choppers) c.render(fromStreet ? near : undefined);
    if (hornHeld && !inCar && !ride.driving) honk(false);
    if (hornHeld && (hornT -= dt) < 0) { hornT = 0.5; scareAhead(); }
    // Helicopters with their rotors turning: yours, others winding down and the police's.
    const rotors: Rotor[] = [];
    for (const c of choppers) if (c.spin > 0.01 && !c.wrecked) rotors.push({ key: c, x: c.x, y: c.y, z: c.z, vx: c.vx, vy: c.vy, spin: c.spin, mine: c === inHeli });
    for (const h of police.helis.list) if (!h.gone) rotors.push({ key: h, x: h.x, y: h.y, z: h.z, vx: h.vx, vy: h.vy, spin: 1, mine: false });
    const earZ = rotors.length ? (inHeli ? inHeli.z : walker.flight?.height ?? ground(px(), py(), inCar || walker)) : 0;
    if (gaitActive) sound.warmFootfalls();
    sound.right = eyes && !metro.active ? earRight.set(1, 0, 0).applyQuaternion(camera.quaternion) : null;
    sound.update(dt, { x: px(), y: py(), z: earZ, shelter: eyes && !eyes.third && gaitActive && !walker.flight ? passageSound() : 0, rotors, car: inCar, throttle: ctl.move, surface, trams: trams.list, quiet: metro.quiet(), rain: weather.now.rain, wet: weather.now.wet, snow: weather.now.snow, strikes: weather.now.strikes, busy, road, hour: (clock.t % 86400) / 3600, season, aloft: inHeli ? clamp((inHeli.air - 5) / 40, 0, 1) : 0, traffic: traffic.agents, sirens: [
      ...police.chasing.map((p) => ({ key: p, kind: 'police' as const, x: p.car.x, y: p.car.y, vx: p.car.vx, vy: p.car.vy })),
      ...brigade.engines.filter((e) => e.phase === 'go' && !e.wrecked).map((e) => ({ key: e, kind: 'fire' as const, x: e.car.x, y: e.car.y, vx: e.car.vx, vy: e.car.vy })),
      ...ambulances.rigs.filter((r) => r.phase === 'go' && !r.wrecked).map((r) => ({ key: r, kind: 'ambulance' as const, x: r.car.x, y: r.car.y, vx: r.car.vx, vy: r.car.vy })),
      ...(ownBeacon(inCar) === 'siren' ? [{ key: inCar!, kind: inCar!.type as 'police' | 'fire' | 'ambulance', x: inCar!.x, y: inCar!.y, vx: inCar!.vx, vy: inCar!.vy }] : []),
    ] });

    // ---- Camera ----------------------------------------------------------
    const vehicle = inCar || inHeli, sp = vehicle ? vehicle.speed : 0;
    // Motion blur from the street while driving: from about 20 km/h, full by about 60 (post.ts).
    POST.blur = inCar && eyeStreet && motionBlurOn() ? (motionBlurFull ? 1 : THREE.MathUtils.smoothstep(Math.abs(sp), 6, 17)) : 0;
    if (inCar) { const { L, W, H } = inCar.spec; POST.car = [inCar.x, world.heightAt(inCar.x, inCar.y) + H / 2, -inCar.y, 1]; POST.box = [L / 2, W / 2, H / 2, inCar.h]; POST.going = [Math.cos(inCar.h) * sp, 0, -Math.sin(inCar.h) * sp]; }
    POST.others.length = 0;
    if (inCar && POST.blur > 0.001) {
      // The nearest vehicles under way within BLUR_NEAR (m), each smeared by how it moves against yours.
      const BLUR_NEAR = 60, me = inCar, far = (c: Car) => (c.x - me.x) ** 2 + (c.y - me.y) ** 2;
      const near = allCars().filter((c) => c !== me && c.vx * c.vx + c.vy * c.vy > 1 && far(c) < BLUR_NEAR ** 2).sort((a, b) => far(a) - far(b));
      for (const c of near.slice(0, OTHERS)) {
        const { L, W, H } = c.spec;
        POST.others.push({ mid: [c.x, world.heightAt(c.x, c.y) + H / 2, -c.y], box: [L / 2, W / 2, H / 2, c.h], going: [c.vx, 0, -c.vy] });
      }
    }
    // On the metro, over the train as it goes (see Metro.view).
    const underway = metro.view();
    // In the air the camera rises with the helicopter, so it stays well above it.
    const want = (underway ? underway.height : inHeli ? 130 + sp * 2.5
      : inCar ? CAR_CAMERA_HEIGHT + Math.min(CAR_CAMERA_MAX_LIFT, sp * CAR_CAMERA_SPEED_LIFT)
      : ride.driving ? 120 + (ride.v?.speed ?? 0) * 3.4
      : ride.on ? 125 + (scale - 1) * 12 : WALK_CAMERA_HEIGHT) * zoom
      + (inHeli ? inHeli.z - world.heightAt(inHeli.x, inHeli.y) : 0);
    heightWanted = want;
    height += (want - height) * Math.min(1, dt * (want > height ? 1.6 : 0.9));
    // (Heading-up keeps the vehicle in the middle of the screen instead of looking ahead of it.)
    const turning = headingUpOn() && !underway && !inHeli && !testkit?.cam && !eyes;
    const lead = underway ? 0.25 : turning && (vehicle || ride.driving) ? 0.1 : vehicle || ride.driving ? 0.7 : ride.on ? 0.5 : 0.3;
    const approaching = watchTransit ? board.approaching?.() : undefined;
    const wasWatching = !!waitingViewTiles;
    if (approaching) {
      waitingViewTiles ??= new Set(world.around(walker.x, walker.y, 160, false));
      look.set(approaching.x, 0, -approaching.y);
    } else if (underway) look.set(underway.x + underway.vx * lead, 0, -(underway.y + underway.vy * lead));
    else look.set(px() + (vehicle || walker).vx * lead, 0, -(py() + (vehicle || walker).vy * lead));
    // Cut to distant vehicles so tile loading follows the vehicle instead of the
    // streets between it and the stop. Keep the platform ready for the return.
    if ((approaching || wasWatching) && camPos.distanceToSquared(look) > 250 ** 2) {
      camPos.copy(look);
      camGround = world.terrainAt(look.x, -look.z);
    } else camPos.lerp(look, Math.min(1, dt * 4));
    if (!approaching && camPos.distanceToSquared(look) < 25) waitingViewTiles = undefined;
    shake *= Math.exp(-6 * dt);
    const jx = (Math.random() - 0.5) * shake * 2, jz = (Math.random() - 0.5) * shake * 2;
    // Follow the ground under the view, smoothed so the camera doesn't bob over kerbs.
    // In a tunnel, the ground above it: the view looks down into the tunnel through
    // the hole round you (below), deep as it may be.
    // (On the metro, the ground above the train: see Metro.view.)
    const body = inHeli || underway || approaching ? null : inCar || walker;
    const deep = !!body && world.buried(body);
    const below = underway ? underway.ground
      : body === walker && (walker.flight || walker.onRoof) ? walker.mesh.position.y
      : deep ? Math.max(world.terrainAt(px(), py()), body.gz ?? 0) : ground(camPos.x, -camPos.z, body);
    camGround += (below - camGround) * Math.min(1, dt * 3);
    const streetFoot = !!eyes && !underway && !inCar && !inHeli && !ride.on && !passenger() && !boats.me && !funicular.me && !ferries.me;
    if (eyes) {
      eyes.onFoot = streetFoot && !eyes.third;
      if (!eyes.onFoot) eyes.pitch = clamp(eyes.pitch, -60, 60);
    }
    let closeWall = false, followed = false;
    const free = testkit?.cam;
    // Drawn as from the street: first person, or the free camera told to (t.look's eye-height views).
    const streetCam = !!eyes || !!free?.street;
    if (free) {
      // The developer panel's free camera: tilted back from the spot it looks at.
      chased = null;
      camPos.set(free.x, 0, -free.y);
      camGround = free.targetY ?? world.terrainAt(free.x, free.y);
      const hd = ((90 - free.heading) * Math.PI) / 180, back = free.height * Math.tan((free.tilt * Math.PI) / 180);
      camera.position.set(free.x - Math.cos(hd) * back, camGround + free.height, -(free.y - Math.sin(hd) * back));
      // (Level: well tilted, the world's up; nearly straight down, the way it faces.)
      if (free.level) { if (free.tilt > 45) camera.up.set(0, 1, 0); else camera.up.set(Math.cos(hd), 0, -Math.sin(hd)); }
      camera.lookAt(free.x, camGround, -free.y);
      camera.up.set(0, 0, -1);
    } else if (eyes && !underway) {
      // The developer panel's first-person view: on foot at eye height, looking the way you
      // face; driving or flying, from behind and above the vehicle, swinging round after it
      // as it turns. Dragging turns the view (round the vehicle when following one).
      const vehicle = inCar || inHeli, me = vehicle || walker;
      const base = inHeli ? inHeli.z : (deep && body ? body.gz ?? 0 : ground(me.x, me.y, body)) + (inCar ? 0 : walker.z + walker.perch + 1.75);
      eyeH += (base - eyeH) * (Math.abs(base - eyeH) > 5 ? 1 : Math.min(1, dt * 12));
      const headset = !!vr?.active;
      // Riding or driving a tram or a bus, third person follows it as the chase camera
      // follows a car (first person stays in your seat).
      const tramOn = !vehicle && eyes.third && ride.on ? ride.v : null;
      const busOn = !vehicle && eyes.third && busRide.on ? busRide.a?.car ?? null : null;
      if (tramOn) {
        // (Its front section: the camera hangs above the middle one, looking down the track.)
        const p = tramOn.parts[2];
        Object.assign(tramFollowed, { x: p.x, y: p.y, h: p.ang, vx: Math.cos(p.ang) * tramOn.speed, vy: Math.sin(p.ang) * tramOn.speed });
      }
      const carried = vehicle || busOn || (tramOn ? tramFollowed : null);
      // (Taken again while you turn it and just after.)
      if (carried && (eyes.still ?? 1) <= 0.4 || lookedFrom?.v !== carried) lookedFrom = carried ? { v: carried, x: carried.x, y: carried.y } : null;
      const moved = !!carried && !!lookedFrom && Math.hypot(carried.x - lookedFrom.x, carried.y - lookedFrom.y) > 2;
      if (carried && !moved) eyes.still = (eyes.still ?? 1) + dt; // standing: the view stays where you turned it
      else if (carried && !headset) follow.recentre(eyes, dt);
      else if (vehicle) {
        // Let go of the mouse and the chase camera swings back behind the vehicle, soon
        // and quickly, so you aren't left driving with the view turned aside.
        eyes.still = (eyes.still ?? 1) + dt;
        if (eyes.still > 0.4) {
          const k = Math.exp(-dt * 5);
          eyes.yaw = Math.abs(eyes.yaw) < 0.05 ? 0 : eyes.yaw * k;
          eyes.pitch = Math.abs(eyes.pitch) < 0.05 ? 0 : eyes.pitch * k;
        }
      }
      const yaw = THREE.MathUtils.degToRad(eyes.yaw), pitch = THREE.MathUtils.degToRad(eyes.pitch);
      camera.up.set(0, 1, 0);
      if (carried && !headset) {
        // Like a driving game's chase camera: high enough to see the road over the roof,
        // the car in the lower third of the picture, swinging round after it as it turns.
        // A wall behind the car brings it in (not in a tunnel or under a bridge).
        // (Going over a bridge's parapet, after the body as it falls.)
        const floor = inHeli ? inHeli.z : inCar?.overboard && inCar.physics ? inCar.physics.origin[2] : deep && body ? body.gz ?? 0 : ground(me.x, me.y, body);
        const open = !inHeli && !deep && !(body && world.covered(body));
        const big = inCar ?? busOn;
        follow.chase(dt, carried, {
          ground: floor, len: big ? big.spec.L : tramOn ? 10.2 : 14, tall: big ? big.spec.H : tramOn ? 3.6 : 4, car: !inHeli, tram: !!tramOn,
          forwardSpeed: inCar ? inCar.forwardSpeed : 0, slide: !!(inCar?.suspension || inCar?.physics), yaw, pitch,
          blocked: open ? (x, y) => !!grid.at(x, y) : undefined,
        }, camera);
        // A big moment, slowed: the camera off to the side (not in a tunnel or under a bridge).
        if (inCar && carried === inCar) {
          const deck = inCar.overboard?.level ?? Math.max(0, inCar.level ?? 0);
          crashCam.frame(inCar, camera, (x, y) => ground(x, y, inCar), open ? (ax, ay, az, bx, by, bz) => world.sightBlocked(ax, ay, az, bx, by, bz, deck) : undefined, dt);
        }
        followed = true;
      } else if (vehicle) {
        // (A new vehicle, or after a teleport, starts straight behind it.)
        if (chased !== vehicle) { chased = vehicle; chaseH = vehicle.h; }
        let followHeading = vehicle.h;
        if ((inCar?.suspension || inCar?.physics) && inCar.forwardSpeed > 3) {
          // Let the car turn across the view in a slide, with the road ahead still in sight.
          const slip = turnOf(inCar.h, Math.atan2(inCar.vy, inCar.vx));
          followHeading += .55 * clamp(slip, -.85, .85);
        }
        chaseH += turnOf(chaseH, followHeading) * Math.min(1, dt * 3);
        const len = inCar ? inCar.spec.L : 14, tall = inCar ? inCar.spec.H : 4;
        // Like a driving game's chase camera: high enough to see the road over the roof,
        // the car in the lower third of the picture.
        const back = len / 2 + (inCar ? 5.5 : 10), up = tall + (inCar ? 1.9 : 4), h = chaseH + yaw;
        const cx = vehicle.x - Math.cos(h) * back, cy = vehicle.y - Math.sin(h) * back;
        camera.position.set(cx, eyeH + up, -cy);
        // Looking over the roof at the road a little ahead.
        const tx = vehicle.x + Math.cos(h) * len, ty = vehicle.y + Math.sin(h) * len;
        camera.lookAt(tx, eyeH + tall * 0.5 + Math.tan(pitch) * (back + len), -ty);
      } else if (eyes.third) {
        // Third person: over your shoulder, a few metres back and a little above your head,
        // looking past you along the way you face. A wall behind you brings the camera in
        // (not on a roof, where the wall below is no reason to). It rises with a jump only
        // part of the way, and eases over kerbs and steps.
        chased = null;
        const floor = deep && body ? body.gz ?? 0 : ground(me.x, me.y, body);
        const lift = walker.flight ? walker.z : walker.z * 0.35;
        // The body turns to face the steering wheel as it lowers. Keep the
        // shoulder camera outside the open door until the chase camera takes over.
        const entry = getIn.play;
        const doorYaw = entry?.kind === 'in' && entry.phase === 'sit' ? entry.h0-me.h : 0;
        follow.foot(dt, me, {
          base: floor + lift + walker.perch + 1.75, yaw:yaw+doorYaw, pitch,
          blocked: walker.onRoof || walker.flight ? undefined : (x, y) => !!grid.at(x, y),
        }, camera);
        followed = true;
      } else {
        chased = null;
        const aim = me.h + yaw;
        const moving = gaitActive && (firstPersonOptions.motion === 'gentle' ||
          (firstPersonOptions.motion === 'device' && !reduceMotion.matches));
        const sway = moving ? gait.sway : 0, eye = eyeH + (moving ? gait.rise : 0);
        const fx = Math.cos(me.h), fy = Math.sin(me.h);
        if (streetFoot && !walker.flight && !walker.onRoof && walker.perch < .4) {
          // A wall can stop the body yet lie inside the camera's 20 cm near
          // plane, especially with a wide lens looking obliquely into a corner.
          const x = me.x + fx * .64, y = me.y + fy * .64, z = walker.gz ?? 0, level = walker.level ?? 0;
          const side = Math.min(.32, .13 * camera.aspect);
          closeWall = !!(world.cellAt(x, y, level, z) || world.cellAt(x - fy * side, y + fx * side, level, z) ||
            world.cellAt(x + fy * side, y - fx * side, level, z));
        }
        if (closeWall) eyeAhead = .16;
        else eyeAhead += (.30 - eyeAhead) * (1 - Math.exp(-14 * dt));
        const ex = me.x + fx * eyeAhead - fy * sway;
        const ey = me.y + fy * eyeAhead + fx * sway;
        const cab = ride.driving && ride.v ? ride.v : null;
        if (cab) {
          // Driving a tram: from the driver's seat in its front cab, looking the way it goes.
          const h = cab.parts[2].ang + yaw;
          cabEye(cab, ground(me.x, me.y, body), camera.position);
          const { x, y, z } = camera.position;
          camera.lookAt(x + Math.cos(h) * Math.cos(pitch), y + Math.sin(pitch), z - Math.sin(h) * Math.cos(pitch));
        } else {
          camera.position.set(ex, eye, -ey);
          camera.lookAt(ex + Math.cos(aim) * Math.cos(pitch), eye + Math.sin(pitch), -(ey + Math.sin(aim) * Math.cos(pitch)));
        }
      }
      camera.up.set(0, 0, -1);
    } else {
      chased = null;
      // Heading-up: the top of the screen follows the vehicle's nose (north again on foot).
      const nose = turning ? inCar?.h ?? null : null;
      const turnTo = nose ?? Math.PI / 2;
      spin += Math.atan2(Math.sin(turnTo - spin), Math.cos(turnTo - spin)) * Math.min(1, dt * (turning ? 5 : 2.5));
      if (turning || Math.abs(spin - Math.PI / 2) > 0.002) screenUp.set(Math.cos(spin), 0, -Math.sin(spin));
      else screenUp.set(0, 0, -1);
      camera.up.copy(screenUp);
      camera.position.set(camPos.x + jx, camGround + height, camPos.z + jz);
      camera.lookAt(camPos.x + jx, camGround, camPos.z + jz);
      camera.up.set(0, 0, -1);
    }

    if (!followed) follow.rest();

    // In a passage under a building, open a hole in the floors above so you stay in view.
    // The same under a bridge, and a wider one down into a tunnel.
    const under = !inHeli && (world.passageAt(px(), py()) || (!!body && world.covered(body)));
    // (The deeper the tunnel, the wider: the view is from above the ground.)
    // On the metro, the hole goes with the train, down to its tunnel.
    const hole = underway ? underway.r : deep && body ? tunnelHole(world.terrainAt(px(), py()) - (body.gz ?? 0)) : 9;
    cutR += ((under || underway ? hole : 0) - cutR) * Math.min(1, dt * 6);
    const [hx, hy] = underway ? [underway.x, underway.y] : [px(), py()];
    // Eye-height inspection views need the same intact vault as gameplay.
    // Elevated views still look through the cutaway to the player below.
    // A low, oblique free camera also needs the street depth pass.
    // Otherwise moving the player under a deck toggles occlusion for
    // the entire view, exposing the ground beneath distant spans.
    const insideView = !!eyes || ((streetCam || eyeStreet) && camera.position.y < camGround + 3);
    CUTAWAY.value.set(hx, (underway ? underway.floor : ground(px(), py(), body)) + 2.5, -hy, cutR > 0.3 && !(insideView && !underway) ? cutR : 0);
    DIG.value.set(hx, -hy, (underway || (deep && !insideView)) && cutR > 0.3 ? cutR : 0, 0);

    sun.target.position.set(camPos.x, camGround, camPos.z);
    sky.street = streetCam;
    sky.update(clock.t % 86400, weather.now, streetCam ? 300 : height, season.day);
    // In first person the horizon shows: a sky behind the city, and haze on the far
    // streets so the edge of what's loaded fades out.
    if (streetCam) {
      const w = weather.now;
      const haze = Math.max(w.rain * .60, w.storm * .76, w.snow * .85, w.mist * .92);
      // (Real mist closes the street in at 150 m: its banks' sheets aren't drawn near the eye,
      // where each would be a level line across the walls: WeatherFx.)
      sky.fog.near = Math.min(sky.fog.near, 120 - 105 * haze, eyeReach * .3, 120 - 116 * w.mist);
      sky.fog.far = Math.min(sky.fog.far, eyeReach - Math.min(305, eyeReach - 35) * haze, eyeReach - Math.max(0, eyeReach - 150) * w.mist);
      (scene.background as THREE.Color).copy(sky.haze);
    } else (scene.background as THREE.Color).set(BACKDROP);
    // (The sky itself, where the renderer can draw it: webgpu/dome.ts. The free camera sees it once it is tilted towards the horizon.)
    const seeSky = !!eyes || !!(free && free.tilt > 25);
    const horizon = seeSky ? DOME_NODE.value : null;
    if (horizon) wantCloudBank();
    if ((scene as { backgroundNode?: unknown }).backgroundNode !== horizon) (scene as { backgroundNode?: unknown }).backgroundNode = horizon;
    const nearPlane = closeWall ? .055 : streetCam ? .2 : 1;
    // A wider view at street level (38° from above, which would feel like a telephoto lens).
    // (Driving, the chase camera widens a little with speed: followCamera.ts.)
    const fov = eyes ? eyes.onFoot ? firstPersonOptions.fov : followed ? (crashCam.cut ? crashCam.fov : follow.fov) : 55 : free?.street ? free.fov ?? 55 : 38;
    cinema?.classList.toggle('on', followed && crashCam.cut);
    if (camera.fov !== fov) { camera.fov = fov; camera.updateProjectionMatrix(); }
    // Down at street level, people (and their bikes) are life size: from above they're drawn bigger to read.
    FIGURE_SIZE.value = streetCam ? 1 : SCALE;
    // Out of first person, the mouse it took to look round with is let go.
    if ((!eyes || paused || metro.active) && document.pointerLockElement === renderer.domElement) document.exitPointerLock();
    if (camera.near !== nearPlane) { camera.near = nearPlane; camera.updateProjectionMatrix(); }
    // From street level the ground hides what's behind it (see GROUND_DEPTH).
    const cutThroughDeck = cutR > .3 && !deep && !underway;
    groundDepthView(streetCam || eyeStreet || cutThroughDeck || (POST.ao && POST.on));
    tunnelEarthView(insideView && !!body && world.needsTunnelCut(body), insideView || cutThroughDeck);
    // …and the trees near you are the ones made to be stood under (map/streetTree.ts).
    // (The free camera too, once it is tilted well off straight down.)
    PEOPLE_SHADOWS.street = fromStreet; // (people cast their own shapes there)
    // Keep the player's ring visible through tree crowns in the overhead view.
    walker.ring.material.depthTest = eyeStreet;
    // (Seen from just behind you, the ring is only in the way.)
    walker.ring.visible = !eyes && !vr?.active;
    // At street level you're a life-size person too, like everyone round you (rocketbox.ts).
    // (Not in the headset, where your eyes are inside your own head.)
    walker.fig.lifeSize = walker.fig.self = (!!eyes || above) && !underway && !vr?.active;
    walker.fig.firstPerson = !!eyes && !!eyes.onFoot && !free;
    if (vr?.active) walker.fig.commit(0);
    else if (walker.mesh.visible) walker.drawFigure(!!missionRack.grip);
    carOutline.update(eyeStreet ? null : inCar, carPool);
    streetSurfaceView(eyeStreet && !!DOME_NODE.value);
    riverBanks.view(eyeStreet && !vr?.active && !!DOME_NODE.value && graphics.water && graphics.tier !== 'lowest', camera.position.x, camera.position.z);
    const streetWalls = fromStreet;
    if (streetWalls && graphics.tier !== 'lowest') loadFacadeFinishes();
    world.facades.update(streetWalls, near.x, near.y, near.z, !!facadeFinishes.masks, clock.hour >= 8 && clock.hour < 18 && sky.dark < .1);
    tunnelFinishesView(insideView && !underway);
    for (const b of boats.list) {
      if (b.live) b.mesh.nearCamera(fromStreet ? near.distanceToSquared(b.mesh.position) : Infinity);
    }
    for (const f of ferries.list) {
      if (f.mesh.visible) f.mesh.nearCamera(fromStreet ? near.distanceToSquared(f.mesh.position) : Infinity);
    }
    for (const c of funicular.cars) {
      if (c.mesh.visible) c.body.nearCamera(fromStreet ? near.distanceToSquared(c.mesh.position) : Infinity);
    }
    world.furnitureCamera(fromStreet, camera.position.x, camera.position.z);
    if (!fromStreet && performance.now() > streetWarmAt) { streetWarmAt = Infinity; warmStreetView(); }
    castleHorizon.update(eyeStreet && !vr?.active,camera,sky);
    world.passageCamera(fromStreet, camera.position.x, -camera.position.z);
    ironwork.update(fromStreet, near, weather.now.wet);
    world.trees.street(eyeStreet, free ? free.x : camera.position.x, free ? -free.y : camera.position.z, eyes && !vr?.active ? camera : undefined, underway ? undefined : litterGround, world.terrainRevision + world.joined);
    streetHedges.street(eyeStreet, free ? free.x : camera.position.x, free ? free.y : -camera.position.z);
    streetGrass.street(eyeStreet && !underway, free ? free.x : camera.position.x, free ? free.y : -camera.position.z, grassGround, world.terrainRevision + world.joined);
    world.trees.canopy(true, eyeStreet);
    sun.position.copy(sun.target.position).add(sky.offset);
    fitShadow();
    const shadowNow = performance.now(), shadowWait = shadowMsTest ?? (graphics.sunEveryFrame ? 0 : SHADOW_MS);
    if (shadowNow - shadowAt >= shadowWait || camera.position.distanceToSquared(shadowFrom) > 25) {
      sun.shadow.needsUpdate = true;
      shadowAt = shadowNow;
      shadowFrom.copy(camera.position);
    }
    // Street lamps and headlights, and the rain, snow and mist round the view.
    {
      // Looking straight down, the light map covers what's in view; the free camera sees further.
      const tan = Math.tan(THREE.MathUtils.degToRad(camera.fov / 2));
      lightOpt.box = free || eyes ? undefined : [height * tan * camera.aspect + 6, height * tan + 6];
      lightOpt.streetView = eyeStreet;
      // In first and third person, the lamps' sharp map lies ahead of you (LAMP_MAP_NEAR).
      if (eyes && !free && !vr?.active) {
        camera.getWorldDirection(lookAhead);
        const run = Math.hypot(lookAhead.x, lookAhead.z);
        lightOpt.ahead = run > 1e-3 ? [lookAhead.x / run, -lookAhead.z / run] : [0, 0];
      } else lightOpt.ahead = undefined;
      lightOpt.time = time.value;
      police.helis.night = sky.dark;
      // The dark, mist, rain and snow shorten what the police see (Police.sees).
      police.dim = Math.min(1, 0.5 * sky.dark + 0.9 * weather.now.mist + 0.3 * Math.max(weather.now.rain, weather.now.snow));
      lightOpt.spots = police.helis.lit;
      lightOpt.wet = weather.now.wet;
      lightOpt.murk = sky.murk;
      floodlightsAt(clock.t % 86400);
      lamps.street(fromStreet && !vr?.active && graphics.tier !== 'lowest' && graphics.tier !== 'low');
      lamps.update(camPos.x, -camPos.z, viewRadius() + 10, sky.dark, drawn, ground, now, trams.list, lightOpt);
    }
    signals.street(fromStreet);
    beacons.draw(flashing, carPool, camera, time.value);
    signals.update(camPos.x, -camPos.z, viewRadius() + 10, now);
    streaks.update(camera, [lamps.glows, signals.flares, signals.glows], (x, y) => world.heightAt(x, y), viewRadius() + 10, time.value);
    weatherFx.tint.value.copy(sky.tint);
    weatherFx.fog.value.copy(sky.haze);
    weatherFx.update(weather.now, time.value, camPos.x, -camPos.z, camGround, height, viewRadius(), renderer.getPixelRatio(), mistGround, mistWater, eyes && !underway ? camera.position : undefined, world.terrainRevision + world.joined, rainSurface);
    // The trees seen from the street sway with the same wind.
    { const wind = weatherFx.wind, blow = Math.hypot(wind.x, wind.y) || 1; TREE_SWAY.value.set(time.value, 0.3 + 0.7 * weather.now.storm, wind.x / blow, wind.y / blow); }
    updateChimneySmoke(WEATHER_DETAIL.value > 0 ? Math.max(season.cold, weather.now.cover) : 0, time.value, weatherFx.wind, weatherFx.tint.value, renderer.domElement.height);
    SPRITE_LIGHT.value.copy(weatherFx.tint.value);
    SPRITE_PIXELS.value = renderer.domElement.height;

    // ---- HUD -------------------------------------------------------------
    // (On the metro, the street the train is under; on a funicular, its name.)
    const name = underway ? names.at(underway.x, underway.y) : funicular.me ? funicular.me.line.spec.name : names.at(px(), py());
    if (name && name !== street) {
      street = name;
      $('street').textContent = name;
    }
    if (shown.streetFoot !== +streetFoot) {
      shown.streetFoot = +streetFoot;
      document.body.classList.toggle('street-foot', streetFoot);
    }
    const carName = inCar ? (inCar.variant ? variantName(inCar.variant) : t(VEHICLE_NAMES[inCar.type] ?? inCar.type)) : '';
    if (carName !== carShown) {
      carShown = carName;
      const box = $('vehicle');
      box.textContent = carName;
      box.hidden = !carName;
    }
    bannerT -= dt;
    show('banner', clamp(bannerT, 0, 1), 'opacity');
    if (underway) districts.hide();
    else districts.update(dt, px(), py(), bannerT > 0);
    // The speedometer shows only in or on something with a speed to read: not on foot.
    const speed = inCar ? Math.round(Math.abs(inCar.forwardSpeed) * 3.6) : inHeli ? Math.round(inHeli.speed * 3.6)
      : ride.on ? Math.round((ride.v?.speed ?? 0) * 3.6) : funicular.me ? Math.round(Math.hypot(funicular.me.vx, funicular.me.vy) * 3.6) : taxi.riding ? Math.round((taxi.agent?.speed ?? 0) * 3.6) : busRide.on ? Math.round((busRide.a?.speed ?? 0) * 3.6) : null;
    show('speed', String(speed ?? '–'));
    if (shown.speedo !== +(speed !== null)) {
      shown.speedo = +(speed !== null);
      $('speedo').hidden = speed === null;
    }
    if (sound.radio) {
      const near = !inCar && !inHeli && !ride.on && [...carsNear(walker.x, walker.y, 25)].some((c) => !c.two && !c.burnt && c.gap(walker.x, walker.y) < 20);
      const lc = sound.radio.lingering as Car | null;
      sound.radio.warm(near, dt, !!lc && lc.gap(walker.x, walker.y) < 30);
    }
    const radio = inCar && !inCar.two ? sound.radio : null;
    const radioText = radio ? radio.station?.name ?? t('Radio off') : '';
    if (radioText !== radioShown) {
      radioShown = radioText;
      const box = $('radio');
      box.hidden = !radio;
      const name = box.querySelector('select')!;
      name.value = String(radio?.station ? STATIONS.indexOf(radio.station) : -1);
      name.classList.toggle('off', !radio?.station);
    }
    if (clock.label() !== clockShown) $('clock').textContent = clockShown = clock.label();
    // On a touch screen the buttons say what they do, so the hint only reports lane assist.
    const streetLevel = !walker.flight && !walker.onRoof;
    const canBoard = streetLevel && !inCar && !inHeli && !ride.on && !metro.active && ride.boardable(walker.x, walker.y);
    const canBus = streetLevel && !inCar && !inHeli && !ride.on && !metro.active && !passenger() ? busRide.boardable(walker.x, walker.y) : null;
    const station = streetLevel && !inCar && !inHeli && !ride.on && !metro.active ? metro.near(walker.x, walker.y) : null;
    const gap = (c: Car) => c.gap(walker.x, walker.y);
    const enterable = streetLevel && !inCar && !inHeli && !ride.on
      ? [...carsNear(walker.x, walker.y, 5)].filter((c) => gap(c) < 1.8 && !c.burnt && !c.overturned && !towing.isWreck(c) && !apartOnFoot(c)).sort((a, b) => gap(a) - gap(b))[0]
      : undefined;
    const boat = !inCar && !inHeli && !ride.on && !boats.me ? boats.near(walker.x, walker.y, world.groundFor(walker, walker.x, walker.y) + walker.z + walker.perch) : null;
    const onFoot = streetLevel && !inCar && !inHeli && !ride.on && !metro.active && !boats.me && !passenger();
    const cabin = onFoot ? funicular.near(walker.x, walker.y) : null;
    const shut = onFoot && !cabin ? funicular.near(walker.x, walker.y, true) : null;
    const ferryHere = onFoot && !ferries.me ? ferries.near(walker.x, walker.y, true) : null;
    const canEnter = !handlingFurniture() && !walker.flight && !inCar && !inHeli && !ride.on && !metro.active && (!!enterable || !!boat || choppers.some((c) => Math.hypot(c.x - walker.x, c.y - walker.y) < 4 && Math.abs(c.z - walker.mesh.position.y) < 2.5 && c.landed));
    const enterHint = t(enterable?.two ? '<b>E</b> get on' : !enterable && boat ? (boat.kind === 'swan' ? '<b>E</b> get in the swan' : '<b>E</b> get in the pedal boat') : '<b>E</b> get in');
    const fareKeys = (timer = '') => {
      const fares = TICKETS.map((k, i) => `<span><b>${i + 1}</b> ${validity(k.minutes)} ${kc(k.price)}</span>`).join('');
      return `<span class="ticket-offer">${t('Buy a ticket')}${timer}<span class="fares">${fares}</span></span>`;
    };
    const withTicket = (rideHint: string) => {
      if (pid.state === 'grace') {
        const timer = ` · ${t('{secs} s left', { secs: Math.ceil(pid.left) })}`;
        if (!touch.active && !usingPad()) return fareKeys(timer) + rideHint;
        const offer = t('Buy a ticket ({price})', { price: kc(TICKET.price) });
        return [rideHint, (touch.active ? '' : '<b>B</b> ') + offer + timer].filter(Boolean).join(' · ');
      }
      return pid.state === 'dodging' ? [rideHint, t('No ticket')].filter(Boolean).join(' · ') : rideHint;
    };
    let hint = '';
    if (metro.active) hint = '';
    else if (inHeli) {
      const up = t('{n} m up', { n: Math.round(inHeli.air) });
      if (touch.active) hint = inHeli.landed ? '' : up;
      else hint = inHeli.landed ? t('<b>Space</b> take off · <b>E</b> get out') : `${up} · ${t('<b>Space</b> climb · <b>Shift</b> down')}`;
      if (!inHeli.landed && inHeli.air < 1 && inHeli.level === ROOFTOP) hint = t('Find a flatter spot to land');
      if (inHeli.damage >= 100) hint = t('Engine failed');
      else if (inHeli.damage > 0) hint = [hint, t('Helicopter damage: {n}%', { n: Math.round(inHeli.damage) })].filter(Boolean).join(' · ');
      if (inHeli.canBailOut && !touch.active) hint += ' · ' + t('<b>E</b> jump out');
    } else if (walker.flight && !walker.flight.open) {
      hint = touch.active ? t('Tap Jump to open your parachute') : t('Press <b>Space</b> to open your parachute');
    } else if (inCar?.overturned) {
      hint = inCar.roll?.moving || inCar.physics?.tumbling ? '' : touch.active ? t('Overturned') : t('Overturned · <b>E</b> get out');
    } else if (inCar) {
      if (busAtStop(inCar)) hint = touch.active ? '' : stopWaiting.doorsOpen(inCar) ? t('<b>X</b> close the doors') : t('<b>X</b> open the doors · <b>E</b> get out');
      else if (!assisted) hint = touch.active ? '' : inCar.type === 'fire' ? t('<b>E</b> get out · <b>F</b> water cannon · <b>X</b> blue lights · <b>Shift</b> lane assist') : inCar.type === 'ambulance' || inCar.type === 'police' ? t('<b>E</b> get out · <b>X</b> blue lights · <b>Shift</b> lane assist') : t(inCar.two ? '<b>E</b> get off · <b>Shift</b> lane assist' : '<b>E</b> get out · <b>Shift</b> lane assist');
      // While the assist is on, the panel stays empty so it doesn't grow.
    }
    else if (boats.me) hint = touch.active ? '' : t('<b>W</b>/<b>S</b> pedal · <b>A</b>/<b>D</b> turn · <b>E</b> get out by the bank');
    else if (funicular.me) hint = withTicket(funicular.hint(touch.active, scale));
    else if (ferries.me) hint = withTicket(ferries.hint(touch.active, scale));
    else if (ride.driving) {
      const d = ride.drive!, parts: string[] = [];
      if (touch.active) { if (d.junction < 400 && d.options.length > 1) parts.push(t('Junction in {m} m', { m: Math.max(0, Math.round(d.junction / 10) * 10) })); }
      else {
        parts.push(t('<b>W</b> drive · <b>S</b> brake · <b>Q</b> bell'));
        if (ride.atName) parts.push(ride.passengers?.doors ? t('<b>X</b> close the doors') : t('<b>X</b> open the doors'));
        if (d.junction < 400 && d.options.length > 1) parts.push(t('<b>A</b>/<b>D</b> pick the way at the junction'));
        parts.push(ride.canLeave() ? t('<b>E</b> get off') : t('stop to get off'));
      }
      hint = parts.join(' · ');
    } else if (ride.on) {
      const halts = ride.v!.line.halts, dest = ride.dest !== null ? halts[ride.dest].name : null;
      const next = ride.dest !== null && ride.dest === ride.upcoming()[0];
      const parts = [];
      if (ride.waiting) parts.push(t('The streets ahead are still loading'));
      else if (scale > 1.5) parts.push(t('{n}× speed', { n: Math.round(scale) }));
      if (dest) parts.push(tHtml(next ? 'Getting off at {name}' : 'Riding to {name}', { name: dest }));
      if (!touch.active) {
        if (ride.atStop()) parts.push(t('<b>E</b> get off'));
        else if (ride.stuck) parts.push(t('<b>E</b> get off here'));
        else if (!next) parts.push(t('<b>E</b> get off at the next stop'));
        if (!dest) parts.push(t('<b>W</b>/<b>S</b> pick a stop'), t('hold <b>Shift</b> to speed up'));
        parts.push(t('<b>F</b> take over the tram'));
      }
      hint = withTicket(parts.filter(Boolean).join(' · '));
    } else if (busRide.on) {
      const r = busRide.run!, dest = busRide.dest !== null ? r.line.stops[busRide.dest]?.[1] : null;
      const next = busRide.off || (busRide.dest !== null && busRide.dest === busRide.upcoming()[0]);
      const parts = [];
      if (busRide.waiting) parts.push(t('The streets ahead are still loading'));
      else if (scale > 1.5) parts.push(t('{n}× speed', { n: Math.round(scale) }));
      if (busRide.off) parts.push(t('Getting off at the next stop'));
      else if (dest) parts.push(tHtml(next ? 'Getting off at {name}' : 'Riding to {name}', { name: dest }));
      if (!touch.active) {
        if (busRide.atStop()) parts.push(t('<b>E</b> get off'));
        else if (busRide.stuck) parts.push(t('<b>E</b> get off here'));
        else if (!next) parts.push(t('<b>E</b> get off at the next stop'));
        if (busRide.dest === null) parts.push(t('<b>W</b>/<b>S</b> pick a stop'), t('hold <b>Shift</b> to speed up'));
        parts.push(t('<b>F</b> take over the bus'));
      }
      hint = withTicket(parts.filter(Boolean).join(' · '));
    } else if (canBus && !touch.active) hint = tHtml('<b>E</b> get on the {line} to {name}', { line: canBus.bus!.line.ref, name: canBus.bus!.line.to });
    else if (canBoard && !touch.active) hint = tHtml('<b>E</b> get on the {line} to {name}', { line: canBoard.line.ref, name: ride.headsign(canBoard) });
    else if (station && !touch.active) hint = station.train ? tHtml('<b>E</b> take the train from {name}', { name: station.name }) : tHtml('<b>E</b> take the metro from {name}', { name: station.name });
    else if ((cabin && !touch.active) || shut) hint = funicular.offer((cabin || shut)!);
    else if (ferryHere && (!ferryHere.open || !touch.active)) hint = ferries.offer(ferryHere);
    else if (board.shown) {
      const bus = board.kind === 'bus';
      const wait = waitScale > 1.5 ? t(bus ? 'Waiting for a bus · {n}× speed' : 'Waiting for a tram · {n}× speed', { n: Math.round(waitScale) }) : touch.active ? '' : t(bus ? 'Hold <b>Space</b> to wait for a bus' : 'Hold <b>Space</b> to wait for a tram');
      hint = [canEnter && !touch.active ? enterHint : '', wait].filter(Boolean).join(' · ');
    } else if (canEnter && !touch.active) hint = enterHint;
    if (onFoot && !cabin && !shut && !board.shown && !touch.active) {
      const lying = !bags.carried && bags.near(walker.x, walker.y);
      if (lying && (!enterable || lying.d <= gap(enterable))) hint = t('<b>E</b> pick up the bag');
      else if (bags.carried && !canEnter) hint = t('<b>E</b> put the bag down');
    }
    hint = (!inCar && !inHeli && !ride.on && !funicular.me && !ferries.me && taxi.hint(touch.active, usingPad())) || hint;
    const bikeRental = (c: Car) => {
      const rental = bikeShare.rental(c);
      return rental && { name: rental.system.name, minutes: String(Math.max(1, Math.round(rental.seconds / 60))), price: kc(rental.paid) };
    };
    if (inCar && !inHeli) {
      const b = bikeRental(inCar);
      if (b && !assisted) hint = [t('{name} bike: {minutes} min, {price} so far', b), hint].filter(Boolean).join(' · ');
    } else if (!inHeli && !ride.on && !funicular.me && !ferries.me && !passenger()) {
      for (const c of loose) {
        const b = c.share && bikeRental(c);
        if (b) { hint = [t('Your {name} bike is still rented: {minutes} min, {price} so far', b), hint].filter(Boolean).join(' · '); break; }
      }
    }
    const machineSale = canBuyAtMachine();
    if (machineSale) {
      const price = kc(TICKET.price);
      if (!touch.active && !usingPad()) hint = fareKeys() + hint;
      else {
        const offer = touch.active ? t('Buy a ticket ({price})', { price }) : t('<b>B</b> buy a ticket ({price})', { price });
        hint = [offer, hint].filter(Boolean).join(' · ');
      }
    }
    if (inspector.phase === 'decide') hint = touch.active ? t('Ticket inspection! Pay the fine ({fine}) or get off and run · {secs} s', { fine: kc(FINE), secs: Math.ceil(inspector.left) }) : t('Ticket inspection! <b>B</b> pay the fine ({fine}) · <b>E</b> get off and run · {secs} s', { fine: kc(FINE), secs: Math.ceil(inspector.left) });
    taxi.render(touch.active, usingPad());
    busRide.render();
    const handoff = missions.handoffLabel();
    if (handlingFurniture()) hint = '';
    if (handoff && !touch.active) hint = `<b>E</b> ${t(handoff)}`;
    // One thing to do on foot ("E get in") is asked at the bottom of the screen, near where
    // you're looking; anything longer, and everything in a vehicle, stays in the panel.
    const ask = !touch.active && !inCar && !inHeli && /^<b>[^<]+<\/b> [^·]+$/.test(hint) ? hint : '';
    show('act', padLabels(ask), 'html');
    show('hint', padLabels(ask ? '' : hint), 'html');
    $('help').dataset.mode = inHeli ? 'heli' : inCar ? 'car' : ride.driving ? 'drive' : ride.on ? 'tram' : funicular.me ? 'funicular' : ferries.me ? 'ferry' : 'foot';
    const emergency = !!inCar && !inCar.burnt && ['police', 'fire', 'ambulance'].includes(inCar.type);
    drawHelp({ street: streetFoot && !walker.flight, mode: $('help').dataset.mode as HelpMode, gun: gunOn(), fire: inCar?.type === 'fire', two: !!inCar?.two, beacon: emergency });
    $('help-pad').dataset.mode = $('help').dataset.mode;
    const padLook = !!eyes && !underway;
    if (shown.padLook !== +padLook) {
      shown.padLook = +padLook;
      $('help-pad').classList.toggle('look', padLook);
    }
    ride.render();
    const label = ride.driving ? (ride.canLeave() ? 'Get off' : null) : ride.on ? (ride.atStop() ? 'Get off' : ride.stuck ? 'Get off here' : ride.dest === ride.upcoming()[0] ? 'Stop requested' : 'Request stop') : funicular.me ? (funicular.me.stop !== null ? 'Get off' : null) : ferries.me ? (ferries.me.stop !== null ? 'Get off' : null) : canBoard || cabin || ferryHere?.open || enterable?.two ? 'Get on' : inCar?.two ? 'Get off' : null;
    const cab = taxi.riding ? 'Get out' : taxi.near() ? 'Get in' : busRide.on ? 'Get off' : canBus ? 'Get on' : null;
    const ticketBtn = inspector.phase === 'decide' ? 2 : pid.state === 'grace' || machineSale ? 1 : 0;
    if (shown.ticketBtn !== ticketBtn) {
      shown.ticketBtn = ticketBtn;
      $('t-ticket').hidden = !ticketBtn;
      $('t-ticket').textContent = t(ticketBtn === 2 ? 'Pay the fine' : 'Buy a ticket');
    }
    const stealLabel = busRide.on ? 'Take over the bus' : 'Take over the tram', stealBtn = $('t-steal');
    if (stealBtn.dataset.t !== stealLabel) { stealBtn.dataset.t = stealLabel; stealBtn.textContent = t(stealLabel); }
    touch.update({ car: inCar || inHeli, wheel, engine: inCar?.type === 'fire', beacon: emergency, doors: busAtStop(inCar), driving: ride.driving, tram: (ride.on && !ride.driving) || passenger() || (!!funicular.me || !!ferries.me), steal: (ride.on && !ride.driving) || busRide.on, wait: !!board.shown || taxi.state === 'coming', label: inHeli?.canBailOut ? 'Jump out' : handoff || cab || label || (station ? (station.train ? 'Train' : 'Metro') : null), canEnter: !!handoff || !!cab || canEnter || !!canBoard || !!station || !!cabin || !!ferryHere?.open || funicular.me?.stop != null || ferries.me?.stop != null, limit: assisted ? assist.limit : null });
    // (Nothing to count yet: no line.)
    show('tally', [stats.wrecked ? tn(stats.wrecked, '{n} car wrecked|{n} cars wrecked') : '', stats.busted ? t('busted {n}×', { n: stats.busted }) : '', stats.wasted ? t('wasted {n}×', { n: stats.wasted }) : ''].filter(Boolean).join(' · '));
    // Wanted stars: they blink while the police have lost sight of you.
    const stars = police.stars, wanted = $('wanted');
    const face = `${getLang()}|${stars}|${stars && !police.seen}`;
    if (wanted.dataset.face !== face) {
      wanted.dataset.face = face;
      wanted.innerHTML = [1, 2, 3, 4, 5].map((i) => `<span${i <= stars ? ' class="on"' : ''}>★</span>`).join('');
      wanted.classList.toggle('hidden', stars === 0);
      wanted.classList.toggle('blink', stars > 0 && !police.seen);
      wanted.setAttribute('aria-label', stars ? t('Wanted: {stars} of 5 stars', { stars }) : t('Not wanted'));
    }
    const money = kc(wallet.balance), paid = wallet.paidT > 0 ? wallet.paid : 0, got = wallet.gotT > 0 ? wallet.got : 0;
    const left = wallet.ticketLeft(clock.t), validFor = left > 0 ? (left < 5400 ? t('{n} min', { n: Math.ceil(left / 60) }) : t('{n} h', { n: Math.ceil(left / 3600) })) : '';
    show('money', `${money}${got ? ` <span class="got">+${kc(got)}</span>` : ''}${paid ? ` <span class="paid">−${kc(paid)}</span>` : ''}${validFor ? ` <span class="valid">${t('ticket: {left}', { left: validFor })}</span>` : ''}`, 'html');
    if (shown.moneyLabel !== money) { shown.moneyLabel = money; $('money').setAttribute('aria-label', t('Money: {money}', { money })); }
    // Health: a bar once you're hurt, and red at the edges of the screen as you're hit.
    const hp = Math.ceil(health.value);
    show('health', hp < MAX_HEALTH ? `<span role="img" aria-label="${t('Health: {n}%', { n: hp })}" style="width:${hp}%"${hp <= 30 ? ' class="low"' : ''}></span>` : '', 'html');
    show('hurt', Math.round(health.flash * 50) / 50, 'opacity');
    // The water left in an engine's tank, while it's being used or isn't full.
    const water_ = Math.ceil((cannon.tank / TANK) * 100);
    show('tank', inCar?.type === 'fire' && water_ < 100 ? `<span role="img" aria-label="${t('Water: {n}%', { n: water_ })}" style="width:${water_}%"></span>` : '', 'html');

    // Work: the offer or the objective in its card, and the marker where the job wants you.
    // (An offer is a card of its own at the bottom of the screen, except on a touch screen.)
    const towPrompt = canTow() ? towing.action(inCar) : '';
    if (towButton.hidden !== !towPrompt) towButton.hidden = !towPrompt;
    if (towPrompt) {
      if (towButton.disabled !== !towing.canAct) towButton.disabled = !towing.canAct;
      const hideKey = touch.active || !towing.canAct;
      if (towKey.hidden !== hideKey) towKey.hidden = hideKey;
      if (towText.textContent !== towPrompt) towText.textContent = towPrompt;
    }
    reception.hidden = !atHotel();
    if (!reception.hidden) {
      const label = (touch.active ? '' : '[Y] ') + t(sundayMorning(clock) ? 'Hotel Orion · Meet Mr Vorel' : 'Wait until Sunday · 08:00 · Free');
      if (reception.textContent !== label) reception.textContent = label;
    }
    const offer = metro.active || touch.active ? '' : missions.offerCard();
    show('offer', offer, 'html');
    const jobCard = metro.active || offer ? '' : missions.card(touch.active);
    show('job', jobCard, 'html');
    if (shown.jobOn !== (jobCard ? 1 : 0)) { shown.jobOn = jobCard ? 1 : 0; $('job').hidden = !jobCard; }
    const wanted_ = metro.active ? null : missions.target();
    if (wanted_) marker.show(wanted_.x, wanted_.y, !!missions.handoff || !!missions.run?.steps[missions.run.i].bay); else marker.hide();
    marker.update(dt, { x: px(), y: py() });
    satnav.update(dt, inCar, { x: px(), y: py(), level: walker.level }, wanted_, !!eyes && !!eyes.onFoot && !walker.flight && !walker.onRoof,
      handoff ? 'exchange' : missions.handoff ? 'approach' : false, missions.run?.steps[missions.run.i]?.guide);
    const navCard = metro.active ? '' : satnav.card();
    show('nav', navCard, 'html');
    if (shown.navOn !== (navCard ? 1 : 0)) { shown.navOn = navCard ? 1 : 0; $('nav').hidden = !navCard; }
    const goTo = satnav.target, meNow = inCar || inHeli || walker;
    const dots = police.cars.map((p) => ({ x: p.car.x, y: p.car.y, colour: '#5b8cff' }));
    for(const y of towing.yards) dots.push({x:y.x,y:y.y,colour:'#ffbf40'});
    if(towing.isTruck(inCar) && !missions.run) for(const w of towing.available()) {
      const {x,y}=w.car??w;
      dots.push({x,y,colour:'#f27951'});
    }
    if (hotelOpen() && !event.active) dots.push({...hotelAt,colour:'#ffd276'});
    if (wanted_ && goTo && !goTo.job) dots.push({ x: wanted_.x, y: wanted_.y, colour: '#5ee6a8' });
    minimap.update(dt, minimapOn() && !vr?.active && !metro.active && !mapOpen(), { x: meNow.x, y: meNow.y, h: meNow.h }, satnav.drawn(),
      goTo ? { x: goTo.x, y: goTo.y, colour: goTo.job ? '#5ee6a8' : '#6cc4ff' } : null, dots);

    dev.update();
    // (Ultra: the street round the middle of the view, for the cars to mirror.)
    lifeSize.carrying = bags.worn;
    lifeSize.chairGrip = missionRack.grip;
    lifeSize.frame(dt, fromStreet && !underway, camera);
    bags.wornByAvatar(lifeSize.wearing);
    if (!vr?.active) culler?.update(camera, !!eyes && !underway && !metro.active);
    lifeSize.culled();
    // (Tests with ?nodraw draw only for their pictures: testkit.ts draws().)
    if (!testkit || testkit.draws()) hitches.render(() => {
      if (vr?.active) {
        RIVER_MIRROR.active.value = 0;
        // Your eyes: on foot where you stand, in a car from the driver's seat (on the left),
        // otherwise where the game's own camera is.
        const vehicle = inCar || inHeli || null, turn = vr.takeTurn();
        if (vehicle !== vrSeat) {
          if (vrSeat && !vehicle) vr.yaw = vrSeat.h + vrSeatTurn;
          vrSeat = vehicle; vrSeatTurn = 0;
        }
        if (vehicle) vrSeatTurn += turn; else vr.yaw += turn;
        // (Culled from both eyes, where the headset has put them this frame.)
        const draw = () => {
          const at = vr.eyes();
          culler?.update(camera, at.length > 0 && !underway && !metro.active, at);
          lifeSize.culled();
          renderer.render(scene, camera);
        };
        // Inside the car you drive its windows are left out (car.ts), as they would be
        // clear: their tint and reflections only fog the view in the headset.
        VR_GLASS.box.value.w = inCar && !underway ? 1 : 0;
        if (inCar) {
          const { L, W, H } = inCar.spec;
          VR_GLASS.at.value.set(inCar.x, eyeH + H / 2, -inCar.y, inCar.h);
          VR_GLASS.box.value.set(L / 2 + 0.15, W / 2 + 0.15, H / 2 + 0.3, VR_GLASS.box.value.w);
        }
        if (inCar && !underway && VR_SEAT.frame === VR_SEAT.frames) {
          const e = VR_SEAT.eye; // (the street model's own driver's seat: car.ts)
          vr.draw(e.x, -e.z, e.y, inCar.h + vrSeatTurn, draw);
        } else if (inCar && !underway) {
          // A bus, lorry or ambulance: up in its cab, on the left behind the windscreen.
          const { L, W, H } = inCar.spec, h = inCar.h, c = Math.cos(h), s = Math.sin(h), cab = VR_CAB[inCar.type];
          const back = cab ? L / 2 - cab[0] : -0.1 * L, left = cab ? W / 2 - 0.6 : W * 0.21;
          const seat = cab ? cab[1] : Math.min(H - 0.3, Math.max(1.1, H * 0.78));
          vr.draw(inCar.x + c * back - s * left, inCar.y + s * back + c * left, eyeH + seat, h + vrSeatTurn, draw);
        } else if (eyes && !underway && !vehicle) vr.draw(walker.x, walker.y, eyeH, vr.yaw, draw);
        else vr.draw(camera.position.x, -camera.position.z, camera.position.y, vehicle ? vehicle.h + vrSeatTurn : vr.yaw, draw);
        return;
      }
      POST.night = sky.dark; POST.wet = weather.now.wet;
      // On a slow GPU the shader warm-up can leave its offscreen framebuffer
      // bound. Draw this view to the display, including the passes which save
      // and restore the current target. The headset owns its target above.
      renderer.setRenderTarget(null);
      const riverLevel = RIVER_MIRROR.waterDrawn && riverBanks.strength.value > .05 && graphics.tier !== 'low' && graphics.reflections !== 'none'
        ? THREE.MathUtils.lerp(riverBanks.a.value.y,riverBanks.b.value.y,riverBanks.mix.value)-.35 : null;
      RIVER_MIRROR.waterDrawn = false;
      // The sun's shadow map is due for the view's own render, not for the mirrors' and the
      // probe's before it: three.js draws the map in the first render of the frame that finds
      // needsUpdate, with that camera's layers (the river mirror's sees only boats and bridge
      // fixtures), and then clears it, so the view used a map with no trees in it. (That flashed
      // the shade under the trees on and off: feedback of 27 November.) They use the last one.
      const shadowDue = sun.shadow.needsUpdate;
      sun.shadow.needsUpdate = false;
      const riverMirrorDrawn = renderRiverMirror(renderer,scene,camera,riverLevel,graphics.tier === 'medium');
      const probed = renderProbe(renderer, scene, camPos.x, camGround, camPos.z, carPool.allMeshes());
      const mirrorDrawn = renderMirror(renderer, scene, camera, camGround, weather.now.wet);
      sun.shadow.needsUpdate = shadowDue;
      buildingDepth.render(world.loaded.values(), camera, fromStreet && graphics.tier === 'high', CUTAWAY.value.w, () => {
        const update = scene.matrixWorldAutoUpdate;
        if (mirrorDrawn || riverMirrorDrawn || probed) scene.matrixWorldAutoUpdate = false;
        try { if (!drawPost(scene, camera)) renderer.render(scene, camera); }
        finally { scene.matrixWorldAutoUpdate = update; }
      });
    });
    startup.playable();
    const timed = hitches.end(), logged = frameEnded(performance.now() - began);
    graphics.rendered(began, (ms) => { hitches.gpu(timed, ms); frameGpu(logged, ms); });
    // A picture of the frame just drawn, asked for by the feedback form: the canvas can only
    // be read in the task that drew it.
    if (pictures.requested) pictures.drawn(captureFrame(renderer.domElement));
  });

  window.__drive = {
    culler, hitches, tilePrograms, birds, birdsView, lifeSize, buildingDepth, scene, camera, traffic, crowd, stopWaiting, tours, loose, looseFurniture, restingByCar, restingIndex, get resting() { return resting; }, boats, drive, walk, grid, walker, stats, world, renderer, police, brigade, refuse, health, fires, trams, ride, taxi, clock, board, busStops, busRide, metro, funicular, ferries, graphics, sound, weather, lamps, sky, skids, bikeShare, carPool, spawnWork, bags,
    get car() { return inCar; },
    // (The least time between drawings of the sun's shadow map, ms: 0 for every frame.)
    get shadowMs() { return shadowMsTest ?? (graphics.sunEveryFrame ? 0 : SHADOW_MS); }, set shadowMs(ms: number | null) { shadowMsTest = ms; },
    get heli() { return inHeli; },
    choppers, addChopper, crashCam,
    teleport: (x: number, y: number) => { (inCar || inHeli || walker).x = x; (inCar || inHeli || walker).y = y; camPos.set(x, 0, -y); },
    enterOrExit, teleportTo, dev, touch, dialog, race, missions, repute, empire, towing, capture, resume,
    // One step of the world with these controls (for tests, and while the tab is hidden).
    simulate: (dt: number, ctl: Partial<Controls> = {}) => simulate(dt, { move: 0, turn: 0, run: false, brake: false, jump: false, aim: null, ...ctl }),
    view: (z: number) => { zoom = z; height = (inCar ? CAR_CAMERA_HEIGHT : WALK_CAMERA_HEIGHT) * z; },
  };
  testkit = setupTestkit({
    toLocal: dev.toLocal, toLonLat: dev.toLonLat, teleport: teleportTo,
    me: () => inCar || inHeli || walker, car: () => inCar, heli: () => inHeli,
    mode: () => (inCar ? 'car' : inHeli ? 'helicopter' : ride.on ? 'tram' : busRide.on ? 'bus' : taxi.riding ? 'taxi' : boats.me ? 'boat' : ferries.me ? 'ferry' : funicular.me ? 'funicular' : metro.active ? 'metro' : 'foot'),
    street: () => street, enterOrExit, interact, arrest,
    bust: () => {
      const me = inCar || walker;
      busted(police.officers.filter((o) => o.down <= 0).sort((a, b) => Math.hypot(a.x - me.x, a.y - me.y) - Math.hypot(b.x - me.x, b.y - me.y))[0]);
    },
    addCar: (c) => { loose.push(c); restingStale = true; },
    loose,
    simulate: (dt, ctl = {}) => simulate(dt, { move: 0, turn: 0, run: false, brake: false, jump: false, aim: null, ...ctl }),
    view: (z) => { zoom = z; height = (inCar ? CAR_CAMERA_HEIGHT : WALK_CAMERA_HEIGHT) * z; },
    look: () => ({ zoom, tier: graphics.tier, graphics: graphics.describe(), ratio: renderer.getPixelRatio(), reflections: graphics.reflections, gpu:!!(renderer as unknown as { backend?: { isWebGPUBackend?: boolean } }).backend?.isWebGPUBackend }),
    loaded: (x, y) => world.loadNow(x, y, 300, testkit?.cam ? Infinity : viewRadius() + world.drawBeyond),
    steps: (x, y, r) => world.stepEdgesNear(x, y, r), ground: (x, y) => world.terrainAt(x, y), levelAt: (x, y, l) => world.levelAt(x, y, l),
    streets: drive, countryside: () => !!world.country?.box, place: () => $('district').textContent || null, taxi,
    builtMap: (x, y) => !pastMap(x, y) && world.available.has(world.keyAt(x, y)),
    grid, boats, ferries, metro, pid, inspector, wallet, police, health, clock, fires, brigade, ambulances, refuse, hurtNearest, switchBeacon, traffic, crowd, rng: seeded, bags, stopWaiting, marketCustomers, tours, busStops, tramStops, busDoorKey,
    missions, satnav, standing: repute, cannon: (on) => { cannonHeld = on; }, tram: { ride, list: () => trams.list, clearRun: (vehicle) => {
      const mid = vehicle.parts[1];
      if (!world.tileAt(mid.x, mid.y)?.drawn) return false;
      const waiting = vehicle.waitFor;
      const gap = trams.gapToTram(vehicle, frontOf(vehicle), 8 + 2 * vehicle.speed);
      vehicle.waitFor = waiting;
      return gap === Infinity;
    } },
    shoot: (h) => (canShoot() ? shoot(h) : null),
    carsNear: (x, y, r) => [...carsNear(x, y, r)],
    recovering: () => wastedT > 0,
    enterCar: (c) => { only = c; try { enterOrExit(); } finally { only = null; } },
    settled: () => moved,
    tramsNear: (x, y, r) => trams.bodies(x, y, r),
    tramStop: () => {
      for (const v of trams.list) {
        const p = v.parts[0];
        if (v.dwell <= 1 || !v.look || Math.hypot(p.x - walker.x, p.y - walker.y) > 300) continue;
        for (const side of [2.5, -2.5]) {
          const x = p.x + Math.sin(p.ang) * side, y = p.y - Math.cos(p.ang) * side;
          if (ride.boardable(x, y)) { walker.x = x; walker.y = y; camPos.set(x, 0, -y); return true; }
        }
      }
      return false;
    },
    view0: () => ({ x: camPos.x, y: -camPos.z, height }),
    viewRadius, offscreen,
    canvas: renderer.domElement, fov: camera.fov,
    weather: { set: (k) => { if (k === 'auto') weather.fixed = false; else weather.set(k, true); }, kind: () => weather.kind },
    birds: (kind, x, y) => !!(kind === 'ground' ? birds.settle(x, y) : birds.add(kind, x, y, 0, birdsView)),
    season: { set: (when) => { const day = parseDay(when); if (!day) throw new Error(`A season's name, MM-DD or a day of the year, not ${when}`); season.set(day); }, date: () => season.date },
  });
  window.__test = testkit;
  photo = setupPhoto({
    kit: testkit, canvas: renderer.domElement,
    ready: () => !settingsPanel.open && !mapOpen() && !metro.active && !dialog.active && !arrest.active && !testkit!.cam && !testkit!.eyes,
    capture: async () => {
      const frame = await pictures.next(3000);
      return frame ? png(frame) : null;
    },
  });
  // ?fps starts in first person, as the developer panel's First person box does; ?tps in third person.
  testkit.eyes = eyesFor(vr ? 'overhead' : startView); // (VR: from above until the headset goes on)
  dev.attach(testkit);
  // A situation from a link: ?spot, ?car, ?stars, ?health, ?look, ?zoom (testkit.ts, fromLink).
  await testkit.fromLink(params, atLink);
  // ?camera=lat,lon,altitude,height,tilt,heading: the free camera there. A fixed target
  // altitude keeps before/after terrain views on the same camera; without it
  // (lat,lon,height,tilt,heading, a situation's link) it looks at the ground there.
  const shot = params.get('camera')?.split(',').map(Number);
  if ((shot?.length === 6 || shot?.length === 5) && shot.every(Number.isFinite)) {
    const fixed = shot.length === 6;
    const [lat, lon, altitude, height, tilt, heading] = fixed ? shot : [shot[0], shot[1], 0, ...shot.slice(2)];
    if (inside(lon, lat) && height > 0 && height <= 1500) {
      await testkit.camera(fixed ? { at: [lat, lon], targetY: altitude - world.ref, height, tilt, heading, level: true } : { at: [lat, lon], height, tilt, heading });
    }
  }
}

// The stick in a car steers towards the heading it points at (see aimSteer).
const stickTurn = { off: 0 };
const steerToward = (car: Car, h: number, throttle: number) => aimSteer(car.h, car.forwardSpeed, h, throttle, stickTurn);

function touching(ca: Point2[], cb: Point2[], rr: number) {
  for (const p of ca) for (const q of cb) if (Math.hypot(p[0] - q[0], p[1] - q[1]) < rr) return true;
  return false;
}

const record = (value: unknown): value is Record<string, unknown> => typeof value === 'object' && value !== null && !Array.isArray(value);
const pair = (value: unknown) => Array.isArray(value) && value.length === 2 && value.every((n) => typeof n === 'number');

function parseTramLines(value: unknown): { lines: RawTramLine[] } {
  if (!record(value) || !Array.isArray(value.lines) || !value.lines.every((line: unknown) =>
    record(line) && typeof line.ref === 'string' && (typeof line.colour === 'string' || line.colour === null)
    && typeof line.from === 'string' && typeof line.to === 'string' && typeof line.night === 'boolean'
    && Array.isArray(line.pts) && line.pts.every(pair) && pair(line.ends)
    && Array.isArray(line.stops) && Array.isArray(line.turns) && Array.isArray(line.speed))) {
    throw new Error('The tram line data has invalid fields');
  }
  return value as unknown as { lines: RawTramLine[] };
}

function parseTrainLines(value: unknown): { lines: MetroLine[]; transfers: MetroTransfer[] } {
  const spans = (v: unknown) => Array.isArray(v) && v.every(pair);
  if (!record(value) || !Array.isArray(value.lines) || !Array.isArray(value.transfers)
    || !value.lines.every((line: unknown) => record(line) && line.kind === 'train' && Array.isArray(line.refs) && line.refs.every((r) => typeof r === 'string')
      && Array.isArray(line.towards) && line.towards.length === 2 && line.towards.every((x) => typeof x === 'string') && spans(line.tunnels))
    || !value.transfers.every((w: unknown) => record(w) && typeof w.train === 'string' && typeof w.metro === 'string' && typeof w.s === 'number')) {
    throw new Error('The train line data has invalid fields');
  }
  return { lines: parseMetroLines({ lines: value.lines }).lines, transfers: value.transfers as unknown as MetroTransfer[] };
}

function parseMetroLines(value: unknown): { lines: MetroLine[] } {
  if (!record(value) || !Array.isArray(value.lines) || !value.lines.every((line: unknown) =>
    record(line) && typeof line.ref === 'string' && typeof line.colour === 'string'
    && record(line.perHour) && Array.isArray(line.stations)
    && line.stations.every((station: unknown) => record(station)
      && typeof station.name === 'string' && typeof station.t === 'number'
      && (station.d === undefined || typeof station.d === 'number')
      && pair(station.at) && Array.isArray(station.entrances) && station.entrances.every(pair))
    && (line.path === undefined || (Array.isArray(line.path) && line.path.every(pair))))) {
    throw new Error('The metro line data has invalid fields');
  }
  return value as unknown as { lines: MetroLine[] };
}

main().catch((e) => {
  startup.failed();
  console.error(e);
  if (reloading) return;
  telemetry.error('startup', e);
  if (retryStart(e)) { status('The graphics failed to start. Trying again…'); return; }
  status(outdated ? 'The game was just updated. Reload the page to continue.'
    : `Something went wrong: ${e instanceof Error ? e.message : String(e)}`);
});
