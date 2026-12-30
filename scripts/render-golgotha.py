"""Renders the rock of Golgotha for stop 11 of the /map page: the darkness of Matthew 27:45.

Seen from the floor of the old quarry towards the south, with the city wall and the towers of Herod behind.
The rock is the end of a tongue of land; to its east the quarry goes down in steps (sources: see render-map.py).
The site, the height of the rock, the wall and the towers come from the city model of render-map.py and are
estimates. The shape of the rock face, the plants and the three empty crosses are an artist's impression:
the rock is made by rock.py as bedded limestone. There are no figures.

Scanned rocks, plants, surfaces and the photographed sky come from Poly Haven (polyhaven.com, CC0) and are
downloaded once.

Usage: pip install bpy rasterio scipy pillow shapely scikit-image
       python3 scripts/render-golgotha.py [--draft]
       python3 scripts/render-golgotha.py --walk=FOLDER [--draft] [--gpu] [--only=1,120]

With --walk it writes the frames of a 360 degree video instead (walk-0001.jpg and on): twelve metres along the path
towards the rock, at 1.2 m/s and 24 frames a second.
"""
import ctypes
import gc
import importlib
import math
import sys
import time
from pathlib import Path

import bpy
import numpy as np
from mathutils import Euler
from PIL import Image
from scipy.ndimage import gaussian_filter, map_coordinates, maximum_filter
from shapely.geometry import LineString, Point

sys.path.insert(0, str(Path(__file__).resolve().parent))
city = importlib.import_module("render-map")
import rock as limestone  # noqa: E402
kit = importlib.import_module("scene_kit")
from scene_kit import LIMESTONE, Mesh, box, masonry, merlons, rng, scans, scatter, shift_down, turned, worn  # noqa: E402

DRAFT = "--draft" in sys.argv
WALK = next((Path(a[7:]) for a in sys.argv if a.startswith("--walk=")), None)
ONLY = [int(n) for a in sys.argv if a.startswith("--only=") for n in a[7:].split(",")]
SIZE, SAMPLES = ((960, 540), 24) if DRAFT else ((1920, 1080), 96)
OUT = city.texture.parent.parent / "draft-golgotha.webp" if DRAFT else city.OUT / "scene-golgotha.webp"
scene, G = city.scene, city.GOLGOTHA
# Local axes in metres: the middle of the rock is x = y = 0, z = 0 is the quarry floor north of it
ORIGIN = np.array([*G, float(city.height(G[0] + 4, G[1] + 17)[0])])
kit.origin[:] = ORIGIN
EYE, HEADING, LENS = np.array([9., 37.]), 191, 27
RADIUS, FAR = 105, 260  # fine ground, coarse ground
START, END = 36.5, 24.5  # the walk, in metres north of the middle of the rock


def path_x(y):
    """The middle of the beaten path towards the rock."""
    return 9 + 1.6 * np.sin(y / 8) - 5.5 * np.clip((30 - y) / 16, 0, 1)


def from_walk(xy):
    """Distance to the line that is walked."""
    y_ = np.clip(xy[:, 1], END - 1, START + 1)
    return np.hypot(xy[:, 0] - path_x(y_), xy[:, 1] - y_)



for old in [o for o in bpy.data.objects if o.name.startswith("set-")]:
    bpy.data.objects.remove(old, do_unlink=True)
bpy.data.orphans_purge(do_recursive=True)

# --- Clear the simple map model around the rock -------------------------------------------------
if "golgotha" not in scene:
    shift_down("monuments", -450, 260, -650, 120, 500)
    shift_down("terrain", -FAR + 12, FAR - 12, -FAR + 12, FAR - 12, 8)
    scene["golgotha"] = True
for old in [o for o in bpy.data.objects if o.name.startswith("trees") or o.name in ("quarry", "water")]:
    bpy.data.meshes.remove(old.data)  # replaced here, or out of sight

