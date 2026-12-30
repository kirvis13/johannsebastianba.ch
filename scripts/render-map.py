"""Models Jerusalem around the year 30 and renders the images under the /map page.

Orthographic, straight from above, so the SVG routes in PassionMap.jsx line up with the pixels.
Terrain: Copernicus DEM GLO-30 (present-day surface, smoothed), corrected in and around the Old City with the
heights of the Ordnance Survey of 1865 (heights-1865.json). Neither is the ground of the year 30. Monuments: schematic volumes,
position and wall course estimated. Houses, gardens and trees: random fill, an artist's impression.
The second wall is deliberately not modelled: its course is unknown (the page draws it dashed).

Walls, gates, streets and routes come from src/data/cityPlan.json, shared with the page. The script
stops if a route would run through a house or cross a wall anywhere but at a gate.

Extents must match TERRAIN and DETAIL_RENDERS in src/data/passionMap.js.
Usage: pip install bpy rasterio scipy pillow shapely
       python3 scripts/render-map.py [terrain|city|golgotha ...] [--draft|--check]
"""
import json
import math
import sys
import tempfile
from pathlib import Path

import bpy
import numpy as np
import rasterio
from PIL import Image, ImageDraw
from rasterio.windows import from_bounds
from scipy.interpolate import RBFInterpolator
from scipy.ndimage import distance_transform_edt, gaussian_filter, map_coordinates
from scipy.spatial import cKDTree
from shapely.geometry import LineString, Point, Polygon
from shapely.ops import unary_union
from shapely.prepared import prep

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "public/images/map"
WEST, EAST, SOUTH, NORTH = 35.195, 35.290, 31.745, 31.808
# name: (west, east, south, north, metres per pixel, edge feather in metres)
RENDERS = {
    "terrain": (WEST, EAST, SOUTH, NORTH, 4, 0),
    "city": (35.2235, 35.2445, 31.7660, 31.7855, 0.8, 90),
    "golgotha": (35.2274, 35.2326, 31.7763, 31.7805, 0.35, 25),
}
DRAFT = "--draft" in sys.argv
# Imported by the scripts for the scene images: only build the model
WANTED = ([a for a in sys.argv[1:] if not a.startswith("-")] or list(RENDERS)) if __name__ == "__main__" else []
KX, KY = 111320 * math.cos(math.radians(31.775)), 110900
BASE = 600  # metres above sea level that become z = 0
rng = np.random.default_rng(244)


def P(lon, lat):
    return np.array([(lon - WEST) * KX, -(NORTH - lat) * KY])


# --- Layout -----------------------------------------------------------------------------------
PLAN = json.loads((ROOT / "src/data/cityPlan.json").read_text())
NODE = {name: P(*at) for name, at in PLAN["nodes"].items()}
FIRST_WALL, SECOND_WALL, MOUNT, ANTONIA, PALACE, POOL, QUARRY, SQUARE = (
    [P(*c) for c in PLAN[key]]
    for key in ("firstWall", "secondWall", "templeMount", "antonia", "palace", "pool", "quarry", "square"))
# Rounded, slightly irregular outline instead of the schematic hexagon
QUARRY_AREA = Polygon(QUARRY).buffer(-28).buffer(34)
GOLGOTHA, TOMB, BETHANY, GETHSEMANE = (NODE[n] for n in ("golgotha", "tomb", "bethany", "gethsemane"))
GATES = [NODE[n] for n in PLAN["gates"]]
STREETS = [([NODE[n] for n in s["nodes"]], s["width"], s["evidence"]) for s in PLAN["streets"]]
ROUTES = {name: LineString([NODE[n] for n in nodes]) for name, nodes in PLAN["routes"].items()}
ROADS = [[NODE[n] for n in road] for road in PLAN["roads"]] + [[P(*c) for c in road] for road in PLAN["countryRoads"]]

# --- Terrain ----------------------------------------------------------------------------------
STEP = 5
W, H = (EAST - WEST) * KX, (NORTH - SOUTH) * KY
nx, ny = round(W / STEP) + 1, round(H / STEP) + 1
gx, gy = np.meshgrid(np.linspace(0, W, nx), np.linspace(0, -H, ny))
URL = ("/vsicurl/https://copernicus-dem-30m.s3.amazonaws.com/"
       "Copernicus_DSM_COG_10_N31_00_E035_00_DEM/Copernicus_DSM_COG_10_N31_00_E035_00_DEM.tif")
with rasterio.open(URL) as src:
    window = from_bounds(WEST - .005, SOUTH - .005, EAST + .005, NORTH + .005, src.transform).round_offsets().round_lengths()
    dem = src.read(1, window=window).astype(float)
    inverse = ~src.window_transform(window)
col, row = inverse * (gx / KX + WEST, gy / KY + NORTH)
z = map_coordinates(gaussian_filter(dem, 0.9), [row - .5, col - .5], order=3, mode="nearest") - BASE
z = gaussian_filter(z, 20 / STEP)
# The satellite sees the roofs of the Old City. The survey of 1865 measured the streets, about 6 m lower:
# apply the smoothed difference where there are measurements and let it fade out beyond them.
SURVEY = np.array([[*P(lon, lat), feet * .3048 - BASE]
                   for lon, lat, feet in json.loads((ROOT / "scripts/heights-1865.json").read_text())["points"]])
missing = SURVEY[:, 2] - map_coordinates(z, [-SURVEY[:, 1] / STEP, SURVEY[:, 0] / STEP], order=1)
coarse = np.c_[gx[::5, ::5].ravel(), gy[::5, ::5].ravel()]
away = cKDTree(SURVEY[:, :2]).query(coarse)[0]
fade = np.clip((330 - away) / 240, 0, 1)
shift_ = np.zeros(len(coarse))
shift_[fade > 0] = RBFInterpolator(SURVEY[:, :2] / 100, missing, smoothing=.5)(coarse[fade > 0] / 100).clip(missing.min(), missing.max())
shift_ = (shift_ * fade * fade * (3 - 2 * fade)).reshape(gx[::5, ::5].shape)
z += map_coordinates(shift_, [-gy / STEP / 5, gx / STEP / 5], order=1, mode="nearest")


