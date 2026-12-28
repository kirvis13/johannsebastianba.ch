"""Renders the square in front of Herod's palace for stops 8 and 9 of the /map page (Matthew 27:11-31).

Early morning at the start of April, about two hours after sunrise: sun in the east, 25 degrees high.
The site, the size of the square and the three towers come from the city model of render-map.py. Hardly
anything of the palace itself is left. After Josephus (War 2.301, 5.156-183): a judgment seat in front of
the palace, a wall of 30 cubits with towers at equal distances, porticoes, gardens, white stone. The
drafted masonry, the stone table and the stone jars follow finds elsewhere in Herodian Jerusalem.
The gate, the platform and everything on it are an artist's impression. There are no figures.

Scanned surfaces and the photographed sky come from Poly Haven (polyhaven.com, CC0) and are downloaded once.

Usage: pip install bpy rasterio scipy pillow shapely
       python3 scripts/render-praetorium.py [--draft]
"""
import importlib
import math
import sys
from pathlib import Path

import bpy
import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter

sys.path.insert(0, str(Path(__file__).resolve().parent))
city = importlib.import_module("render-map")
kit = importlib.import_module("scene_kit")
from scene_kit import (LIMESTONE, WHITE, Mesh, ashlar, box, column, lathe, leafy, masonry, merlons,  # noqa: E402
                       moulding, nodes_of, rng, shift_down, tube, worn)

DRAFT = "--draft" in sys.argv
SIZE, SAMPLES = ((960, 540), 24) if DRAFT else ((1920, 1080), 96)
OUT = city.texture.parent.parent / "draft-praetorium.webp" if DRAFT else city.OUT / "scene-praetorium.webp"
scene = city.scene
# Local axes in metres: x = 0 on the outer face of the palace wall (east is positive), y = 0 in the gate, z = 0 on the paving
ORIGIN = np.array([*city.NODE["palaceGate"], city.sq_z + .4])
kit.origin[:] = ORIGIN
WALL_TOP = 9.0  # some 14 m above the palace ground, which lies lower than the square

for old in [o for o in bpy.data.objects if o.name.startswith("set-")]:
    bpy.data.objects.remove(old, do_unlink=True)
bpy.data.orphans_purge(do_recursive=True)


# --- Clear the simple map model around the square -----------------------------------------------
if "praetorium" not in scene:
    shift_down("monuments", -112, 70, -145, 176, 500)
    shift_down("terrain", -100, 70, -140, 132, 6)
    shift_down("houses", -5, 16, 60, 150, 500)  # plain blocks of the map model, right against the palace wall
    scene["praetorium"] = True
for name in ("garden", "water"):
    bpy.data.objects[name].hide_render = True


# --- Materials ----------------------------------------------------------------------------------
stone = worn("set-stone", bump=1.1, streaks=.55, splash=.75, grain=.6,
             scanned=(("worn_rock_natural_01", 1.6, .9, .035), ("concrete_wall_003", 4.2, .40, .012)))
paving = worn("set-paving", rough=(.42, .85), dirt=.75, streaks=0, bump=.7, grain=.6,
              scanned=(("sandstone_cracks", 2.0, .85, .035), ("concrete_wall_003", 5.0, .30, .006)))
soil = worn("set-soil", (.33, .25, .16), dirt=0, streaks=0, bump=2)
plaster = worn("set-plaster", (.66, .58, .45), bump=.6)
wood = worn("set-wood", (.17, .105, .06), rough=(.5, .8), streaks=.4, bump=.5, dirt=.4, scanned=(("wood_planks_dirt", 1.7, 1, .02),))
bronze = worn("set-bronze", (.52, .33, .13), rough=(.22, .42), bump=.15, dirt=.3, streaks=0, metallic=1)
tiles = worn("set-tiles", (.46, .20, .11), bump=.8)