# --- Materials ----------------------------------------------------------------------------------
stone = worn("set-stone", bump=1.1, streaks=.6, splash=.3, grain=.7,
             scanned=(("worn_rock_natural_01", 1.6, .9, .035), ("concrete_wall_003", 4.2, .40, .012)))
rock = worn("set-rock", bump=1.4, streaks=.5, dirt=.8, per_block=False,
            scanned=(("rock_boulder_dry", 3.4, .85, .16), ("worn_rock_natural_01", 1.3, .6, .05)))
soil = worn("set-soil", bump=1.2, streaks=0, dirt=.3, per_block=False,
            scanned=(("dry_ground_rocks", 2.6, .95, .07), ("rocky_trail", 4.1, .55, .05)))
for photo_ in [n for n in soil.node_tree.nodes if n.type == "TEX_IMAGE" and "Diffuse" in n.image.filepath]:  # its pebbles are bluish
    plain, tree = soil.node_tree.nodes.new("ShaderNodeHueSaturation"), soil.node_tree
    plain.inputs["Saturation"].default_value = .25
    for target in [out.to_socket for out in photo_.outputs["Color"].links]:
        tree.links.new(plain.outputs[0], target)
        if target.node.type == "VECT_MATH":  # worn() divides by the average colour, which is now greyer too
            mean = np.array(target.node.inputs[1].default_value)
            target.node.inputs[1].default_value = mean.mean() + .25 * (mean - mean.mean())
    tree.links.new(photo_.outputs["Color"], plain.inputs["Color"])
timber = worn("set-timber", (.13, .092, .062), streaks=.4, bump=1, dirt=.5, scanned=(("wood_planks_dirt", 1.1, .9, .03),))

bpy.data.objects["houses"].data.materials[0] = worn("set-plaster", bump=.6, streaks=.5, per_block=False, scanned=(("concrete_wall_003", 4.2, .6, .012),))


bpy.data.objects["monuments"].data.materials[0] = worn("set-far", bump=.8, streaks=.6, per_block=False, scanned=(("concrete_wall_003", 6, .6, .02),))

# --- Ground -------------------------------------------------------------------------------------
def edge(x, y):
    """0 in the middle of the rock, about 1.3 at its foot; the same outline as in render-map.py."""
    return np.hypot(x / 9.5, y / 7.5)


def relief(x, y):
    x, y = np.asarray(x, float), np.asarray(y, float)
    return city.height((x + G[0]).ravel(), (y + G[1]).ravel()).reshape(x.shape) - ORIGIN[2]


N, CELL = 1050, RADIUS * 2 / 1049
gx, gy = np.meshgrid(np.arange(N) * CELL - RADIUS, np.arange(N) * CELL - RADIUS)
n1, n2, n3 = (city.noise(gx, gy, s, 40 + k) for k, s in enumerate((14, 4.5, 1.3)))
spread = np.maximum(1, 1.55 / np.maximum(edge(gx, gy), .05))  # under the rock the quarry floor simply continues
base = relief(gx * spread, gy * spread)


def silted(x, y):
    """1 on the quarry floor in front of the rock, where earth has covered the steps; 0 further away."""
    return np.clip((34 - np.hypot(x - 5, y - 24)) / 9, 0, 1)