def fbm(shape, scales, seed):
    r = np.random.default_rng(seed)
    total = np.zeros(shape)
    for scale, weight in scales:
        small = r.normal(size=(max(4, int(shape[0] / scale) + 4), max(4, int(shape[1] / scale) + 4)))
        yy, xx = np.mgrid[0:shape[0], 0:shape[1]] / scale
        total += weight * map_coordinates(small, [yy + 1, xx + 1], order=3)
    return total / math.sqrt(sum(w * w for _, w in scales))


def raster(polygon, shape, step):
    image = Image.new("L", (shape[1], shape[0]))
    ImageDraw.Draw(image).polygon([(p[0] / step, -p[1] / step) for p in polygon], fill=1)
    return np.array(image).astype(bool)


z += fbm(z.shape, [(14, .5), (6, .35)], 1) * .8
MOUNT_Z = 738 - BASE  # the courtyard is at 736-741 m on the survey of 1865
mount_mask = raster(MOUNT, z.shape, STEP)
z[mount_mask] = np.minimum(z[mount_mask], MOUNT_Z - 4)
for level, drop in ((PALACE, 0), (POOL, 6)):  # levelled palace terrace, excavated pool
    area = raster(level, z.shape, STEP)
    z[area] = np.median(z[area]) - drop


# Old quarry: rectangular cuts going down in steps, with the rock of Golgotha left standing in it as the end of
# a tongue of land from the south-west. Measured (H. Siegel, dissertation Wuppertal, on the Holy Sepulchre): the
# rock under the rotunda just below 753.8 m, some 7 m lower east of Calvary, 739-740 m in the shaft and the cistern
# further east. The outline of the quarry, the top of the rock and everything in between are estimates.
QUARRY_FLOOR = ((-30, -22, 14, 30, 55), (753.6, 753.6, 747, 744, 739.5))  # metres to the south-east of the rock: height
ROCK_TOP, TONGUE_TOP, BED = 760 - BASE, 757 - BASE, 1.45  # BED = thickness of the limestone layers in the rock
qx0, qy0, qx1, qy1 = QUARRY_AREA.buffer(22).bounds
lattice = np.random.default_rng(33).normal(size=(64, 64))
dug = np.array([[QUARRY_AREA.exterior.distance(Point(x, y)) * (1 if QUARRY_AREA.contains(Point(x, y)) else -1)
                 for x in np.arange(qx0, qx1 + 2, 2)] for y in np.arange(qy0, qy1 + 2, 2)])


def noise(x, y, scale, seed):
    """Smooth noise at any position, so every mesh and texture sees the same shapes."""
    return map_coordinates(lattice, [y / scale + 7.3 * seed, x / scale + 11.9 * seed], order=3, mode="grid-wrap")


CUT_LONG, CUT_WIDE, CUT_TURN = 7.5, 5.2, math.radians(-13)  # the quarry was cut in blocks: size and direction


def quarry_block(row_, col_):
    """One block of the quarry: its middle, how far it was dug out (0 to 1) and down to what height."""
    chance = lattice[row_.astype(int) % 64, col_.astype(int) % 64]
    cu, cv = (col_ + .5) * CUT_LONG - lattice[row_.astype(int) % 64, 5] * 3, (row_ + .5) * CUT_WIDE
    bx, by = cu * math.cos(CUT_TURN) - cv * math.sin(CUT_TURN), cu * math.sin(CUT_TURN) + cv * math.cos(CUT_TURN)
    inside = map_coordinates(dug, [(by - qy0) / 2, (bx - qx0) / 2], order=1, mode="nearest")
    across = (bx - GOLGOTHA[0]) * math.cos(math.radians(30)) - (by - GOLGOTHA[1]) * math.sin(math.radians(30))
    bench = np.round((np.interp(across, *QUARRY_FLOOR) + .3 * chance) / 1.1) * 1.1 - BASE + .12 * chance
    return bx, by, np.clip(np.round((inside + 2.5 * chance) / 4), 0, 4) / 4, bench


def quarry_relief(x, y):
    """Height of the quarry and the rock relative to the original hillside, 0 outside the quarry."""
    x, y = np.asarray(x, float), np.asarray(y, float)
    out = np.zeros(x.shape)
    near_ = (x > qx0) & (x < qx1) & (y > qy0) & (y < qy1)
    x, y = x[near_], y[near_]
    wx, wy = x + .16 * noise(x, y, 2.6, 1), y + .16 * noise(x, y, 2.6, 3)
    u_, v_ = wx * math.cos(CUT_TURN) + wy * math.sin(CUT_TURN), -wx * math.sin(CUT_TURN) + wy * math.cos(CUT_TURN)
    row_ = np.floor(v_ / CUT_WIDE)
    _, _, level, bench = quarry_block(row_, np.floor((u_ + lattice[row_.astype(int) % 64, 5] * 3) / CUT_LONG))
    ground_ = map_coordinates(hillside, [-y / STEP, x / STEP], order=1, mode="nearest")
    cut = ground_ + level * np.minimum(bench - ground_, 0) + .25 * noise(x, y, 9, 5) * (level > 0)
    # The rock: steep to the north and east, on the south-west side joined to the land outside the quarry
    dx, dy = x - GOLGOTHA[0], y - GOLGOTHA[1]
    rough = 1 + .13 * noise(x, y, 5, 6) + .05 * noise(x, y, 1.7, 7)
    knob = np.clip((1.30 - np.hypot(dx / 9.5, dy / 7.5) * rough) / .62, 0, 1) ** .75
    heading = math.radians(218)
    along, beside = dx * math.cos(heading) + dy * math.sin(heading), -dx * math.sin(heading) + dy * math.cos(heading)
    reach = np.clip(along, 0, None)
    beside = beside + (5 * np.sin(reach / 19) + 7 * noise(x, y, 31, 11)) * np.clip(reach / 25, 0, 1)
    wide = 6 + .13 * reach + 3.5 * noise(x, y, 23, 13) * np.clip(reach / 20, 0, 1)
    ridge = np.clip((1.45 - np.abs(beside) / np.clip(wide, 4.5, None) * rough) / .75, 0, 1) ** .75 * (along > 0)
    crest = TONGUE_TOP + np.clip(reach - 45, 0, None) * .06 + 1.1 * noise(x, y, 13, 12)
    deep = 747 - BASE - 1
    for shape_, top_ in ((ridge, crest), (knob, ROCK_TOP)):
        rise = shape_ * (top_ - deep)
        band_ = rise / BED + .22 * noise(x, y, 6, 8)
        layered = (np.floor(band_) + np.clip((band_ % 1 - .55) / .45, 0, 1)) * BED
        rock_ = deep + .3 * rise + .7 * np.clip(layered, 0, None) + .30 * noise(x, y, 2.2, 9) + .13 * noise(x, y, .7, 10)
        cut = np.where((rise > .05) & (level > 0), np.maximum(cut, rock_), cut)
    out[near_] = cut - ground_
    return out


