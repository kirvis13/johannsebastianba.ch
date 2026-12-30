"""Renders a 360 degree walk through the garden of Gethsemane by night, at eye level, shown on /map (stops 3 and 4).

Matthew 26:36-46. Twelve metres downhill between old olive trees, with the temple across the Kidron valley.
The place and the slope come from the city model of render-map.py and are estimates. The trees, terraces, stones and
the trodden path are an artist's impression, there are no figures.

Light: Matthew sets the night at Passover, so the moon is close to full. Around 22:30 at the start of April it stands
in the south-southeast, some 50 degrees high. The stars are the real ones for that hour, turned back to the
first century (Yale Bright Star Catalogue); a year only shifts them by a few degrees.

Scans come from Poly Haven (polyhaven.com, CC0) and are downloaded once.

Usage: pip install bpy rasterio scipy pillow shapely scikit-image
       python3 scripts/render-garden.py --walk=FOLDER [--draft] [--gpu] [--only=1,120]
"""
import ctypes
import gc
import importlib
import json
import math
import re
import sys
import time
from pathlib import Path

import bpy
import numpy as np
from mathutils import Euler
from scipy.ndimage import gaussian_filter, map_coordinates
from shapely.geometry import LineString, Point
from shapely.ops import unary_union
from skimage.measure import find_contours

sys.path.insert(0, str(Path(__file__).resolve().parent))
city = importlib.import_module("render-map")
from olive import olive  # noqa: E402
kit = importlib.import_module("scene_kit")
from scene_kit import Mesh, ashlar, rng, scans, scatter, shift_down, worn  # noqa: E402

DRAFT = "--draft" in sys.argv
WALK = next(Path(a[7:]) for a in sys.argv if a.startswith("--walk="))
ONLY = [int(n) for a in sys.argv if a.startswith("--only=") for n in a[7:].split(",")]
scene, G = city.scene, city.GETHSEMANE
# Local axes in metres, east and north of the point on the map; the walk runs along SIGHT, towards the temple
SIGHT = (city.P(*city.PLAN["temple"]) - G) / np.linalg.norm(city.P(*city.PLAN["temple"]) - G)
RIGHT = np.array([SIGHT[1], -SIGHT[0]])
FAR, NEAR = 290, 34  # half the width of the coarse and the fine ground
MIDDLE = SIGHT * 95  # of the coarse ground
START, END = -8.5, 3.5  # the walk, in metres along SIGHT
MOON = math.radians(152), math.radians(50)  # azimuth, altitude


def smooth_height(xy):
    x, y = (np.asarray(xy) + G).T
    return map_coordinates(city.z, [-y / city.STEP, x / city.STEP], order=3, mode="nearest")


kit.origin[:] = [*G, float(smooth_height(np.zeros((1, 2)))[0])]
ORIGIN = kit.origin.copy()


def along(xy):
    """Distance along the walk, and sideways from the middle of the path."""
    s, t = xy @ SIGHT, xy @ RIGHT
    return s, t - path_t(s)


def path_t(s):
    return .55 * np.sin(np.asarray(s, float) / 4.2) + .25 * np.sin(np.asarray(s, float) / 1.9)


# --- Clear the simple map model ------------------------------------------------------------------
for old in [o for o in bpy.data.objects if o.name in ("quarry", "water")]:
    bpy.data.meshes.remove(old.data)
for g in range(6):
    shift_down(f"trees{g}", MIDDLE[0] - FAR, MIDDLE[0] + FAR, MIDDLE[1] - FAR, MIDDLE[1] + FAR, 500)
shift_down("houses", -90, 90, -90, 90, 500)
shift_down("terrain", MIDDLE[0] - FAR + 8, MIDDLE[0] + FAR - 8, MIDDLE[1] - FAR + 8, MIDDLE[1] + FAR - 8, 6)

# --- Ground: terraces on a slope -----------------------------------------------------------------
TERRACE = 1.35  # height between two terraces
roads = unary_union([LineString(np.asarray(road) - G) for road in city.ROADS])
line = np.array([SIGHT * s + RIGHT * path_t(s) for s in np.arange(-34, 75, .25)])


