"""Old olive trees that can be looked at from close by, used by render-garden.py.

The trunk is one closed mass: a ring of stems that twist around each other and have grown together, with hollows
between them and roots that spread over the ground. The branches and every leaf are separate. The shapes are invented,
after what old olive trees in general look like; they are not portraits of the trees that stand in the garden today.
"""
import math

import numpy as np
from scipy.ndimage import gaussian_filter, map_coordinates, zoom
from scipy.spatial import cKDTree
from skimage.measure import marching_cubes


def unit(v):
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-9)


def smooth_path(points, n):
    """A flowing line through a few points (Catmull-Rom)."""
    p = np.asarray(points, float)
    p = np.concatenate([[2 * p[0] - p[1]], p, [2 * p[-1] - p[-2]]])
    t = np.linspace(0, len(p) - 3 - 1e-6, n)
    i, f = t.astype(int), (t % 1)[:, None]
    a, b, c, d = p[i], p[i + 1], p[i + 2], p[i + 3]
    return .5 * (2 * b + (c - a) * f + (2 * a - 5 * b + 4 * c - d) * f ** 2 + (3 * b - a - 3 * c + d) * f ** 3)


def tube(points, radii, sides):
    """Vertices and quads of a round branch."""
    d = unit(np.gradient(points, axis=0))
    side = unit(np.cross(d, [.31, .87, .12]))
    up = np.cross(d, side)
    a = np.linspace(0, 2 * math.pi, sides, endpoint=False)
    ring = points[:, None] + (side[:, None] * np.cos(a)[None, :, None] + up[:, None] * np.sin(a)[None, :, None]) * np.asarray(radii)[:, None, None]
    k = np.arange(sides)
    faces = [np.stack([i * sides + k, i * sides + (k + 1) % sides, (i + 1) * sides + (k + 1) % sides, (i + 1) * sides + k], -1) for i in range(len(points) - 1)]
    return ring.reshape(-1, 3), np.concatenate(faces)


def trunk(stems, cell, rng):
    """Closed surface around thick stems: a list of (points, radii)."""
    coarse = .045
    every = np.concatenate([p for p, _ in stems])
    lo, hi = every.min(0) - .8, every.max(0) + .5
    axes = [np.arange(a, b, coarse) for a, b in zip(lo, hi)]
    X = np.stack(np.meshgrid(*axes, indexing="ij"), -1)
    flat = X.reshape(-1, 3)
    near = np.flatnonzero(cKDTree(every).query(flat, distance_upper_bound=.8, workers=-1)[0] < .8)
    total = np.zeros(len(near))
    SOFT = .032  # how far neighbouring stems flow into one another
    for p, r in stems:
        d, i = cKDTree(p).query(flat[near], workers=-1)
        total += np.exp(np.clip((r[i] - d) / SOFT, -40, 12))
    f = np.full(len(flat), -.5, np.float32)
    f[near] = np.maximum(np.log(np.maximum(total, 1e-9)) * SOFT, -.5)
    f = f.reshape(X.shape[:3])
    lumps = zoom(rng.normal(0, 1, [max(3, int(n * coarse / .22)) for n in f.shape]), 1, order=0)
    f += .022 * map_coordinates(lumps, np.stack(np.meshgrid(*[np.linspace(0, m - 1, n) for n, m in zip(f.shape, lumps.shape)], indexing="ij")), order=3)
    finer = round(coarse / cell)
    shape = [(n - 1) * finer + 1 for n in f.shape]
    f = zoom(f.astype(np.float32), [m / n for m, n in zip(shape, f.shape)], order=1, grid_mode=False)
    f = gaussian_filter(f, finer * .55)
    f[[0, -1]], f[:, [0, -1]], f[..., [0, -1]] = -1, -1, -1
    verts, faces, normals, _ = marching_cubes(f, 0)
    del f
    verts, faces = verts * coarse / finer + lo, faces[:, ::-1]
    normals = unit(-normals)
    face_normal = np.cross(verts[faces[:, 1]] - verts[faces[:, 0]], verts[faces[:, 2]] - verts[faces[:, 0]])
    if (face_normal * normals[faces[:, 0]]).sum() < 0:
        normals = -normals

    # Long ridges and furrows that run along with the nearest stem
    along, around, best = np.zeros(len(verts)), np.zeros(len(verts)), np.full(len(verts), 1e9)
    which = np.zeros(len(verts), int)
    for k, (p, r) in enumerate(stems):
        d, i = cKDTree(p).query(verts, workers=-1)
        t = unit(np.gradient(p, axis=0))
        side = unit(np.cross(t, [.31, .87, .12]))
        up = np.cross(t, side)
        length = np.r_[0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]
        here = d - r[i] < best
        out = verts - p[i]
        best[here] = (d - r[i])[here]
        around[here] = np.arctan2((out * up[i]).sum(1), (out * side[i]).sum(1))[here]
        along[here], which[here] = length[i][here], k
    girth = np.array([r.mean() for _, r in stems])[which]

    def ridges(wide, long, seed):
        """Noise that is stretched along the stem and closes on itself around it."""
        table = np.random.default_rng(seed).normal(size=(64, 64, 32))
        return map_coordinates(table, [(np.cos(around) * girth / wide + 9 * which) % 63, (np.sin(around) * girth / wide + 5 * which) % 63, along / long % 31], order=1)

    knots = np.clip(map_coordinates(np.random.default_rng(3).normal(size=(24, 24, 24)), ((verts + 9) / .17).T % 23, order=2) - 1.5, 0, 1)
    push = .020 * ridges(.075, .55, 1) + .010 * -np.abs(ridges(.028, .30, 2)) + .0035 * ridges(.010, .08, 4) + .05 * knots
    verts = verts + normals * push[:, None]
    deep = np.clip(.5 + push / .05, 0, 1)
    return verts, faces, deep