hillside = z.copy()
z[raster(QUARRY_AREA.buffer(6).exterior.coords, z.shape, STEP)] = 733 - BASE  # hidden below the finer quarry mesh


def height(x, y):
    x, y = np.atleast_1d(np.asarray(x, float)), np.atleast_1d(np.asarray(y, float))
    return map_coordinates(hillside, [-y / STEP, x / STEP], order=1, mode="nearest") + quarry_relief(x, y)


# --- Ground colour, painted at 2 m per pixel --------------------------------------------------
TEX = 2
shape = (round(H / TEX), round(W / TEX))
ty, tx = np.mgrid[0:shape[0], 0:shape[1]] * TEX
tz = height(tx.ravel(), -ty.ravel()).reshape(shape)
sy, sx = np.gradient(gaussian_filter(tz, 4), TEX)
slope = np.hypot(sx, sy)
large, mid, fine = (fbm(shape, s, i) for i, s in enumerate(([(420, 1), (160, .6)], [(60, 1), (25, .7)], [(9, 1), (4, .8), (2, .5)]), 10))


def mix(a, b, k):
    return a + (np.asarray(b) - a) * np.clip(k, 0, 1)[..., None]


seeds = np.array([(x, y) for x in np.arange(0, W, 46) for y in np.arange(0, H, 34)]) + rng.uniform(-17, 17, (math.ceil(W / 46) * math.ceil(H / 34), 2))
near, cell = cKDTree(seeds).query(np.c_[tx.ravel(), ty.ravel()] + np.c_[mid.ravel(), fine.ravel()] * 1.5, k=2, workers=-1)
border = ((near[:, 1] - near[:, 0]).reshape(shape) < 2.6)
CROPS = np.array([(.125, .155, .045), (.165, .185, .055), (.25, .235, .075), (.30, .20, .115), (.36, .255, .15), (.215, .17, .085)])
crop = CROPS[rng.choice(6, len(seeds), p=[.22, .24, .16, .12, .12, .14])] * rng.normal(1, .07, (len(seeds), 1))
wild = np.full((*shape, 3), (.30, .235, .135))
wild = mix(wild, (.155, .165, .06), .55 + .3 * large + .3 * mid)
farmed = np.clip(1.15 + .55 * large - slope * 3.0, 0, 1)
ground = mix(wild, crop[cell[:, 0]].reshape(*shape, 3), farmed * .9)
ground = mix(ground, (.43, .355, .25), border * farmed * .75)                                  # dry-stone field walls
ground = mix(ground, (.44, .36, .25), (slope - .26) * 1.9 + .22 * fine + .10 * mid)          # bare limestone
desert = np.clip((tx - 5600) / 2600 + .15 * large, 0, 1)
ground = mix(ground, (.42, .305, .175), desert * .85)                                             # towards the desert
terrace = np.abs((tz / 3.2 + .08 * mid) % 1 - .5) < .09
ground = mix(ground, (.42, .35, .24), gaussian_filter((terrace & (slope > .10) & (slope < .6)).astype(float), .6) * .65)
city_poly = Polygon(FIRST_WALL)
new_city = Polygon(SECOND_WALL + FIRST_WALL[:3])
city_mask = raster(FIRST_WALL, shape, TEX) | raster(SECOND_WALL + FIRST_WALL[:3], shape, TEX)
ground = mix(ground, (.36, .275, .175), gaussian_filter(city_mask.astype(float), 3) * .92)
q = raster(QUARRY_AREA.exterior.coords, shape, TEX)
ground = mix(ground, (.47, .39, .28), gaussian_filter(q.astype(float), 1.5) * .9)
plots = q & (distance_transform_edt(q) * TEX > 15 + 4 * mid) & (np.hypot(tx - GOLGOTHA[0], -ty - GOLGOTHA[1]) > 19)
bed_seeds = np.argwhere(q)[rng.choice(q.sum(), 70, replace=False)]
bed = np.zeros(shape, bool)
qi = np.argwhere(q)
bed_near, _ = cKDTree(bed_seeds).query(qi, k=2)
bed[tuple(qi.T)] = bed_near[:, 1] - bed_near[:, 0] > 1.3
ground = mix(ground, (.15, .155, .05), (plots & bed) * (.8 + .15 * mid))
roads = Image.new("L", (shape[1], shape[0]))
for road in ROADS:
    ImageDraw.Draw(roads).line([(p[0] / TEX, -p[1] / TEX) for p in np.array(LineString(road).segmentize(20).coords)], fill=255, width=3)
ground = mix(ground, (.47, .37, .24), gaussian_filter(np.array(roads) / 255, .9) * 1.1 * .85)
ground *= (1 + .10 * fine + .05 * mid)[..., None]
srgb = np.clip(ground, 0, 1) ** (1 / 2.2)
texture = Path(tempfile.mkdtemp()) / "ground.png"
Image.fromarray((srgb * 255).astype("uint8")).save(texture)

# --- Blender scene ----------------------------------------------------------------------------
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene


