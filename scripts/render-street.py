"""Renders seven 360 degree views, 12 m apart, in a street of the Upper City between Pilate and Golgotha (Matthew 27:31-32).

Trial, not shown on the site. The street is an assumption: no street has been excavated here. Its line and width
come from cityPlan.json, its slope from the survey of 1865, the plots and heights of the houses from render-map.py.
Doors, windows, plaster, shops and everything on the street are an artist's impression, after finds elsewhere in
Jerusalem: the low steps follow the excavated stepped street, the stone jars the houses of the Upper City. The
shops are shut and the street is empty unless --people is given. The sagging walls, straw, sacks, baskets, firewood and washing are invented too.
Late morning at the start of April.

Scanned surfaces, plants and the photographed sky come from Poly Haven (polyhaven.com, CC0) and are downloaded once.

Usage: pip install bpy rasterio scipy pillow shapely
       python3 scripts/render-street.py OUTPUT_FOLDER [--draft] [--gpu] [--only=1,4] [--walk=0,12] [--people=FOLDER]

Writes point-1.jpg (nearest to Pilate) to point-7.jpg and points.json, with the places of the viewpoints and objects.
With --walk it writes the frames of a 360 degree video instead: a walk between two places in metres along the street,
at 1.2 m/s and 24 frames a second (walk-0001.jpg and on). --only then picks frames.
With --people the bystanders made by figures.py stand along the street; in a walk they breathe, look around and gesture.
"""
import importlib
import json
import math
import sys
import time
from pathlib import Path

import bpy
import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter1d
from shapely.geometry import LineString, Point, Polygon

sys.path.insert(0, str(Path(__file__).resolve().parent))
city = importlib.import_module("render-map")
kit = importlib.import_module("scene_kit")
from scene_kit import (WHITE, Mesh, box, lathe, leafy, masonry, merlons, moulding, palm,  # noqa: E402
                       rng, scans, scatter, slabs, tube, turned, worn)

began = time.process_time()
DRAFT = "--draft" in sys.argv
OUT = Path(next(a for a in sys.argv[1:] if not a.startswith("-")))
OUT.mkdir(parents=True, exist_ok=True)
ONLY = [int(n) for a in sys.argv if a.startswith("--only=") for n in a[7:].split(",")] or range(1, 8)
WALK = next(([float(v) for v in a[7:].split(",")] for a in sys.argv if a.startswith("--walk=")), None)
PEOPLE = next((Path(a[9:]) for a in sys.argv if a.startswith("--people=")), None)  # folder written by figures.py
WIDTH, SAMPLES = (2048, 12) if DRAFT else (4096, 64) if WALK else (6144, 72)
scene = city.scene
# Local axes in metres: x runs down the street to the east, y = 0 in the middle, z = 0 near the eye point
ORIGIN = np.array([3322., city.NODE["u7"][1], 168.])
kit.origin[:] = ORIGIN
LIMESTONE = np.array([.60, .515, .385])  # paler than the palace: small houses, bleached by the sun
HALF = 4.4  # from the middle of the street to the houses
WEST, EAST = -38., 47.  # corners with the streets towards Pilate and towards the gate

for old in [o for o in bpy.data.objects if o.name.startswith("set-")]:
    bpy.data.objects.remove(old, do_unlink=True)
bpy.data.orphans_purge(do_recursive=True)


# --- Take the plain blocks of the map model away ------------------------------------------------
def boxes_of(collected):
    corners = np.array(collected.v)  # 16 vertices per block, in this order in the mesh
    return corners - ORIGIN


def drop(name, which):
    mesh = bpy.data.objects[name].data
    co = np.empty(len(mesh.vertices) * 3)
    mesh.vertices.foreach_get("co", co)
    co = co.reshape(-1, 16, 3)
    co[which, :, 2] -= 500
    mesh.vertices.foreach_set("co", co.ravel())
    mesh.update()


plots, blocks = boxes_of(city.houses), boxes_of(city.m)
centre = plots[:, :4, :2].mean(1)
rebuilt = np.flatnonzero((np.abs(centre[:, 0]) < 68) & (centre[:, 1] > -40) & (centre[:, 1] < 30))
centre = blocks[:, :4, :2].mean(1)
near_street = (np.abs(centre[:, 0]) < 64) & (centre[:, 1] > -61) & (centre[:, 1] < 34.5)
town_wall = (centre[:, 0] > -78) & (centre[:, 0] < 42) & (np.abs(centre[:, 1] - 38.8) < 1.5)
herod = (centre[:, 0] > -160) & (centre[:, 0] < -76) & (centre[:, 1] > 5) & (centre[:, 1] < 36) & (blocks[:, :, 2].max(1) > 22)
if "street" not in scene:
    drop("houses", rebuilt)
    drop("monuments", np.flatnonzero(near_street | town_wall | herod))
    kit.shift_down("terrain", -70, 66, -66, 36, 4)
    scene["street"] = True


# --- Heights ------------------------------------------------------------------------------------
def ground(x, y):
    x, y = np.asarray(x, float), np.asarray(y, float)
    return city.height(x.ravel() + ORIGIN[0], y.ravel() + ORIGIN[1]).reshape(x.shape) + .55 - ORIGIN[2]


line_x = np.arange(WEST - 12, EAST + 12, .5)
line_z = gaussian_filter1d(ground(line_x, 0 * line_x), 8)


def slope(x):
    return np.interp(x, line_x, line_z)


treads, x = [], WEST
while x < EAST:  # long and short treads in turn, as in the excavated stepped street
    end = min(x + (2.35 if len(treads) % 2 == 0 else 1.2) * rng.uniform(.95, 1.05), EAST)
    treads.append((x, end, float(slope((x + end) / 2))))
    x = end
tread_x, tread_z = np.array([t[0] for t in treads]), np.array([t[2] for t in treads])


def level(x, y):
    """Top of the paving."""
    x, y = np.asarray(x, float), np.asarray(y, float)
    step = tread_z[np.clip(np.searchsorted(tread_x, x.mean()) - 1, 0, len(treads) - 1)]
    return np.full(x.shape, step) if WEST < x.mean() < EAST and abs(y.mean()) < HALF else ground(x, y)


def around(x, y):
    """Top of the paving beside and beyond the street: joins the street without a step."""
    x, y = np.asarray(x, float), np.asarray(y, float)
    off = np.hypot(np.clip(np.maximum(WEST - x, x - EAST), 0, None), np.clip(np.abs(y) - HALF, 0, None))
    k = np.clip(off / 6, 0, 1)
    k = k * k * (3 - 2 * k)
    return (1 - k) * (slope(np.clip(x, WEST, EAST)) + np.where(np.abs(y) < 3.72, -.01, .03)) + k * ground(x, y)


EYES = np.array([(x, -.35, float(level(np.array([x]), np.array([0.]))[0]) + 1.65) for x in np.arange(-36., 37, 12)])
if WALK:  # these places set how fine the model is
    PATH = np.arange(WALK[0], WALK[1], .05)
    PATH = np.stack([PATH, 0 * PATH - .35, slope(PATH) + 1.65], -1)  # glides over the steps
    EYES = PATH[np.linspace(0, len(PATH) - 1, 9).astype(int)]


def nearest(x, y):
    """Distance on the ground to the nearest viewpoint."""
    return np.hypot(np.asarray(x)[..., None] - EYES[:, 0], np.asarray(y)[..., None] - EYES[:, 1]).min(-1)


# --- Materials ----------------------------------------------------------------------------------
ROCK = (("worn_rock_natural_01", 1.3, .9, .03), ("concrete_wall_003", 3.4, .35, .01))
stone = worn("set-stone", bump=1.1, streaks=.4, grain=.7, dirt=.75, scanned=ROCK)
plaster = worn("set-plaster", bump=.8, streaks=.5, grain=.55, dirt=.5, per_block=False,
               scanned=(("concrete_wall_003", 2.6, .42, .012), ("dry_ground_rocks", 3.1, .12, .004)))
paving = worn("set-paving", rough=(.42, .85), dirt=.85, streaks=0, bump=.7, grain=.75, dust=.75,
              scanned=(("sandstone_cracks", 2.0, .85, .035), ("concrete_wall_003", 5.0, .30, .006)))
