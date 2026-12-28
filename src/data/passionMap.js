/**
 * Geometry for the /map page: Jerusalem around the year 30, following Matthew 26-27.
 *
 * All coordinates are [lon, lat] (WGS84) and ESTIMATED from the known position of present-day
 * monuments; they have not been surveyed. Walls and buildings are schematic.
 * Texts live in src/translations (map_page); this file only holds language-independent data.
 */

// Extent of public/images/map/terrain.webp. Must match scripts/render-map-terrain.py.
export const TERRAIN = { west: 35.195, east: 35.29, south: 31.745, north: 31.808 };

const METRES_PER_LON = 111320 * Math.cos((31.775 * Math.PI) / 180);
const METRES_PER_LAT = 110900;

/** [lon, lat] -> metres east/south of the terrain's north-west corner (the SVG user space). */
export const project = ([lon, lat]) => [
    (lon - TERRAIN.west) * METRES_PER_LON,
    (TERRAIN.north - lat) * METRES_PER_LAT,
];

export const TERRAIN_SIZE = project([TERRAIN.east, TERRAIN.south]);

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

// --- Schematic city -------------------------------------------------------------------------

export const FIRST_WALL = [
    [35.2342, 31.7768], [35.2325, 31.7767], [35.2306, 31.7765], [35.229, 31.7765], [35.2278, 31.7764],
    [35.2276, 31.7745], [35.2275, 31.772], [35.2279, 31.7704], [35.2298, 31.7694], [35.2325, 31.7694],
    [35.2352, 31.7698], [35.2361, 31.7711], [35.2366, 31.7735], [35.2372, 31.7753], [35.2374, 31.7765],
];

// The second wall certainly existed, its course is unknown.
export const SECOND_WALL = [[35.2306, 31.7765], [35.231, 31.778], [35.2318, 31.7793], [35.2333, 31.7802]];

export const TEMPLE_MOUNT = [[35.2345, 31.7759], [35.2374, 31.7765], [35.2365, 31.7808], [35.2333, 31.7802]];

export const BUILDINGS = [
    // Temple and its inner courts
    [[35.2349, 31.7777], [35.236, 31.7779], [35.2359, 31.7784], [35.2348, 31.7782]],
    // Royal Stoa along the south side
    [[35.23455, 31.77595], [35.23735, 31.77655], [35.2373, 31.7768], [35.2345, 31.7762]],
    // Antonia
    [[35.2333, 31.7802], [35.2343, 31.7804], [35.2342, 31.781], [35.2332, 31.7808]],
    // Herod's palace: two wings with a garden between them
    [[35.2279, 31.7756], [35.2288, 31.7756], [35.2288, 31.776], [35.2279, 31.776]],
    [[35.2279, 31.7737], [35.2288, 31.7737], [35.2288, 31.7741], [35.2279, 31.7741]],
    // The three towers
    [[35.22785, 31.7762], [35.22805, 31.7762], [35.22805, 31.77637], [35.22785, 31.77637]],
    [[35.2283, 31.7762], [35.2285, 31.7762], [35.2285, 31.77637], [35.2283, 31.77637]],
    [[35.22875, 31.7762], [35.22895, 31.7762], [35.22895, 31.77637], [35.22875, 31.77637]],
];

export const PALACE_GROUNDS = [[35.2278, 31.7736], [35.2289, 31.7736], [35.2289, 31.7761], [35.2278, 31.7761]];

export const SILOAM_POOL = [[35.2348, 31.7703], [35.2354, 31.7703], [35.2354, 31.7708], [35.2349, 31.7708]];

export const STEPPED_STREET = [[35.235, 31.7709], [35.2349, 31.7725], [35.2346, 31.7742], [35.2343, 31.7758]];

export const QUARRY = [[35.229, 31.7776], [35.2301, 31.7774], [35.2307, 31.7781], [35.2306, 31.7789], [35.2294, 31.7791], [35.2288, 31.7784]];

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