def material(name, colour=None, image=None, attribute=False, rough=.95, noise=0., noise_scale=.4, random=0., metallic=0.):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    n, link = m.node_tree.nodes, m.node_tree.links
    bsdf = next(node for node in n if node.type == "BSDF_PRINCIPLED")
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Metallic"].default_value = metallic
    if image:
        source = n.new("ShaderNodeTexImage")
        source.image = bpy.data.images.load(str(image))
        out = source.outputs["Color"]
    elif attribute:
        source = n.new("ShaderNodeVertexColor")
        source.layer_name = "tint"
        out = source.outputs["Color"]
    else:
        source = n.new("ShaderNodeRGB")
        source.outputs[0].default_value = (*colour, 1)
        out = source.outputs[0]
    if noise or random:
        hsv = n.new("ShaderNodeHueSaturation")
        link.new(out, hsv.inputs["Color"])
        ranged = n.new("ShaderNodeMapRange")
        if random:
            link.new(n.new("ShaderNodeObjectInfo").outputs["Random"], ranged.inputs["Value"])
        else:
            tex = n.new("ShaderNodeTexNoise")
            tex.inputs["Scale"].default_value = noise_scale
            tex.inputs["Detail"].default_value = 6
            link.new(n.new("ShaderNodeNewGeometry").outputs["Position"], tex.inputs["Vector"])
            link.new(tex.outputs[0], ranged.inputs["Value"])
        amount = noise or random
        ranged.inputs["To Min"].default_value, ranged.inputs["To Max"].default_value = 1 - amount, 1 + amount
        link.new(ranged.outputs[0], hsv.inputs["Value"])
        out = hsv.outputs["Color"]
    link.new(out, bsdf.inputs["Base Color"])
    return m


def add_mesh(name, verts, faces, mat, tints=None, uv=None, smooth=False):
    mesh = bpy.data.meshes.new(name)
    faces = np.asarray(faces, dtype=np.int32)
    k = faces.shape[1]
    mesh.vertices.add(len(verts))
    mesh.vertices.foreach_set("co", np.asarray(verts, dtype=np.float32).ravel())
    mesh.loops.add(faces.size)
    mesh.loops.foreach_set("vertex_index", faces.ravel())
    mesh.polygons.add(len(faces))
    mesh.polygons.foreach_set("loop_start", np.arange(0, faces.size, k, dtype=np.int32))
    if uv is not None:
        mesh.uv_layers.new(name="uv").data.foreach_set("uv", np.asarray(uv, dtype=np.float32)[faces.ravel()].ravel())
    if tints is not None:
        rgba = np.c_[np.asarray(tints), np.ones(len(tints))].repeat(k, axis=0)
        mesh.color_attributes.new("tint", "FLOAT_COLOR", "CORNER").data.foreach_set("color", rgba.astype(np.float32).ravel())
    mesh.polygons.foreach_set("use_smooth", np.full(len(faces), smooth))
    mesh.update()
    mesh.validate()
    mesh.materials.append(mat)
    obj = bpy.data.objects.new(name, mesh)
    scene.collection.objects.link(obj)
    return obj


index = np.arange(nx * ny).reshape(ny, nx)
quads = np.stack([index[:-1, :-1], index[1:, :-1], index[1:, 1:], index[:-1, 1:]], -1).reshape(-1, 4)
add_mesh("terrain", np.c_[gx.ravel(), gy.ravel(), z.ravel()], quads, material("ground", image=texture, noise=.10, noise_scale=.6),
         uv=np.c_[gx.ravel() / W, 1 + gy.ravel() / H], smooth=True)


# The quarry itself, at a finer resolution than the terrain
QUARRY_CELL = .3
fx, fy = np.meshgrid(np.arange(qx0, qx1, QUARRY_CELL), np.arange(qy0, qy1, QUARRY_CELL))
rim_ = np.minimum(np.minimum(fx - qx0, qx1 - fx), np.minimum(fy - qy0, qy1 - fy))
fz = height(fx.ravel(), fy.ravel()).reshape(fx.shape) + .13 - .38 * np.clip(1 - rim_ / 9, 0, 1)  # the edge dips below the terrain
steep = np.hypot(*np.gradient(gaussian_filter(fz, 1), QUARRY_CELL))
quarry_tint = np.stack([map_coordinates(ground[..., k], [-fy / TEX, fx / TEX], order=1) for k in range(3)], -1)
on_rock = np.clip((1.5 - np.hypot((fx - GOLGOTHA[0]) / 9.5, (fy - GOLGOTHA[1]) / 7.5)) / .25, 0, 1)
quarry_tint = mix(quarry_tint, (.50, .425, .315), np.maximum(np.clip(steep - .5, 0, 1), on_rock) * .95)
index = np.arange(fx.size).reshape(fx.shape)
quads = np.stack([index[:-1, :-1], index[:-1, 1:], index[1:, 1:], index[1:, :-1]], -1).reshape(-1, 4)
add_mesh("quarry", np.c_[fx.ravel(), fy.ravel(), fz.ravel()], quads, material("quarry", attribute=True, noise=.12, noise_scale=1.5),
         tints=np.clip(quarry_tint[:-1, :-1].reshape(-1, 3), 0, 1))


class Boxes:
    """Collects prisms with an optional parapet into one mesh with a colour per face."""

    def __init__(self):
        self.v, self.f, self.c = [], [], []

    def add(self, quad, z0, z1, wall, roof, parapet=0.):
        quad = np.asarray(quad)
        z1 += rng.uniform(0, .15)  # avoids coincident surfaces where volumes overlap
        (ax, ay), (bx, by) = quad[1] - quad[0], quad[2] - quad[1]
        if ax * by - ay * bx < 0:
            quad = quad[::-1]
        n = len(self.v) * 16
        centre = quad.mean(0)
        size = np.linalg.norm(quad - centre, axis=1).min()
        inner = centre + (quad - centre) * (1 - min(.45, .75 / size if parapet else 1e-3))
        ring = [(quad, z0), (quad, z1), (inner, z1), (inner, z1 - parapet)]
        self.v.append(np.concatenate([np.c_[p, np.full(4, h)] for p, h in ring]))
        for level in range(3):
            for i in range(4):
                j = (i + 1) % 4
                self.f.append([n + level * 4 + i, n + level * 4 + j, n + level * 4 + 4 + j, n + level * 4 + 4 + i])
                self.c.append(wall)
        self.f.append([n + 12, n + 13, n + 14, n + 15])
        self.c.append(roof)

    def build(self, name, mat):
        return add_mesh(name, np.concatenate(self.v), self.f, mat, tints=self.c)


LIME = np.array([.52, .415, .275])
PLASTER = np.array([.47, .365, .235])
WHITE = np.array([.72, .64, .51])