base += (gaussian_filter(base, 2.6 / CELL) - base) * silted(gx, gy)
steep = np.hypot(*np.gradient(gaussian_filter(base, 2), CELL))
on_rock = np.clip((1.45 - edge(gx, gy)) / .15, 0, 1)
bare = np.clip(steep * 1.6 - .5, 0, 1) * (1 - on_rock)
line = path_x(gy)
path = np.exp(-((gx - line) / 1.25) ** 2) * (gy > 9) * (1 - on_rock)
ground = base + .16 * n2 + .05 * n3 + .02 * city.noise(gx, gy, .4, 44) - .13 * path + .4 - 2 * np.clip(1 - (RADIUS - np.hypot(gx, gy)) / 14, 0, 1)
rim = maximum_filter(np.clip(steep - .55, 0, 1), round(2.0 / CELL)) * (1 - silted(gx, gy)) * (edge(gx, gy) > 1.5)
ground -= 1.3 * gaussian_filter(np.clip(rim * 3, 0, 1), 2)  # bare stone along the edges of the cuts, no soil hanging over
tint = city.mix(np.full((N, N, 3), (.235, .185, .115)), (.15, .125, .07), np.clip(.4 + .4 * n1 + .25 * n2, 0, 1))
tint = city.mix(tint, (.36, .30, .21), np.clip(path * (.9 + .3 * n3), 0, 1))
tint = city.mix(tint, (.40, .345, .26), np.maximum(bare, np.clip(1.9 - edge(gx, gy), 0, .5) * 1.4))
index = np.arange(N * N).reshape(N, N)
quads = np.stack([index[:-1, :-1], index[:-1, 1:], index[1:, 1:], index[1:, :-1]], -1).reshape(-1, 4)
city.add_mesh("set-ground", np.c_[gx.ravel(), gy.ravel(), ground.ravel()] + ORIGIN, quads, soil,
              tints=np.clip(tint[:-1, :-1].reshape(-1, 3), 0, 1), smooth=True)
M = 500  # the slopes further away
fx, fy = np.meshgrid(np.linspace(-FAR, FAR, M), np.linspace(-FAR, FAR, M))
fz = relief(fx, fy) + .12 * city.noise(fx, fy, 6, 45) + .3 - 5 * (np.hypot(fx, fy) < RADIUS - 10)
index = np.arange(M * M).reshape(M, M)
grown = np.clip(.5 + .4 * city.noise(fx, fy, 14, 40) + .3 * city.noise(fx, fy, 3, 46), 0, 1)
city.add_mesh("set-slopes", np.c_[fx.ravel(), fy.ravel(), fz.ravel()] + ORIGIN,
              np.stack([index[:-1, :-1], index[:-1, 1:], index[1:, 1:], index[1:, :-1]], -1).reshape(-1, 4), soil,
              tints=city.mix(np.full((M, M, 3), (.27, .215, .14)), (.13, .12, .06), grown)[:-1, :-1].reshape(-1, 3), smooth=True)


def sample(field, xy):
    return map_coordinates(field, [(xy[:, 1] + RADIUS) / CELL, (xy[:, 0] + RADIUS) / CELL], order=1, mode="nearest")


def on_ground(xy):
    return np.c_[xy, sample(ground, xy)]

def broken(mesh, x0, x1, y0, y1, z0, z1, tint, at, size):
    """A bed of rock: a box whose sides and top are broken up into an irregular surface."""
    xs, ys, zs = (np.linspace(a, b, max(2, round((b - a) / size)) + 1) for a, b in ((x0, x1), (y0, y1), (z0, z1)))
    for a, b, spot in ((xs, zs, lambda u, v: (u, 0 * u + y0, v)), (xs[::-1], zs, lambda u, v: (u, 0 * u + y1, v)),
                       (ys[::-1], zs, lambda u, v: (0 * u + x0, u, v)), (ys, zs, lambda u, v: (0 * u + x1, u, v)),
                       (xs, ys, lambda u, v: (u, v, 0 * u + z1))):
        u, v = np.meshgrid(a, b)
        p = np.stack(spot(u, v), -1).reshape(-1, 3)
        s, t = p[:, 0] + at[0] + 1.9 * p[:, 2], p[:, 1] + at[1] - 1.3 * p[:, 2]
        p = p + np.stack([.11 * city.noise(s, t, 1.5, 60) + .06 * city.noise(s, t, .6, 61), .11 * city.noise(s, t, 1.5, 62) + .06 * city.noise(s, t, .6, 63),
                          .07 * city.noise(s, t, 1.9, 64)], -1)
        k = np.arange(len(p)).reshape(u.shape)
        mesh.add(p, np.stack([k[:-1, :-1], k[:-1, 1:], k[1:, 1:], k[1:, :-1]], -1).reshape(-1, 4), tint)


