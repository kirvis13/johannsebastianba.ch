"""The rock of Golgotha as one closed mass of bedded limestone, used by render-golgotha.py.

A solid is cut out of the height model of render-map.py: tilted beds of half a metre to a metre and a half, broken
along joints, some blocks set back or gone, everything weathered. The beds and joints are invented; the outline and
the height follow the model. Fine relief comes from a photographed rock (Poly Haven, CC0).
"""
import numpy as np
from scipy.ndimage import distance_transform_edt, gaussian_filter, map_coordinates, zoom
from scipy.spatial import cKDTree
from skimage.measure import marching_cubes

LOW, HIGH, REACH = -8.0, 10.6, 15.6  # metres around the middle of the rock


def height_at(z, k, fold, X, Y, near):
    """Height along the tilted beds."""
    i, j = near[0], near[1]
    return z[k] + .085 * X[i, j] - .05 * Y[i, j] + .16 * fold[i, j]


def massif(relief, relief_map, cell=.06, seed=5, turn=-.23, finer=True):
    """relief(x, y): height of the model. relief_map: a square photograph of heights, 0 to 1.

    Returns vertices, triangles and a colour per triangle."""
    rng = np.random.default_rng(seed)
    x, y, z = (np.arange(a, b, cell, dtype=np.float32) for a, b in ((-REACH, REACH), (-REACH * .86, REACH * .86), (LOW, HIGH)))
    shape = len(x), len(y), len(z)

    def cloud(size, amount):
        """Smooth noise in three dimensions, about -1 to 1."""
        few = [int(np.ceil(n * cell / size)) + 3 for n in shape]
        small = rng.normal(0, 1, few).astype(np.float32)
        full = zoom(small, [n / (f - 2) for n, f in zip(shape, few)], order=2 if size > .5 else 1, mode="nearest", grid_mode=False)
        return full[:shape[0], :shape[1], :shape[2]] * amount

    # Distance to the surface of the model, measured on a coarse grid
    step = 4
    cx, cy = np.meshgrid(x[::step], y[::step], indexing="ij")
    top = gaussian_filter(relief(cx, cy), .45 / (cell * step))
    edge = np.hypot(cx / 9.5, cy / 7.5)
    top = top - 3.5 * np.clip((edge - 1.36) / .2, 0, None)  # dives below the ground all around
    solid = z[::step][None, None] < top[..., None]
    apart = (distance_transform_edt(solid) - distance_transform_edt(~solid)) * cell * step
    grid = np.ix_(*(np.arange(n) / step for n in shape))
    f = zoom(apart.astype(np.float32), step, order=1, grid_mode=False, mode="nearest")
    f = f[:shape[0], :shape[1], :shape[2]]
    f = np.pad(f, [(0, n - m) for n, m in zip(shape, f.shape)], mode="edge")
    del apart, solid, grid

    # Beds: tilted, gently folded, no two equally thick
    X, Y = np.meshgrid(x, y, indexing="ij")
    fold = map_coordinates(rng.normal(0, 1, (12, 12)), [(X + 20) / 5, (Y + 20) / 5], order=3).astype(np.float32)
    height = z[None, None] + (.085 * X - .05 * Y + .16 * fold)[..., None]
    height += cloud(1.6, .05)
    limits = np.cumsum(np.r_[LOW - 3, rng.choice([.45, .7, .95, 1.3, 1.6], 30, p=[.2, .25, .25, .2, .1]) * rng.uniform(.85, 1.15, 30)])
    bed = np.clip(np.searchsorted(limits, height.ravel()).reshape(shape) - 1, 0, 29).astype(np.int8)
    seam = np.minimum(height - limits[bed], limits[bed + 1] - height).astype(np.float32)
    del height
    # Every bed juts out in one place and has weathered back in another
    jut, tone = np.zeros(shape, np.float32), np.zeros(shape, np.float32)
    for k in np.unique(bed):
        wave = map_coordinates(rng.normal(0, 1, (14, 14)), [(X + 20) / 3.6, (Y + 20) / 3.6], order=3).astype(np.float32)
        here = bed == k
        jut += here * (rng.normal(0, .16) + .20 * wave)[..., None]
        tone += here * np.float32(rng.normal(0, 1))
    f += jut + cloud(4.2, .40) * np.clip((f + 3) / 3, 0, 1)
    del jut
    # A few long fractures through the whole mass, in two directions
    u, v = X * np.cos(turn) + Y * np.sin(turn), -X * np.sin(turn) + Y * np.cos(turn)
    bend = [cloud(3.0, .45) + cloud(.8, .07) for _ in range(2)]
    crack = np.full(shape, 9, np.float32)
    for across, sway, lines in ((u, bend[0], (-7.6, -2.9, .9, 5.6, 9.8)), (v, bend[1], (-5.2, -.6, 3.1, 7.2))):
        for line in lines:
            wide = rng.uniform(.6, 1.5)
            crack = np.minimum(crack, np.abs(across[..., None] + sway + rng.uniform(-.42, .42) * z - line) / wide)
    del bend
    open_ = np.clip(cloud(2.4, 1) * .9 + .45, .0, 1.6)  # seams are open in one place and closed in another
    f -= open_ * .34 * np.exp(-np.clip(seam, 0, None) / .05) + .50 * np.exp(-crack / .065) * np.clip(open_ + .4, 0, 1.2)
    # Angular pieces: every fragment has its own flat, slightly tilted face
    near = np.nonzero(np.abs(f) < 1.3)
    where = np.stack([x[near[0]], y[near[1]], height_at(z, near[2], fold, X, Y, near)], -1)
    for size, amount, tilt in ((2.4, .30, .20), (.85, .085, .24), (.3, .02, .18)):
        squash = np.array([1, 1, 1.7])  # flatter than wide, along the beds
        lo, hi = where.min(0) * squash, where.max(0) * squash
        seeds = rng.uniform(lo, hi, (int(np.prod((hi - lo) / size)), 3))
        _, which = cKDTree(seeds).query(where * squash, workers=-1)
        lean = rng.normal(0, tilt, seeds.shape)
        f[near] += (rng.normal(0, amount, len(seeds))[which] + ((where * squash - seeds[which]) * lean[which]).sum(1)).astype(np.float32)
    del near, where, which
    f += cloud(.5, .035) + cloud(.17, .014)
    seamless = np.minimum(seam / np.clip(open_, .15, 1), crack)
    del seam, crack, open_
    f = gaussian_filter(f, .7)
    core = distance_transform_edt(f[::3, ::3, ::3] > 0) * cell * 3 > .30
    spare = (.30 + .22 - distance_transform_edt(~core) * cell * 3).astype(np.float32)
    spare = zoom(gaussian_filter(spare, .8), 3, order=1, grid_mode=True, mode="nearest")[:shape[0], :shape[1], :shape[2]]
    f = np.minimum(f, spare)
    del core, spare
    f[[0, -1]], f[:, [0, -1]], f[..., [0, -1]] = -1, -1, -1
    verts, faces, normals, _ = marching_cubes(f, 0)
    del f
    grid = verts.T
    shade = map_coordinates(tone, grid, order=0)
    deep = map_coordinates(seamless, grid, order=1)
    verts = verts * cell + [x[0], y[0], z[0]]
    faces = faces[:, ::-1]

    # Loose crumbs of the marching: keep the largest connected mass
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    links = np.concatenate([faces[:, [0, 1]], faces[:, [1, 2]]])
    _, part = connected_components(coo_matrix((np.ones(len(links), np.int8), links.T), (len(verts),) * 2), False)
    keep = part == np.bincount(part).argmax()
    faces = faces[keep[faces[:, 0]]]

    def halve(verts, faces, *fields):
        """Split every triangle in four."""
        pairs = np.sort(np.concatenate([faces[:, [0, 1]], faces[:, [1, 2]], faces[:, [2, 0]]]), axis=1).astype(np.int64)
        _, first, back = np.unique(pairs[:, 0] * len(verts) + pairs[:, 1], return_index=True, return_inverse=True)
        middle = pairs[first]
        a, b, c = (back.reshape(3, -1) + len(verts))
        p, q, r = faces.T
        out = [np.concatenate([g, (g[middle[:, 0]] + g[middle[:, 1]]) / 2]) for g in (verts, *fields)]
        return out[0], np.concatenate([np.c_[p, a, c], np.c_[a, q, b], np.c_[c, b, r], np.c_[a, b, c]]), *out[1:]

    normals = -normals / np.maximum(np.linalg.norm(normals, axis=1), 1e-6)[:, None]
    outward = np.sign((np.cross(verts[faces[:, 1]] - verts[faces[:, 0]], verts[faces[:, 2]] - verts[faces[:, 0]]) * normals[faces[:, 0]]).sum(1).mean())
    normals = normals * outward
    if finer:
        verts, faces, normals, deep, shade = halve(verts, faces, normals, deep, shade)
    weight = np.abs(normals) ** 4
    weight /= np.maximum(weight.sum(1, keepdims=True), 1e-6)
    side = relief_map.shape[0]
    for metres, amount in ((2.6, .16), (.9, .035)):
        push = 0
        for axis, (a, b) in enumerate(((1, 2), (0, 2), (0, 1))):
            push = push + weight[:, axis] * map_coordinates(relief_map, [(verts[:, b] / metres % 1) * side, (verts[:, a] / metres % 1) * side], order=1, mode="grid-wrap")
        verts = verts + normals * ((push - relief_map.mean()) * amount)[:, None]
    at, first = verts[faces].mean(1), faces[:, 0]
    grey = np.array([.50, .44, .345])
    patch = map_coordinates(rng.normal(0, 1, (24, 24, 24)), ((at + 20) / [2.1, 2.1, 1.5]).T % 23, order=1)
    colour = grey * (1 + .055 * shade[first] + .10 * patch)[:, None]
    fresh = np.clip(map_coordinates(rng.normal(0, 1, (24, 24, 24)), ((at + 20) / [1.7, 1.7, 1.2]).T % 23, order=1) - .55, 0, 1)[:, None]
    colour = colour * (1 + fresh * [.12, .02, -.14])  # rust from the seams, and faces that broke off recently
    colour *= (.60 + .40 * np.clip(deep[first] / .10, 0, 1))[:, None]  # soil and lichen in the seams
    flat = np.clip(normals[first, 2], 0, 1)[:, None] ** 2
    colour = colour * (1 - .16 * flat * [1.2, .9, 1.1])
    return verts, faces, np.clip(colour, .02, .9), at