def rect(centre, u, v, a, b):
    return [centre - u * a / 2 - v * b / 2, centre + u * a / 2 - v * b / 2, centre + u * a / 2 + v * b / 2, centre - u * a / 2 + v * b / 2]


# --- Houses: recursive blocks and streets -----------------------------------------------------
houses = Boxes()
blocked = [Polygon(MOUNT).buffer(7), Polygon(PALACE).buffer(7), Polygon(POOL).buffer(12), Polygon(ANTONIA).buffer(8), Polygon(SQUARE).buffer(2)]
blocked += [LineString(line).buffer(width / 2 + 1.2, cap_style="square") for line, width, _ in STREETS]
blocked += [Point(*gate).buffer(11) for gate in GATES]
allowed = city_poly.buffer(-7).union(new_city.buffer(-6))
for shape_ in blocked:
    allowed = allowed.difference(shape_)
upper_limit = P(35.2330, 31.77)[0]


def house(quad, upper, ok):
    quad = np.asarray(quad)
    if not ok(quad) or rng.random() < .05:
        return
    base = height(quad[:, 0], quad[:, 1])
    if np.ptp(base) > 9:
        return
    storeys = rng.choice([1, 2, 2, 3], p=[.35, .3, .25, .1])
    top = base.mean() + 1.2 + storeys * 2.9 + rng.uniform(-.4, .5)
    tone = rng.normal(1, .09)
    wall = PLASTER * tone * (1.06 if upper else .97)
    roof = np.array([.475, .37, .24]) * rng.normal(1, .17) * [1, rng.normal(1, .03), rng.normal(1, .07)]
    side = min(np.linalg.norm(quad[1] - quad[0]), np.linalg.norm(quad[2] - quad[1]))
    if side > 12.5 and rng.random() < (.85 if upper else .5):
        centre = quad.mean(0)
        inner = centre + (quad - centre) * rng.uniform(.30, .46)
        for i in range(4):
            j = (i + 1) % 4
            houses.add([quad[i], quad[j], inner[j], inner[i]], base.min() - 3, top + rng.choice([-2.6, 0, 0, 0, 2.2]), wall, roof * rng.normal(1, .04), .7)
        return
    houses.add(quad, base.min() - 3, top, wall, roof, .7)
    if storeys < 3 and side > 7 and rng.random() < .35:  # upper room on part of the roof
        a, b, c, d = quad
        t = rng.uniform(.35, .6)
        houses.add([a, a + (b - a) * t, d + (c - d) * t, d], top - .5, top + 2.5, wall, roof * 1.05, .5)


def subdivide(quad, stop, gap, leaf):
    a, b, c, d = (np.asarray(p) for p in quad)
    along, across = np.linalg.norm(b - a) + np.linalg.norm(c - d), np.linalg.norm(d - a) + np.linalg.norm(c - b)
    if max(along, across) / 2 < stop * rng.uniform(.85, 1.25):
        if gap:
            centre = (a + b + c + d) / 4
            shrink = 1 - gap * rng.uniform(.7, 1.5) / (min(along, across) / 4)
            a, b, c, d = (centre + (p - centre) * shrink for p in (a, b, c, d))
        leaf([a, b, c, d])
        return
    t = rng.uniform(.38, .62)
    s = np.clip(t + rng.normal(0, .035), .3, .7)
    if along > across:
        m, n = a + (b - a) * t, d + (c - d) * s
        subdivide([a, m, n, d], stop, gap, leaf)
        subdivide([m, b, c, n], stop, gap, leaf)
    else:
        m, n = a + (d - a) * t, b + (c - b) * s
        subdivide([a, b, n, m], stop, gap, leaf)
        subdivide([m, n, c, d], stop, gap, leaf)


# First a row of houses along both sides of every street, then the blocks behind them
frontage = []
for line, width, _ in STREETS:
    path = LineString(line)
    for side in (1, -1):
        s = 2.
        while s < path.length - 6:
            wide = rng.uniform(8, 15)
            a, b = (np.array(path.interpolate(min(t, path.length)).coords[0]) for t in (s, s + wide - .4))
            s += wide
            length = np.linalg.norm(b - a)
            if length < 5:
                continue
            d = (b - a) / length
            n = np.array([-d[1], d[0]]) * side
            near_, far = width / 2 + 1.4, width / 2 + 1.4 + rng.uniform(9, 15)
            quad = [a + n * near_, b + n * near_, b + n * far, a + n * far]
            shape_ = Polygon(quad)
            if allowed.contains(shape_) and not any(shape_.intersects(f) for f in frontage):
                frontage.append(shape_.buffer(-.05))
                house(quad, a[0] < upper_limit, lambda qd: True)
allowed_fast = prep(allowed.difference(unary_union(frontage).buffer(.6)))


def block(quad):
    upper = np.mean([p[0] for p in quad]) < upper_limit
    subdivide(quad, 17 if upper else 11, 0, lambda h: house(h, upper, lambda qd: allowed_fast.contains(Polygon(qd))))


bounds = allowed.buffer(60).bounds
theta = math.radians(-9)
u, v = np.array([math.cos(theta), math.sin(theta)]), np.array([-math.sin(theta), math.cos(theta)])
middle = np.array([(bounds[0] + bounds[2]) / 2, (bounds[1] + bounds[3]) / 2])
subdivide(rect(middle, u, v, 1500, 1700), 44, 1.7, block)

open_roads = unary_union([LineString(road) for road in ROADS])
for centre, radius, count in ((BETHANY, 95, 90), (P(35.2520, 31.7768), 45, 22), (GETHSEMANE + [38, 48], 14, 3)):  # villages, farm
    placed = []
    for _ in range(count * 12):
        r, a = radius * math.sqrt(rng.random()), rng.uniform(0, 2 * math.pi)
        c = centre + r * np.array([math.cos(a), math.sin(a) * .8])
        size = rng.uniform(8, 13, 2)
        if len(placed) < count and all(np.linalg.norm(c - p) > 13 for p in placed):
            placed.append(c)
            t = rng.normal(.2, .25)
            house(rect(c, np.array([math.cos(t), math.sin(t)]), np.array([-math.sin(t), math.cos(t)]), *size), False,
                  lambda qd: Polygon(qd).distance(open_roads) > 3)