def cloth(name, colour):
    mat, n, link, shader = nodes_of(name)
    shader.inputs["Base Color"].default_value, shader.inputs["Roughness"].default_value = (*colour, 1), .9
    shader.inputs["Sheen Weight"].default_value = .3
    return mat


linen, scarlet = cloth("set-linen", (.80, .76, .67)), cloth("set-scarlet", (.27, .022, .024))


palm_leaf, cypress_leaf = leafy("set-palm", (.10, .13, .045), (.20, .24, .05)), leafy("set-cypress", (.030, .048, .018), (.04, .07, .02))


# --- Paving: large worn slabs, no two alike -----------------------------------------------------
EYE = np.array([16.6, -4.8, 1.95])


def slabs(rects, res, mesh):
    s = np.linspace(-1, 1, res)
    s = np.sign(s) * np.abs(s) ** .45
    gu, gv = np.meshgrid(s, s)
    index = np.arange(res * res).reshape(res, res)
    quads = np.stack([index[:-1, :-1], index[:-1, 1:], index[1:, 1:], index[1:, :-1]], -1).reshape(-1, 4)
    for x0, x1, y0, y1 in rects:
        gap = rng.uniform(.008, .022, 4)
        x0, x1, y0, y1 = x0 + gap[0], x1 - gap[1], y0 + gap[2], y1 - gap[3]
        hx, hy = (x1 - x0) / 2, (y1 - y0) / 2
        x, y = (x0 + x1) / 2 + gu * hx, (y0 + y1) / 2 + gv * hy
        edge = np.minimum((1 - np.abs(gu)) * hx, (1 - np.abs(gv)) * hy)
        corner = np.hypot((1 - np.abs(gu)) * hx, (1 - np.abs(gv)) * hy)
        chip = np.clip(city.noise(x, y, .16, 51) - .5, 0, 1) * np.exp(-edge / .05) * .035
        z = -.050 * np.exp(-edge / rng.uniform(.012, .022)) - .022 * np.exp(-corner / .06) - chip
        z += rng.normal(0, .006) + gu * rng.normal(0, .004) + gv * rng.normal(0, .004)
        z += .006 * city.noise(x, y, .8, 52) + .0025 * city.noise(x, y, .22, 53) - .012 * np.exp(-((gu ** 2 + gv ** 2) / .7)) * rng.random()
        wobble = .012 * np.exp(-edge / .08)
        x, y = x + wobble * city.noise(y, x, .35, 54), y + wobble * city.noise(x, y, .35, 55)
        tone = LIMESTONE * np.array([.93, .94, .97]) * rng.normal(.97, .085) * (1 + rng.normal(0, .025, 3))
        mesh.add(np.stack([x, y, z], -1), quads, tone)


rects, x = [], .0
while x < 66:
    wide, y = rng.uniform(.75, 1.45), -45 - rng.uniform(0, 2)
    while y < 64:
        long = wide * rng.uniform(.9, 2.1)
        rects.append((x, x + wide, y, y + long))
        y += long
    x += wide
rects = np.array(rects)
middle = np.c_[rects[:, :2].mean(1), rects[:, 2:].mean(1)]
far = np.hypot(*(middle - EYE[:2]).T)
floor = Mesh()
slabs(rects[far < 9], 22 if DRAFT else 48, floor)
slabs(rects[(far >= 9) & (far < 26)], 16, floor)
slabs(rects[far >= 26], 8, floor)
floor.build("paving", paving, smooth=True)
base = Mesh()
box(base, -.5, 72, -60, 150, -3, -.028)
box(base, -100, -.5, -60, 130, -3, .25)
base.build("soil", soil)

