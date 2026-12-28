"""Renders the oblique scene images for the /map page, using the city model of render-map.py.

Around the viewpoint the coarse map model is replaced by a detailed set: olive trees with branches and
leaves, grass, stones and terrace walls. All of that is an artist's impression, there are no figures.

gethsemane: moonlight. Matthew sets the night at Passover, so the moon is close to full. Around 22:30 at
the start of April it stands in the south-southeast, some 50 degrees high.
golgotha: the darkness of Matthew 27:45, seen from the floor of the old quarry towards the rock, with the
city wall and the towers of Herod behind it. The three empty crosses are a sign, not a reconstruction.

Usage: pip install bpy rasterio scipy pillow shapely
       python3 scripts/render-scenes.py gethsemane|golgotha [--draft]
"""
import importlib
import math
import sys
from pathlib import Path

import bpy
import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter, map_coordinates, minimum_filter
from shapely.geometry import LineString, Point
from shapely.ops import unary_union

sys.path.insert(0, str(Path(__file__).resolve().parent))
city = importlib.import_module("render-map")

DRAFT = "--draft" in sys.argv
VIEW = "golgotha" if "golgotha" in sys.argv else "gethsemane"
DARKNESS = VIEW == "golgotha"
SIZE = (800, 450) if DRAFT else (1920, 1080)
SAMPLES = 24 if DRAFT else 96
OUT = city.texture.parent.parent / f"draft-{VIEW}.webp" if DRAFT else city.OUT / f"scene-{VIEW}.webp"
rng = np.random.default_rng(26)
scene, G = city.scene, city.GOLGOTHA if DARKNESS else city.GETHSEMANE

# --- Viewpoint: on the slope above the garden, looking across the Kidron valley to the temple ---
temple = city.P(*city.PLAN["temple"])
sight = (temple - G) / np.linalg.norm(temple - G)
EYE_XY = G - sight * 150 + np.array([sight[1], -sight[0]]) * 6
EYE_UP = 24  # metres above the slope, enough to look over the porticoes into the courts
AIM = np.array([*(temple - np.array([sight[1], -sight[0]]) * 20), 742 - city.BASE - 62])
CENTRE, RADIUS = G + sight * 72, 300  # this circle gets the detailed set
if DARKNESS:  # low in the quarry, looking up at the rock from the north
    EYE_XY, EYE_UP = G + [9, 43], 2.3
    sight = (G - EYE_XY) / np.linalg.norm(G - EYE_XY)
    AIM = np.array([*(G + [-2.5, 0]), city.height(*G)[0] - .5])
    CENTRE, RADIUS = G + [0, -8], 105

# The set can be rebuilt on a model that is still in memory
for old in [o for o in bpy.data.objects if o.name.startswith("set-")]:
    bpy.data.objects.remove(old, do_unlink=True)
bpy.data.orphans_purge(do_recursive=True)


def smooth_height(x, y):
    if DARKNESS:
        x = np.asarray(x, float)
        return city.height(x.ravel(), np.asarray(y, float).ravel()).reshape(x.shape)
    return map_coordinates(city.z, [-np.asarray(y) / city.STEP, np.asarray(x) / city.STEP], order=3, mode="nearest")


city_quarry = bpy.data.objects["quarry"]
city_quarry.hide_render = DARKNESS  # the detailed ground takes its place

# Take the simple map trees out of the detailed area
far_trees = []
for g in range(6):
    mesh = bpy.data.objects[f"trees{g}"].data
    co = np.empty(len(mesh.vertices) * 3)
    mesh.vertices.foreach_get("co", co)
    co = co.reshape(-1, 3)
    gone = (np.hypot(*(co[:, :2] - CENTRE).T) < RADIUS) | ((np.hypot(*(co[:, :2] - EYE_XY).T) < 800) & (co[:, 2] > 0))
    far_trees.append(co[gone & (co[:, 2] > 0)][:, :2].copy())
    co[gone, 2] = -500
    mesh.vertices.foreach_set("co", co.ravel())
    mesh.update()
if len(np.concatenate(far_trees)):
    city.far_trees = np.concatenate(far_trees)

# --- Detailed ground --------------------------------------------------------------------------
paths = unary_union([LineString(road) for road in city.ROADS])
N, CELL = 1300, RADIUS * 2 / 1299
px, py = np.meshgrid(CENTRE[0] + (np.arange(N) - N / 2) * CELL, CENTRE[1] + (np.arange(N) - N / 2) * CELL)
n1, n2, n3 = (city.fbm((N, N), s, i) for i, s in enumerate(([(90, 1), (40, .6)], [(22, 1), (9, .7)], [(5, 1), (2.5, .8), (1.3, .5)]), 40))
road_image = np.zeros((N, N))
for road in city.ROADS:
    dense = np.array(LineString(road).segmentize(.15).coords)
    i, j = ((dense[:, 1] - py[0, 0]) / CELL).round().astype(int), ((dense[:, 0] - px[0, 0]) / CELL).round().astype(int)
    ok = (i >= 0) & (i < N) & (j >= 0) & (j < N)
    road_image[i[ok], j[ok]] = 1