print("houses", len(houses.v))
built = unary_union([Polygon(corners[:4, :2]).buffer(0) for corners in houses.v])
for name, route in ROUTES.items():
    through = route.intersection(built).length
    crossings = route.intersection(LineString(FIRST_WALL))
    stray = [p for p in getattr(crossings, "geoms", [crossings]) if not p.is_empty and min(p.distance(Point(*g)) for g in GATES) > 6]
    print(f"route {name}: {route.length:.0f} m, through houses {through:.1f} m, wall crossings away from a gate: {len(stray)}")
    if through > .1 or stray:
        sys.exit(f"Route {name} does not follow the streets and gates")
if "--check" in sys.argv:
    sys.exit()
stone = material("stone", attribute=True, noise=.13, noise_scale=.9)
houses.build("houses", stone)

# --- Monuments --------------------------------------------------------------------------------
m = Boxes()


def wall_line(line, width, rise, spacing, colour, tower=9):
    dense = np.array(LineString(line).segmentize(4).coords)
    opening = unary_union([Point(*gate).buffer(4.5) for gate in GATES])
    for k, (a, b) in enumerate(zip(dense, dense[1:])):
        if LineString([a, b]).intersects(opening):
            continue
        d = (b - a) / np.linalg.norm(b - a)
        n = np.array([-d[1], d[0]]) * (width / 2 + .04 * (k % 2))  # overlapping pieces must not share a face
        h = height([a[0], b[0]], [a[1], b[1]])
        m.add([a - n - d, b - n + d, b + n + d, a + n - d], h.min() - 8, h.mean() + rise, colour, colour * 1.05, 1.1)
    path = LineString(line)
    stations = [s for s in np.arange(spacing / 2, path.length, spacing)
                if min(np.linalg.norm(np.array(path.interpolate(s).coords[0]) - gate) for gate in GATES) > 16]
    for gate in GATES:  # a tower on either side of every gate
        if path.distance(Point(*gate)) < 2:
            stations += [s for s in (path.project(Point(*gate)) - 10, path.project(Point(*gate)) + 10) if 0 < s < path.length - 1]
    for s in stations:
        c, e = np.array(path.interpolate(s).coords[0]), np.array(path.interpolate(s + 1).coords[0])
        d = (e - c) / np.linalg.norm(e - c)
        h = height(c[0], c[1])[0]
        m.add(rect(c, d, np.array([-d[1], d[0]]), tower, tower), h - 9, h + rise + 4.5, colour, colour * 1.08, 1.2)


wall_line(FIRST_WALL, 4.6, 9, 46, LIME)

# Temple platform with porticoes, Royal Stoa, courts and sanctuary
sw, se, ne, nw = MOUNT
m.add(MOUNT, 40, MOUNT_Z, LIME * 1.08, np.array([.52, .43, .30]))
ue, un = (se - sw) / np.linalg.norm(se - sw), (nw - sw) / np.linalg.norm(nw - sw)
CEDAR = np.array([.33, .20, .115])


def portico(a, b, inward, depth_, rise):
    m.add([a + inward * .3, b + inward * .3, b + inward * depth_, a + inward * depth_], MOUNT_Z, MOUNT_Z + rise, WHITE, CEDAR * 1.15, .5)
    m.add([a, b, b + inward * 2, a + inward * 2], MOUNT_Z, MOUNT_Z + rise + 1.6, LIME, LIME * 1.1)
    for k in np.linspace(.01, .99, int(np.linalg.norm(b - a) / 6)):  # columns along the open side
        c = a + (b - a) * k + inward * (depth_ + .6)
        m.add(rect(c, ue, un, 1.3, 1.3), MOUNT_Z, MOUNT_Z + rise - 1, WHITE, WHITE)


for a, b in ((sw, nw), (nw, ne), (ne, se)):
    d = (b - a) / np.linalg.norm(b - a)
    portico(a, b, np.array([d[1], -d[0]]), 14, 11)
for offset, wide, rise in ((0, 10, 15), (10, 14, 27), (24, 10, 15)):
    a, b = sw + un * offset, se + un * offset
    m.add([a, b, b + un * wide, a + un * wide], MOUNT_Z, MOUNT_Z + rise, WHITE * .97, CEDAR * (1.3 if rise > 20 else 1.1), .8)

# Common view: the Holy of Holies stood on the rock under the Dome of the Rock ("temple" in the plan),
# which is 55 m west of the middle of the courts
C = P(*PLAN["temple"]) + ue * 55


def T(e, n, a, b, rise, colour=WHITE, roof=None, parapet=0., base=MOUNT_Z):
    m.add(rect(C + ue * e + un * n, ue, un, a, b), base, base + rise, colour, colour if roof is None else roof, parapet)


T(8, 0, 178, 92, 2.2, LIME * 1.05, np.array([.60, .51, .37]))                      # raised inner terrace
floor = MOUNT_Z + 2.2
for e, n, a, b in ((8, 39, 160, 6), (8, -39, 160, 6), (-70, 0, 6, 82), (86, 0, 5, 82), (28, 0, 5, 82)):
    T(e, n, a, b, 12, WHITE * .95, CEDAR * 1.25, .6, floor)                        # courts of women and priests
for e in (-52, -12, 16):
    for n in (39, -39):
        T(e, n, 13, 9, 17, WHITE, np.array([.72, .55, .25]), .8, floor)            # gates
T(28, 0, 9, 18, 19, WHITE, np.array([.72, .55, .25]), .8, floor)                   # Nicanor gate
T(9, -5, 16, 16, 5, LIME * .85, np.array([.42, .35, .28]), 0, floor)               # altar
T(9, -21, 8, 16, 3, LIME * .9, LIME * .95, 0, floor)                               # ramp
T(-40, 0, 48, 34, 38, WHITE * 1.08, np.array([.86, .80, .68]), 1.6, floor)         # sanctuary
T(-12, 0, 11, 50, 44, WHITE * 1.1, np.array([.88, .82, .70]), 1.6, floor)          # porch

