/**
 * Geometry for the /map page: Jerusalem around the year 30, following Matthew 26-27.
 *
 * All coordinates are [lon, lat] (WGS84). They are ESTIMATES, compared with present-day landmarks
 * in OpenStreetMap, not surveyed. Walls, gates, streets and routes live in cityPlan.json, which
 * scripts/render-map.py also reads to model the city, so routes always follow the rendered streets.
 * Texts live in src/translations (map_page); this file only holds language-independent data.
 */
import plan from './cityPlan.json';

// Extent of public/images/map/terrain.webp. Must match scripts/render-map.py.
export const TERRAIN = { west: 35.195, east: 35.29, south: 31.745, north: 31.808 };

const METRES_PER_LON = 111320 * Math.cos((31.775 * Math.PI) / 180);
const METRES_PER_LAT = 110900;

/** [lon, lat] -> metres east/south of the terrain's north-west corner (the SVG user space). */
export const project = ([lon, lat]) => [
    (lon - TERRAIN.west) * METRES_PER_LON,
    (TERRAIN.north - lat) * METRES_PER_LAT,
];

export const TERRAIN_SIZE = project([TERRAIN.east, TERRAIN.south]);

// Sharper renders laid over the terrain once zoomed in past minScale (pixels per metre).
// Extents must match RENDERS in scripts/render-map.py.
export const DETAIL_RENDERS = [
    { name: 'city', minScale: 0.18, west: 35.2235, east: 35.2445, south: 31.766, north: 31.7855 },
    { name: 'golgotha', minScale: 1, west: 35.2274, east: 35.2326, south: 31.7763, north: 31.7805 },
];

// Fixed camera positions: centre + the area (metres) that must stay in view.
export const VIEWS = {
    overview: { center: [35.2453, 31.775], width: 3950, height: 1900 },
    valley: { center: [35.2343, 31.7743], width: 1350, height: 1450 },
    gethsemane: { center: [35.2388, 31.7792], width: 750, height: 600 },
    upperCity: { center: [35.2292, 31.7738], width: 620, height: 720 },
    wayOfCross: { center: [35.2297, 31.7768], width: 560, height: 620 },
    golgotha: { center: [35.2299, 31.7784], width: 330, height: 300 },
    north: { center: [35.231, 31.7772], width: 900, height: 1350 },
    gardenTomb: { center: [35.2308, 31.7806], width: 850, height: 1000 },
};

// certainty: 'medium' | 'low'. radius = margin of error in metres.
export const PLACES = {
    bethany: { at: plan.nodes.bethany, radius: 300, certainty: 'medium' },
    meal: { at: plan.nodes.meal, radius: 400, certainty: 'low' },
    gethsemane: { at: plan.nodes.gethsemane, radius: 150, certainty: 'medium' },
    caiaphas: { at: plan.nodes.caiaphas, radius: 300, certainty: 'low' },
    temple: { at: plan.temple, radius: 100, certainty: 'medium' },
    akeldama: { at: plan.nodes.akeldama, radius: 200, certainty: 'low' },
    praetorium: { at: plan.nodes.praetorium, radius: 150, certainty: 'medium' },
    golgotha: { at: plan.nodes.golgotha, radius: 50, certainty: 'medium' },
    tomb: { at: plan.nodes.tomb, radius: 30, certainty: 'medium' },
};

// line: 'probable' (solid) | 'uncertain' (dashed) | 'unknown' (dotted: Matthew gives no route)
const route = (key, line) => ({ line, path: plan.routes[key].map((node) => plan.nodes[node]) });

export const ROUTES = {
    bethanyToCity: route('bethanyToCity', 'uncertain'),
    mealToGethsemane: route('mealToGethsemane', 'probable'),
    gethsemaneToCaiaphas: route('gethsemaneToCaiaphas', 'probable'),
    judas: route('judas', 'unknown'),
    caiaphasToPilate: route('caiaphasToPilate', 'probable'),
    pilateToGolgotha: route('pilateToGolgotha', 'uncertain'),
    golgothaToTomb: route('golgothaToTomb', 'probable'),
};