def shape_of(x, y):
    """Height above the smooth slope, trodden path and terrace walls at any place."""
    xy = np.c_[x.ravel(), y.ravel()]
    base = smooth_height(xy).reshape(x.shape) - ORIGIN[2]
    s, t = along(xy)
    t = np.where((s > -34) & (s < 75), np.abs(t), 99).reshape(x.shape)
    band = (base + .45 * city.noise(x, y, 19, 71) + .10 * city.noise(x, y, 4, 72)) / TERRACE
    whole = np.clip(city.noise(x, y, 11, 73) * 1.6 + 1.25, 0, 1)  # 0 where the wall has collapsed
    whole = whole * np.clip((t - 1.2) / .8, 0, 1)
    wide = .62 - .56 * whole
    part = band % 1
    rise = np.clip((part - 1 + wide) / wide, 0, 1)
    rise = rise * rise * (3 - 2 * rise)
    step = (np.floor(band) + rise - band + .5) * TERRACE * .80
    trod = np.exp(-(t / .75) ** 2)
    keep = np.clip((t - .5) / 1.6, 0, 1)
    return base, base + step * keep, band, whole, trod


def grid(half, cells, middle=(0, 0)):
    a = np.linspace(-half, half, cells)
    return np.meshgrid(a + middle[0], a + middle[1])


def quads_of(rows, cols):
    k = np.arange(rows * cols).reshape(rows, cols)
    return np.stack([k[:-1, :-1], k[:-1, 1:], k[1:, 1:], k[1:, :-1]], -1).reshape(-1, 4)


def tints(x, y, trod, whole, band):
    n1, n2, n3 = (city.noise(x, y, s, 80 + k) for k, s in enumerate((9, 2.6, .7)))
    tint = city.mix(np.full((*x.shape, 3), (.150, .114, .070)), (.070, .072, .034), np.clip(.55 + .4 * n1 + .25 * n2, 0, 1))
    tint = city.mix(tint, (.245, .20, .137), np.clip(trod * (.85 + .3 * n3), 0, 1))
    return np.clip(tint * (1 + .10 * n3)[..., None], .02, .9)


soil = worn("set-soil", bump=1.2, streaks=0, dirt=.3, per_block=False,
            scanned=(("dry_ground_rocks", 2.6, .95, .07), ("rocky_trail", 4.1, .55, .05)))
kit.greyed(soil, .5)  # its pebbles are bluish
fine = 900 if DRAFT else 1500
gx, gy = grid(NEAR, fine)
CELL = gx[0, 1] - gx[0, 0]
base, ground, band, whole, trod = shape_of(gx, gy)
ground = ground + (.05 * city.noise(gx, gy, 2.2, 74) + .022 * city.noise(gx, gy, .7, 75)) * (1 - .6 * trod) + .010 * city.noise(gx, gy, .23, 76) - .09 * trod
near_trees = np.array([[-5.2, 3.6], [-1.6, -3.7], [3.9, 3.5], [7.6, -4.6], [-13.0, -4.6], [12.2, 5.2], [-12.5, 4.9], [-6.8, -9.6], [2.2, 10.2], [4.6, -11.5], [-3.2, 12.4], [14.5, -9.5], [18.5, -2.9]])
near_trees = near_trees[:, :1] * SIGHT + near_trees[:, 1:] * RIGHT
for spot in near_trees:
    ground += .20 * np.exp(-((gx - spot[0]) ** 2 + (gy - spot[1]) ** 2) / 1.3 ** 2)
edge = np.clip((NEAR - np.maximum(np.abs(gx), np.abs(gy))) / 1.5, 0, 1)
ground = ground + .03 - .5 * (1 - edge)
city.add_mesh("set-ground", np.c_[gx.ravel(), gy.ravel(), ground.ravel()] + ORIGIN, quads_of(fine, fine), soil,
              tints=tints(gx, gy, trod, whole, band)[:-1, :-1].reshape(-1, 3), smooth=True)