# Antonia: a block with four corner towers
a0, a1, a2, a3 = ANTONIA
ground_z = float(height(*np.mean(ANTONIA, 0))[0])
centre = np.mean(ANTONIA, 0)
m.add(ANTONIA, ground_z - 12, ground_z + 16, LIME * .95, LIME, 1.2)
m.add(centre + (np.array(ANTONIA) - centre) * .5, ground_z, ground_z + 16.2, LIME * .8, LIME * .82, 7)
for corner, rise in zip(ANTONIA, (34, 25, 25, 25)):
    m.add(rect(corner + (centre - corner) * .12, ue, un, 15, 15), ground_z - 12, ground_z + rise, LIME, LIME * 1.08, 1.4)

# Herod's palace: enclosure, two wings, garden, and the three towers to the north
wall_line(PALACE + PALACE[:1], 3, 12, 70, LIME * 1.05, 8)
ex, ey = np.array([1., 0]), np.array([0, 1.])
pc = np.mean(PALACE, 0)
pz = float(height(*pc)[0])
garden = Boxes()
for sign in (1, -1):
    c = pc + ey * sign * 100
    m.add(rect(c, ex, ey, 82, 46), pz - 6, pz + 13, WHITE * .96, np.array([.66, .50, .36]), 1)
    m.add(rect(c, ex, ey, 30, 22), pz, pz + 13.3, LIME * .8, LIME * .85, 9)
    for e in (-34, 34):
        m.add(rect(c + ex * e, ex, ey, 14, 46), pz - 6, pz + 17, WHITE, np.array([.70, .54, .39]), 1)
for e, n, long in ((-42, 0, 150), (42, 40, 70), (42, -40, 70)):  # the eastern colonnade leaves room for the entrance
    m.add(rect(pc + ex * e + ey * n, ex, ey, 7, long), pz - 4, pz + 7, WHITE, CEDAR * 1.25, .5)
garden.add(rect(pc, ex, ey, 74, 150), pz - 8, pz + .6, np.array([.2, .2, .08]), np.array([.17, .19, .07]))
for lon, size, rise in ((35.22795, 17, 40), (35.2284, 19, 45), (35.22885, 13, 28)):
    c = P(lon, 31.77629)
    h = float(height(*c)[0])
    m.add(rect(c, ex, ey, size, size), h - 6, h + rise * .7, WHITE * .93, LIME * 1.1, 1.2)
    m.add(rect(c, ex, ey, size * .6, size * .6), h, h + rise, WHITE, WHITE * .95, 1.2)

# Streets: excavated ones paved with large slabs, assumed ones as beaten earth
PAVED, EARTH = np.array([.62, .52, .37]), np.array([.47, .37, .235])


def paving(line, width, colour, step):
    dense = np.array(LineString(line).segmentize(step).coords)
    for a, b in zip(dense, dense[1:]):
        d = (b - a) / np.linalg.norm(b - a)
        n = np.array([-d[1], d[0]]) * width / 2
        h = height([a[0], b[0]], [a[1], b[1]]).max()
        m.add([a - n - d * .5, b - n + d * .5, b + n + d * .5, a + n - d * .5], h - 5, h + .5, colour, colour * rng.normal(1, .03))


for line, width, evidence in STREETS[::-1]:
    if line[0] is not NODE["archTop"]:
        paving(line, width, PAVED if evidence == "excavated" else EARTH, 5)
sq_z = max(height(p[0], p[1])[0] for p in SQUARE)
m.add(SQUARE, sq_z - 9, sq_z + .4, LIME, EARTH * 1.12)
# Robinson's Arch: from the stoa over the street, then a stairway down to it
top, turn, foot = NODE["archTop"], NODE["archTurn"], NODE["st4"]
foot_z = height(*foot)[0] + 1
d = (turn - top) / np.linalg.norm(turn - top)
m.add(rect((top + turn) / 2, d, np.array([-d[1], d[0]]), np.linalg.norm(turn - top) + 9, 11), MOUNT_Z - 4, MOUNT_Z, LIME, PAVED, .6)
d = (foot - turn) / np.linalg.norm(foot - turn)
for k in range(14):
    c = turn + (foot - turn) * (k + .8) / 14.5
    m.add(rect(c, d, np.array([-d[1], d[0]]), np.linalg.norm(foot - turn) / 14, 9), foot_z - 6, MOUNT_Z + (foot_z - MOUNT_Z) * (k + 1) / 14, LIME, PAVED)
water = Boxes()
plz = float(height(*np.mean(POOL, 0))[0]) + 6
pool_centre = np.mean(POOL, 0)
for k in range(4):  # steps down to the water: four rings of four slabs
    outer, inner = (pool_centre + (np.array(POOL) - pool_centre) * (1.24 - .07 * j) for j in (k, k + 1))
    for i in range(4):
        j = (i + 1) % 4
        m.add([outer[i], outer[j], inner[j], inner[i]], plz - 6, plz + 2.4 - .8 * k, LIME, LIME * (1.12 - .07 * k))
water.add(pool_centre + (np.array(POOL) - pool_centre) * .97, plz - 5, plz - .6, (.035, .10, .10), (.035, .10, .10))
water.add(rect(pc, ex, ey, 12, 34), pz - 4, pz + .9, (.035, .10, .10), (.035, .10, .10))
# Rock-cut tomb: a dark opening with a small forecourt
tz0 = float(height(*TOMB)[0])
m.add(rect(TOMB + [-5, 3], ex, ey, 13, 12), tz0 - 4, tz0 + 4.5, LIME * .85, LIME * .9)
m.add(rect(TOMB + [3.2, 1], ex, ey, 5, 5), tz0 - 4, tz0 + .3, LIME * .3, np.array([.10, .08, .06]))
m.build("monuments", stone)
garden.build("garden", material("lawn", attribute=True, noise=.3, noise_scale=.25))
water.build("water", material("water", attribute=True, rough=.12))

# --- Trees ------------------------------------------------------------------------------------
site = QUARRY_AREA
keep_out = city_poly.union(new_city).union(Polygon(MOUNT)).union(Polygon(ANTONIA)).buffer(14)
for road in ROADS:
    keep_out = keep_out.union(LineString(road).buffer(7))