soil = worn("set-soil", (.33, .25, .16), dirt=0, streaks=0, bump=2)
wood = worn("set-wood", (.19, .12, .07), rough=(.55, .85), streaks=.4, bump=.5, dirt=.4, scanned=(("wood_planks_dirt", 1.7, 1, .02),))
grey_wood = worn("set-grey-wood", (.27, .21, .15), rough=(.6, .9), streaks=.4, bump=.5, dirt=.4, scanned=(("wood_planks_dirt", 1.4, 1, .02),))
iron = worn("set-iron", (.07, .055, .045), rough=(.45, .7), bump=.4, streaks=0, dirt=0, metallic=.6)
clay = worn("set-clay", bump=.35, streaks=.2, dirt=.35)
dark = worn("set-dark", (.012, .010, .008), dirt=0, streaks=0)
WEAVE = (("rough_linen", .45, .9, .0015),)
linen, madder = (worn(f"set-{name}", colour, rough=(.85, 1), bump=.12, dirt=.3, streaks=.45, grain=.5, scanned=WEAVE)
                 for name, colour in (("linen", (.55, .47, .345)), ("madder", (.27, .085, .055))))
woven = worn("set-woven", rough=(.85, 1), bump=.12, dirt=.3, streaks=.15, grain=.35, per_block=False, scanned=WEAVE)  # colour per piece
sacking = worn("set-sacking", (.33, .245, .15), rough=(.85, 1), bump=.25, dirt=.6, streaks=.2, scanned=(("hessian_230", .5, .9, .004),))
hemp = worn("set-hemp", (.30, .225, .135), rough=(.85, 1), bump=.3, dirt=.4, streaks=0)
straw = worn("set-straw", (.56, .42, .19), rough=(.5, .8), bump=.1, dirt=.3, streaks=0)
leaves = leafy("set-leaf", (.09, .115, .035), (.18, .22, .05))
distant = worn("set-distant", bump=2.2, streaks=.3, grain=1, dirt=0, scanned=(("concrete_wall_003", 4.5, .8, .03),))
for name in ("houses", "monuments"):  # the rest of the city keeps its shape and gets weathered walls
    bpy.data.objects[name].data.materials[0] = distant

parts = {name: Mesh() for name in ("stone", "plaster", "wood", "grey_wood", "iron", "clay", "dark", "linen", "madder", "woven", "sacking", "hemp", "paving", "soil")}

# --- Paving -------------------------------------------------------------------------------------
rects = []
for x0, x1, z in treads:
    columns = [(x0, x1)] if x1 - x0 < 1.6 else [(x0, x0 + (x1 - x0) * (cut := rng.uniform(.42, .58))), (x0 + (x1 - x0) * cut, x1)]
    for a, b in columns:
        y = -3.72 - rng.uniform(0, .6)
        while y < 3.72:
            long = rng.uniform(.75, 1.75)
            end = min(y + long, 3.72) if 3.72 - y - long > .45 else 3.72
            rects.append((a, b, max(y, -3.72), end))
            y = end
    y = -HALF
    while y < HALF:  # the riser: a row of blocks under the front edge, seen from below
        wide = rng.uniform(.7, 1.5)
        box(parts["stone"], x1 - .35, x1 - .012 + rng.normal(0, .004), y + .004, min(y + wide, HALF) - .004, z - .8, z - .028, LIMESTONE * rng.normal(.92, .06), .03)
        y += wide
    box(parts["soil"], x0, x1 - .1, -HALF - .15, HALF + .15, z - 1, z - .042)
rects = np.array(rects)
far = nearest(rects[:, :2].mean(1), rects[:, 2:].mean(1))
slabs(rects[far < 7], 22 if DRAFT else 46, parts["paving"], level)
slabs(rects[(far >= 7) & (far < 18)], 16, parts["paving"], level)
slabs(rects[far >= 18], 8, parts["paving"], level)
corners = []
for bx0, bx1, by0, by1 in ((-66, WEST - .5, -62, 12), (WEST - .5, -27.4, -62, -HALF - .2), (EAST + .5, 64, -8, 36), (30, EAST + .5, HALF + .2, 36), (40.2, EAST + .5, -8, -HALF - .2)):
    x = bx0
    while x < bx1:
        wide, y = min(rng.uniform(.9, 1.6), bx1 - x), by0
        while y < by1:
            long = rng.uniform(1, 2.2)
            corners.append((x, x + wide, y, min(y + long, by1)))
            y += long
        x += wide
corners = np.array(corners)
far = nearest(corners[:, :2].mean(1), corners[:, 2:].mean(1))
for near, away, res in ((0, 9, 14 if DRAFT else 40), (9, 20, 14), (20, 999, 6)):
    slabs(corners[(far >= near) & (far < away)], res, parts["paving"], around)

gu, gv = np.meshgrid(np.arange(-70, 66.1, .5), np.arange(-66, 36.1, .5))  # earth under everything
index = np.arange(gu.size).reshape(gu.shape)
earth = around(gu, gv) - .10
earth[(gu > WEST + .2) & (gu < EAST - .2) & (np.abs(gv) < 3.7)] -= .9
parts["soil"].add(np.stack([gu, gv, earth], -1), np.stack([index[:-1, :-1], index[:-1, 1:], index[1:, 1:], index[1:, :-1]], -1).reshape(-1, 4))

kerb = []
for side in (-1, 1):  # a raised edge along the houses
    x = WEST
    while x < EAST:
        long = min(rng.uniform(.9, 1.9), EAST - x)
        for corner in (-27.4, 40.2):
            if side < 0 and x < corner - .1 < x + long:
                long = corner - x
        z = float(slope(x + long / 2)) + (.15 if side > 0 or -27.5 < x < 40.1 else .035)  # flush where a side street begins
        kerb.append((side, x, x + long, z))
        edge = sorted((side * 3.74, side * (HALF + .2)))
        box(parts["stone"], x + .006, x + long - .006, *edge, z - .9, z + rng.normal(0, .008), LIMESTONE * rng.normal(1, .07), .035)
        x += long

for x0, x1 in ((WEST - .5, WEST), (EAST, EAST + .5)):  # a row of blocks across, at both ends
    y = -HALF - .2
    while y < HALF + .2:
        long = min(rng.uniform(.9, 1.7), HALF + .2 - y)
        box(parts["stone"], x0 + .006, x1 - .006, y + .006, y + long - .006, float(slope((x0 + x1) / 2)) - 1, float(slope((x0 + x1) / 2)) + .03 + rng.normal(0, .006), LIMESTONE * rng.normal(1, .07), .035)
        y += long


# --- Houses -------------------------------------------------------------------------------------
# A front is built along +x, facing -y, and then turned into place.
def grime(x, z, foot, seed):
    """How much a wall darkens towards the ground: rising damp, splashes and dust, with an uneven edge."""
    high = z - np.interp(x, np.arange(len(foot)) * .5, foot)
    edge = .42 + .20 * city.noise(x + seed * 37., z, 1.1, 91) + .08 * city.noise(x + seed * 37., z, .25, 92)
    return np.clip(1.25 - high / np.clip(edge, .12, None), 0, 1) * .55


def coursed(mesh, width, z0, z1, holes, course, colour, bed=0., foot=None):
    """Wall of roughly dressed stones that leaves the openings free."""
    marks = [z0]
    for h in sorted(h for hole in holes for h in hole[2:]):  # no slivers: the frames cover the difference
        if marks[-1] + .12 < h < z1 - .12:
            marks.append(h)
    marks.append(z1)
    for low, high in zip(marks, marks[1:]):
        rows = max(1, round((high - low) / course))
        rows_z = np.linspace(low, high, rows + 1)
        rows_z[1:-1] += rng.normal(0, course * .07, rows - 1)
        for a, b in zip(rows_z, rows_z[1:]):
            free, start = [], 0.
            for x0, x1, _, _ in sorted(h for h in holes if h[2] < b - .01 and h[3] > a + .01):
                free.append((start, x0))
                start = x1
            for begin, end in [*free, (start, width)]:
                if end - begin < .02:
                    continue
                n = max(1, round((end - begin) / (course * rng.uniform(1.3, 1.9))))
                cuts = np.linspace(begin, end, n + 1)
                cuts[1:-1] += rng.normal(0, course * .22, n - 1)
                for c, d in zip(cuts, cuts[1:]):
                    half = np.array([d - c, b - a]) / 2
                    if half.min() < .01:
                        continue
                    signs = np.array([[-1, -1], [1, -1], [1, 1], [-1, 1]])
                    out, shake = rng.normal(0, .008) - bed, rng.normal(0, .010, (4, 2))
                    rings = [(0, .07), (.004, .012), (.016, -.004), (min(.06, half.min() * .5), -.016 * rng.uniform(.4, 1.6))]
                    verts = [[(c + d) / 2 + signs[k, 0] * (half[0] - inset) + shake[k, 0], y - out, (a + b) / 2 + signs[k, 1] * (half[1] - inset) + shake[k, 1]]
                             for inset, y in rings for k in range(4)]
                    faces = [[4 * r + k, 4 * r + (k + 1) % 4, 4 * r + 4 + (k + 1) % 4, 4 * r + 4 + k] for r in range(3) for k in range(4)]
                    tone = colour * rng.normal(1, .10) * (1 + rng.normal(0, .03, 3))
                    if foot is not None:
                        tone = tone * (1 - float(grime(np.array([(c + d) / 2]), np.array([(a + b) / 2]), foot, 1)[0]) * DAMP)
                    mesh.add(verts, faces + [[12, 13, 14, 15]], tone)