fx, fy = grid(FAR, 1000, MIDDLE)
_, fz, fband, fwhole, ftrod = shape_of(fx, fy)
fz = fz + .10 * city.noise(fx, fy, 3, 77) - 1.2 * (np.maximum(np.abs(fx), np.abs(fy)) < NEAR - 2) - 3 * np.clip(1 - (FAR - np.maximum(np.abs(fx - MIDDLE[0]), np.abs(fy - MIDDLE[1]))) / 20, 0, 1)
fcell = fx[0, 1] - fx[0, 0]
city.add_mesh("set-slopes", np.c_[fx.ravel(), fy.ravel(), fz.ravel()] + ORIGIN, quads_of(1000, 1000), soil,
              tints=tints(fx, fy, ftrod, fwhole, fband)[:-1, :-1].reshape(-1, 3), smooth=True)


def on_ground(xy):
    xy = np.asarray(xy, float)
    close = map_coordinates(ground, [(xy[:, 1] + NEAR) / CELL, (xy[:, 0] + NEAR) / CELL], order=1, mode="nearest")
    off = map_coordinates(fz, [(xy[:, 1] - MIDDLE[1] + FAR) / fcell, (xy[:, 0] - MIDDLE[0] + FAR) / fcell], order=1, mode="nearest")
    return np.c_[xy, np.where(np.abs(xy).max(1) < NEAR - 1.6, close, off)]


wall_side = city.city_poly.union(city.new_city).union(city.Polygon(city.MOUNT)).buffer(4)


def free(xy):
    """Outside the city, on the coarse ground."""
    return np.array([not wall_side.contains(Point(*(p + G))) for p in xy])


# --- Olive trees -----------------------------------------------------------------------------------
bark = worn("set-bark", bump=1, streaks=.2, dirt=.75, per_block=False, scanned=(("bark_willow_02", 1.0, .9, .018),))
leaf = bpy.data.materials.new("set-leaf")
leaf.use_nodes = True
n, link = leaf.node_tree.nodes, leaf.node_tree.links
shader = next(node for node in n if node.type == "BSDF_PRINCIPLED")
shader.inputs["Roughness"].default_value = .55
sides = n.new("ShaderNodeMix")
sides.data_type = "RGBA"
sides.inputs[6].default_value, sides.inputs[7].default_value = (.085, .110, .050, 1), (.30, .33, .25, 1)  # silvery underside
link.new(n.new("ShaderNodeNewGeometry").outputs["Backfacing"], sides.inputs[0])
link.new(sides.outputs[2], shader.inputs["Base Color"])
through, both = n.new("ShaderNodeBsdfTranslucent"), n.new("ShaderNodeMixShader")
through.inputs[0].default_value, both.inputs[0].default_value = (.17, .21, .07, 1), .22
link.new(shader.outputs[0], both.inputs[1])
link.new(through.outputs[0], both.inputs[2])
link.new(both.outputs[0], next(node for node in n if node.type == "OUTPUT_MATERIAL").inputs[0])

KINDS = ((.62, 1.45, 3.5), (.48, 1.8, 3.2), (.74, 1.3, 3.7), (.55, 1.6, 3.4))  # girth, height of the trunk, reach
grove, tries = list(near_trees), rng.uniform(-FAR + 8, FAR - 8, (9000, 2)) + MIDDLE
tries = tries[free(tries)]
s, t = along(tries)
for p, s_, t_ in zip(tries, s, t):
    r = np.linalg.norm(p)
    if r < 14 or (0 < s_ < 60 and abs(t_) < 3 + s_ * .05) or (abs(t_) < 3.5 and s_ > -34) or roads.distance(Point(*p)) < 3.5:
        continue
    if rng.random() < (1 if r < 60 else .7) and min(np.linalg.norm(p - q) for q in grove) > (7.2 if r < 60 else 8.5):
        grove.append(p)