trod = gaussian_filter(road_image, 1.4 / CELL)
trod = np.clip(trod / max(trod.max(), 1e-9) * 2.4 + .18 * n2 * (trod > .002), 0, 1)
base = smooth_height(px, py)
TERRACE = 2.6  # height between terrace walls
band = (base + .5 * n1) / TERRACE
step = np.floor(band) + np.clip((band % 1 - .80) / .20, 0, 1)
rim = np.clip((RADIUS - np.hypot(px - CENTRE[0], py - CENTRE[1])) / 18, 0, 1)
terraced = np.clip(rim * (1 - trod * 1.6), 0, 1) * (not DARKNESS)
ground = base + (step * TERRACE - .5 * n1 - base + .5) * .55 * terraced
ground += (.13 * n2 + .045 * n3) * (1 - .7 * trod) - .16 * trod + .4 - 1.6 * (1 - rim)


def on_ground(x, y):
    inside = np.hypot(x - CENTRE[0], y - CENTRE[1]) < RADIUS - 2
    return np.where(inside, map_coordinates(ground, [(np.asarray(y) - py[0, 0]) / CELL, (np.asarray(x) - px[0, 0]) / CELL], order=1, mode="nearest"), smooth_height(x, y))


wallness = ((band % 1 > .80) & (terraced > .55) & (n1 * .7 + n2 * .5 > -.55)).astype(float)  # with gaps where a wall has collapsed
colour = np.full((N, N, 3), (.085, .088, .034))
colour = city.mix(colour, (.165, .13, .072), .45 + .35 * n1 + .25 * n2)
colour = city.mix(colour, (.20, .17, .12), gaussian_filter(wallness, 1) * .8)
colour = city.mix(colour, (.29, .235, .16), trod)
if DARKNESS:  # bare limestone on the rock and the quarry faces, rubble at their foot, soil and grass between
    steep = np.hypot(*np.gradient(gaussian_filter(base, 1.5), CELL))
    on_rock = np.clip((1.42 - np.hypot((px - G[0]) / 9.5, (py - G[1]) / 7.5) + .08 * n2) / .2, 0, 1)
    bare = np.maximum(np.clip(steep * 1.6 - .5, 0, 1), on_rock)
    foot = np.clip(gaussian_filter(bare, 1.6 / CELL) * 2, 0, 1) * (1 - on_rock * .7)
    trod = trod * (1 - bare)
    along, across = (px - EYE_XY[0]) * sight[0] + (py - EYE_XY[1]) * sight[1], (px - EYE_XY[0]) * -sight[1] + (py - EYE_XY[1]) * sight[0]
    beaten = np.exp(-((across - 2.2 * np.sin(along / 9) - 1) / 1.5) ** 2) * (along > -12) * (along < 48)  # path towards the rock
    trod = np.maximum(trod, np.clip(beaten * (.95 + .25 * n2), 0, 1) * (1 - on_rock))
    colour = city.mix(colour, (.27, .225, .155), foot * (.65 + .3 * n3))
    colour = city.mix(colour, np.array([.42, .36, .275]), bare)
    colour *= (1 - .16 * bare * np.clip(n1 + .6 * n2, -1, 1))[..., None]
    ground += bare * (.10 * n3 + .05 * city.noise(px, py, .45, 12)) - .10 * beaten
    wallness = ((foot > .30) & (bare < .4) & (rng.random((N, N)) < .10)).astype(float)
colour *= (1 + .16 * n3)[..., None]
index = np.arange(N * N).reshape(N, N)
quads = np.stack([index[:-1, :-1], index[:-1, 1:], index[1:, 1:], index[1:, :-1]], -1).reshape(-1, 4)


def bumpy(mat, scale, strength, detail=8):
    n, link = mat.node_tree.nodes, mat.node_tree.links
    bump, tex = n.new("ShaderNodeBump"), n.new("ShaderNodeTexNoise")
    tex.inputs["Scale"].default_value, tex.inputs["Detail"].default_value = scale, detail
    bump.inputs["Strength"].default_value, bump.inputs["Distance"].default_value = strength, .12
    link.new(n.new("ShaderNodeNewGeometry").outputs["Position"], tex.inputs["Vector"])
    link.new(tex.outputs[0], bump.inputs["Height"])
    link.new(bump.outputs[0], next(node for node in n if node.type == "BSDF_PRINCIPLED").inputs["Normal"])
    return mat


city_side = city.city_poly.union(city.new_city).union(city.Polygon(city.MOUNT)).buffer(4)
outside_city = ~city.raster(city_side.exterior.coords, (round(city.H), round(city.W)), 1)


def is_free(xy):
    return outside_city[(-xy[:, 1]).astype(int), xy[:, 0].astype(int)]


if "set-bump" not in bpy.data.materials["ground"]:
    far = bumpy(bpy.data.materials["ground"], .35, 1, 12)
    far["set-bump"] = True
    vary = next(node for node in far.node_tree.nodes if node.type == "MAP_RANGE")
    vary.inputs["To Min"].default_value, vary.inputs["To Max"].default_value = .30, .78  # the map colours are too pale from the side
rock = bumpy(city.material("set-rock", colour=(.27, .235, .175), random=.45), 5, .9)
earth = bumpy(city.material("set-earth", attribute=True, noise=.16, noise_scale=3), 7, .7)
city.add_mesh("set-ground", np.c_[px.ravel(), py.ravel(), ground.ravel()], quads, earth,
              tints=np.clip(colour[:-1, :-1].reshape(-1, 3), 0, 1), smooth=True)
