/**
 * Annotations on public/images/map/seutter-1730.webp (Matthäus Seutter, Augsburg, c. 1730; Library of Congress).
 * Positions are in a plane of 4512 x 3081, independent of the pixel size of the image. East is at the top.
 * Texts live in src/translations (map_page.bach.places), in the same order.
 */
export const BACH_MAP_SIZE = [4512, 3081];

// layer: 'matthew' = the 12 stops, in order | 'other' = other gospels or later tradition | 'wrong' = not there in the year 30.
// number: the number engraved on the map.
export const BACH_PLACES = [
    { layer: 'matthew', mark: '1', at: [2651, 207], number: 173 },
    { layer: 'matthew', mark: '2', at: [3890, 1926], number: 6 },
    { layer: 'matthew', mark: '3', at: [1606, 455], number: 182 },
    { layer: 'matthew', mark: '4', at: [2186, 420], number: 204 },
    { layer: 'matthew', mark: '5', at: [3850, 2125], number: 17 },
    { layer: 'matthew', mark: '6', at: [4065, 2131], number: 17 },
    { layer: 'matthew', mark: '7', at: [4215, 2729], number: 220 },
    { layer: 'matthew', mark: '8', at: [1386, 1266], number: 110 },
    { layer: 'matthew', mark: '9', at: [1570, 1215], number: 52 },
    { layer: 'matthew', mark: '10', at: [1571, 1986], number: 118 },
    { layer: 'matthew', mark: '11', at: [254, 2404], number: 238 },
    { layer: 'matthew', mark: '12', at: [137, 2904], number: 225 },
    { layer: 'other', mark: 'A', at: [3745, 1248], number: 8 },
    { layer: 'other', mark: 'B', at: [1002, 2211], number: 131 },
    { layer: 'other', mark: 'C', at: [1700, 1190], number: 115 },
    { layer: 'other', mark: 'D', at: [1640, 1600], number: 117 },
    { layer: 'other', mark: 'E', at: [1262, 2594], number: 233 },
    { layer: 'other', mark: 'F', at: [957, 2800], number: 234 },
    { layer: 'other', mark: 'G', at: [1808, 1965], number: 40 },
    { layer: 'wrong', mark: '!', at: [462, 1300], number: 144 },
    { layer: 'wrong', mark: '!', at: [2541, 1458], number: 74 },
    { layer: 'wrong', mark: '!', at: [2368, 2424], number: 55 },
    { layer: 'wrong', mark: '!', at: [3840, 2261], number: 22 },
];

export const LAYER_COLORS = { matthew: '#ffd34d', other: '#8fc4e6', wrong: '#f0785f' };

// The German legend, spelled out from the print. Shown in German in every language, with a translation. Do not modernise.
export const LEGEND_QUOTES = [
    'Bethanien, der Flecken Mariae und Marthae',
    'Das Gast-Haus und der gepflasterte Saal, darinnen Christus mit seinen Jüngern das Oster-Lamm gessen',
    'Der Garten am Oelberg, da Christus auf die Erden gefallen',
    'Der Ort, da Christus von Juda Ischarioth mit einem Kuß verrathen',
    'Der Palast Caiphae und der Hohenpriester insgemein',
    'Der Palast Caiphae',
    'Judas der Verräther',
    'Der Richtstuhl, an der Stätte, die da heisset Hochpflaster, Hebr. Gabbatha',
    'Das Haus und der Palast Pilati und der andern Römischen Landpfleger',
    'Die Stätte, da Christus zum andernmal soll gefallen seyn',
    'Der Ort, da das Creutz aufgerichtet worden',
    'Das Grab des Herrn Christi, in dem Garten bey dem Oelberg',
];

// Follows the roads Seutter drew; where he drew none, the line is ours.
export const BACH_ROUTES = [
    [
        [1606, 455], [1900, 440], [2186, 420], [2401, 443], [2626, 482], [2866, 525], [3006, 550], [3160, 585],
        [3315, 645], [3315, 775], [3305, 858], [3330, 908], [3385, 926], [3435, 898], [3470, 870], [3530, 878],
        [3590, 938], [3625, 1028], [3628, 1178], [3648, 1290],
    ],
    [
        [3648, 1290], [3655, 1378], [3610, 1518], [3595, 1621], [3610, 1721], [3655, 1861], [3655, 2041], [3690, 2161],
    ],
    [
        [3690, 2161], [3600, 2201], [3480, 2219], [3430, 2226], [3380, 2253], [3335, 2221], [3300, 2151], [3200, 2136],
        [3001, 2136], [2896, 2096], [2761, 2021], [2739, 1891], [2736, 1771], [2706, 1748], [2396, 1744], [1856, 1739],
        [1814, 1711], [1798, 1611], [1769, 1525], [1693, 1491], [1597, 1430], [1510, 1338],
    ],
    [
        [1510, 1338], [1568, 1410], [1597, 1480], [1597, 1592], [1599, 1711], [1596, 1911], [1571, 2011], [1511, 2251],
        [1432, 2364], [1342, 2474], [1275, 2540], [1232, 2614], [1082, 2734], [952, 2814], [872, 2824], [732, 2794],
        [560, 2740], [350, 2680], [292, 2620], [254, 2514],
    ],
    [
        [254, 2514], [230, 2700], [150, 2840],
    ],
];
