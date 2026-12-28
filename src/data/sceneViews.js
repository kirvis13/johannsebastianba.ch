/**
 * Oblique 3D images, rendered by scripts/render-gethsemane.py, render-praetorium.py and render-golgotha.py.
 * Label positions are pixels in the image, so they need checking after a new render. Texts: map_page.scene_views[key].
 */
export const SCENE_SIZE = [1920, 1080];

export const SCENE_VIEWS = {
    gethsemane: {
        image: '/images/map/scene-gethsemane.webp',
        labels: { stoa: [330, 262], city: [715, 258], temple: [994, 200], antonia: [1740, 222], kidron: [1330, 690], garden: [840, 960] },
    },
    praetorium: {
        image: '/images/map/scene-praetorium.webp',
        labels: { gate: [420, 330], seat: [1115, 715], towers: [1500, 422] },
    },
    golgotha: {
        image: '/images/map/scene-golgotha.webp',
        labels: { golgotha: [1035, 318], wall: [195, 622], towers: [1457, 455] },
    },
};