if DARKNESS:  # the rock gets its own mesh, evenly fine on its steep sides, with ledges and joints of layered limestone
    sink = np.clip((1.12 - np.hypot((px - G[0]) / 9.5, (py - G[1]) / 7.5)) / .1, 0, 1)
    bpy.data.objects["set-ground"].data.vertices.foreach_set("co", np.c_[px.ravel(), py.ravel(), (ground - 2.5 * sink).ravel()].astype(np.float32).ravel())
    turns, rows, reach = *((1100, 300) if DRAFT else (1600, 440)), np.linspace(0, 17, 700)
    theta = np.linspace(0, 2 * math.pi, turns, endpoint=False)[:, None]
    rx, ry = G[0] + np.cos(theta) * reach, G[1] + np.sin(theta) * reach
    rz = city.height(rx.ravel(), ry.ravel()).reshape(rx.shape) + .30
    length = np.cumsum(np.hypot(np.diff(rz, axis=1, prepend=rz[:, :1]) * 1.6, reach[1]), axis=1)
    spot = np.stack([np.interp(np.linspace(l[0], l[-1], rows), l, reach) for l in length])
    rx, ry = G[0] + np.cos(theta) * spot, G[1] + np.sin(theta) * spot
    rz = city.height(rx.ravel(), ry.ravel()).reshape(rx.shape) + .30
    side = theta * 9 + 1.3 * city.noise(rx, rz * 2, 3, 31)
    layer_z = rz / 1.15 + .35 * city.noise(rx, ry, 7, 32)
    bed = np.floor(layer_z).astype(int)
    joint = side / 2.9 + city.lattice[bed % 64, 9]
    jut = .42 * city.lattice[bed % 64, 17] + .40 * city.lattice[bed % 64, np.floor(joint).astype(int) % 64]
    seam = np.minimum(np.minimum(layer_z % 1, 1 - layer_z % 1) * 1.15, np.minimum(joint % 1, 1 - joint % 1) * 2.9)
    rough = .20 * city.noise(side, rz, 1.1, 33) + .11 * city.noise(side, rz, .42, 34) + .04 * city.noise(side, rz, .17, 35)
    jut = gaussian_filter(jut, (1.5, 1.5), mode=("wrap", "nearest")) - .55 * np.exp(-(seam / .11) ** 2) + rough
    upright = np.clip((rz - rz.min(axis=1, keepdims=True)) / 1.2, 0, 1) * np.clip(spot / 5 - .5, 0, 1)
    rx, ry = rx + np.cos(theta) * jut * upright, ry + np.sin(theta) * jut * upright
    rz = rz + .5 * rough * np.clip(1.2 - upright, 0, 1)
    index = np.arange(turns * rows).reshape(turns, rows)
    ring = np.roll(index, -1, axis=0)
    stain = 1 + .16 * city.noise(side, rz * .35, 1.3, 36) + .12 * city.noise(side, rz, 3.5, 37) - .35 * np.exp(-(seam / .13) ** 2)
    tint = np.array([.43, .37, .285]) * stain[..., None]
    city.add_mesh("set-golgotha", np.c_[rx.ravel(), ry.ravel(), rz.ravel()],
                  np.stack([index[:, :-1], index[:, 1:], ring[:, 1:], ring[:, :-1]], -1).reshape(-1, 4), earth,
                  tints=np.clip(tint[:, :-1].reshape(-1, 3), 0, 1))


def scatter(name, source, xy, scale, sink=0., tilt=0.):
    """One copy of source per point, with random heading: instanced on small square faces."""
    xy, scale = np.asarray(xy), np.broadcast_to(scale, len(xy)).astype(float)
    a = rng.uniform(0, 2 * math.pi, len(xy))
    centre = np.c_[xy, on_ground(xy[:, 0], xy[:, 1]) - sink * scale]
    lean = rng.normal(0, tilt, (len(xy), 2)) if tilt else np.zeros((len(xy), 2))
    u = np.c_[np.cos(a), np.sin(a), lean[:, 0]] * scale[:, None] / 2
    v = np.c_[-np.sin(a), np.cos(a), lean[:, 1]] * scale[:, None] / 2
    verts = np.stack([centre - u - v, centre + u - v, centre + u + v, centre - u + v], 1).reshape(-1, 3)
    parent = city.add_mesh(name, verts, np.arange(len(verts)).reshape(-1, 4), rock)
    source.parent = parent
    parent.instance_type, parent.use_instance_faces_scale = "FACES", True
    parent.show_instancer_for_render = False


# --- Olive trees ------------------------------------------------------------------------------
bark = bumpy(city.material("set-bark", colour=(.155, .125, .092), noise=.35, noise_scale=6), 14, 1)
leaf = bpy.data.materials.new("set-leaf")
leaf.use_nodes = True
nodes, links = leaf.node_tree.nodes, leaf.node_tree.links
shader = next(node for node in nodes if node.type == "BSDF_PRINCIPLED")
shader.inputs["Roughness"].default_value = .42
two_sided = nodes.new("ShaderNodeMix")
two_sided.data_type = "RGBA"
two_sided.inputs[6].default_value, two_sided.inputs[7].default_value = (.070, .090, .036, 1), (.24, .26, .19, 1)  # silvery underside
links.new(nodes.new("ShaderNodeNewGeometry").outputs["Backfacing"], two_sided.inputs[0])
links.new(two_sided.outputs[2], shader.inputs["Base Color"])


