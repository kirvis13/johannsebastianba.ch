import { project } from '../data/passionMap';

const fmt = (n) => n.toFixed(1);

/** Straight-edged line through [lon, lat] points. */
export const linePath = (points) =>
    points.map(project).map(([x, y], i) => `${i ? 'L' : 'M'}${fmt(x)} ${fmt(y)}`).join('');

/** Smooth curve through [x, y] points (Catmull-Rom converted to cubic Béziers). */
export const smoothPath = (p) => {
    let d = `M${fmt(p[0][0])} ${fmt(p[0][1])}`;
    for (let i = 0; i < p.length - 1; i++) {
        const [p0, p1, p2, p3] = [p[i - 1] || p[i], p[i], p[i + 1], p[i + 2] || p[i + 1]];
        d += `C${fmt(p1[0] + (p2[0] - p0[0]) / 6)} ${fmt(p1[1] + (p2[1] - p0[1]) / 6)} `
            + `${fmt(p2[0] - (p3[0] - p1[0]) / 6)} ${fmt(p2[1] - (p3[1] - p1[1]) / 6)} `
            + `${fmt(p2[0])} ${fmt(p2[1])}`;
    }
    return d;
};

/** Smooth curve through [lon, lat] points. */
export const curvePath = (points) => smoothPath(points.map(project));
