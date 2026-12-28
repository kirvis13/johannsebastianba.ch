/**
 * Geometry for the /map page: Jerusalem around the year 30, following Matthew 26-27.
 *
 * All coordinates are [lon, lat] (WGS84) and ESTIMATED from the known position of present-day
 * monuments; they have not been surveyed. The city itself is a 3D model, rendered from above by
 * scripts/render-map.py; walls and buildings there are schematic.
 * Texts live in src/translations (map_page); this file only holds language-independent data.
 */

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
    bethany: { at: [35.2612, 31.7717], radius: 300, certainty: 'medium' },
    meal: { at: [35.229, 31.7717], radius: 400, certainty: 'low' },
    gethsemane: { at: [35.2398, 31.7794], radius: 150, certainty: 'medium' },
    caiaphas: { at: [35.2293, 31.7722], radius: 300, certainty: 'low' },
    temple: { at: [35.2354, 31.778], radius: 100, certainty: 'medium' },
    akeldama: { at: [35.232, 31.7685], radius: 200, certainty: 'low' },
    praetorium: { at: [35.2283, 31.775], radius: 150, certainty: 'medium' },
    golgotha: { at: [35.2299, 31.7784], radius: 50, certainty: 'medium' },
    tomb: { at: [35.2296, 31.7785], radius: 30, certainty: 'medium' },
};

// line: 'probable' (solid) | 'uncertain' (dashed) | 'unknown' (dotted: Matthew gives no route)
export const ROUTES = {
    bethanyToCity: {
        line: 'uncertain',
        path: [[35.2612, 31.7717], [35.25, 31.774], [35.242, 31.7745], [35.237, 31.772], [35.2352, 31.77], [35.233, 31.7708], [35.2305, 31.7712], [35.229, 31.7717]],
    },
    mealToGethsemane: {
        line: 'probable',
        path: [[35.229, 31.7717], [35.231, 31.7708], [35.2335, 31.77], [35.2352, 31.7698], [35.2365, 31.7715], [35.238, 31.775], [35.2392, 31.778], [35.2398, 31.7794]],
    },
    gethsemaneToCaiaphas: {
        line: 'probable',
        path: [[35.2398, 31.7794], [35.2392, 31.778], [35.238, 31.775], [35.2365, 31.7715], [35.2352, 31.7698], [35.2335, 31.77], [35.231, 31.7712], [35.2293, 31.7722]],
    },
    judas: {
        line: 'unknown',
        path: [[35.2354, 31.778], [35.235, 31.7745], [35.2345, 31.771], [35.2335, 31.769], [35.232, 31.7685]],
    },
    caiaphasToPilate: {
        line: 'probable',
        path: [[35.2293, 31.7722], [35.229, 31.7735], [35.2283, 31.775]],
    },
    pilateToGolgotha: {
        line: 'uncertain',
        path: [[35.2283, 31.775], [35.2295, 31.7758], [35.2306, 31.7765], [35.2303, 31.7775], [35.2299, 31.7784]],
    },
    golgothaToTomb: {
        line: 'probable',
        path: [[35.2299, 31.7784], [35.2296, 31.7785]],
    },
};

// Later tradition, only shown when the visitor switches it on.
export const TRADITION_PLACES = {
    cenacle: [35.229, 31.7717],
    gallicantu: [35.2316, 31.7716],
    antonia: [35.2338, 31.7806],
    gardenTomb: [35.2298, 31.784],
};

export const TRADITION_ROUTES = [
    [[35.2338, 31.7806], [35.232, 31.7805], [35.231, 31.78], [35.2303, 31.779], [35.2299, 31.7784]],
];

/**
 * The 12 stops. Ids match story_page.chapters, which supplies title, time and listen_link.
 * traditionView replaces view when the tradition layer is on, so the alternative stays in frame.
 */
export const STOPS = [
    { id: 1, verses: '26:1-16', place: 'bethany', view: 'overview' },
    { id: 2, verses: '26:17-30', place: 'meal', view: 'overview', route: 'bethanyToCity' },
    { id: 3, verses: '26:30-46', place: 'gethsemane', view: 'valley', route: 'mealToGethsemane' },
    { id: 4, verses: '26:47-56', place: 'gethsemane', view: 'gethsemane' },
    { id: 5, verses: '26:57-68', place: 'caiaphas', view: 'valley', route: 'gethsemaneToCaiaphas' },
    { id: 6, verses: '26:69-75', place: 'caiaphas', view: 'upperCity' },
    { id: 7, verses: '27:1-10', place: 'temple', extraPlace: 'akeldama', view: 'valley', route: 'judas' },
    { id: 8, verses: '27:11-26', place: 'praetorium', view: 'upperCity', traditionView: 'north', route: 'caiaphasToPilate' },
    { id: 9, verses: '27:26-31', place: 'praetorium', view: 'upperCity', traditionView: 'north' },
    { id: 10, verses: '27:31-44', place: 'golgotha', view: 'wayOfCross', traditionView: 'north', route: 'pilateToGolgotha' },
    { id: 11, verses: '27:45-56', place: 'golgotha', view: 'golgotha', traditionView: 'gardenTomb' },
    { id: 12, verses: '27:57-66', place: 'tomb', view: 'golgotha', traditionView: 'gardenTomb', route: 'golgothaToTomb' },
];

// The second wall certainly existed, its course is unknown: drawn as a dashed line, not part of the 3D model.
export const SECOND_WALL = [[35.2306, 31.7765], [35.231, 31.778], [35.2318, 31.7793], [35.2333, 31.7802]];

// minScale: only show the label once the map is zoomed in past this many pixels per metre.
export const LABELS = [
    { key: 'mount_of_olives', at: [35.2452, 31.7795], area: true, maxScale: 0.8 },
    { key: 'kidron', at: [35.2398, 31.7748], area: true, minScale: 0.3 },
    { key: 'hinnom', at: [35.2288, 31.7682], area: true, minScale: 0.3 },
    { key: 'upper_city', at: [35.2308, 31.7737], area: true, minScale: 0.3 },
    { key: 'lower_city', at: [35.2356, 31.7728], area: true, minScale: 0.3 },
    { key: 'temple_mount', at: [35.2354, 31.7794], area: true, minScale: 0.12 },
    { key: 'antonia', at: [35.2338, 31.7812], minScale: 0.45, hideWithTradition: true },
    { key: 'palace', at: [35.2264, 31.7748], minScale: 0.45 },
    { key: 'siloam', at: [35.2334, 31.7705], minScale: 0.45 },
    { key: 'gennath', at: [35.2311, 31.7763], minScale: 0.7 },
    { key: 'quarry', at: [35.2298, 31.7776], minScale: 0.9 },
];