DAMP = np.array([.72, .84, 1.])  # dirt takes away more blue than red


def lines(a, b, marks, cell):
    """Grid lines from a to b that run exactly along the openings."""
    v = np.linspace(a, b, max(2, round((b - a) / cell)))
    return np.unique(np.concatenate([[p for p in v if all(abs(p - m) > cell * .3 for m in marks) or p in (a, b)], [m for m in marks if a < m < b]]))


def panel(width, z0, z1, holes, cell):
    xs, zs = lines(0, width, [v for h in holes for v in h[:2]], cell), lines(z0, z1, [v for h in holes for v in h[2:]], cell)
    u, v = np.meshgrid(xs, zs)
    index = np.arange(u.size).reshape(u.shape)
    quads = np.stack([index[:-1, :-1], index[:-1, 1:], index[1:, 1:], index[1:, :-1]], -1)
    mu, mv = (u[:-1, :-1] + u[1:, 1:]) / 2, (v[:-1, :-1] + v[1:, 1:]) / 2
    keep = np.ones(mu.shape, bool)
    for a, b, c, d in holes:
        keep &= ~((mu > a) & (mu < b) & (mv > c) & (mv < d))
    return u, v, mu, mv, quads, keep


def coat(mesh, width, z0, z1, holes, cell, colour, loss, seed, foot, spouts=()):
    """Hand-smoothed plaster that has come off in places, most of all near the ground."""
    u, v, mu, mv, quads, keep = panel(width, z0, z1, holes, cell)
    loose = np.random.default_rng(seed)  # shifted grid points: a ragged edge in place of small square steps
    fixed_u, fixed_v = [0, width, *(m for h in holes for m in h[:2])], [z0, z1, *(m for h in holes for m in h[2:])]
    u = u + loose.uniform(-.42, .42, u.shape) * cell * ~np.isclose(u[..., None], fixed_u).any(-1)
    v = v + loose.uniform(-.42, .42, v.shape) * cell * ~np.isclose(v[..., None], fixed_v).any(-1)
    s = seed * 37.
    field = city.noise(u + s, v, 1.9, 81) + .55 * city.noise(u + s, v, .5, 82) + .22 * city.noise(u + s, v, .16, 83) + .10 * city.noise(u + s, v, .06, 87)
    field += loss - .9 * np.exp(-np.clip(v - np.interp(u, np.arange(len(foot)) * .5, foot), 0, None) / .55)  # above zero: plaster still there
    lumps = .012 * city.noise(u + s, v, .9, 84) + .005 * city.noise(u + s, v, .22, 85)
    y = -(.040 + lumps) * np.clip(field / .05, -1, 1)  # a broken edge, not a slope
    y -= .012
    tone = colour * (1 + .07 * np.clip(city.noise(mu + s, mv, 2.4, 86), -1.5, 1.5))[..., None]
    mended = np.clip((city.noise(mu + s, mv, 1.25, 93) - .75) / .05, 0, 1) * (mv - z0 > .8)  # later coats of plaster, paler
    tone = tone * (1 + .17 * mended[..., None])
    dark = grime(mu, mv, foot, seed)
    for x in spouts:  # a run of dirt under every rain spout
        drop = np.clip((z1 - .70) - mv, 0, None)
        run = np.exp(-(((mu - x + .05 * city.noise(mv, mu * 0 + s, .8, 94)) / (.075 + .035 * drop)) ** 2)) * np.exp(-drop / 2.2) * (drop > 0)
        dark = np.maximum(dark, .75 * run * (.75 + .25 * np.clip(city.noise(mu + s, mv * .2, .07, 95), -1, 1)))
    for a, b, c, _ in holes:  # and under the corners of the sills
        for x in (a - .12, b + .12):
            drop = np.clip(c - .1 - mv, 0, None)
            dark = np.maximum(dark, .5 * np.exp(-(((mu - x) / (.05 + .03 * drop)) ** 2)) * np.exp(-drop / .7) * (drop > 0))
    tone = tone * (1 - dark[..., None] * DAMP)
    mesh.add(np.stack([u, y, v], -1), quads[keep], tone[keep])
    for end in (0, -1):  # close the layer at the corners of the house
        n = len(v)
        strip = np.concatenate([np.c_[u[:, end], y[:, end], v[:, end]], np.c_[u[:, end], np.full(n, .06), v[:, end]]])
        k = np.arange(n - 1)
        mesh.add(strip, np.stack([k, k + 1, k + n + 1, k + n], -1), colour * .97)


def frame(mesh, a, b, c, d, wide, out, tint):
    """Dressed stones around an opening."""
    for x0, x1 in ((a - wide, a + .01), (b - .01, b + wide)):
        cuts = np.linspace(c, d, max(2, round((d - c) / .75) + 1))
        for low, high in zip(cuts, cuts[1:]):
            box(mesh, x0 - rng.uniform(0, .05), x1 + rng.uniform(0, .02), -out, .34, low + .003, high - .003, tint * rng.normal(1, .05), .018)
    box(mesh, a - wide - .10, b + wide + .10, -out - .012, .34, d, d + wide * 1.35, tint * rng.normal(1.02, .04), .022)


def planks(mesh, a, b, c, d, y, wide=.19):
    n = max(1, round((b - a) / wide))
    cuts = np.linspace(a, b, n + 1)
    for p, q in zip(cuts, cuts[1:]):
        box(mesh, p + .004, q - .004, y + rng.normal(0, .003), y + .05, c + rng.uniform(0, .012), d - .005, bevel=.008)


def door(p, a, b, c, d, old):
    frame(p["stone"], a, b, c, d, .22, .055, WHITE * .95)
    box(p["stone"], a - .30, b + .30, -.34, .34, c - .5, c, WHITE * .92, .03)
    leaf = p["grey_wood" if old else "wood"]
    planks(leaf, a, b, c + .015, d, .17)
    for h in (c + .32, (c + d) / 2, d - .38):
        box(leaf, a + .02, b - .02, .125, .175, h, h + .13, bevel=.01)
        for x in np.arange(a + .10, b - .05, .17):
            lathe(p["iron"], (x, .125, h + .065), [(0, -.022), (.020, -.018), (.020, .018), (0, .022)], 8)
    t = np.linspace(0, 2 * math.pi, 20)
    tube(p["iron"], np.c_[b - .22 + .055 * np.cos(t), np.full(20, .115), c + 1.12 + .055 * np.sin(t)], .009, 6)
    box(p["dark"], a, b, .30, .34, c, d)


def window(p, a, b, c, d, kind):
    frame(p["stone"], a, b, c, d, .13, .03, WHITE * .93)
    box(p["stone"], a - .16, b + .16, -.075, .34, c - .11, c, WHITE * .95, .018)
    box(p["dark"], a, b, .29, .34, c, d)
    if kind == "bars":
        for x in np.arange(a + .10, b - .03, .125):
            tube(p["iron"], [(x, .10, c), (x, .10, (c + d) / 2), (x, .10, d)], .011, 6)
        tube(p["iron"], [(a, .10, (c + d) / 2), ((a + b) / 2, .10, (c + d) / 2), (b, .10, (c + d) / 2)], .010, 6)
    elif kind == "lattice":
        for k in np.arange(-(d - c), b - a, .13):
            for flip in (False, True):
                lo, hi = max(k, 0), min(k + d - c, b - a)
                if hi - lo > .05:
                    x = np.array([lo, (lo + hi) / 2, hi])
                    tube(p["grey_wood"], np.c_[b - x if flip else a + x, np.full(3, .10 + .02 * flip), c + x - k], .012, 5)
    else:
        middle = (a + b) / 2
        planks(p["wood"], a + .01, middle - .004, c + .01, d - .01, .11, .15)
        planks(p["wood"], middle + .004, b - .01, c + .01, d - .01, .11, .15)
        for h in (c + .14, d - .22):
            box(p["wood"], a + .03, middle - .02, .075, .115, h, h + .08, bevel=.008)
            box(p["wood"], middle + .02, b - .03, .075, .115, h, h + .08, bevel=.008)