# --- Palace wall, turrets and gate ----------------------------------------------------------------
wall, trim = Mesh(), Mesh()
GATE = 5.2  # half the width of the gate block
for y0, y1 in ((-45, -GATE), (GATE, 128)):
    masonry(wall, -3, 0, y0, y1, 0, WALL_TOP - .5, "E")
    box(trim, -3.1, .14, y0, y1, -.1, .42, LIMESTONE * .92, .05)
    for a in np.arange(y0, y1 - 1, 2.2):
        box(trim, -3.1, .20, a, min(a + 2.19, y1), WALL_TOP - .5, WALL_TOP - .22, LIMESTONE * rng.normal(1, .05), .03)
        box(trim, -2.9, .08, a, min(a + 2.19, y1), WALL_TOP - .22, WALL_TOP + .1, LIMESTONE * rng.normal(1.03, .05), .06)


for y in (-23, 26, 75, 124):  # turrets at equal distances
    masonry(wall, -5, 1.7, y - 3.5, y + 3.5, 0, 12.2)
    top = moulding(trim, -5, 1.7, y - 3.5, y + 3.5, 12.2, ((.16, .06), (.20, .18), (.14, .28)))
    merlons(trim, -5, 1.7, y - 3.5, y + 3.5, top)

DEEP, DOOR, HIGH = 1.3, 2.1, 6.3  # the gate block stands forward of the wall
for a, b in ((-GATE, -DOOR), (DOOR, GATE)):
    masonry(wall, -3.4, DEEP, a, b, 0, 8.6, "ESN", colour=WHITE, course=.86, boss=.006)
box(wall, -3.4, DEEP, -DOOR - .3, DOOR + .3, HIGH, HIGH + .95, WHITE, .03)  # lintel, one stone
masonry(wall, -3.4, DEEP - .02, -DOOR, DOOR, HIGH + .95, 8.6, "E", colour=WHITE, course=.68, boss=.004)
for side in (-1, 1):
    for y in (DOOR + .72, DOOR + 2.35):
        box(trim, DEEP, DEEP + 1.0, side * y - .62, side * y + .62, 0, .75, WHITE, .03)
        column(trim, DEEP + .48, side * y, .75, 7.35, .42)
    edge = sorted((side * (DOOR + .02), side * (DOOR - .24)))
    box(trim, DEEP - .5, DEEP + .10, *edge, .2, HIGH - .02, WHITE * 1.03, .02)  # door frame
box(trim, DEEP - .5, DEEP + .10, -DOOR + .24, DOOR - .24, HIGH - .26, HIGH - .02, WHITE * 1.03, .02)
z = 8.1
box(trim, DEEP - .2, DEEP + 1.02, -GATE, GATE, z, z + .52, WHITE, .02)
box(trim, DEEP - .2, DEEP + 1.08, -GATE - .05, GATE + .05, z + .52, z + .62, WHITE, .01)
box(trim, DEEP - .2, DEEP + .98, -GATE, GATE, z + .62, z + 1.32, WHITE * .97, .01)
for y in np.arange(-GATE + .30, GATE, .92):  # Doric frieze, as found in the houses of the Upper City
    for k in (-1, 0, 1):
        box(trim, DEEP + .9, DEEP + 1.05, y + k * .125 - .045, y + k * .125 + .045, z + .64, z + 1.30, WHITE * 1.02, .015)
    box(trim, DEEP + .9, DEEP + 1.10, y - .20, y + .20, z + .47, z + .52, WHITE, .01)
top = moulding(trim, -3.4, DEEP + .95, -GATE, GATE, z + 1.32, ((.12, .10), (.10, .20), (.26, .48), (.10, .56), (.12, .62)), WHITE)
masonry(wall, -3.0, DEEP + .55, -GATE + .2, GATE - .2, top, top + 1.5, "ESN", colour=WHITE, course=.75, boss=.004)
moulding(trim, -3.0, DEEP + .55, -GATE + .2, GATE - .2, top + 1.5, ((.12, .08), (.16, .18)), WHITE)
for k in range(2):
    box(trim, DEEP - .4, DEEP + 1.15 + .38 * (2 - k), -DOOR - .3 - .38 * (1 - k), DOOR + .3 + .38 * (1 - k), .14 * k - .05, .14 * (k + 1), LIMESTONE * 1.02, .025)
