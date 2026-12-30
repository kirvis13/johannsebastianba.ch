/**
 * Walks of twelve metres as 360 degree video, rendered by scripts/render-garden.py, render-street.py and render-golgotha.py
 * (--walk) and encoded at 2880x1440. `look` is the first viewing direction in degrees: [heading, pitch], 90 is the middle
 * of the frame. Texts: map_page.walks[key].
 */
const walk = (key, look) => ({
    look,
    poster: `/images/map/walk-${key}-poster.webp`,
    still: `/images/map/walk-${key}.webp`, // first frame, shown while the video loads
    video: { there: `/videos/walk-${key}-there.mp4`, back: `/videos/walk-${key}-back.mp4` },
});

export const WALKS = {
    gethsemane: walk('gethsemane', [90, 3]),
    street: walk('street', [88, -4]),
    golgotha: walk('golgotha', [98, 2]),
};