def shop(p, a, b, c, d, stuff):
    """A shop, shut with boards behind a stone counter, under an awning."""
    frame(p["stone"], a, b, c, d, .26, .06, WHITE * .95)
    planks(p["grey_wood"], a, b, c + .02, d, .20, .27)
    box(p["grey_wood"], a + .02, b - .02, .12, .20, c + 1.35, c + 1.49, bevel=.012)
    box(p["dark"], a, b, .30, .34, c, d)
    door_side = b - .95
    box(p["stone"], a - .02, door_side, -.42, .18, c - .4, c + .82, LIMESTONE * 1.02, .03)
    box(p["stone"], a - .10, door_side + .06, -.50, .18, c + .82, c + .93, WHITE * .98, .025)
    reach, high, low = 1.75, d + .62, d + .02
    u, v = np.meshgrid(np.linspace(0, 1, 60), np.linspace(0, 1, 34))
    index = np.arange(u.size).reshape(u.shape)
    quads = np.stack([index[:-1, :-1], index[:-1, 1:], index[1:, 1:], index[1:, :-1]], -1).reshape(-1, 4)
    sag = .13 * np.sin(math.pi * u) * np.sin(math.pi * np.clip(v, 0, .97)) + .018 * np.sin(u * 21) * v
    p[stuff].add(np.stack([a - .45 + u * (b - a + .9), -.05 - v * reach, high + (low - high) * v - sag], -1), quads)
    hem = np.stack([a - .45 + u * (b - a + .9), -.05 - reach - .02 * np.sin(u * 40) * v, low - .018 * np.sin(u * 21) - v * (.20 + .03 * np.sin(u * 9))], -1)
    p[stuff].add(hem, quads)
    for x in (a - .45, b + .45):
        tube(p["grey_wood"], [(x, -.02, high), (x, -reach / 2, (high + low) / 2), (x, -reach - .1, low - .01)], .028, 8)
        tube(p["grey_wood"], [(x, 0, low - .75), (x, -reach / 2, low - .38), (x, -reach - .03, low - .03)], .024, 8)
    tube(p["grey_wood"], [(a - .55, -reach - .03, low), ((a + b) / 2, -reach - .03, low - .02), (b + .55, -reach - .03, low)], .030, 8)


streets = [LineString([(WEST, 0), (EAST, 0)]), LineString([(WEST, 0), (-57, -50)]), LineString([(EAST, 0), (EAST, 34)]), LineString([(EAST, 0), (70, 2)])]
shapes = {i: Polygon(plots[i, :4, :2]) for i in rebuilt}
SHOPS = {368: (1.6, 4.4, "linen"), 447: (8.2, 10.9, "madder"), 369: (6.4, 9.0, "madder"), 453: (3.0, 5.8, "linen")}  # plot: from, to, along the front
UPPER = {i for i in rebuilt if i - 1 in shapes and plots[i, :, 2].min() > plots[i - 1, :, 2].max() - 1}


def floor_at(x, y):
    """Street or yard level next to a house."""
    return float(slope(x)) + .15 if WEST < x < EAST and abs(y) < HALF + .4 else float(around(x, y))


taken, marks = [], []  # parts of the fronts with a door or shop; places for the captions
for i in rebuilt:
    quad, top = plots[i, :4, :2], plots[i, :, 2].max()
    colour = [np.array([.64, .555, .43]), np.array([.70, .625, .50]), np.array([.60, .49, .35])][rng.integers(3)] * rng.normal(1, .05)
    loss, dressed = rng.choice([.25, .65, 1.]), rng.random() < .15  # share of the plaster still there; or stone only
    course = rng.uniform(.25, .30) if dressed else rng.uniform(.17, .25)
    if i in UPPER:
        bottom = plots[i - 1, :, 2].max()
    for k in range(4):
        a, b = quad[k], quad[(k + 1) % 4]
        width = np.linalg.norm(b - a)
        u = (b - a) / width
        out = np.array([u[1], -u[0]])
        middle = (a + b) / 2
        gap = Point(middle + out * .8)
        covered = any(j not in (i, i - 1, i + 1) and shapes[j].contains(gap) and plots[j, :, 2].max() > top - .6 for j in rebuilt)
        angle, at = math.atan2(u[1], u[0]), np.array([*a, 0.])
        low = bottom if i in UPPER else min(floor_at(*a), floor_at(*b)) - .4
        reach = nearest(*(a + (b - a) * np.linspace(0, 1, 9)[:, None]).T).min()
        faces_eye = ((EYES[:, :2] - middle) @ out > 0).any()
        p = {name: Mesh() for name in parts}
        if covered or not faces_eye or reach > 75:
            under = low if i in UPPER else low - 2  # not in the same plane as the storey below
            p["plaster"].add([(0, 0, under), (width, 0, under), (width, 0, top - .02), (0, 0, top - .02)], [[0, 1, 2, 3]], colour * .9)
        else:
            on_street = min(s.distance(Point(middle)) for s in streets) < 6.5
            storeys = 1 if i in UPPER else max(1, round((top - .7 - low - .4) / 2.9))
            holes, jobs = [], []

            def level_at(x):
                return low if i in UPPER else floor_at(*(a + u * x + out * .1))

            if on_street and i not in UPPER:
                if i in SHOPS:
                    x0, x1, stuff = SHOPS[i]
                    c = max(level_at(x0), level_at(x1)) + .06
                    jobs.append((shop, (x0, x1, c, c + 2.35), stuff))
                w = rng.uniform(1.05, 1.3)
                x0 = rng.uniform(1.0, width - 2.4)
                if i in SHOPS:
                    x0 = width - w - 1.0 if SHOPS[i][1] < width - 3.6 else 1.0
                c = level_at(x0 + w / 2) + .16
                jobs.append((door, (x0, x0 + w, c, c + rng.uniform(2.0, 2.2)), rng.random() < .5))
            for storey in range(storeys):
                if storey == 0 and i not in UPPER and not on_street:
                    continue
                x = rng.uniform(.9, 2.2)
                while x < width - 1.4:
                    if storey == 0 and i not in UPPER:  # small and high, out of reach of passers-by
                        w, h, sill, kind = rng.uniform(.32, .5), rng.uniform(.4, .6), 2.05, "bars"
                    else:
                        w, h, sill, kind = rng.uniform(.55, .85), rng.uniform(.8, 1.15), 1.0, rng.choice(["shut", "lattice", "shut", "bars"])
                    c = (low + sill if i in UPPER else level_at(width / 2) + storey * 2.9 + sill) + rng.uniform(-.05, .05)
                    hole = (x, x + w, c, c + h)
                    clear = all(hole[1] + .5 < o[1][0] or hole[0] - .5 > o[1][1] or hole[2] > o[1][3] + (1.1 if o[0] is shop else .55) or hole[3] < o[1][2] - .3 for o in jobs)
                    if clear and c + h < top - 1.05:
                        jobs.append((window, hole, kind))
                    x += w + rng.uniform(1.5, 3.6)
            holes = [job[1] for job in jobs]
            foot = np.interp(np.arange(0, width + .5, .5), (0, width / 2, width), [level_at(x) for x in (0, width / 2, width)])
            coursed(p["stone"], width, low, top - .02, holes, course if reach < 40 else course * 1.6, LIMESTONE * rng.normal(1, .04), .0, foot)
            u_, v_, _, _, quads, keep = panel(width, low, top - .03, holes, 2)  # mortar between the stones
            p["stone"].add(np.stack([u_, 0 * u_ + .028, v_], -1), quads[keep], LIMESTONE * .72)
            for make, hole, extra in jobs:
                make(p, *hole, extra)
                if make is not window and abs(abs(middle[1]) - HALF) < .2:
                    span = sorted((a + u * hole[0])[:1].tolist() + (a + u * hole[1])[:1].tolist())
                    taken.append((np.sign(middle[1]), span[0] - .45, span[1] + .45))
                    marks.append(dict(kind=make.__name__, at=[*(a + u * (hole[0] + hole[1]) / 2).tolist(), hole[2] + 1.2]))
                x0, x1, c, d = hole[0], hole[1], hole[2] - .02, hole[3] + .02  # sides of the opening, clear of sill and lintel
                p["stone"].add([(x0, -.01, c), (x0, .4, c), (x0, .4, d), (x0, -.01, d), (x1, -.01, c), (x1, .4, c), (x1, .4, d), (x1, -.01, d)],
                               [[0, 1, 2, 3], [4, 7, 6, 5], [3, 2, 6, 7], [0, 4, 5, 1]], LIMESTONE * .9)
            spouts = []
            for x in np.arange(.8, width - .5, rng.uniform(2.6, 4)):  # rain spouts below the edge of the roof
                if rng.random() < .5:
                    spouts.append(x)
                    tube(p["clay"], [(x, .1, top - .72), (x, -.12, top - .74), (x, -.34, top - .79)], .055, 10, (.50, .27, .16))
            if rng.random() < .35 and i not in UPPER:  # ends of the roof beams
                for x in np.arange(.5, width - .3, rng.uniform(.55, .75)):
                    tube(p["grey_wood"], [(x, .1, top - 1.02), (x, -.08, top - 1.02), (x, -rng.uniform(.14, .26), top - 1.02)], rng.uniform(.055, .075), 9)
            if not dressed:
                cell = .12 if DRAFT else .022 if reach < 9 else .06 if reach < 25 else .12
                coat(p["plaster"], width, low, top - .03, holes, cell, colour, loss, int(i) + 5 * k, foot, spouts)
        x = 0.  # top of the parapet, rounded by hand
        while x < width:
            long = min(rng.uniform(.8, 1.7), width - x)
            if long > .1:
                box(p["plaster"], x, x + long, -.075, .42, top - .10, top + rng.normal(.02, .012), colour * rng.normal(1.02, .03), .05)
            x += long
        p["plaster"].add([(0, .38, top - .75), (width, .38, top - .75), (width, .38, top), (0, .38, top)], [[0, 1, 2, 3]], colour * .95)
        for name, part in p.items():
            if part.count:
                turned(parts[name], part, angle, at)
    parts["plaster"].add(np.c_[quad, np.full(4, top - .7)], [[0, 1, 2, 3]], colour * np.array([.92, .88, .82]))