// evidence: 'excavated' (this street was found) | 'assumed' (our own guess)
export const STREETS = plan.streets.map(({ name, evidence, nodes }) => ({
    name, evidence, path: nodes.map((node) => plan.nodes[node]),
}));

// Later tradition, only shown when the visitor switches it on.
export const TRADITION_PLACES = {
    cenacle: [35.22927, 31.77191],
    gallicantu: [35.23207, 31.77128],
    antonia: [35.2342, 31.7804],
    gardenTomb: [35.2298, 31.784],
};

export const TRADITION_ROUTES = [
    [[35.2342, 31.7804], [35.232, 31.7805], [35.231, 31.78], [35.2303, 31.779], [35.2299, 31.7784]],
];

/**
 * The 12 stops. Ids match story_page.chapters, which supplies title, time and listen_link.
 * sceneView is an oblique 3D image from sceneViews.js.
 * traditionView replaces view when the tradition layer is on, so the alternative stays in frame.
 */
export const STOPS = [
    { id: 1, verses: '26:1-16', place: 'bethany', view: 'overview' },
    { id: 2, verses: '26:17-30', place: 'meal', view: 'overview', route: 'bethanyToCity' },
    { id: 3, verses: '26:30-46', place: 'gethsemane', view: 'valley', route: 'mealToGethsemane', sceneView: 'gethsemane', walk: 'gethsemane' },
    { id: 4, verses: '26:47-56', place: 'gethsemane', view: 'gethsemane', sceneView: 'gethsemane', walk: 'gethsemane' },
    { id: 5, verses: '26:57-68', place: 'caiaphas', view: 'valley', route: 'gethsemaneToCaiaphas' },
    { id: 6, verses: '26:69-75', place: 'caiaphas', view: 'upperCity' },
    { id: 7, verses: '27:1-10', place: 'temple', extraPlace: 'akeldama', view: 'valley', route: 'judas' },
    { id: 8, verses: '27:11-26', place: 'praetorium', view: 'upperCity', traditionView: 'north', route: 'caiaphasToPilate', sceneView: 'praetorium' },
    { id: 9, verses: '27:26-31', place: 'praetorium', view: 'upperCity', traditionView: 'north', sceneView: 'praetorium' },
    { id: 10, verses: '27:31-44', place: 'golgotha', view: 'wayOfCross', traditionView: 'north', route: 'pilateToGolgotha', walk: 'street' },
    { id: 11, verses: '27:45-56', place: 'golgotha', view: 'golgotha', traditionView: 'gardenTomb', sceneView: 'golgotha', walk: 'golgotha' },
    { id: 12, verses: '27:57-66', place: 'tomb', view: 'golgotha', traditionView: 'gardenTomb', route: 'golgothaToTomb' },
];

// The second wall certainly existed, its course is unknown: drawn as a dashed line, not part of the 3D model.
export const SECOND_WALL = plan.secondWall;

// minScale: only show the label once the map is zoomed in past this many pixels per metre.
export const LABELS = [
    { key: 'mount_of_olives', at: [35.2452, 31.7795], area: true, maxScale: 0.8 },
    { key: 'kidron', at: [35.2398, 31.7748], area: true, minScale: 0.3 },
    { key: 'hinnom', at: [35.2303, 31.7681], area: true, minScale: 0.3 },
    { key: 'upper_city', at: [35.2308, 31.7737], area: true, minScale: 0.3 },
    { key: 'lower_city', at: [35.2356, 31.7728], area: true, minScale: 0.3 },
    { key: 'temple_mount', at: [35.2354, 31.7794], area: true, minScale: 0.12 },
    { key: 'antonia', at: [35.2338, 31.7812], minScale: 0.45, hideWithTradition: true },
    { key: 'palace', at: [35.2264, 31.7748], minScale: 0.45 },
    { key: 'siloam', at: [35.2371, 31.7699], minScale: 0.45 },
    { key: 'siloam_gate', at: [35.2368, 31.7686], minScale: 0.45 },
    { key: 'stepped_street', at: [35.2362, 31.7719], minScale: 0.45 },
    { key: 'gennath', at: [35.2313, 31.7766], minScale: 0.7 },
    { key: 'quarry', at: [35.2298, 31.7776], minScale: 0.9 },
];