box(trim, -3.6, DEEP - .3, -DOOR, DOOR, -.1, .27, LIMESTONE * .9)

doors, studs = Mesh(), Mesh()
for side in (-1, 1):  # both leaves stand open, against the sides of the passage
    y = side * (DOOR - .13)
    for k in range(6):
        box(doors, -2.35 + k * .33, -2.02 + k * .33 - .008, y - .05, y + .05, .32, HIGH - .15, bevel=.008)
    for h in (.9, 2.4, 3.9, 5.4):
        box(studs, -2.35, -.37, y - .075, y + .075, h, h + .13, bevel=.01)
        for k in range(6):
            lathe(studs, (-2.18 + k * .33, y - side * .07, h + .30), [(.05, -.05), (.05, .05), (.0, .06)], 10)
doors.build("doors", wood)
studs.build("studs", bronze)

# Court behind the gate: portico and garden
court = Mesh()
for y in np.arange(-24, 24.1, 3):
    column(court, -17, y, .5, 6, .42)
box(court, -26, -16.2, -27, 27, .25, .5, WHITE * .95, .04)
box(court, -17.5, -16.5, -26, 26, 6.5, 7.4, WHITE, .03)
box(court, -17.6, -16.2, -26, 26, 7.4, 7.65, WHITE, .03)
masonry(court, -27, -24, -26, 26, .5, 8, "E", colour=WHITE, boss=.004)
court.build("court", stone)
roof = Mesh()
for y in np.arange(-26, 26, .34):  # pan and cover tiles
    tube(roof, [(-16.1, y, 7.75), (-24.5, y, 9.9)], .10, 8)
roof.add([(-16.1, -26, 7.7), (-16.1, 26, 7.7), (-24.5, 26, 9.85), (-24.5, -26, 9.85)], [[0, 1, 2, 3]])
roof.build("roof", tiles)

kit.herod_towers(wall, trim)

# --- The judgment seat --------------------------------------------------------------------------
BX0, BX1, BY0, BY1, BZ = 5.0, 10.6, 4.6, 10.6, 1.05
t = moulding(trim, BX0, BX1, BY0, BY1, -.05, ((.24, .16), (.08, .10), (.07, .05)), WHITE)
masonry(wall, BX0, BX1, BY0, BY1, t, BZ - .30, "ESN", colour=WHITE, course=.86, boss=.004)
moulding(trim, BX0, BX1, BY0, BY1, BZ - .30, ((.07, .05), (.08, .12)), WHITE)
for x in np.arange(BX0 - .14, BX1, 1.27):
    for y in np.arange(BY0 - .14, BY1, 1.18):
        box(trim, x, min(x + 1.262, BX1 + .16), y, min(y + 1.172, BY1 + .16), BZ - .15, BZ + rng.normal(0, .002), WHITE * rng.normal(1, .05), .012)
for k in range(6):  # steps on the south side, next to the gate
    box(trim, 5.5, 8.1, BY0 - .16 - .32 * (6 - k), BY0 - .1, (BZ / 6) * k - .05, (BZ / 6) * (k + 1) - (.004 if k == 5 else 0), WHITE * rng.normal(1, .04), .02)
box(trim, 5.6, 8.9, 6.6, 9.9, BZ, BZ + .19, WHITE * 1.02, .02)
Z = BZ + .19

seat, pads, metal = Mesh(), Mesh(), Mesh()
cx, cy = 7.0, 8.25
for x in (cx - .24, cx + .24):  # folding chair of a Roman magistrate: two crossed pairs of curved legs
    for side in (-1, 1):
        t = np.linspace(0, 1, 18)
        tube(seat, np.c_[np.full(18, x), cy + side * (.36 - .72 * t + .13 * np.sin(2 * math.pi * t)), Z + .03 + .50 * t], .034 - .008 * np.sin(math.pi * t), 12)
    lathe(metal, (x, cy, Z + .28), [(0, -.05), (.05, -.05), (.05, .05), (0, .05)], 16)
    tube(seat, [(x, cy - .40, Z + .54), (x, cy, Z + .54), (x, cy + .40, Z + .54)], .034, 12)