# The cut faces of the quarry: every block as a stack of limestone beds, just proud of the ground mesh
cuts, GREY = Mesh(), np.array([.50, .435, .335])
turn_, reach_ = np.array([[math.cos(city.CUT_TURN), math.sin(city.CUT_TURN)], [-math.sin(city.CUT_TURN), math.cos(city.CUT_TURN)]]), RADIUS + 15
middle = turn_ @ G
for row_ in range(int((middle[1] - reach_) // city.CUT_WIDE), int((middle[1] + reach_) // city.CUT_WIDE) + 1):
    for col_ in range(int((middle[0] - reach_) // city.CUT_LONG), int((middle[0] + reach_) // city.CUT_LONG) + 1):
        bx, by, level_, bench = (float(v[0]) for v in city.quarry_block(np.array([float(row_)]), np.array([float(col_)])))
        if not (city.qx0 < bx < city.qx1 and city.qy0 < by < city.qy1) or city.QUARRY_AREA.distance(Point(bx, by)) > 9 \
                or silted(bx - G[0], by - G[1]) > .35:
            continue
        at = (np.array([[0, 0], [-3.6, -2.4], [3.6, -2.4], [3.6, 2.4], [-3.6, 2.4]]) @ turn_ + [bx, by])
        hill = map_coordinates(city.hillside, [-at[:, 1] / city.STEP, at[:, 0] / city.STEP], order=1)
        top = float((hill + level_ * np.minimum(bench - hill, 0)).min()) - ORIGIN[2] + .16
        part, shade = Mesh(), rng.normal(1, .06)
        lowest = max(top - 6, -13)
        while top > lowest:
            bed, skew = rng.uniform(.6, 1.7), rng.uniform(.36, .52, 2)
            joints = np.r_[-3.75 - skew[0], np.sort(rng.uniform(-3, 3, rng.integers(0, 2))), 3.75 + skew[1]]
            for x0, x1 in zip(joints, joints[1:]):  # broken along natural joints, never quite in line
                n, o = rng.uniform(.40, .56, 2) + .25 * (rng.random(2) < .2)
                broken(part, x0, x1 + .02, -2.6 - o, 2.6 + n, top - bed - .1, top - rng.uniform(0, .07), GREY * shade * rng.normal(1, .04), (bx, by), .5 if np.hypot(bx - G[0] - EYE[0], by - G[1] - EYE[1] + 6) < 45 else 1.)
            top -= bed - .01
        turned(cuts, part, city.CUT_TURN, np.array([bx - G[0], by - G[1], 0]))
cuts.build("cuts", worn("set-cuts", bump=1.5, streaks=.55, dirt=.8, splash=.3,
                        scanned=(("rock_boulder_dry", 3.1, .7, .09), ("worn_rock_natural_01", 1.5, .7, .05))))

# --- The rock ---------------------------------------------------------------------------------------
photo = np.asarray(Image.open(kit.download("rock_boulder_dry", "Displacement", "2k", "jpg")).convert("L"), np.float32) / 255
crag, faces, tones, middles = limestone.massif(relief, photo, cell=.08 if DRAFT else .06)
city.add_mesh("set-rock", crag + ORIGIN, faces, rock, tints=tones, smooth=True)
upward = middles[np.cross(crag[faces[:, 1]] - crag[faces[:, 0]], crag[faces[:, 2]] - crag[faces[:, 0]])[:, 2] > 0]
print("rock", len(faces))


def on_rock_top(x, y, near=.22):
    """Height of the top of the rock at a place."""
    here = upward[np.hypot(upward[:, 0] - x, upward[:, 1] - y) < near]
    return float(np.quantile(here[:, 2], .8)) if len(here) else float(relief(np.array([x]), np.array([y]))[0])


blocks = [o for a, c in (("namaqualand_boulder_02", (2.1, 1.85, 1.55)), ("namaqualand_boulder_03", (1.5, 1.38, 1.2)), ("boulder_01", (2.0, 1.8, 1.5)))
          for o in scans(a, .35, c)]
rubble = scans("sand_rocks_small_01", .7, (.80, .74, .64))[0]


def place(source, at, heading, scale=1., lean=0., flip=False, roll=0.):
    """The front of a scan is its -Y side; heading is where that side has to look, in radians from east."""
    o = source.copy()
    o.name = "set-placed"
    o.location = ORIGIN + at
    o.rotation_euler = Euler((-lean, roll, heading + math.pi / 2), "XYZ")
    o.scale = (-scale if flip else scale, scale, scale)
    scene.collection.objects.link(o)


for k in range(26):  # broken pieces against the foot
    a = rng.uniform(-1.3, math.pi + .6)
    xy = np.array([math.cos(a) * 9.5, math.sin(a) * 7.5]) * rng.uniform(1.34, 1.56)
    size = rng.uniform(.55, 1.15)
    place(blocks[rng.integers(3)], on_ground(xy[None])[0] - [0, 0, .3 * size], rng.uniform(0, 6.3), size, rng.normal(0, .25))
for k in range(34):  # fallen blocks and rubble at the foot
    a = rng.uniform(-1.3, math.pi + .6)
    xy = np.array([math.cos(a) * 9.5, math.sin(a) * 7.5]) * rng.uniform(1.40, 1.9)
    size = rng.uniform(.2, .62)
    if k % 2:
        place(blocks[rng.integers(3)], on_ground(xy[None])[0] - [0, 0, .25 * size], rng.uniform(0, 6.3), size, rng.normal(0, .2))
    else:
        place(rubble, on_ground(xy[None])[0] + [0, 0, .02], rng.uniform(0, 6.3), rng.uniform(.8, 1.3), rng.normal(0, .06))

# --- Loose stones, grass and shrubs ---------------------------------------------------------------
view = -np.array([math.sin(math.radians(HEADING - 180)), math.cos(math.radians(HEADING - 180))])
loose = rng.uniform(-RADIUS, RADIUS, (8000, 2)) * .8
near = np.array([8, 30]) + rng.normal(0, 11, (2000, 2))
loose = np.concatenate([loose, near])
loose = loose[(edge(*loose.T) > 1.35) & (from_walk(loose) > .3)]
size = np.clip(rng.lognormal(-3.3, .7, len(loose)), .012, .22) * np.clip(from_walk(loose) / 7, .4, 1)
grit = np.c_[path_x(ys := rng.uniform(END - 4, START + 7, 34000)) + rng.normal(0, 3.2, len(ys)), ys]  # pebbles underfoot
size = np.r_[size, np.clip(rng.lognormal(-4.9, .5, len(grit)), .004, .028)]
loose = np.concatenate([loose, grit])
kind = rng.integers(0, 2, len(loose))
for k in range(2):
    scatter(f"stones-{k}", blocks[k + 1], on_ground(loose[kind == k]), size[kind == k], sink=.15, tilt=.3)

foot_ = gaussian_filter(np.clip(steep, 0, 3), 1.1 / CELL)  # debris below the cut faces
debris = rng.uniform(-75, 75, (94000, 2))
debris = debris[(sample(foot_, debris) > rng.uniform(.25, 1.6, len(debris))) & (sample(steep, debris) < .4) & (edge(*debris.T) > 1.4)
                & (from_walk(debris) > 2.2)]
size = np.clip(rng.lognormal(-2.3, .75, len(debris)), .03, .55)
for k in range(3):
    scatter(f"debris-{k}", blocks[k], on_ground(debris[k::3]), size[k::3], sink=.2, tilt=.4)
print("debris", len(debris))

tufts = [o for o in scans("grass_medium_01", .75, (1.35, 1.3, .8)) if "tiny" not in o.name]
dry = scans("grass_medium_02", .8, (1.5, 1.35, 1.0))
sources = tufts + dry
count = 330000
away = rng.uniform(0, 1, count) ** .66 * 62
turn = rng.uniform(0, 2 * math.pi, count)
spots = np.array([8, 28]) + np.c_[np.cos(turn), np.sin(turn)] * away[:, None]
patchy = sample(n2 + .5 * n1, spots) + rng.normal(0, .5, count)
spots = spots[(edge(*spots.T) > 1.4) & (sample(path, spots) < rng.uniform(.02, .55, count)) & (sample(bare, spots) < .3) & (patchy > -.8) & (from_walk(spots) > .7 + rng.exponential(.55, count))]
kind = rng.integers(0, len(sources), len(spots))
for k, source in enumerate(sources):
    here = spots[kind == k]
    scatter(f"grass-{k}", source, on_ground(here), rng.uniform(.8, 2.1, len(here)), sink=.02, tilt=.08)

bushes = scans("searsia_burchellii", .7, (1.1, 1.05, .85)) + scans("searsia_lucida", .7, (1.0, .98, .85))[:5]
spots = rng.uniform(-100, 100, (1500, 2))
line_ = LineString([(path_x(y), y) for y in np.arange(12, 60, 4.)])
open_to = np.abs(np.degrees(np.arctan2(spots[:, 0] - 8, -(spots[:, 1] - 30)))) < 40  # keeps the view of the rock free
spots = spots[(edge(*spots.T) > 1.9) & (sample(bare, spots) < .3) & (sample(n1, spots) > -.3) & np.array([line_.distance(Point(*p)) > 6 for p in spots])
              & ~(open_to & (spots[:, 1] > 4) & (spots[:, 1] < 30))]
framing = np.array([[-3.5, 25.5], [-10.5, 17], [-13, 9], [-15.5, 14], [21.5, 24.5], [22.5, 16], [25, 10], [20, 6], [-17, 3], [30, 2], [-22, 8], [16.5, 3], [19, -3], [14, 12.5], [24, 1], [1.5, 41], [17.5, 44], [22, 38], [-5, 46], [27, 33], [-14, 34], [12, 53]])
spots = np.concatenate([framing, spots])
kind = np.arange(len(spots)) % len(bushes)
for k, source in enumerate(bushes):
    here = spots[kind == k]
    scatter(f"bush-{k}", source, on_ground(here), rng.uniform(.8, 1.25, len(here)), sink=.05, tilt=.05)
# Low scrub on the open ground between the quarry and the wall
open_ = rng.uniform(-190, 190, (5200, 2))
open_ = open_[(np.hypot(*open_.T) > 60) & ~np.array([city.QUARRY_AREA.buffer(3).contains(Point(*(p + G))) for p in open_])]
open_ = open_[city.noise(*open_.T, 21, 47) + .5 * city.noise(*open_.T, 7, 48) > -.1]
kind = rng.integers(0, len(bushes), len(open_))
for k, source in enumerate(bushes):
    here = open_[kind == k]
    scatter(f"scrub-{k}", source, np.c_[here, relief(*here.T) + .25], rng.uniform(.35, 1.0, len(here)), sink=.05, tilt=.05)
print("grass and stones", len(loose), "bushes", len(spots))

# --- City wall and the towers of Herod --------------------------------------------------------------
wall, trim = Mesh(), Mesh()
COURSE, THICK, RISE = 1.08, 4.6, 9


def level(value):
    return round(value / COURSE) * COURSE


def battlements(part, length, top):
    box(part, 0, length, -.12, .5, top, top + .35, LIMESTONE * 1.05, .04)
    for x in np.arange(.4, length - .6, 1.9):
        box(part, x, x + 1.1, 0, .5, top + .35, top + 1.45, LIMESTONE * rng.normal(1, .05), .04)


def outward(a, b):
    """Turn a piece of wall so that its built side, local -Y, looks at the rock."""
    d = (b - a) / np.linalg.norm(b - a)
    return (a, b, d) if d[1] * -a[0] - d[0] * -a[1] > 0 else (b, a, -d)


for border in (city.FIRST_WALL, city.SECOND_WALL):
    route = LineString(np.asarray(border) - G)
    gates = [Point(*(gate - G)) for gate in city.GATES]
    points = np.array([route.interpolate(s).coords[0] for s in np.arange(0, route.length, 13)] + [route.coords[-1]])
    for a, b in zip(points, points[1:]):
        if np.linalg.norm((a + b) / 2) > 230 or np.linalg.norm(b - a) < 1:
            continue
        if any(LineString([a, b]).distance(gate) < 4 for gate in gates):
            continue
        a, b, d = outward(a, b)
        z = relief(*np.array([a, b]).T)
        length, foot, top = np.linalg.norm(b - a), level(z.min() - 2), level(z.mean() + RISE)
        at, turn = np.array([*(a - np.array([d[1], -d[0]]) * -THICK / 2), 0]), math.atan2(d[1], d[0])
        part, edges = Mesh(), Mesh()
        masonry(part, 0, length, 0, THICK, foot, top, "ESW", course=COURSE, joint=.02, boss=.035)
        battlements(edges, length, top)
        turned(wall, part, turn, at)
        turned(trim, edges, turn, at)
    for s in np.arange(23, route.length, 46):
        c, e = np.array(route.interpolate(s).coords[0]), np.array(route.interpolate(s + 1).coords[0])
        if np.linalg.norm(c) > 230 or any(Point(*c).distance(gate) < 9 for gate in gates):
            continue
        _, _, d = outward(c, e)
        z = float(relief(c[:1], c[1:])[0])
        part, edges = Mesh(), Mesh()
        masonry(part, -4.5, 4.5, -4.5, 4.5, level(z - 2), level(z + RISE + 4.5), "ESNW", course=COURSE, joint=.02, boss=.035)
        box(edges, -4.7, 4.7, -4.7, 4.7, level(z + RISE + 4.5), level(z + RISE + 4.5) + .35, LIMESTONE, .04)
        merlons(edges, -4.6, 4.6, -4.6, 4.6, level(z + RISE + 4.5) + .35)
        turned(wall, part, math.atan2(d[1], d[0]), np.array([*c, 0]))
        turned(trim, edges, math.atan2(d[1], d[0]), np.array([*c, 0]))
kit.herod_towers(wall, trim)
wall.build("wall", stone)
trim.build("trim", stone)

# --- Three bare crosses: a sign, not a reconstruction ------------------------------------------------
wood = Mesh()
for (x, y, tall), heading in zip(((.2, 2.0, 4.0), (-3.9, 2.3, 3.6), (4.1, 2.2, 3.6)), (4, -9, 13)):
    top = on_rock_top(x, y)
    print("cross stands at", round(top, 1))
    part = Mesh()
    box(part, -.105, .105, -.095, .095, -2, tall, (.5,) * 3, .025)
    box(part, -1.02, 1.02, .08, .23, tall - .50, tall - .32, (.5,) * 3, .025)
    turned(wood, part, math.radians(heading), np.array([x, y, top]))
    wedge = np.arange(7) / 7 * 2 * math.pi + rng.uniform(0, 1)
    scatter(f"wedge-{x:.0f}", blocks[1], np.c_[x + np.cos(wedge) * .27, y + np.sin(wedge) * .27, np.full(7, top)], rng.uniform(.09, .16, 7), sink=.2, tilt=.3)
wood.build("crosses", timber)

for heavy in ("cuts", "wall", "trim", "part", "edges", "fx", "fy", "fz", "grown", "quads", "index", "tint", "cx", "cy", "cz", "ring", "debris", "foot_"):
    globals().pop(heavy, None)  # Cycles needs the memory
gc.collect()
ctypes.CDLL("libc.so.6").malloc_trim(0)

# --- Light and camera ---------------------------------------------------------------------------------
azimuth, altitude = math.radians(238), math.radians(34)  # a dull glow where the afternoon sun is hidden
sun = city.sun
sun.rotation_euler = (math.pi / 2 - altitude, 0, math.pi - azimuth)
sun.data.energy, sun.data.angle, sun.data.color = 1.9, math.radians(9), (1, .84, .66)
kit.photographed_sky("overcast_soil_puresky", azimuth, light=.42, backdrop=.20, quantile=.999, size="4k" if DRAFT else "8k")
camera = city.camera
camera.data.type, camera.data.lens, camera.data.clip_start, camera.data.clip_end = "PERSP", LENS, .1, 9000
camera.location = ORIGIN + on_ground(EYE[None])[0] + [0, 0, 1.65]
camera.rotation_euler = (math.pi / 2, 0, -math.radians(HEADING))
camera.data.shift_y = .11
scene.cycles.samples, scene.cycles.max_bounces, scene.cycles.use_denoising = SAMPLES, 5, True
scene.cycles.transparent_max_bounces = 12
scene.render.film_transparent = False
scene.view_settings.view_transform, scene.view_settings.look, scene.view_settings.exposure = "AgX", "AgX - Medium High Contrast", 0
scene.render.image_settings.color_mode = "RGB"


def eye_at(y):
    """Where the eyes are when walking past this place: the ground, evened out over a few steps."""
    steps = np.linspace(y - 1.2, y + 1.2, 13)
    return ORIGIN + np.array([float(path_x(np.array(y))), y, sample(ground, np.c_[path_x(steps), steps]).mean() + 1.65])


# --- Frames of a walk ---------------------------------------------------------------------------------
if WALK:
    WALK.mkdir(parents=True, exist_ok=True)
    kit.haze(30, 700, (.075, .073, .070))
    scene.view_settings.exposure = -.1
    camera.data.type, camera.data.panorama_type, camera.data.shift_y, camera.data.clip_start = "PANO", "EQUIRECTANGULAR", 0, .05
    camera.rotation_euler = (math.pi / 2, 0, -math.pi)  # the middle of the image looks south, at the rock
    scene.render.resolution_x, scene.render.resolution_y = (2048, 1024) if DRAFT else (4096, 2048)
    scene.cycles.samples, scene.cycles.denoising_use_gpu = 12 if DRAFT else 64, "--gpu" in sys.argv
    scene.render.use_persistent_data = True
    scene.render.image_settings.file_format, scene.render.image_settings.quality = "JPEG", 95
    count = round((START - END) / 1.2 * 24)
    for n in ONLY or range(1, count + 1):
        camera.location = eye_at(START + (END - START) * (n - 1) / (count - 1))
        scene.render.filepath = str(WALK / f"walk-{n:04d}.jpg")
        started = time.time()
        bpy.ops.render.render(write_still=True)
        print(f"frame {n} of {count} rendered in {time.time() - started:.1f} s", flush=True)
    print("DONE", WALK)
    sys.exit()

scene.render.resolution_x, scene.render.resolution_y = SIZE
scene.render.filepath = str(city.texture.parent / "scene.png")
bpy.ops.render.render(write_still=True)
image = np.asarray(Image.open(scene.render.filepath).convert("RGB")).astype(float) / 255
away, solid = kit.distance(1500)

h, w = image.shape[:2]
haze = (1 - np.exp(-np.clip(away * 1500 - 30, 0, None) / 700)) * solid
image += (np.array([.36, .355, .35]) - image) * haze[..., None]
grey = image.mean(-1, keepdims=True)
image = np.clip(grey + (image - grey) * .85, 0, 1)
image = image + .42 * image * (1 - image) * (image - .27) * 4  # deeper shadows, clearer lights
yy, xx = np.mgrid[-1:1:h * 1j, -1:1:w * 1j]
image *= (1 - .32 * np.clip(xx ** 2 * .7 + yy ** 2 * .6 - .2, 0, 1))[..., None]
image += rng.normal(0, .008, (h, w, 1))
Image.fromarray((np.clip(image, 0, 1) * 255).astype("uint8")).save(OUT, quality=84, method=6)
print(OUT, OUT.stat().st_size)
