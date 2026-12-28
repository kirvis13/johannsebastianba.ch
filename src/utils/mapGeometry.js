import { project, FIRST_WALL, SECOND_WALL, TEMPLE_MOUNT, PALACE_GROUNDS, SILOAM_POOL, STEPPED_STREET } from '../data/passionMap';

const fmt = (n) => n.toFixed(1);

/** Straight-edged outline through [lon, lat] points. */
export const linePath = (points, closed = false) =>
    points.map(project).map(([x, y], i) => `${i ? 'L' : 'M'}${fmt(x)} ${fmt(y)}`).join('') + (closed ? 'Z' : '');

/** Smooth curve through [lon, lat] points (Catmull-Rom converted to cubic Béziers). */
export const curvePath = (points) => {
    const p = points.map(project);
    let d = `M${fmt(p[0][0])} ${fmt(p[0][1])}`;
    for (let i = 0; i < p.length - 1; i++) {
        const [p0, p1, p2, p3] = [p[i - 1] || p[i], p[i], p[i + 1], p[i + 2] || p[i + 1]];
        d += `C${fmt(p1[0] + (p2[0] - p0[0]) / 6)} ${fmt(p1[1] + (p2[1] - p0[1]) / 6)} `
            + `${fmt(p2[0] - (p3[0] - p1[0]) / 6)} ${fmt(p2[1] - (p3[1] - p1[1]) / 6)} `
            + `${fmt(p2[0])} ${fmt(p2[1])}`;
    }
    return d;
};

const inside = ([x, y], polygon) => {
    let hit = false;
    for (let i = 0, j = polygon.length - 1; i < polygon.length; j = i++) {
        const [xi, yi] = polygon[i];
        const [xj, yj] = polygon[j];
        if ((yi > y) !== (yj > y) && x < ((xj - xi) * (y - yi)) / (yj - yi) + xi) hit = !hit;
    }
    return hit;
};

/**
 * Artist's impression of the houses: a deterministic scatter of small blocks within the walls.
 * Not based on excavated plans, and labelled as such in the legend.
 */
export const housesPath = () => {
    const oldCity = FIRST_WALL.map(project);
    const newCity = [...SECOND_WALL, ...FIRST_WALL.slice(0, 3)].map(project);
    const open = [TEMPLE_MOUNT, PALACE_GROUNDS, SILOAM_POOL].map((shape) => shape.map(project));
    const street = STEPPED_STREET.map(project);

    let seed = 244;
    const random = () => {
        seed = (seed * 16807) % 2147483647;
        return seed / 2147483647;
    };

    const xs = oldCity.map(([x]) => x);
    const ys = [...oldCity, ...newCity].map(([, y]) => y);
    const step = 21;
    let d = '';
    for (let y = Math.min(...ys); y < Math.max(...ys); y += step) {
        for (let x = Math.min(...xs); x < Math.max(...xs); x += step) {
            const w = 9 + random() * 8;
            const h = 9 + random() * 8;
            const left = x + random() * 5;
            const top = y + random() * 5;
            const skip = random() < 0.12;
            const corners = [[left - 4, top - 4], [left + w + 4, top - 4], [left + w + 4, top + h + 4], [left - 4, top + h + 4]];
            const inCity = corners.every((c) => inside(c, oldCity)) || corners.every((c) => inside(c, newCity));
            const onOpenGround = corners.some((c) => open.some((shape) => inside(c, shape)));
            const onStreet = street.some(([sx, sy], i) => {
                const next = street[i + 1];
                if (!next || top + h < Math.min(sy, next[1]) || top > Math.max(sy, next[1])) return false;
                const at = sx + ((next[0] - sx) * (top + h / 2 - sy)) / (next[1] - sy);
                return at > left - 7 && at < left + w + 7;
            });
            if (skip || !inCity || onOpenGround || onStreet) continue;
            d += `M${fmt(left)} ${fmt(top)}h${fmt(w)}v${fmt(h)}h${fmt(-w)}z`;
        }
    }
    return d;
};