print("houses rebuilt", len(rebuilt), f"{time.process_time() - began:.0f} s")

# Narrow gaps between neighbours are walled up; open plots get a garden wall
for x0, x1, side in ((-21.3, -20.9, 1), (-11.4, -11, 1), (0, .4, 1), (9.2, 9.6, 1), (21.4, 21.8, 1), (-18.2, -17.8, -1), (-3.6, -3.2, -1), (8, 8.4, -1), (19.5, 19.9, -1), (28.2, 28.6, -1)):
    z = float(slope(x0))
    p = {}
    wide = x1 - x0 + .2
    beside = [q[:, 2].max() for q in plots[rebuilt] if min(abs(q[:4, 0].max() - x0), abs(q[:4, 0].min() - x1)) < .15 and np.abs(q[:4, 1] - side * HALF).min() < .2]
    high = min(beside, default=z + 3.4) - .25
    p["plaster"] = Mesh()
    coat(p["plaster"], wide, z - 1, high, [], .025 if not DRAFT else .06, np.array([.62, .54, .42]), 2.5, abs(int(x0 * 10)), np.array([z, z]))
    turned(parts["plaster"], p["plaster"], math.pi if side > 0 else 0, np.array([x1 + .1 if side > 0 else x0 - .1, side * (HALF + .06), 0]))
    box(parts["stone"], x0 - .1, x1 + .1, *sorted((side * (HALF + .10), side * (HALF + .6))), z - 1, high, LIMESTONE * .8)
GARDENS = (((WEST - 6, HALF), (-32.9, HALF), 2.7), ((31.3, HALF), (43.4, HALF), 2.5), ((43.4, HALF), (43.4, 33), 2.4))
for a, b, rise in GARDENS:
    a, b = np.array(a), np.array(b)
    n = math.ceil(np.linalg.norm(b - a) / 3)
    for k in range(n):  # the top follows the slope in steps
        c, d = a + (b - a) * k / n, a + (b - a) * (k + 1) / n
        w, u = np.linalg.norm(d - c), (b - a) / np.linalg.norm(b - a)
        z = floor_at(*((c + d) / 2 + np.array([u[1], -u[0]]) * .3))
        p = {name: Mesh() for name in parts}
        coursed(p["stone"], w, z - .8, z + rise, [], .26, LIMESTONE * .95)
        box(p["plaster"], 0, w, .05, .45, z - 1, z + rise - .03, LIMESTONE * .8)
        box(p["stone"], -.03, w + .03, -.07, .5, z + rise - .02, z + rise + .10, LIMESTONE, .04)
        for name, part in p.items():
            if part.count:
                turned(parts[name], part, math.atan2(u[1], u[0]), np.array([*c, 0.]))

# --- On the street --------------------------------------------------------------------------------
stone_jar = np.array([(.17, 0), (.20, .03), (.15, .08), (.13, .13), (.24, .24), (.31, .40), (.33, .56), (.31, .68), (.335, .70), (.335, .75), (.29, .75), (.27, .60), (0, .55)])
clay_jar = np.array([(.03, 0), (.10, .04), (.19, .16), (.225, .32), (.21, .47), (.13, .58), (.075, .63), (.07, .70), (.095, .735), (.09, .75), (.06, .74), (.055, .66), (0, .6)])


def free(x, side, half):
    """The place nearest to x where something of this width does not stand before a door or shop."""
    spots = x + np.array(sorted(np.arange(-8, 8.01, .05), key=abs))
    return float(next(v for v in spots if all(s != side or v + half < lo or v - half > hi for s, lo, hi in taken)))


def stand(mesh, profile, x, side, k, tint, off=.32):
    lathe(mesh, (x, side * (HALF - off), float(slope(x)) + .15), profile * k, 40, tint * rng.normal(1, .06))


for x, side, k in ((-3.7, 1, 1.0), (-4.6, 1, .82), (13.2, -1, 1.05), (-22.5, 1, 1), (24.6, 1, .95), (-29, 1, 1.05), (34, -1, .9)):
    x = free(x, side, .36 * k)
    marks.append(dict(kind="jar", at=[x, side * (HALF - .32), float(slope(x)) + .6]))
    stand(parts["stone"], stone_jar, x, side, k, WHITE * .97)
    taken.append((side, x - .33 * k, x + .33 * k))
for x, side, k in ((6.35, 1, 1.0), (6.85, 1, .9), (6.6, 1, .72), (-9.5, -1, 1), (-10.05, -1, .85), (3.4, -1, 1), (17.6, 1, .95), (-15.2, 1, .9), (-24.5, -1, 1), (29, 1, 1), (29.5, 1, .8)):
    x = free(x, side, .20 * k)
    taken.append((side, x - .2 * k, x + .2 * k))
    stand(parts["clay"], clay_jar, x, side, k, np.array([.50, .285, .17]), rng.uniform(.27, .42))
    for turn in (0, math.pi):  # two handles
        t = np.linspace(0, math.pi, 10)
        r = (.075 + .10 * np.sin(t)) * k
        z = float(slope(x)) + .15 + (.50 + .17 * t / math.pi) * k
        tube(parts["clay"], np.c_[x + math.cos(turn) * r, np.full(10, side * (HALF - .34)), z], .014 * k, 7, np.array([.50, .285, .17]))
benches = []
for x, side, long in ((-7.6, 1, 1.7), (11, -1, 1.5), (-25, -1, 1.8), (24, -1, 1.6)):  # stone benches
    x = free(x, side, long / 2)
    taken.append((side, x - long / 2, x + long / 2))
    benches.append((x, side))
    z, y = float(slope(x)) + .15, side * (HALF - .30)
    for end in (-1, 1):
        box(parts["stone"], x + end * long * .36 - .14, x + end * long * .36 + .14, y - .17, y + .17, z - .2, z + .36, LIMESTONE, .02)
    box(parts["stone"], x - long / 2, x + long / 2, y - .24, y + .24, z + .36, z + .48, WHITE * .95, .025)
x = free(5.6, -1, .5)
z = float(slope(x)) + .15  # a ladder against the front opposite
for shift in (0, .42):
    tube(parts["grey_wood"], [(x + shift, -HALF + .75, z), (x + shift, -HALF + .42, z + 1.7), (x + shift, -HALF + .10, z + 3.4)], .032, 8)