for y in (cy - .38, cy + .38):
    tube(seat, [(cx - .30, y, Z + .54), (cx, y, Z + .54), (cx + .30, y, Z + .54)], .030, 12)
u, v = np.meshgrid(np.linspace(-1, 1, 25), np.linspace(-1, 1, 25))
index = np.arange(625).reshape(25, 25)
sheet = np.stack([index[:-1, :-1], index[:-1, 1:], index[1:, 1:], index[1:, :-1]], -1).reshape(-1, 4)
puff = (1 - u ** 6) * (1 - v ** 6)
for sign in (1, -1):
    pads.add(np.stack([cx + u * .30, cy + v * .40, Z + .60 + sign * .055 * puff ** .5 - (.02 * (1 - v ** 2))], -1), sheet)
run_u, run_v = np.meshgrid(np.linspace(0, 1, 60), np.linspace(-1, 1, 25))  # a red runner over the dais and its edge
index = np.arange(1500).reshape(25, 60)
runner = np.stack([index[:-1, :-1], index[:-1, 1:], index[1:, 1:], index[1:, :-1]], -1).reshape(-1, 4)
x = 5.8 + run_u * 4.0
drop = np.clip((x - 8.91) / .07, 0, 1)
pads.add(np.stack([x, cy + run_v * .62 + .012 * np.sin(x * 5), Z + .012 - .19 * drop + .006 * city.noise(x, run_v, .4, 60)], -1), runner)
seat.build("chair", bronze, smooth=True)
pads.build("cushion", scarlet, smooth=True)

tx, ty = 7.5, 5.9  # stone table with one leg, a bronze basin, a jug and a towel: Matthew 27:24
box(trim, tx - .27, tx + .27, ty - .46, ty + .46, BZ + .72, BZ + .80, WHITE * 1.03, .012)
lathe(trim, (tx, ty, BZ), [(.24, 0), (.24, .07), (.18, .10), (.125, .15), (.115, .55), (.16, .64), (.20, .72)], tint=WHITE)
lathe(metal, (tx, ty + .14, BZ + .80), [(.10, 0), (.10, .02), (.07, .035), (.16, .07), (.215, .125), (.225, .13), (.205, .122), (.15, .075), (0, .055)], 48)
lathe(metal, (tx + .02, ty - .24, BZ + .80), [(.05, 0), (.055, .015), (.04, .03), (.085, .10), (.09, .15), (.06, .21), (.032, .25), (.030, .29), (.055, .33), (.048, .33), (.024, .28)], 36)
handle = np.linspace(0, math.pi, 12)
tube(metal, np.c_[np.full(12, tx + .02), ty - .24 - .05 - .075 * np.sin(handle), BZ + 1.02 + .085 * np.cos(handle) + .015], .009, 8)
metal.build("bronzes", bronze, smooth=True)
hang_u, hang_v = np.meshgrid(np.linspace(0, 1, 60), np.linspace(-1, 1, 25))
s = hang_u * .82
over = np.clip(s - .30, 0, 1)
fold = .016 * np.sin(hang_v * 9 + 1.5 * hang_u) * np.clip(over * 6, 0, 1)
towel = Mesh()
towel.add(np.stack([tx + .02 + np.minimum(s, .27) + .018 * (over > 0) + fold, ty + .36 + hang_v * .085 * (1 - .15 * over), BZ + .81 - over + .004 * np.sin(hang_v * 7)], -1), runner)
towel.build("towel", linen, smooth=True)