LEAF = np.array([[0, 0, 0], [.24, 1, .10], [.62, .92, .06], [1, 0, -.10], [.62, -.92, .06], [.24, -1, .10]])
LEAF_FACES = np.array([[0, 1, 2, 3], [0, 3, 4, 5]])  # two halves, folded along the midrib


def olive(seed, girth=.6, tall=1.5, spread=3.4, cell=.015, twigs=8):
    """One tree. Returns (vertices, faces, depth per vertex) of the trunk, the (vertices, faces) of the branches and
    the (vertices, faces) of the leaves."""
    rng = np.random.default_rng(seed)
    twist, bend = rng.uniform(.7, 1.7) * rng.choice([-1, 1]), rng.normal(0, .28, 2)
    stems, tips = [], []
    count = 8
    mouth = rng.uniform(0, 2 * math.pi)  # on this side the trunk is open
    s = np.linspace(0, 1, 7)
    for k in range(count):
        a = k * 2 * math.pi / count + s * twist + rng.normal(0, .12)
        gap = .55 + .45 * abs(math.sin((k * 2 * math.pi / count - mouth) / 2)) ** .5
        r = girth * (.60 + .42 * np.exp(-s * 6) - .02 * s + rng.normal(0, .06, 7))
        p = np.c_[np.cos(a) * r + bend[0] * s ** 1.6, np.sin(a) * r + bend[1] * s ** 1.6, s * tall]
        p = smooth_path(p, 90)
        t = np.linspace(0, 1, 90)
        thick = girth * rng.uniform(.27, .40) * gap * (1 + .5 * np.exp(-t * 7)) * (1 + .12 * np.sin(t * rng.uniform(5, 14) + rng.uniform(0, 6)))
        stems.append((p, thick))
        # its root, partly above the ground
        b, reach = a[0] + rng.normal(0, .3), girth * rng.uniform(1.0, 2.1)
        way = np.array([math.cos(b), math.sin(b)])
        turn = np.array([-way[1], way[0]]) * rng.normal(0, .25)
        q = np.array([[*(p[6, :2]), p[6, 2] + .12], [*(p[0, :2] + way * reach * .22), .10], [*(p[0, :2] + (way + turn) * reach * .6), -.05], [*(p[0, :2] + (way + 2.4 * turn) * reach), -.34]])
        stems.append((smooth_path(q, 50), np.linspace(thick[0] * .85, thick[0] * .28, 50)))
    # The hollow middle fills up towards the fork, where the great branches start
    crown = np.array([*bend, tall])
    stems.append((smooth_path([[0, 0, -.3], [bend[0] * .15, bend[1] * .15, tall * .45], [*bend * .8, tall * .92]], 60), np.linspace(girth * .30, girth * .46, 60)))
    wood_v, wood_f, base = [], [], 0
    leaders = rng.integers(4, 6)
    for k in range(leaders):
        a = k * 2 * math.pi / leaders + rng.normal(0, .25)
        way = np.array([math.cos(a), math.sin(a), 0])
        reach, rise = spread * rng.uniform(.36, .52), rng.uniform(.9, 1.7)
        q = [crown + way * girth * .25 - [0, 0, .35], crown + way * girth * .75 + [0, 0, .10], crown + way * reach * .55 + [*rng.normal(0, .14, 2), rise * .42], crown + way * reach + [*rng.normal(0, .2, 2), rise]]
        p = smooth_path(q, 70)
        r = girth * rng.uniform(.27, .36) * np.linspace(1, .42, 70)
        stems.append((p, r))
        tips.append((p, r))

    def wood(p, r, sides):
        nonlocal base
        v, f = tube(p, r, sides)
        wood_v.append(v)
        wood_f.append(f + base)
        base += len(v)

    ends = []

    def branch(start, way, length, radius, level):
        steps, p = 7, [np.array(start)]
        for _ in range(steps):
            out = p[-1] - crown
            pull = np.array([0, 0, .10]) if level < 3 else np.array([0, 0, -.10])
            if np.hypot(*out[:2]) > spread or out[2] > 2.7:
                pull = pull - unit(out) * .30  # pruned and grazed: the crown stays round
            if out[2] < .15:
                pull = pull + [0, 0, .22]
            way = unit(way + rng.normal(0, .17, 3) + pull)
            p.append(p[-1] + way * length / steps)
        p = np.array(p)
        radius = min(radius, (.2, .2, .03, .008, .0032)[level])
        wood(p, np.linspace(radius, radius * .5, steps + 1), (10, 8, 5, 3, 3)[level])
        if level >= 3:
            ends.append(p)
        if level == 4:
            return
        for k in range((6, 6, 6, twigs)[level]):
            i = steps if k == 0 else int(rng.integers(2, steps + 1))
            here = unit(p[i] - p[i - 1])
            out = unit(here * rng.uniform(.5, 1.0) + rng.normal(0, .55, 3) + [0, 0, .10])
            branch(p[i], out, length * rng.uniform(.52, .78), radius * rng.uniform(.42, .6), level + 1)

    for p, r in tips:
        for at in (69, 69, 48, 36):
            here = unit(p[at] - p[at - 4])
            branch(p[at - 3 if at == 69 else at], unit(here * .8 + rng.normal(0, .5, 3) + [0, 0, .15]), rng.uniform(.75, 1.15), r[at] * .72, 1)
    for _ in range(9):  # young shoots from the foot of the trunk
        a, r0 = rng.uniform(0, 2 * math.pi), girth * rng.uniform(1.0, 1.25)
        branch([math.cos(a) * r0, math.sin(a) * r0, -.03], unit(np.array([math.cos(a) * .3, math.sin(a) * .3, 1.])), rng.uniform(.35, .7), .008, 4)

    ends = np.array(ends)
    pairs = 17
    t = np.tile((np.arange(pairs) + .8) / pairs, (len(ends), 1)) + rng.normal(0, .012, (len(ends), pairs))
    t = np.clip(t, 0, .999) * (ends.shape[1] - 1)
    i, f = t.astype(int), (t % 1)[..., None]
    row = np.arange(len(ends))[:, None]
    at = ends[row, i] * (1 - f) + ends[row, i + 1] * f
    along = unit(ends[row, i + 1] - ends[row, i])
    side = unit(np.cross(along, unit(rng.normal(0, 1, (len(ends), 1, 3)))))
    side = np.where((np.arange(pairs) % 2)[None, :, None] == 0, side, np.cross(along, side))  # every pair a quarter turn further
    root, d, u = [], [], []
    for sign in (1, -1):
        way = unit(along * .75 + side * sign * .8 + rng.normal(0, .22, at.shape) + [0, 0, .08])
        root.append(at)
        d.append(way)
        u.append(unit(np.cross(way, np.cross(along, side)) * sign + rng.normal(0, .25, at.shape)))
    root, d, u = (np.concatenate(v).reshape(-1, 3) for v in (root, d, u))
    keep = rng.random(len(root)) > .12
    root, d, u = root[keep], d[keep], u[keep]
    across = unit(np.cross(u, d))
    up = np.cross(d, across)
    long_, wide = rng.uniform(.048, .080, (len(root), 1, 1)), rng.uniform(.0060, .0092, (len(root), 1, 1))
    leaf = root[:, None] + d[:, None] * LEAF[None, :, :1] * long_ + across[:, None] * LEAF[None, :, 1:2] * wide + up[:, None] * LEAF[None, :, 2:] * wide * 4
    faces = (LEAF_FACES[None] + np.arange(len(root))[:, None, None] * 6).reshape(-1, 4)
    return trunk(stems, cell, rng), (np.concatenate(wood_v), np.concatenate(wood_f)), (leaf.reshape(-1, 3), faces)