for t in np.linspace(.08, .94, 10):
    tube(parts["grey_wood"], [(x - .03, -HALF + .75 - .65 * t, z + 3.4 * t), (x + .21, -HALF + .75 - .65 * t, z + 3.4 * t), (x + .45, -HALF + .75 - .65 * t, z + 3.4 * t)], .019, 7)

# --- Signs of life: a random series of its own, so the houses stay the same --------------------------
life = np.random.default_rng(31)


def standing(x, side, half, off):
    """A free place against the houses, now taken: x, y and height."""
    x = free(x, side, half)
    taken.append((side, x - half, x + half))
    return x, side * (HALF - off), float(slope(x)) + .15


def hanging(mesh, x, y0, y1, z0, z1, tint, seed):
    """A cloth over a rope along y, in folds that deepen towards the hem."""
    n, m = max(24, round((y1 - y0) / .018)), 60
    u, v = np.meshgrid(np.linspace(0, 1, n), np.linspace(-1, 1, m))
    long = np.where(v > 0, 1, .82)  # the back hangs less low
    drop = np.abs(v) * long
    y = y0 + u * (y1 - y0) + .05 * drop * city.noise(u * 1.3 + seed, v, .5, 71)
    fold = .055 * np.sin(u * (y1 - y0) * 19 + 1.6 * city.noise(u + seed, v * .2, .35, 72)) + .035 * city.noise(u * 2 + seed, v * .4, .3, 73)
    off = np.sign(v) * (.012 + .03 * drop) + fold * drop ** .7 + .05 * drop ** 2
    z = rope_z(y, *ROPE) - np.sqrt((drop * (z1 - z0)) ** 2 + .0002) + .012
    index = np.arange(u.size).reshape(u.shape)
    mesh.add(np.stack([x + off, y, z], -1), np.stack([index[:-1, :-1], index[:-1, 1:], index[1:, 1:], index[1:, :-1]], -1).reshape(-1, 4), tint)


def rope_z(y, high_a, high_b, sag):
    k = np.clip((np.asarray(y) + HALF) / (2 * HALF), 0, 1)
    return high_a + (high_b - high_a) * k - sag * 4 * k * (1 - k)


def sack(x, side, k, off=.36):
    """A full sack, slumped and tied at the neck."""
    x, y, z = standing(x, side, .30 * k, off)
    a, h = np.meshgrid(np.linspace(0, 2 * math.pi, 72, endpoint=False), np.linspace(0, 1, 60))
    r = np.interp(h, [0, .03, .14, .36, .60, .76, .84, .88, .94, 1], [0, .22, .285, .29, .235, .13, .055, .05, .09, .11])
    seed = life.uniform(0, 50)
    r = r * (1 + .10 * city.noise(np.cos(a) + seed, np.sin(a) + h * 2, .8, 74)) + .012 * np.sin(a * 13 + 5 * city.noise(h + seed, 0 * h, .4, 75)) * np.exp(-((h - .82) / .16) ** 2)
    lean = .09 * h ** 2
    index = np.arange(a.size).reshape(a.shape)
    ring = np.roll(index, -1, 1)
    parts["sacking"].add(np.stack([x + (r * np.cos(a) * 1.08 + lean * math.cos(seed)) * k, y + (r * np.sin(a) * .92 + lean * -side * .5) * k, z + h * .74 * k], -1),
                         np.stack([index[:-1], ring[:-1], ring[1:], index[1:]], -1).reshape(-1, 4))
    t = np.linspace(0, 4 * math.pi, 50)
    tube(parts["hemp"], np.c_[x + (.062 * np.cos(t) + .068 * math.cos(seed)) * k, y + (.062 * np.sin(t) - side * .034) * k, z + (.625 + .012 * t / math.pi / 2) * k], .008, 6)


def bundle(x, side, long, n):
    """Firewood stacked along the wall."""
    x, y, z = standing(x, side, long / 2 + .1, .24)
    row, count, stack = 0, 0, []
    while count < n:
        width = 6 - row // 2
        for k in range(width):
            stack.append((side * (k - (width - 1) / 2) * .068, .035 + row * .058))
            count += 1
        row += 1
    for dy, dz in stack:
        bend, r, end = life.normal(0, .014, (2, 4)), life.uniform(.020, .036), life.normal(0, .07, 2)
        at = np.linspace(-long / 2 + end[0], long / 2 + end[1], 4)
        tube(parts["grey_wood"], np.c_[x + at, y + dy + bend[0], z + dz + bend[1] * .6], np.linspace(r, r * life.uniform(.6, 1), 4), 9)
        for a in (0, -1):  # sawn or broken ends
            lathe(parts["wood"], (x + at[a], y + dy + bend[0, a], z + dz + bend[1, a] * .6), [(0, -.004), (r * .55, -.004), (r * .55, .004), (0, .004)], 8)


bundle(4.4, -1, .95, 34)
sack(9.9, 1, 1.)
sack(10.6, 1, .86)
sack(14.6, -1, .95)
sack(-2.4, -1, 1.)
baskets, fruit = [], []
for x, side, k in ((5.3, 1, 1.15), (11.6, 1, 1.2), (8.6, -1, 1.2), (1.2, 1, 1.1), (16.0, 1, 1.2), (-1.0, -1, 1.15)):
    x, y, z = standing(x, side, .22 * k, .27)
    baskets.append((x, y, z, k))
for x, y, z, k in baskets[:2]:
    for _ in range(26):
        r, a = .125 * k * math.sqrt(life.random()), life.uniform(0, 2 * math.pi)
        fruit.append((x + r * math.cos(a) * 1.1, y + r * math.sin(a) * .85, z + .045 + .055 * life.random() + .05 * (1 - r / (.125 * k)), life.uniform(.55, .72)))

ROPE = (0, 0, 0)
BLEACHED, BROWN, BLUE, OCHRE = WHITE * .98, (.33, .24, .15), (.17, .20, .26), (.52, .43, .29)
# ropes from house to house, above head height: place, height, start of the folds, and per cloth the colour, width and drop
for x, across, seed, wash in ((9.4, 4.55, 3, ((BLEACHED, 1.25, 1.2), (BLUE, .9, 1.35), (OCHRE, 1.5, .85))),
                              (15.8, 4.7, 11, ((BROWN, .85, 1.1), (OCHRE, 1.1, 1.3), (BLEACHED, .55, .7), (BLEACHED, .6, .65))),
                              (-4.6, 4.6, 23, ((OCHRE, 1.3, 1.0), (BLEACHED, 1.2, 1.3), (BROWN, 1.0, 1.15)))):
    ROPE = (float(slope(x)) + across, float(slope(x)) + across + .5, .30)
    y = np.linspace(-HALF - .05, HALF + .05, 40)
    tube(parts["hemp"], np.c_[np.full(40, x), y, rope_z(y, *ROPE)], .011, 7)
    at = -3.4 + .8 * life.random()
    for tint, wide, drop in wash:
        if at + wide > 3.5:
            break
        hanging(parts["woven"], x, at, at + wide, 0, drop, np.array(tint), seed + at)
        at += wide + life.uniform(.12, .7)

# A coil of rope and a mat against the wall
x, y, z = standing(12.9, -1, .3, .30)
t = np.linspace(0, 2 * math.pi * 7, 260)
r = .20 + .025 * np.sin(t * .37)
tube(parts["hemp"], np.c_[x + r * np.cos(t), y + r * np.sin(t), z + .018 + .012 * t / math.pi / 2 + .006 * np.sin(t * 1.7)], .013, 7)


# --- Nothing is straight: walls lean and bulge, lintels and roof lines sag ----------------------------
def settle(v):
    side = np.sign(v[:, 1])
    high = v[:, 2] - slope(v[:, 0])
    k = np.clip((np.abs(v[:, 1]) - 2.2) / 1.6, 0, 1) * np.clip(high / 1.4, 0, 1) * np.clip((v[:, 0] - WEST) / 4, 0, 1) * np.clip((EAST - v[:, 0]) / 4, 0, 1)
    k = k * (np.abs(v[:, 1]) < 16)
    s = v[:, 0] + 90 * side
    out = np.empty_like(v)
    out[:, 0] = v[:, 0] + k * .035 * city.noise(s, v[:, 2], 3.6, 61)
    out[:, 1] = v[:, 1] + k * (.060 * city.noise(s, v[:, 2], 3.2, 62) + .022 * high * city.noise(s, 0 * s, 7.5, 63))
    out[:, 2] = v[:, 2] + k * (.050 * city.noise(s, 0 * s, 2.9, 64) + .018 * high * city.noise(s, 0 * s, 9., 65))
    return out