# Large stone jars and a bench by the wall
jar = [(.17, 0), (.20, .03), (.15, .08), (.13, .13), (.24, .24), (.31, .40), (.33, .56), (.31, .68), (.335, .70), (.335, .75), (.29, .75), (.27, .60), (0, .55)]
for x, y, k in ((.75, 12.2, 1.05), (.8, 13.2, .9), (.75, 14.1, 1.0)):
    lathe(trim, (x, y, 0), np.array(jar) * k, 48, WHITE * rng.normal(.97, .03))
for y in (20.2, 21.6):
    box(trim, .45, .8, y - .12, y + .12, 0, .42, LIMESTONE, .02)
box(trim, .32, .95, 19.8, 22.0, .42, .56, LIMESTONE * 1.05, .02)

wall.build("wall", stone)
trim_object = trim.build("trim", stone)


# --- Date palms and cypresses ---------------------------------------------------------------------
def palm(x, y, z, tall):
    trunk, leaves = Mesh(), Mesh()
    t = np.linspace(0, 1, 70)
    lean = rng.normal(0, .05, 2) * tall
    spine = np.c_[x + lean[0] * t ** 2, y + lean[1] * t ** 2, z + t * tall]
    tube(trunk, spine, .21 * (1 - .18 * t) + .025 * (np.arange(70) % 2), 14)
    trunk.build(f"palm-trunk-{x:.0f}-{y:.0f}", wood)
    crown = spine[-1]
    for k in range(70):
        a, rise = k * 2.39996, 1.25 - 2.0 * (k / 70) ** .8
        s = np.linspace(0, 1, 46)
        length = rng.uniform(2.9, 3.8)
        droop = rise - s * rng.uniform(1.0, 1.5)
        run = np.cumsum(np.cos(droop)) / 46 * length
        path = np.c_[crown[0] + math.cos(a) * run, crown[1] + math.sin(a) * run, crown[2] + np.cumsum(np.sin(droop)) / 46 * length]
        tube(leaves, path[::5], np.linspace(.022, .005, len(path[::5])), 5)
        d = np.gradient(path, axis=0)
        d /= np.linalg.norm(d, axis=1)[:, None]
        across = np.cross(d, [0, 0, 1.])
        across /= np.linalg.norm(across, axis=1)[:, None]
        up = np.cross(across, d)
        for side in (-1, 1):
            for shift in (0, .5):
                root = path[4:-1] + (path[5:] - path[4:-1]) * shift
                m = len(root)
                size = (.42 * np.sin(np.linspace(.35, 2.9, m)) + .07)[:, None] * rng.uniform(.85, 1.1, (m, 1))
                way = across[4:-1] * side * .82 + d[4:-1] * .55 + up[4:-1] * .28 + rng.normal(0, .07, (m, 3))
                wide = d[4:-1] * .014
                quad = np.stack([root - wide, root + wide, root + way * size + [0, 0, -.03] + wide * .1, root + way * size + [0, 0, -.03] - wide * .1], 1)
                leaves.add(quad, np.arange(m * 4).reshape(-1, 4))
    leaves.build(f"palm-leaves-{x:.0f}-{y:.0f}", palm_leaf)


def cypress(x, y, z, tall):
    n = 16000 if DRAFT else 45000
    h, a = rng.beta(1.3, 1.6, n), rng.uniform(0, 2 * math.pi, n)
    r = 1.15 * (1 - h) ** .7 * np.clip(h * 9, .3, 1) * (.8 + .22 * np.sin(a * 5 + h * 30)) * rng.uniform(.35, 1, n) ** .4 * tall / 11
    c = np.c_[x + np.cos(a) * r, y + np.sin(a) * r, z + .4 + h * tall]
    up = np.c_[np.cos(a) * .35, np.sin(a) * .35, np.ones(n)] + rng.normal(0, .25, (n, 3))
    side = np.cross(up, rng.normal(0, 1, (n, 3)))
    side *= .035 / np.linalg.norm(side, axis=1)[:, None]
    leaves = Mesh()
    leaves.add(np.stack([c - side, c + side, c + up * .20 + side * .2, c + up * .20 - side * .2], 1), np.arange(n * 4).reshape(-1, 4))
    leaves.build(f"cypress-{x:.0f}-{y:.0f}", cypress_leaf)