def tube(points, radii, sides, verts, faces):
    points = np.asarray(points)
    d = np.gradient(points, axis=0)
    d /= np.linalg.norm(d, axis=1)[:, None]
    side = np.cross(d, [.31, .87, .12])
    side /= np.linalg.norm(side, axis=1)[:, None]
    up = np.cross(d, side)
    a = np.linspace(0, 2 * math.pi, sides, endpoint=False)
    start = sum(map(len, verts))
    ring = points[:, None] + (side[:, None] * np.cos(a)[None, :, None] + up[:, None] * np.sin(a)[None, :, None]) * np.asarray(radii)[:, None, None]
    verts.append(ring.reshape(-1, 3))
    for i in range(len(points) - 1):
        for j in range(sides):
            k = (j + 1) % sides
            faces.append([start + i * sides + j, start + i * sides + k, start + (i + 1) * sides + k, start + (i + 1) * sides + j])


def olive(name, leaves_per_twig):
    verts, faces, twigs = [], [], []
    tall, girth, twist = rng.uniform(1.5, 2.3), rng.uniform(.34, .60), rng.uniform(1.2, 2.6) * rng.choice([-1, 1])
    bend = rng.normal(0, .28, 2)
    s = np.linspace(0, 1, 12)
    for strand in range(6):  # old olive trunks look like ropes of several stems grown together
        a = strand * math.pi / 3 + s * twist + rng.normal(0, .15)
        r = girth * (.72 + .75 * np.exp(-s * 5) + .22 * s)
        path = np.c_[np.cos(a) * r + bend[0] * s ** 1.5, np.sin(a) * r + bend[1] * s ** 1.5, s * tall - .35]
        tube(path + rng.normal(0, .025, path.shape), girth * (.50 + .25 * np.exp(-s * 6)) * rng.uniform(.8, 1.2) * np.ones(12), 9, verts, faces)

    def branch(start, d, length, radius, level):
        path, p, way = [start], np.array(start), np.array(d)
        steps = 6
        for _ in range(steps):
            way = way + rng.normal(0, .20, 3) + [0, 0, .06 if level < 2 else -.05]
            way /= np.linalg.norm(way)
            p = p + way * length / steps
            path.append(p.copy())
        tube(path, np.linspace(radius, radius * .5, steps + 1), 7 if level < 2 else 4, verts, faces)
        if level >= 3:
            twigs.append(np.array(path))
            return
        for k in range((5, 6, 6)[level]):
            t = rng.uniform(.35, 1) if k else 1
            i = min(steps, int(round(t * steps)))
            out = way * .75 + rng.normal(0, .62, 3) + [0, 0, .12]
            branch(path[i], out / np.linalg.norm(out), length * rng.uniform(.50, .74), radius * .5, level + 1)

    top = np.array([bend[0], bend[1], tall - .5])
    for k in range(5):
        a = k * 2 * math.pi / 5 + rng.normal(0, .3)
        d = np.array([math.cos(a), math.sin(a), rng.uniform(.65, 1.5)])
        branch(top + d * [girth * .5, girth * .5, 0], d / np.linalg.norm(d), rng.uniform(1.3, 1.9), girth * .36, 0)
    wood = city.add_mesh("set-wood-" + name, np.concatenate(verts), faces, bark, smooth=True)
    twigs = np.array(twigs)
    which, at = rng.integers(0, len(twigs), len(twigs) * leaves_per_twig), rng.uniform(0, 5.99, len(twigs) * leaves_per_twig)
    lo = at.astype(int)
    c = twigs[which, lo] + (twigs[which, lo + 1] - twigs[which, lo]) * (at - lo)[:, None] + rng.normal(0, .055, (len(at), 3))
    u = rng.normal(0, 1, c.shape) + [0, 0, .15]
    u /= np.linalg.norm(u, axis=1)[:, None]
    v = np.cross(u, rng.normal(0, 1, c.shape))
    v /= np.linalg.norm(v, axis=1)[:, None]
    long_, wide = rng.uniform(.045, .075, (len(at), 1)), .013 * math.sqrt(90 / leaves_per_twig)
    quad = np.stack([c - u * long_, c + v * wide, c + u * long_, c - v * wide], 1).reshape(-1, 3)
    crown = city.add_mesh("set-crown-" + name, quad, np.arange(len(quad)).reshape(-1, 4), leaf)
    return wood, crown, len(twigs)


def bare_at(p):
    return bare[int((p[1] - py[0, 0]) / CELL) % N, int((p[0] - px[0, 0]) / CELL) % N]


grove = []
clear = Point(*EYE_XY).buffer(9).union(paths.buffer(3.2)).union(LineString([EYE_XY, EYE_XY + sight * 30]).buffer(5))
for _ in range(16000):
    p = CENTRE + rng.uniform(-RADIUS, RADIUS, 2)
    away = np.linalg.norm(p - G)
    if DARKNESS and (abs((p - EYE_XY) @ [-sight[1], sight[0]]) < 7 + .16 * max(0, (p - EYE_XY) @ sight) and (p - EYE_XY) @ sight < 62 or bare_at(p) > .2):
        continue
    if np.linalg.norm(p - CENTRE) > RADIUS - 4 or rng.random() > (1 if away < 48 else .16) or clear.contains(Point(*p)) or not is_free(p[None])[0]:
        continue
    if all(np.linalg.norm(p - q) > (6.6 if away < 48 else 8.5) for q in grove):
        grove.append(p)
