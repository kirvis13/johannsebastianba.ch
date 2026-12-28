/**
 * Annotations on public/images/map/adrichom-1584.webp (Christiaan van Adrichem, 1584).
 * Positions are pixels in that image, read off by eye. East is at the top of this map.
 * Texts live in src/translations (map_page.bach.places), in the same order.
 */
export const BACH_MAP_SIZE = [1832, 1250];

// inMatthew: false = the place or scene comes from another gospel or from later tradition.
// stop: the matching stop on the map of the year 30.
export const BACH_PLACES = [
    { key: 'bethany', at: [1025, 118], inMatthew: true, stop: 1 },
    { key: 'meal', at: [1520, 790], inMatthew: true, stop: 2 },
    { key: 'gethsemane', at: [628, 205], inMatthew: true, stop: 3 },
    { key: 'arrest', at: [855, 180], inMatthew: true, stop: 4 },
    { key: 'annas', at: [1462, 530], inMatthew: false, stop: 5 },
    { key: 'caiaphas', at: [1510, 885], inMatthew: true, stop: 5 },
    { key: 'temple', at: [990, 590], inMatthew: true, stop: 7, width: 420 },
    { key: 'judas', at: [1645, 1125], inMatthew: true, stop: 7 },
    { key: 'akeldama', at: [1710, 452], inMatthew: true, stop: 7 },
    { key: 'pilate', at: [597, 525], inMatthew: true, stop: 8 },
    { key: 'falls', at: [626, 792], inMatthew: false, stop: 10, width: 460 },
    { key: 'veronica', at: [596, 893], inMatthew: false, stop: 10 },
    { key: 'gate', at: [508, 1015], inMatthew: false, stop: 10 },
    { key: 'simon', at: [355, 1142], inMatthew: true, stop: 10 },
    { key: 'golgotha', at: [118, 1040], inMatthew: true, stop: 11 },
    { key: 'tomb', at: [52, 1180], inMatthew: true, stop: 12 },
];

// The way of the cross as Adrichem drew it, from Pilate's steps to Mount Calvary.
export const BACH_ROUTE = [
    [585, 562], [618, 580], [631, 612], [631, 657], [631, 727], [625, 795], [602, 895], [552, 972], [518, 1022],
    [500, 1050], [446, 1100], [370, 1142], [335, 1152], [235, 1130], [187, 1107], [140, 1070],
];