keep_out = keep_out.union(Point(*BETHANY).buffer(100)).union(site.buffer(4))
spacing = 11
cx, cy = np.meshgrid(np.arange(0, W, spacing), np.arange(0, -H, -spacing))
cx, cy = (c.ravel() + rng.uniform(-3, 3, c.size) for c in (cx, cy))
ix, iy = (cx / TEX).astype(int).clip(0, shape[1] - 1), (-cy / TEX).astype(int).clip(0, shape[0] - 1)
olives = np.exp(-(((cx - P(35.2435, 31.778)[0]) / 420) ** 2 + ((cy - P(35.2435, 31.778)[1]) / 850) ** 2))  # Mount of Olives
near = np.exp(-(((cx - GETHSEMANE[0]) ** 2 + (cy - GETHSEMANE[1]) ** 2) / 120 ** 2))
density = .10 + .30 * (large[iy, ix] + .7 * mid[iy, ix] > .55) + .42 * olives + .5 * near - .9 * desert[iy, ix] - .5 * (slope[iy, ix] > .5)
chosen = rng.random(cx.size) < density
keep_fast = prep(keep_out)
trees = np.array([(x, y) for x, y in zip(cx[chosen], cy[chosen]) if not keep_fast.contains(Point(x, y))])
extra = []
for _ in range(500):
    p = np.array([rng.uniform(*sorted((QUARRY[5][0], QUARRY[2][0]))), rng.uniform(QUARRY[1][1], QUARRY[4][1])])
    if site.buffer(-14).contains(Point(p)) and np.linalg.norm(p - GOLGOTHA) > 17 and np.linalg.norm(p - TOMB) > 15 \
            and ROUTES["pilateToGolgotha"].distance(Point(p)) > 6 \
            and all(np.linalg.norm(p - e) > 9 for e in extra) and len(extra) < 55:
        extra.append(p)
for _ in range(160):
    p = pc + [rng.uniform(-34, 34), rng.uniform(-70, 70)]
    if abs(p[0] - pc[0]) > 9 and abs(p[1] - pc[1]) > 7 and len(extra) < 120:
        extra.append(p)
trees = np.concatenate([trees, extra])
print("trees", len(trees))
leaf = material("leaf", colour=(.075, .092, .032), random=.45)
groups = rng.integers(0, 6, len(trees))
for g in range(6):
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=3, radius=rng.uniform(2.3, 4.2), location=(0, 0, 0))
    tree = bpy.context.object
    co = np.empty(len(tree.data.vertices) * 3)
    tree.data.vertices.foreach_get("co", co)
    co = co.reshape(-1, 3)
    lumps = sum(np.sin(co @ rng.normal(0, 1.5, 3) + rng.uniform(0, 6)) for _ in range(5))
    co *= (1 + .10 * lumps)[:, None] * [1, 1, .8]
    tree.data.vertices.foreach_set("co", co.ravel())
    tree.data.materials.append(leaf)
    where = trees[groups == g]
    emitter = bpy.data.meshes.new(f"trees{g}")
    emitter.from_pydata([(x, y, h + 2.6) for (x, y), h in zip(where, height(where[:, 0], where[:, 1]))], [], [])
    parent = bpy.data.objects.new(f"trees{g}", emitter)
    scene.collection.objects.link(parent)
    tree.parent = parent
    parent.instance_type = "VERTS"

# --- Light and camera -------------------------------------------------------------------------
sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
sun.data.energy, sun.data.angle, sun.data.color = 5.6, math.radians(1.0), (1, .82, .60)
azimuth, altitude = math.radians(285), math.radians(29)  # late April afternoon, low light from the west
sun.rotation_euler = (math.pi / 2 - altitude, 0, math.pi - azimuth)
scene.collection.objects.link(sun)
scene.world = bpy.data.worlds.new("sky")
scene.world.use_nodes = True
background = next(node for node in scene.world.node_tree.nodes if node.type == "BACKGROUND")
background.inputs[0].default_value, background.inputs[1].default_value = (.46, .62, .95, 1), .42
camera = bpy.data.objects.new("camera", bpy.data.cameras.new("camera"))
camera.data.type, camera.data.clip_end = "ORTHO", 5000
scene.collection.objects.link(camera)
scene.camera = camera
scene.render.engine = "CYCLES"
scene.cycles.device = "CPU"
if "--gpu" in sys.argv:  # NVIDIA (OPTIX, CUDA) or Apple (METAL)
    cycles = bpy.context.preferences.addons["cycles"].preferences
    for kind in ("OPTIX", "CUDA", "METAL"):
        try:
            cycles.compute_device_type = kind
        except TypeError:  # not in this build of Blender
            continue
        cycles.refresh_devices()
        found = [d for d in cycles.devices if d.type == kind]
        if found:
            break
    else:
        sys.exit("no graphics card found")
    for device in cycles.devices:
        device.use = device in found
    scene.cycles.device = "GPU"
    print("rendering on", kind, [d.name for d in found], flush=True)
scene.cycles.samples = 12 if DRAFT else 32
scene.cycles.use_denoising = True
scene.cycles.max_bounces = 3
scene.view_settings.view_transform = "AgX"
scene.view_settings.look = "AgX - High Contrast"
scene.view_settings.exposure = .45
scene.render.image_settings.file_format = "PNG"

for name in WANTED:
    west, east, south, north, mpp, feather = RENDERS[name]
    mpp *= 2.5 if DRAFT else 1
    (x0, y0), (x1, y1) = P(west, north), P(east, south)
    width, high = x1 - x0, y0 - y1
    scene.render.resolution_x, scene.render.resolution_y = round(width / mpp), round(high / mpp)
    camera.data.ortho_scale = max(width, high)
    camera.location = ((x0 + x1) / 2, (y0 + y1) / 2, 2000)
    scene.render.filepath = str(texture.parent / f"{name}.png")
    bpy.ops.render.render(write_still=True)
    image = Image.open(scene.render.filepath).convert("RGB")
    if feather:  # soft edge so the detailed render blends into the one below it
        iw, ih = image.size
        edge = np.minimum(np.minimum(np.arange(iw), np.arange(iw)[::-1])[None], np.minimum(np.arange(ih), np.arange(ih)[::-1])[:, None])
        k = np.clip(edge * mpp / feather, 0, 1)
        image.putalpha(Image.fromarray((255 * k * k * (3 - 2 * k)).astype("uint8")))
    target = (texture.parent.parent if DRAFT else OUT) / f"{'draft-' if DRAFT else ''}{name}.webp"
    image.save(target, quality=70, method=6)
    print(target, image.size, target.stat().st_size)