SAND, start = np.array([.40, .315, .205]), 0
for k, (v, f) in enumerate(zip(parts["paving"].verts, parts["paving"].faces)):  # sand gathers along the houses and in the joints
    spot = v[f - start].mean(1)
    start += len(v)
    off = np.clip(3.74 - np.abs(spot[:, 1]), 0, None)
    patch = .5 + .9 * city.noise(spot[:, 0], spot[:, 1], .9, 78) + .45 * city.noise(spot[:, 0], spot[:, 1], .22, 79)
    share = np.clip(np.exp(-off / .5) * (.55 + patch) + .22 * np.clip(patch - .6, 0, 1), 0, .85)
    low = np.clip((np.median(v[:, 2]) - spot[:, 2] - .008) / .03, 0, 1) if abs(spot[:, 1]).max() < HALF else 0 * off
    share = np.maximum(share, .8 * low)[:, None]
    parts["paving"].tints[k] = parts["paving"].tints[k] * (1 - share) + SAND * share
for name, part in parts.items():
    if name not in ("paving", "soil"):
        part.verts = [settle(v) for v in part.verts]

# --- City wall and the towers of Herod ------------------------------------------------------------
wall, trim = Mesh(), Mesh()
for x in np.arange(-77, 38, 5.):
    z = float(ground(np.array([x + 2.5]), np.array([38.8]))[0]) - .55
    masonry(wall, x, x + 5.02, 36.5, 41.1, z - 1, z + 8, "S", course=.8, boss=.03)
    for along in (x, x + 1.67, x + 3.33):
        box(trim, along, along + .95, 36.5, 37, z + 7.9, z + 9, LIMESTONE * rng.normal(1, .04), .03)
for x in (16.3, -29.7, 37):
    z = float(ground(np.array([x]), np.array([38.8]))[0]) - .55
    masonry(wall, x - 4.5, x + 4.5, 34.3, 43.3, z - 1, z + 12.3, "ESW", course=.85, boss=.035)
    merlons(trim, x - 4.5, x + 4.5, 34.3, 43.3, moulding(trim, x - 4.5, x + 4.5, 34.3, 43.3, z + 12.3, ((.15, .06), (.18, .16))))
kit.herod_towers(wall, trim)
wall.build("wall", stone)
trim.build("trim", stone)

for name, mat in (("stone", stone), ("plaster", plaster), ("wood", wood), ("grey_wood", grey_wood), ("iron", iron), ("clay", clay), ("dark", dark),
                  ("linen", linen), ("madder", madder), ("woven", woven), ("sacking", sacking), ("hemp", hemp), ("paving", paving), ("soil", soil)):
    if parts[name].count:
        parts[name].build(name.replace("_", "-"), mat, smooth=name in ("paving", "plaster", "clay", "linen", "madder", "woven", "sacking", "hemp"))
bpy.data.objects["set-plaster"].data.set_sharp_from_angle(angle=math.radians(38))  # broken edges stay crisp

# --- Plants ---------------------------------------------------------------------------------------
for x, y, tall in ((-39.5, 8.5, 9.5), (37.5, 10, 8.5)):
    palm(x, y, float(ground(np.array([x]), np.array([y]))[0]), tall, wood, leaves)
bushes = scans("searsia_burchellii", .8, (1.0, 1.05, .8)) + scans("searsia_lucida", .8, (.95, 1.0, .8))[:4]
places = np.array([(-42, 7.6, 1.9), (-36, 7.9, 2.2), (-34.6, 8.4, 1.6), (33.5, 7.8, 2.2), (36, 7.9, 1.8), (39.5, 7.8, 2.2), (40.5, 13, 2.2), (39, 19, 2.4)])
for k, (x, y, size) in enumerate(places):
    scatter(f"bush-{k}", bushes[k % len(bushes)], [[x, y, float(ground(np.array([x]), np.array([y]))[0])]], [size])
tufts = [o for o in scans("grass_medium_01", .75, (1.3, 1.25, .8)) if "tiny" not in o.name]
n = 290
x, side = rng.uniform(WEST, EAST, n), rng.choice([-1, 1], n)
where = np.c_[x, side * np.where(rng.random(n) < .6, 4.36, 3.73), slope(x) + .02]
where[np.abs(where[:, 1]) > 4, 2] += .13
which = rng.integers(0, len(tufts), n)
for k, source in enumerate(tufts):
    scatter(f"tuft-{k}", source, where[which == k], rng.uniform(.7, 1.9, (which == k).sum()), sink=.02, tilt=.1)

rocks = [o for a in ("boulder_01", "namaqualand_boulder_02", "namaqualand_boulder_03") for o in scans(a, .5, (1.25, 1.15, 1.0))]
n = 2400  # grit and small stones, swept to the sides
x, side = rng.uniform(WEST, EAST, n), rng.choice([-1, 1], n)
y = side * (3.70 - np.minimum(rng.exponential(.35, n), 3.4))
grit = np.stack([x, y, tread_z[np.clip(np.searchsorted(tread_x, x) - 1, 0, None)]], -1)
which = rng.integers(0, len(rocks), n)
for k, source in enumerate(rocks):
    size = np.clip(rng.lognormal(-3.5, .55, (which == k).sum()), .012, .10) / max(source.dimensions)
    scatter(f"grit-{k}", source, grit[which == k], size, tilt=.3)

baskets_a = scans("wicker_basket_01", .85, (1, .93, .82))[0]
scatter("baskets", baskets_a, [b[:3] for b in baskets], [b[3] for b in baskets])
scatter("fruit", scans("food_pomegranate_01", .9, (1, .9, .85))[0], [f[:3] for f in fruit], [f[3] for f in fruit], tilt=.5)


def on_paving(n, spread):
    """Places on the treads, most of them near the houses."""
    x = life.uniform(WEST, EAST, n)
    y = life.choice([-1, 1], n) * (3.68 - np.minimum(life.exponential(spread, n), 3.6))
    return np.stack([x, y, tread_z[np.clip(np.searchsorted(tread_x, x) - 1, 0, None)] + .004], -1)