outside = city.far_trees[np.hypot(*(city.far_trees - CENTRE).T) > RADIUS]
grove = np.concatenate([grove, outside])
kinds = rng.integers(0, 5, len(grove))
sizes = rng.uniform(.85, 1.3, len(grove)) * (.8 if DARKNESS else 1)
for k in range(5):
    wood, crown, count = olive(str(k), 60 if DRAFT else 90)
    for part, source in (("wood", wood), ("crown", crown)):
        state = rng.bit_generator.state  # same heading for trunk and crown
        scatter(f"set-{part}-at-{k}", source, grove[kinds == k], sizes[kinds == k])
        if part == "wood":
            rng.bit_generator.state = state
print("olive trees", len(grove), "twigs", count)

# --- Stones, terrace walls and grass ----------------------------------------------------------
stones = []
for k in range(4):
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=3, radius=.5)
    s = bpy.context.object
    s.name = f"set-stone-{k}"
    co = np.empty(len(s.data.vertices) * 3)
    s.data.vertices.foreach_get("co", co)
    co = co.reshape(-1, 3)
    co = np.sign(co) * np.abs(co) ** .72 * (1 + .12 * sum(np.sin(co @ rng.normal(0, 5, 3) + rng.uniform(0, 6)) for _ in range(3)))[:, None] * [1, .8, .62]
    s.data.vertices.foreach_set("co", co.ravel())
    s.data.materials.append(rock)
    stones.append(s)
spots = np.argwhere(wallness > 0)
spots = spots[rng.random(len(spots)) < .34]
wall_xy = np.c_[px[0, spots[:, 1]], py[spots[:, 0], 0]] + rng.uniform(-.15, .15, (len(spots), 2))
loose = CENTRE + rng.uniform(-RADIUS, RADIUS, (9000 if DARKNESS else 26000, 2))
loose = loose[np.hypot(*(loose - CENTRE).T) < RADIUS - 6]
free = np.concatenate([is_free(wall_xy), is_free(loose)])
everywhere = np.concatenate([wall_xy, loose])
size = np.concatenate([rng.uniform(.28, .62, len(wall_xy)), np.clip(rng.lognormal(-2.0, .6, len(loose)), .05, 1.1)])
everywhere, size = everywhere[free], size[free]
kind = rng.integers(0, 4, len(everywhere))
for k in range(4):
    scatter(f"set-stones-at-{k}", stones[k], everywhere[kind == k], size[kind == k], sink=.08, tilt=.25)

# Low scrub on the open slopes
far = CENTRE + rng.uniform(-RADIUS, RADIUS, (11000, 2))
far = far[(np.hypot(*(far - CENTRE).T) < RADIUS - 5) & is_free(far)]
patchy = map_coordinates(n1 + n2, [(far[:, 1] - py[0, 0]) / CELL, (far[:, 0] - px[0, 0]) / CELL], order=1)
scrub_xy = far[(patchy + rng.normal(0, .9, len(far)) > .9) & (map_coordinates(trod, [(far[:, 1] - py[0, 0]) / CELL, (far[:, 0] - px[0, 0]) / CELL], order=1) < .2)]
if DARKNESS:  # keep the rock and the view towards it open
    open_ = np.array([bare_at(p) < .15 and not (abs((p - EYE_XY) @ [-sight[1], sight[0]]) < 9 and (p - EYE_XY) @ sight < 36) for p in scrub_xy])
    scrub_xy = scrub_xy[open_]

grass = bpy.data.materials.new("set-grass")
grass.use_nodes = True
shader = next(node for node in grass.node_tree.nodes if node.type == "BSDF_PRINCIPLED")
shader.inputs["Base Color"].default_value, shader.inputs["Roughness"].default_value = (.12, .135, .045, 1), .6
away = rng.uniform(0, 1, 120000) ** .6 * (62 if DARKNESS else 130)
turn = rng.uniform(0, 2 * math.pi, len(away))
tufts = EYE_XY + sight * (30 if DARKNESS else 45) + np.c_[np.cos(turn), np.sin(turn)] * away[:, None]
tufts = tufts[(np.hypot(*(tufts - CENTRE).T) < RADIUS - 8) & (np.hypot(*(tufts - EYE_XY).T) > (5 if DARKNESS else 0))]
i, j = ((tufts[:, 1] - py[0, 0]) / CELL).astype(int).clip(0, N - 1), ((tufts[:, 0] - px[0, 0]) / CELL).astype(int).clip(0, N - 1)
tufts = tufts[(trod[i, j] < .25) & ((bare[i, j] < .15) if DARKNESS else True) & (wallness[i, j] < .5) & (n2[i, j] + rng.normal(0, .8, len(i)) > -.5)]
kind = rng.integers(0, 3, len(tufts))
for k in range(3):
    blades = 70
    root = rng.normal(0, .16, (blades, 2))
    lean, tall = rng.normal(0, .11, (blades, 2)) + root * .5, rng.uniform(.10, .34, (blades, 1))
    side = rng.normal(0, 1, (blades, 2))
    side *= .006 / np.linalg.norm(side, axis=1)[:, None]
    quad = np.stack([np.c_[root - side, np.zeros(blades)], np.c_[root + side, np.zeros(blades)],
                     np.c_[root + lean + side * .3, tall], np.c_[root + lean - side * .3, tall]], 1).reshape(-1, 3)
    source = city.add_mesh(f"set-tuft-{k}", quad, np.arange(len(quad)).reshape(-1, 4), grass)
    scatter(f"set-grass-at-{k}", source, tufts[kind == k], rng.uniform(.7, 1.6, (kind == k).sum()) * (.62 if DARKNESS else 1))