grove = np.array(grove)
kind = np.r_[[0, 2, 1, 3, 2, 0, 1, 3, 1, 0, 2, 3, 1], rng.integers(0, 4, len(grove) - len(near_trees))]
size, heading = rng.uniform(.86, 1.12, len(grove)), rng.uniform(0, 2 * math.pi, len(grove))
for k, (girth, tall, spread) in enumerate(KINDS):
    (tv, tf, deep), wood, crown = olive(k + 1, girth, tall, spread, cell=.022 if DRAFT else .013)
    tone = np.array([.235, .21, .17]) * (.35 + .85 * deep[tf].mean(1))[:, None]
    parts = [city.add_mesh(f"set-trunk-{k}", tv, tf, bark, tints=tone, smooth=True),
             city.add_mesh(f"set-wood-{k}", *wood, bark, tints=np.full((len(wood[1]), 3), (.19, .17, .135)), smooth=True),
             city.add_mesh(f"set-crown-{k}", *crown, leaf)]
    for name, part in zip(("trunk", "wood", "crown"), parts):
        scene.collection.objects.unlink(part)
        here = kind == k
        scatter(f"{name}-at-{k}", part, on_ground(grove[here]) - [0, 0, .12], size[here], heading=heading[here])
print("olive trees", len(grove), "leaves of one tree", len(crown[1]) // 2)

# --- Dry stone walls along the terraces ---------------------------------------------------------------
stones = [o for name, tint in (("namaqualand_boulder_02", (1.35, 1.27, 1.12)), ("namaqualand_boulder_03", (1.05, 1.0, .92)), ("boulder_01", (1.3, 1.22, 1.08)))
          for o in scans(name, .35, tint)][:3]
for o in stones:  # to a size of one metre in every direction, so the sizes below are real sizes
    co = np.empty(len(o.data.vertices) * 3)
    o.data.vertices.foreach_get("co", co)
    co = co.reshape(-1, 3)
    co = (co - (co.min(0) + co.max(0)) / 2) / np.ptp(co, axis=0)
    o.data.vertices.foreach_set("co", co.ravel())
    o.data.update()
    o.location, o.rotation_euler, o.scale = (0, 0, 0), (0, 0, 0), (1, 1, 1)


def lay(at, heading, size, lean=.12):
    o = stones[rng.integers(3)].copy()
    o.name = "set-laid"
    o.location = ORIGIN + at
    o.rotation_euler = Euler((rng.normal(0, lean), rng.normal(0, lean), heading + math.pi * rng.integers(2)), "XYZ")
    o.scale = size
    scene.collection.objects.link(o)


laid = 0

for level in range(int(np.floor(band.min())), int(np.ceil(band.max())) + 1):
    for c in find_contours(band, level - .035):
        xy = np.c_[c[:, 1], c[:, 0]] * CELL - NEAR
        length = np.r_[0, np.cumsum(np.linalg.norm(np.diff(xy, axis=0), axis=1))]
        if length[-1] < 1.5:
            continue
        for row in range(6):
            at = rng.uniform(0, .3)
            while at < length[-1] - .3:
                wide = rng.uniform(.26, .56) * (1 if row < 4 else .8)
                p = np.array([np.interp(at + wide / 2, length, xy[:, k]) for k in (0, 1)])
                q = np.array([np.interp(at + wide / 2 + .15, length, xy[:, k]) for k in (0, 1)])
                at += wide * .93
                if np.abs(p).max() > NEAR - 2.5:
                    continue
                i, j = (int(round((v + NEAR) / CELL)) for v in (p[1], p[0]))
                d = (q - p) / max(np.linalg.norm(q - p), 1e-6)
                across = np.array([-d[1], d[0]])
                sides_ = [on_ground((p + across * o)[None])[0, 2] for o in (-.42, .42)]
                foot, top, down = min(sides_), max(sides_), across * (-1 if sides_[0] < sides_[1] else 1)
                z = foot + .10 + row * .215
                if whole[i, j] < .55 + .35 * rng.random() * (row / 5) or z > top + .10 + .12 * rng.random():
                    continue
                spot = p + down * (.10 - .035 * row + rng.normal(0, .02))
                lay(np.array([*spot, z + rng.normal(0, .015)]), math.atan2(d[1], d[0]) + rng.normal(0, .08), (wide * 1.12, rng.uniform(.30, .46), rng.uniform(.23, .30)))
                laid += 1
spots = rng.uniform(-NEAR + 2, NEAR - 2, (5200, 2))  # what has rolled down where a wall has collapsed
i, j = ((spots[:, 1] + NEAR) / CELL).round().astype(int), ((spots[:, 0] + NEAR) / CELL).round().astype(int)
spots = spots[(whole[i, j] < .5) & (band[i, j] % 1 > .55) & (np.abs(along(spots)[1]) > 1.1)][:420]
for p in on_ground(spots):
    r = np.clip(rng.lognormal(-1.75, .45), .07, .42)
    lay(p + [0, 0, .12 * r], rng.uniform(0, 6.3), (r * 1.2, r, r * .75), .4)
print("stones laid", laid, "fallen", len(spots))

# --- Grit, grass, fallen leaves and shrubs ---------------------------------------------------------------
ys = rng.uniform(START - 6, END + 8, 26000)
grit = ys[:, None] * SIGHT + (path_t(ys) + rng.normal(0, 1.5, len(ys)))[:, None] * RIGHT
loose = np.concatenate([grit, rng.uniform(-NEAR + 2, NEAR - 2, (9000, 2))])
width = np.r_[np.clip(rng.lognormal(-4.6, .55, len(grit)), .005, .045), np.clip(rng.lognormal(-3.2, .7, 9000), .015, .20)]
width = np.where(np.abs(along(loose)[1]) < .6, np.minimum(width, .035), width)
which = rng.integers(0, 3, len(loose))
for k in range(3):
    scatter(f"grit-{k}", stones[k], on_ground(loose[which == k]), width[which == k], sink=-.12, tilt=.3)

count = 190000
away, turn = rng.uniform(0, 1, count) ** .62 * 33, rng.uniform(0, 2 * math.pi, count)
spots = SIGHT * -2 + np.c_[np.cos(turn), np.sin(turn)] * away[:, None]
spots = spots[np.abs(spots).max(1) < NEAR - 2]
s, t = along(spots)
shade = np.min([np.hypot(*(spots - p).T) for p in near_trees], axis=0)
keep = (np.abs(t) > .55 + rng.exponential(.45, len(spots))) & (city.noise(*spots.T, 3.4, 78) + .5 * city.noise(*spots.T, .9, 79) + rng.normal(0, .5, len(spots)) > .0 + .5 * (shade < 1.1))
spots = spots[keep]
tufts = [o for o in scans("grass_medium_01", .75, (1.35, 1.3, .8)) if "tiny" not in o.name] + scans("grass_medium_02", .8, (1.5, 1.35, 1.0))
which = rng.integers(0, len(tufts), len(spots))
for k, source in enumerate(tufts):
    here = spots[which == k]
    scatter(f"grass-{k}", source, on_ground(here), rng.uniform(.55, 1.6, len(here)), sink=.02, tilt=.08)
far_grass = rng.uniform(-110, 110, (60000, 2)) + SIGHT * 40
far_grass = far_grass[(np.abs(far_grass).max(1) > NEAR - 2) & (city.noise(*far_grass.T, 6, 78) > -.3)]
which = rng.integers(0, len(tufts), len(far_grass))
for k, source in enumerate(tufts):
    here = far_grass[which == k]
    scatter(f"grass-far-{k}", source, on_ground(here), rng.uniform(1.0, 2.2, len(here)), sink=.02, tilt=.08)

litter = np.concatenate([p + rng.normal(0, 1.7, (9000, 2)) for p in near_trees[:8]])  # old leaves under the trees
at = on_ground(litter) + [0, 0, .006]
a, lift = rng.uniform(0, 2 * math.pi, len(at)), rng.normal(0, .25, (len(at), 2))
d = np.c_[np.cos(a), np.sin(a), lift[:, 0]] * rng.uniform(.020, .034, (len(at), 1))
w = np.c_[-np.sin(a), np.cos(a), lift[:, 1]] * .0062
city.add_mesh("set-litter", np.stack([at - d, at + w, at + d, at - w], 1).reshape(-1, 3) + ORIGIN, np.arange(4 * len(at)).reshape(-1, 4),
              worn("set-dry-leaf", (.24, .20, .12), streaks=0, dirt=0, bump=.1))

bushes = scans("searsia_burchellii", .7, (1.0, 1.0, .8)) + scans("searsia_lucida", .7, (.92, .92, .78))[:5]
spots = rng.uniform(-FAR + 10, FAR - 10, (2600, 2)) + MIDDLE
spots = spots[free(spots)]
s, t = along(spots)
spots = spots[(np.linalg.norm(spots, axis=1) > 11) & ((np.abs(t) > 3.5) | (s > 40)) & (city.noise(*spots.T, 17, 90) > .1)
              & (np.array([np.linalg.norm(grove - p, axis=1).min() for p in spots]) > 2.4)]
which = rng.integers(0, len(bushes), len(spots))
for k, source in enumerate(bushes):
    here = spots[which == k]
    scatter(f"bush-{k}", source, on_ground(here), np.clip(rng.lognormal(-.55, .35, len(here)), .28, 1.1), sink=.05, tilt=.05)
print("grass and bushes", len(bushes), len(spots))

# --- The temple across the valley -------------------------------------------------------------------------
kit.courses()
city.houses.v = [v for v in city.houses.v if np.linalg.norm(v[:, :2].mean(0) - G) > 180]  # the farms close by are gone
kit.city_lamps(SIGHT, rng)
kit.temple_front()
east = sorted(sorted((np.asarray(c) - G for c in city.MOUNT), key=lambda c: c @ SIGHT)[:2], key=lambda c: c[1])  # from south to north
u = (east[1] - east[0]) / np.linalg.norm(east[1] - east[0])
wall, long_ = Mesh(), np.linalg.norm(east[1] - east[0])
deck = city.MOUNT_Z - ORIGIN[2]
p = east[0] + np.array([u[1], -u[0]]) * .12
foot = min(smooth_height(p + np.arange(0, long_, 10.)[:, None] * u)) - ORIGIN[2] - 3
rows = round((deck - foot) / 1.08)
ashlar(wall, (*p, deck - rows * 1.08), u, long_, rows * 1.08, joint=.03, boss=.05)
wall.build("temple-wall", worn("set-ashlar", bump=.8, streaks=.7, dirt=0, splash=0))

for heavy in ("gx", "gy", "fx", "fy", "base", "band", "whole", "fband", "fwhole", "ftrod", "wall", "crown", "wood", "tv", "tf", "at", "d", "w", "loose", "grit", "spots"):
    globals().pop(heavy, None)  # Cycles needs the memory
gc.collect()
ctypes.CDLL("libc.so.6").malloc_trim(0)

# --- The sky of that night -----------------------------------------------------------------------------------


def heaven(wide, detailed):
    """Panorama of the night sky; the middle looks east, as Blender expects. Values are linear light."""
    tall = wide // 2
    lon = math.pi - (np.arange(wide) + .5) / wide * 2 * math.pi  # angle from east, counter-clockwise
    lat = ((np.arange(tall) + .5) / tall - .5) * math.pi  # from the bottom up, as Blender stores it
    up = np.clip(np.sin(lat), 0, 1)[:, None]
    moon = np.array([math.sin(MOON[0]) * math.cos(MOON[1]), math.cos(MOON[0]) * math.cos(MOON[1]), math.sin(MOON[1])])
    cos = np.cos(lat)[:, None] * (np.cos(lon) * moon[0] + np.sin(lon) * moon[1])[None] + np.sin(lat)[:, None] * moon[2]
    apart = np.degrees(np.arccos(np.clip(cos, -1, 1)))
    dark, pale = np.array([.0058, .0108, .0250]), np.array([.026, .036, .056])
    sky = dark + (pale - dark) * np.exp(-up / .16)[..., None]
    sky = sky * (1 + 1.5 * np.exp(-apart / 14) + .5 * np.exp(-apart / 45))[..., None]  # moonlight scattered in the air
    if not detailed:
        return sky.astype(np.float32)
    path = kit.CACHE / "bright-stars.json"
    if not path.exists():
        path.write_bytes(kit.fetch("https://raw.githubusercontent.com/brettonw/YaleBrightStarCatalog/master/bsc5-short.json"))
    stars = np.array([[*(float(v) for v in re.findall(r"[\d.]+", s["RA"])), *(float(v) for v in re.findall(r"[\d.]+", s["Dec"])),
                       -1 if s["Dec"].strip()[0] in "-\u2212" else 1, float(s["V"]), float(s.get("K") or 6500)] for s in json.loads(path.read_text()) if "RA" in s and "V" in s])
    ra = np.radians((stars[:, 0] + stars[:, 1] / 60 + stars[:, 2] / 3600) * 15)
    dec = np.radians((stars[:, 3] + stars[:, 4] / 60 + stars[:, 5] / 3600) * stars[:, 6])
    v = np.stack([np.cos(dec) * np.cos(ra), np.cos(dec) * np.sin(ra), np.sin(dec)], -1)
    T = -19.68  # centuries before 2000; precession after Lieske (1977)
    zeta, z_, theta = (math.radians(p / 3600) for p in (2306.2181 * T + .30188 * T ** 2 + .017998 * T ** 3, 2306.2181 * T + 1.09468 * T ** 2 + .018203 * T ** 3, 2004.3109 * T - .42665 * T ** 2 - .041833 * T ** 3))

    def about(axis, a):
        c, s = math.cos(a), math.sin(a)
        return np.array([[c, s, 0], [-s, c, 0], [0, 0, 1]]) if axis == "z" else np.array([[c, 0, -s], [0, 1, 0], [s, 0, c]])
    v = v @ (about("z", -z_) @ about("y", theta) @ about("z", -zeta)).T
    hour = math.radians(11.3 * 15) - np.arctan2(v[:, 1], v[:, 0])  # sidereal time 11.3 h: 22:30 at the start of April
    d, north = np.arcsin(v[:, 2]), math.radians(31.78)
    east_, north_ = -np.cos(d) * np.sin(hour), np.sin(d) * math.cos(north) - np.cos(d) * np.cos(hour) * math.sin(north)
    height = np.sin(d) * math.sin(north) + np.cos(d) * np.cos(hour) * math.cos(north)
    seen = height > .01
    faint = .28 / np.maximum(height, .03)  # the air dims what stands low
    light = 10 ** (-.4 * (stars[:, 7] + faint - 1)) * 3.2
    warm = np.clip((stars[:, 8] - 3500) / 7000, 0, 1)[:, None]
    tint = np.array([1.15, .92, .70]) * (1 - warm) + np.array([.85, .95, 1.2]) * warm
    column, row = ((.5 - np.arctan2(north_, east_) / (2 * math.pi)) % 1) * wide - .5, (np.arcsin(np.clip(height, -1, 1)) / math.pi + .5) * tall - .5
    sky = np.ascontiguousarray(sky)
    for k in np.flatnonzero(seen & (stars[:, 7] < 5.2)):
        i, j, soft = int(round(row[k])), int(round(column[k])), .95 * wide / 8192
        ii, jj = np.mgrid[i - 5:i + 6, j - 5:j + 6]
        squeeze = max(math.sqrt(max(1 - height[k] ** 2, 0)), .05)  # panoramas are stretched towards the zenith
        spot = np.exp(-(((jj - column[k]) * squeeze) ** 2 + (ii - row[k]) ** 2) / (2 * soft ** 2))
        ok = (ii >= 0) & (ii < tall)
        sky[ii[ok], jj[ok] % wide] += (spot[ok] * light[k] * .55)[:, None] * tint[k]
    seas = city.noise(np.degrees(lon)[None] * np.ones((tall, 1)), np.degrees(lat)[:, None] * np.ones((1, wide)), .11, 91) if wide <= 8192 else 0
    disc = np.clip((.30 - apart) / .03, 0, 1)
    sky += (disc * (1.9 + .35 * np.clip(seas, -1, 1)))[..., None] * [1, .97, .90]
    sky += (.22 * np.exp(-apart / .55) + .05 * np.exp(-apart / 2.6))[..., None] * [.80, .90, 1.1]
    return sky.astype(np.float32)


def as_image(name, pixels):
    image = bpy.data.images.new(name, pixels.shape[1], pixels.shape[0], alpha=False, float_buffer=True)
    image.colorspace_settings.name = "Linear Rec.709"
    image.pixels.foreach_set(np.concatenate([pixels, np.ones((*pixels.shape[:2], 1), np.float32)], -1).ravel())
    image.pack()
    return image


strength = 5  # the sky as a lamp: brighter than it looks, as eyes that are used to the dark would see it
n, link, background = scene.world.node_tree.nodes, scene.world.node_tree.links, city.background
seen, light, ray, pick = n.new("ShaderNodeTexEnvironment"), n.new("ShaderNodeTexEnvironment"), n.new("ShaderNodeLightPath"), n.new("ShaderNodeMix")
seen.image, light.image = as_image("sky-seen", heaven(8192, True)), as_image("sky-light", heaven(512, False) * strength)
pick.data_type = "RGBA"
link.new(ray.outputs["Is Camera Ray"], pick.inputs[0])
link.new(light.outputs[0], pick.inputs[6])
link.new(seen.outputs[0], pick.inputs[7])
link.new(pick.outputs[2], background.inputs[0])
background.inputs[1].default_value = 1
scene.world.cycles.sampling_method, scene.world.cycles.sample_map_resolution = "MANUAL", 512

moon = city.sun
moon.rotation_euler = (math.pi / 2 - MOON[1], 0, math.pi - MOON[0])
moon.data.energy, moon.data.angle, moon.data.color = 1.9, math.radians(.53), (.56, .77, 1)
kit.haze(70, 1500, (.030, .042, .068))

# --- Frames of the walk --------------------------------------------------------------------------------------
camera = city.camera
camera.data.type, camera.data.panorama_type, camera.data.shift_y = "PANO", "EQUIRECTANGULAR", 0
camera.data.clip_start, camera.data.clip_end = .05, 12000
camera.rotation_euler = (math.pi / 2, 0, math.atan2(SIGHT[1], SIGHT[0]) - math.pi / 2)  # the middle of the image looks at the temple


def eye_at(s):
    """Where the eyes are when walking past this place: the ground, evened out over a few steps."""
    steps = np.linspace(s - 1.2, s + 1.2, 13)
    return ORIGIN + np.array([*(SIGHT * s + RIGHT * path_t(s)), on_ground(steps[:, None] * SIGHT + path_t(steps)[:, None] * RIGHT)[:, 2].mean() + 1.65])


WALK.mkdir(parents=True, exist_ok=True)
scene.view_settings.view_transform, scene.view_settings.look, scene.view_settings.exposure = "AgX", "AgX - Medium High Contrast", 1.75
scene.render.resolution_x, scene.render.resolution_y = (2048, 1024) if DRAFT else (4096, 2048)
scene.cycles.samples, scene.cycles.max_bounces, scene.cycles.transparent_max_bounces = 10 if DRAFT else 64, 5, 12
scene.cycles.use_denoising, scene.cycles.denoising_use_gpu = True, "--gpu" in sys.argv
scene.cycles.sample_clamp_indirect = 3
scene.render.film_transparent, scene.render.use_persistent_data = False, True
scene.render.image_settings.file_format, scene.render.image_settings.quality, scene.render.image_settings.color_mode = "JPEG", 95, "RGB"
count = round((END - START) / 1.2 * 24)
for k in ONLY or range(1, count + 1):
    camera.location = eye_at(START + (END - START) * (k - 1) / (count - 1))
    scene.render.filepath = str(WALK / f"walk-{k:04d}.jpg")
    started = time.time()
    bpy.ops.render.render(write_still=True)
    print(f"frame {k} of {count} rendered in {time.time() - started:.1f} s", flush=True)
print("DONE", WALK)