for k in range(6):  # wisps of straw, blown together in places
    wisp = Mesh()
    for _ in range((3, 6, 10, 16, 24, 34)[k]):
        long, turn, away = life.uniform(.05, .19), life.uniform(0, 2 * math.pi), life.normal(0, .05 + .012 * k, 2)
        t = np.linspace(-.5, .5, 5)
        bow = long * life.normal(0, .12) * (1 - 4 * t ** 2)
        along, across = np.array([math.cos(turn), math.sin(turn)]), np.array([-math.sin(turn), math.cos(turn)])
        flat = away + t[:, None] * long * along + bow[:, None] * across
        tube(wisp, np.c_[flat, life.uniform(.004, .012 + .003 * k) + t * long * life.normal(0, .06)], life.uniform(.0014, .0026), 5)
    source = city.add_mesh(f"set-wisp-{k}", np.concatenate(wisp.verts), np.concatenate(wisp.faces), straw)
    at = on_paving(5200 // (k + 1), .55)
    at = at[city.noise(at[:, 0], at[:, 1], 1.5, 76) + .5 * city.noise(at[:, 0], at[:, 1], .4, 77) > life.normal(.45, .3, len(at))]
    scatter(f"straw-{k}", source, at, life.uniform(.8, 1.25, len(at)))
    bpy.data.objects.remove(source)
n = 1500  # crumbs of plaster under the walls that lose it
x, side = life.uniform(WEST, EAST, n), life.choice([-1, 1], n)
crumbs = np.c_[x, side * (4.36 - np.minimum(life.exponential(.10, n), .55)), slope(x) + .15]
which = life.integers(0, len(rocks), n)
for k, source in enumerate(rocks):
    scatter(f"crumbs-{k}", source, crumbs[which == k], np.clip(life.lognormal(-3.9, .55, (which == k).sum()), .008, .07) / max(source.dimensions), tilt=.4)

crowd = []

# --- Bystanders -----------------------------------------------------------------------------------
if PEOPLE:
    figures = importlib.import_module("figures")
    figures.materials()
    cast = {f.stem: dict(np.load(f)) for f in sorted(PEOPLE.glob("*.npz"))}
    UNDYED, SAND_, GREY, RUST = (.50, .42, .30), (.42, .32, .20), (.27, .23, .19), (.27, .125, .065)
    DARK, INDIGO, OLIVE, WALNUT = (.13, .088, .058), (.085, .115, .165), (.20, .185, .10), (.20, .125, .075)
    MADDER, BLEACHED = (.20, .045, .035), (.66, .60, .49)

    def bystander(who, x, y, heading, **look):
        """heading: 0 looks south across the street, 90 down the street, -90 towards the viewer who comes down it."""
        k = np.clip(np.searchsorted(tread_x, x) - 1, 0, None)
        if abs(y) < 3.74:  # both feet on one step
            low, high = treads[k][0], treads[k][1] - .4  # away from the higher step, which would hide the feet
            x, z = float(np.clip(x, min(low + .8, high), high)), tread_z[k]
        else:  # or on one block of the raised edge
            _, a, b, z = next(q for q in kerb if q[0] == np.sign(y) and q[1] <= x < q[2])
            x = float(np.clip(x, a + .38, b - .38)) if b - a > .76 else (a + b) / 2
        close = nearest(x, y) < 9
        crowd.append(figures.stand(f"{who}-{len(marks)}", cast[who], ORIGIN + (x, y, z - .004), heading, worn, seed=len(marks), dense=1. if close else .25, **look))
        marks.append(dict(kind="bystander", at=[x, y, z + 1.6]))

    bench = next(b for b in benches if b[1] < 0 and 5 < b[0] < 16)
    old = cast["elder"]
    # Whoever stands close looks away from the walk: at each other, a door or down the street
    bystander("elder", bench[0], -(HALF - .20) + float(old["seat"]), 180, tunic=UNDYED, over=GREY, hair=(.36, .33, .29), tone=(.64, .56, .50))
    bystander("watcher", 13.9, -2.75, 118, tunic=BLEACHED, stripe=MADDER, over=WALNUT)
    bystander("woman", 8.9, 3.0, 112, tunic=RUST, over=UNDYED, tone=(.76, .66, .58))
    bystander("mother", 10.3, 3.1, -132, tunic=INDIGO, over=SAND_, tone=(.70, .60, .52))
    bystander("worker", 17.4, 2.7, 35, tunic=UNDYED, tone=(.64, .53, .45))
    bystander("talker", 19.6, -2.5, 60, tunic=BLEACHED, stripe=INDIGO, over=OLIVE)
    bystander("merchant", 21.0, -1.9, -75, tunic=RUST, over=INDIGO, hair=(.20, .17, .14), tone=(.70, .61, .54))
    bystander("youth", 22.8, 2.9, -60, tunic=SAND_, tone=(.70, .58, .49))
    bystander("grandmother", 26.3, 3.0, 70, tunic=WALNUT, over=BLEACHED, hair=(.40, .38, .35), tone=(.72, .63, .56))
    bystander("neighbour", 27.5, 2.6, -80, tunic=SAND_, stripe=DARK, tone=(.66, .56, .48))
    bystander("greybeard", 25.0, -2.9, -95, tunic=GREY, over=UNDYED, hair=(.42, .40, .37), tone=(.66, .57, .51))
    bystander("maid", 31.5, -2.8, -60, tunic=OLIVE, over=RUST, tone=(.78, .68, .60))
    bystander("traveller", 34, 1.8, -90, tunic=UNDYED, over=GREY, tone=(1.5, 1.3, 1.15))
    bystander("traveller", -9.5, -2.6, 75, tunic=BLEACHED, stripe=DARK, over=WALNUT, tone=(1.5, 1.3, 1.15), mirror=True)
    bystander("grandmother", -12, 2.9, 40, tunic=GREY, over=SAND_, hair=(.40, .38, .35), tone=(.72, .63, .56), mirror=True)
    bystander("youth", -13.2, 2.7, 70, tunic=RUST, tone=(.70, .58, .49), mirror=True)

# --- Late morning light and camera ------------------------------------------------------------------
azimuth, altitude = math.radians(130), math.radians(46)
sun = city.sun
sun.rotation_euler = (math.pi / 2 - altitude, 0, math.pi - azimuth)
sun.data.energy, sun.data.angle, sun.data.color = 5.6, math.radians(.53), (1, .85, .66)
kit.photographed_sky("kloofendal_48d_partly_cloudy_puresky", azimuth, light=.62, backdrop=.50)
camera = city.camera
camera.data.type, camera.data.panorama_type, camera.data.clip_start, camera.data.clip_end = "PANO", "EQUIRECTANGULAR", .05, 9000
camera.rotation_euler = (math.pi / 2, 0, -math.pi / 2)  # the middle of the image looks down the street, to the east
scene.render.resolution_x, scene.render.resolution_y = WIDTH, WIDTH // 2
scene.cycles.samples, scene.cycles.max_bounces, scene.cycles.use_denoising = SAMPLES, 6, True
scene.cycles.transparent_max_bounces = 12
scene.cycles.denoising_use_gpu = "--gpu" in sys.argv
scene.render.film_transparent = False
scene.view_settings.view_transform, scene.view_settings.look, scene.view_settings.exposure = "AgX", "AgX - Medium High Contrast", 0
scene.render.image_settings.color_mode = "RGB"
if WALK:
    for material in bpy.data.materials:  # haze in the surfaces themselves, so a frame needs no second render
        if not material.node_tree:
            continue
        n, link = material.node_tree.nodes, material.node_tree.links
        end = next((o for o in n if o.type == "OUTPUT_MATERIAL" and o.is_active_output), None)
        if not end or not end.inputs["Surface"].links:
            continue
        surface = end.inputs["Surface"].links[0].from_socket
        ray, amount, air, mix = (n.new("ShaderNode" + k) for k in ("LightPath", "Math", "Emission", "MixShader"))
        view, power, less = n.new("ShaderNodeCameraData"), n.new("ShaderNodeMath"), n.new("ShaderNodeMath")
        less.operation, less.inputs[1].default_value = "SUBTRACT", 60
        link.new(view.outputs["View Distance"], less.inputs[0])
        power.operation, power.inputs[0].default_value = "POWER", math.exp(-1 / 1300)
        link.new(less.outputs[0], power.inputs[1])
        amount.operation, amount.use_clamp = "SUBTRACT", True
        link.new(ray.outputs["Is Camera Ray"], amount.inputs[0])
        link.new(power.outputs[0], amount.inputs[1])
        air.inputs["Color"].default_value = (.20, .205, .215, 1)
        link.new(amount.outputs[0], mix.inputs["Fac"])
        link.new(surface, mix.inputs[1])
        link.new(air.outputs[0], mix.inputs[2])
        link.new(mix.outputs[0], end.inputs["Surface"])
    scene.render.use_persistent_data = True  # only the camera moves
    scene.render.image_settings.file_format, scene.render.image_settings.quality = "JPEG", 95
    for n in [n for n in range(1, len(PATH) + 1) if not any(a.startswith("--only=") for a in sys.argv) or n in ONLY]:
        camera.location = ORIGIN + PATH[n - 1]
        for figure in crowd:
            figure.move((n - 1) / 24)
        scene.render.filepath = str(OUT / f"walk-{n:04d}.jpg")
        started = time.time()
        bpy.ops.render.render(write_still=True)
        print(f"frame {n} of {len(PATH)} rendered in {time.time() - started:.1f} s", flush=True)
    print("DONE", OUT)
    sys.exit()
names = [n for n in range(1, 8) if n in ONLY]
for n in names:
    camera.location = ORIGIN + EYES[n - 1]
    scene.render.filepath = str(city.texture.parent / f"scene-{n}.png")
    started = time.time()
    bpy.ops.render.render(write_still=True)
    print(f"point {n} rendered in {time.time() - started:.0f} s", flush=True)
for n in names:  # after all the images, because this takes the sky away
    camera.location = ORIGIN + EYES[n - 1]
    image = np.asarray(Image.open(city.texture.parent / f"scene-{n}.png").convert("RGB")).astype(np.float32) / 255
    away, solid = kit.distance(3000)
    haze = (1 - np.exp(-np.clip(away * 3000 - 60, 0, None) / 2600)) * solid
    image += (np.array([.62, .68, .76], np.float32) - image) * haze[..., None].astype(np.float32)
    Image.fromarray((np.clip(image, 0, 1) * 255).astype("uint8")).save(OUT / f"point-{n}.jpg", quality=90)
(OUT / "points.json").write_text(json.dumps(dict(eyes=EYES.round(2).tolist(), marks=[dict(m, at=np.round(m["at"], 2).tolist()) for m in marks])))
print("DONE", OUT)