bush_leaf = city.material("set-bush-leaf", colour=(.055, .066, .026), random=.4)
for k in range(2):
    c = rng.normal(0, 1, (900, 3)) * [.34, .34, .24] + [0, 0, .3]
    u, v = rng.normal(0, .07, (2, 900, 3))
    quad = np.stack([c - u, c + v, c + u, c - v], 1).reshape(-1, 3)
    bush = city.add_mesh(f"set-bush-{k}", quad, np.arange(len(quad)).reshape(-1, 4), bush_leaf)
    scatter(f"set-bushes-at-{k}", bush, scrub_xy[k::2], np.clip(rng.lognormal(-.25, .4, len(scrub_xy[k::2])), .3, 2))

# Farm buildings of the map model that stand inside the detailed set
mesh = bpy.data.objects["houses"].data
co = np.empty(len(mesh.vertices) * 3)
mesh.vertices.foreach_get("co", co)
co = co.reshape(-1, 3)
co[np.hypot(*(co[:, :2] - city.GETHSEMANE).T) < 90, 2] = -500
mesh.vertices.foreach_set("co", co.ravel())
mesh.update()

# --- Masonry on walls and houses, lamps in the city, the fire on the altar -----------------------
stone = city.stone
if "set-courses" not in stone.node_tree.nodes:
    n, link = stone.node_tree.nodes, stone.node_tree.links
    shader = next(node for node in n if node.type == "BSDF_PRINCIPLED")
    split, join, add = n.new("ShaderNodeSeparateXYZ"), n.new("ShaderNodeCombineXYZ"), n.new("ShaderNodeMath")
    link.new(n.new("ShaderNodeNewGeometry").outputs["Position"], split.inputs[0])
    link.new(split.outputs[0], add.inputs[0])
    link.new(split.outputs[1], add.inputs[1])
    link.new(add.outputs[0], join.inputs[0])
    link.new(split.outputs[2], join.inputs[1])
    brick = n.new("ShaderNodeTexBrick")
    brick.name = "set-courses"
    for key, value in (("Scale", 1), ("Brick Width", 2.6), ("Row Height", 1.1), ("Mortar Size", .07), ("Mortar Smooth", .4)):
        brick.inputs[key].default_value = value
    brick.inputs["Color1"].default_value, brick.inputs["Color2"].default_value, brick.inputs["Mortar"].default_value = (1, 1, 1, 1), (.80, .78, .76, 1), (.50, .46, .42, 1)
    link.new(join.outputs[0], brick.inputs["Vector"])
    tint = n.new("ShaderNodeMix")
    tint.data_type, tint.blend_type = "RGBA", "MULTIPLY"
    tint.inputs[0].default_value = 1
    link.new(shader.inputs["Base Color"].links[0].from_socket, tint.inputs[6])
    link.new(brick.outputs["Color"], tint.inputs[7])
    link.new(tint.outputs[2], shader.inputs["Base Color"])


def glow(name, colour, strength):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    shader = next(node for node in mat.node_tree.nodes if node.type == "BSDF_PRINCIPLED")
    shader.inputs["Base Color"].default_value = (0, 0, 0, 1)
    shader.inputs["Emission Color"].default_value, shader.inputs["Emission Strength"].default_value = (*colour, 1), strength
    return mat


lamps = []
for corners in city.houses.v:  # dim oil lamps behind some of the windows that face this way
    if rng.random() > (.07 if DARKNESS else .16) or corners[4:8, 2].max() - corners[:4, 2].min() < 6:
        continue
    k = np.argmax(((corners[[1, 2, 3, 0], :2] + corners[:4, :2]) / 2 - corners[:4, :2].mean(0)) @ -sight)
    a, b = corners[k], corners[(k + 1) % 4]
    d = (b - a) / np.linalg.norm(b - a)
    out = np.array([d[1], -d[0], 0])
    c = a + (b - a) * rng.uniform(.25, .75) + out * .06
    c[2] = corners[4:8, 2].max() - rng.uniform(1.9, 2.5)
    lamps.append([c - d * .35, c + d * .35, c + d * .35 + [0, 0, .9], c - d * .35 + [0, 0, .9]])