for x, y, tall in ((-8, 14.5, 14.5), (-10.5, 19.5, 17), (-12, -4, 7), (-13, 47, 15), (21.5, 0, 14)):  # the last one only throws its shadow
    palm(x, y, 0, tall)
for x, y, tall in ((-7, 37, 15), (-7, 40.5, 13.5), (-7, 60, 14), (-7, 64, 13)):
    cypress(x, y, 0, tall)

# Houses behind the camera, only there for the morning shadow they throw over the square
shade, y = Mesh(), -60.
while y < 70:
    wide = rng.uniform(5, 11)
    box(shade, 31, 40, y, y + wide - rng.choice([0, 0, 1.6]), 0, rng.uniform(7.9, 9.3))
    y += wide
shade.build("shade", plaster)

# Weeds and dry leaves in the joints
weeds = Mesh()
pick = rng.choice(len(rects), 420, p=1 / (far + 3) ** 1.5 / (1 / (far + 3) ** 1.5).sum())
for x0, _, y0, y1 in rects[pick]:
    root = np.array([x0 + rng.normal(0, .012), rng.uniform(y0, y1), -.03])
    m = rng.integers(5, 16)
    base_ = root + rng.normal(0, 1, (m, 3)) * [.012, .05, 0]
    tip = base_ + np.c_[rng.normal(0, .04, (m, 2)), rng.uniform(.03, .10, m)]
    side = np.c_[rng.normal(0, .003, (m, 2)), np.zeros(m)]
    weeds.add(np.stack([base_ - side, base_ + side, tip + side * .2, tip - side * .2], 1), np.arange(m * 4).reshape(-1, 4))
weeds.build("weeds", palm_leaf)

# --- Morning light and camera ---------------------------------------------------------------------
azimuth, altitude = math.radians(100), math.radians(25)
sun = city.sun
sun.rotation_euler = (math.pi / 2 - altitude, 0, math.pi - azimuth)
sun.data.energy, sun.data.angle, sun.data.color = 6.2, math.radians(.53), (1, .83, .62)
kit.photographed_sky("kloofendal_48d_partly_cloudy_puresky", azimuth, light=.30, backdrop=.46)

camera = city.camera
camera.data.type, camera.data.lens, camera.data.clip_start, camera.data.clip_end = "PERSP", 25, .1, 9000
camera.location = ORIGIN + EYE
camera.rotation_euler = (math.pi / 2, 0, -math.radians(317))  # level camera, so upright lines stay upright
camera.data.shift_y = .105
scene.render.resolution_x, scene.render.resolution_y = SIZE
scene.cycles.samples, scene.cycles.max_bounces, scene.cycles.use_denoising = SAMPLES, 6, True
scene.render.film_transparent = False
scene.view_settings.view_transform, scene.view_settings.look, scene.view_settings.exposure = "AgX", "AgX - Medium High Contrast", 0
scene.render.image_settings.color_mode = "RGB"
scene.render.filepath = str(city.texture.parent / "scene.png")
bpy.ops.render.render(write_still=True)

image = np.asarray(Image.open(scene.render.filepath).convert("RGB")).astype(float) / 255
h, w = image.shape[:2]
bright = np.clip(image - .78, 0, 1)
image += np.stack([gaussian_filter(bright[..., k], w / 110) for k in range(3)], -1) * .35
yy, xx = np.mgrid[-1:1:h * 1j, -1:1:w * 1j]
image *= (1 - .20 * np.clip(xx ** 2 * .7 + yy ** 2 * .6 - .3, 0, 1))[..., None]
image += rng.normal(0, .007, (h, w, 1))
Image.fromarray((np.clip(image, 0, 1) * 255).astype("uint8")).save(OUT, quality=84, method=6)
print(OUT, OUT.stat().st_size)