lamps = np.array(lamps).reshape(-1, 3)
city.add_mesh("set-lamps", lamps, np.arange(len(lamps)).reshape(-1, 4), glow("set-lamp", (1, .50, .16), 60))
print("lamps", len(lamps) // 4)
C, ue, un, top = city.C, city.ue, city.un, city.floor

details = city.Boxes()
GOLD = np.array([.80, .56, .20])
front = C + ue * -6.3  # the tall open porch of the sanctuary, facing east
details.add(city.rect(front, ue, un, .5, 13), top, top + 23, GOLD, GOLD)
details.add(city.rect(front + ue * .1, ue, un, .6, 10.5), top, top + 21, np.array([.05, .035, .02]), GOLD)
for n in (-22, -11, 11, 22):
    details.add(city.rect(front + un * n, ue, un, 1.4, 1.8), top, top + 41, city.WHITE * 1.12, city.WHITE)
details.add(city.rect(front, ue, un, 1.6, 50.5), top + 40.5, top + 42, GOLD, GOLD)
ne, se = city.ne, city.se  # shallow pilasters on the outside of the porticoes, as on other walls of Herod
along = (se - ne) / np.linalg.norm(se - ne)
for d in np.arange(3, np.linalg.norm(se - ne) - 2, 6.4):
    details.add(city.rect(ne + along * d, along, np.array([-along[1], along[0]]), 1.7, .7), city.MOUNT_Z - .5, city.MOUNT_Z + 12.2, city.LIME * 1.12, city.LIME * 1.1)
details.build("set-temple", stone)
altar = C + ue * 9 + un * -5
fire = bpy.data.objects.new("set-fire", bpy.data.lights.new("set-fire", "POINT"))
fire.data.energy, fire.data.color, fire.data.shadow_soft_size = 5200, (1, .46, .14), 2.5
fire.location = (*altar, top + 9)
scene.collection.objects.link(fire)

if DARKNESS:  # three bare crosses on the rock: square beams, a crossbar and a wedge of stones at the foot
    timber = bumpy(city.material("set-timber", colour=(.15, .108, .075), noise=.3, noise_scale=3), 9, .8)
    for k, (east, north, tall) in enumerate(((.2, 1.8, 4.0), (-4.2, .8, 3.5), (4.3, .6, 3.55))):
        foot_xy = G + [east, north]
        z0 = on_ground(foot_xy[:1], foot_xy[1:])[0]
        turn = math.radians((4, -9, 13)[k])
        for size, at in (((.21, .19, tall + .8), (tall - .8) / 2), ((2.0, .15, .17), tall - .42)):
            bpy.ops.mesh.primitive_cube_add(size=1, location=(*(foot_xy + ([0, .16] if size[0] > 1 else [0, 0])), z0 + at))
            beam = bpy.context.object
            beam.name, beam.scale, beam.rotation_euler = f"set-beam-{k}-{size[0]}", size, (0, math.radians((0, 1.5, -2)[k]), turn)
            beam.data.materials.append(timber)
        ring = rng.uniform(0, 2 * math.pi, 9)
        scatter(f"set-wedge-{k}", stones[k], foot_xy + np.c_[np.cos(ring), np.sin(ring)] * .3, rng.uniform(.22, .42, 9), tilt=.3)

# --- Moonlight and camera ---------------------------------------------------------------------
moon = city.sun
azimuth, altitude = math.radians(152), math.radians(50)
moon.rotation_euler = (math.pi / 2 - altitude, 0, math.pi - azimuth)
moon.data.energy, moon.data.angle, moon.data.color = 4.4, math.radians(.53), (.50, .70, 1)
sky = city.background
sky.inputs[0].default_value, sky.inputs[1].default_value = (.16, .27, .55, 1), .10
if DARKNESS:  # a dull glow from the south, where the midday sun is hidden
    azimuth, altitude = math.radians(222), math.radians(38)
    moon.rotation_euler = (math.pi / 2 - altitude, 0, math.pi - azimuth)
    moon.data.energy, moon.data.angle, moon.data.color = 2.6, math.radians(14), (1, .86, .70)
    sky.inputs[0].default_value, sky.inputs[1].default_value = (.42, .47, .56, 1), .55
camera = city.camera
eye = np.array([*EYE_XY, on_ground(EYE_XY[:1], EYE_XY[1:])[0] + EYE_UP])
camera.data.type, camera.data.lens, camera.data.clip_start, camera.data.clip_end = "PERSP", 30 if DARKNESS else 31, .3, 12000
direction = AIM - eye
camera.location = eye
camera.rotation_euler = (math.atan2(np.hypot(*direction[:2]), -direction[2]), 0, math.atan2(-direction[0], direction[1]))
scene.render.resolution_x, scene.render.resolution_y = SIZE
scene.cycles.samples, scene.cycles.max_bounces = SAMPLES, 4
scene.view_settings.exposure = .95
scene.view_settings.look = "AgX - High Contrast"
layer = scene.view_layers[0]


def render(name):
    scene.render.filepath = str(city.texture.parent / f"{name}.png")
    bpy.ops.render.render(write_still=True)
    return np.asarray(Image.open(scene.render.filepath).convert("RGBA")).astype(float) / 255


scene.render.film_transparent, scene.render.image_settings.color_mode = DARKNESS, "RGBA" if DARKNESS else "RGB"
beauty = render("scene")
beauty, open_sky = beauty[..., :3], 1 - beauty[..., 3:]
scene.render.film_transparent, scene.render.image_settings.color_mode = False, "RGB"

# Distance to the camera, rendered as brightness: used for night haze and to find the sky
probe = bpy.data.materials.new("set-distance")
probe.use_nodes = True
n, link = probe.node_tree.nodes, probe.node_tree.links
n.clear()
emit, divide = n.new("ShaderNodeEmission"), n.new("ShaderNodeMath")
divide.operation, divide.inputs[1].default_value = "DIVIDE", 1500
link.new(n.new("ShaderNodeCameraData").outputs["View Distance"], divide.inputs[0])
link.new(divide.outputs[0], emit.inputs["Color"])
link.new(emit.outputs[0], n.new("ShaderNodeOutputMaterial").inputs["Surface"])
layer.material_override = probe
settings = scene.view_settings
keep = settings.view_transform, settings.look, settings.exposure, sky.inputs[1].default_value
settings.look = "None"
settings.view_transform, settings.look, settings.exposure = "Raw", "None", 0
sky.inputs[0].default_value, sky.inputs[1].default_value = (1, 1, 1, 1), 1
scene.cycles.samples, scene.cycles.use_denoising = 16, False
away = render("distance")[..., 0]
layer.material_override = None
settings.look = "None"
settings.view_transform, settings.look, settings.exposure = keep[:3]
scene.cycles.use_denoising = True

h, w = away.shape
unit = w / 1920
heaven = np.clip((away - .985) / .015, 0, 1)


def under_moon(beauty):
    rise = np.linspace(0, 1, h)[:, None]
    night = np.array([.030, .052, .115]) + (np.array([.16, .205, .30]) - [.030, .052, .115]) * np.clip(rise / .42, 0, 1)[..., None] ** 1.8
    night = np.broadcast_to(night, (h, w, 3)).copy()
    stars = np.zeros((h, w, 3))
    for _ in range(420):
        y, x = int(rng.uniform(0, h * .5)), int(rng.uniform(0, w))
        stars[y, x] = min(1, .10 + rng.pareto(2.6) * .22) * np.array([1, rng.uniform(.88, 1), rng.uniform(.82, 1.1)])
    stars = np.stack([gaussian_filter(stars[..., k], .85 * max(unit, .6)) * (7.5 if unit > .6 else 3) for k in range(3)], -1)
    night += stars * (1 - np.clip(rise / .42, 0, 1))[..., None]
    haze = 1 - np.exp(-np.clip(away * 1500 - 180, 0, None) / 2600)
    image = beauty + (np.array([.15, .195, .29]) - beauty) * haze[..., None]
    image = image * (1 - heaven[..., None]) + night * heaven[..., None]
    warmth = np.clip((image[..., 0] - image[..., 2]) * 3.5 + .25, 0, 1)[..., None]
    image = np.clip(image, 0, 1) ** 1.18 * (np.array([.85, .95, 1.11]) + (np.array([1.12, 1.02, .92]) - [.85, .95, 1.11]) * warmth)
    bright = np.clip(image - .62, 0, 1)
    image += np.stack([gaussian_filter(bright[..., k], 9 * unit) for k in range(3)], -1) * 1.1  # glow around lamps and fire
    return image


def under_darkness(beauty):
    """A closed, leaden sky: clouds on a flat layer above the city, with a dull strip of light low in the distance."""
    turn = np.array(camera.rotation_euler.to_matrix())
    sx_, sy_ = np.meshgrid((np.arange(w) + .5) / w - .5, .5 * h / w - (np.arange(h) + .5) / w)
    rays = np.stack([sx_, sy_, np.full((h, w), -camera.data.lens / 36)], -1) @ turn.T
    rays /= np.linalg.norm(rays, axis=-1, keepdims=True)
    up = np.clip(rays[..., 2], .012, 1)
    cx_, cy_ = rays[..., 0] / (up + .10), rays[..., 1] / (up + .10)
    warp = city.noise(cx_, cy_, .55, 21)
    cloud = sum(weight * city.noise(cx_ + .10 * warp, cy_ - .08 * warp, scale, 22 + k)
                for k, (scale, weight) in enumerate(((.95, .50), (.42, .42), (.19, .28), (.085, .17), (.04, .10), (.018, .05))))
    lit = np.clip(.45 + .40 * cloud, 0, 1)[..., None] ** 1.3
    dark = np.array([.07, .078, .095]) + (np.array([.37, .38, .40]) - [.07, .078, .095]) * lit
    strip = np.exp(-np.clip(rays[..., 2], 0, 1) / .10)[..., None] * (.6 + .4 * lit)
    dark = dark + (np.array([.66, .57, .455]) - dark) * strip * .8
    near_ = np.where(open_sky[..., 0] > .004, minimum_filter(away, 5), away)  # outlines are as hazy as the thing itself
    haze = 1 - np.exp(-np.clip(near_ * 1500 - 40, 0, None) / 1500)
    image = beauty + (np.array([.36, .34, .32]) - beauty) * haze[..., None]
    image = image * (1 - open_sky) + dark * open_sky
    grey = image.mean(-1, keepdims=True)
    return np.clip(grey + (image - grey) * .85, 0, 1) ** 1.05 * 1.10


image = (under_darkness if DARKNESS else under_moon)(beauty)
yy, xx = np.mgrid[-1:1:h * 1j, -1:1:w * 1j]
image *= (1 - .22 * np.clip(xx ** 2 * .7 + yy ** 2 * .6 - .25, 0, 1))[..., None]
image += rng.normal(0, .006, (h, w, 1))
Image.fromarray((np.clip(image, 0, 1) * 255).astype("uint8")).save(OUT, quality=82, method=6)
print(OUT, OUT.stat().st_size)
