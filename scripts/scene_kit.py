"""Shared by the detailed scenes (render-gethsemane.py, render-praetorium.py, render-golgotha.py, render-street.py): scanned materials and models,
Herodian masonry and the photographed sky. Scans come from Poly Haven (polyhaven.com, CC0) and are
downloaded once to the temporary folder.
"""
import ctypes
import gc
import importlib
import json
import math
import sys
import tempfile
import urllib.request
from pathlib import Path

import bpy
import numpy as np
from PIL import Image

city = importlib.import_module("render-map")
scene = city.scene
rng = np.random.default_rng(27)
origin = np.zeros(3)  # set by the scene: where its local axes start in the city model
LIMESTONE, WHITE = np.array([.56, .445, .295]), np.array([.68, .585, .44])

for name, value in list(vars(city).items()):  # layers of the painted map texture: 3 GB that no scene needs
    if isinstance(value, np.ndarray) and value.nbytes > 100e6:
        delattr(city, name)


def shift_down(name, x0, x1, y0, y1, drop):
    mesh = bpy.data.objects[name].data
    co = np.empty(len(mesh.vertices) * 3)
    mesh.vertices.foreach_get("co", co)
    co = co.reshape(-1, 3)
    x, y = co[:, 0] - origin[0], co[:, 1] - origin[1]
    co[(x > x0) & (x < x1) & (y > y0) & (y < y1) & (co[:, 2] > -100), 2] -= drop
    mesh.vertices.foreach_set("co", co.ravel())
    mesh.update()


# --- Scans and materials ----------------------------------------------------------------------
CACHE = Path(tempfile.gettempdir()) / "polyhaven"
CACHE.mkdir(exist_ok=True)


def fetch(url):
    return urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "scene-render/1.0"}), timeout=120).read()


def download(asset, kind, size, form):
    path = CACHE / f"{asset}-{kind}-{size}.{form}"
    if not path.exists():
        files = json.loads(fetch(f"https://api.polyhaven.com/files/{asset}"))
        path.write_bytes(fetch(files[kind][size][form]["url"]))
    return path


def scan(asset, kind):
    image = bpy.data.images.load(str(download(asset, kind, "2k", "jpg")), check_existing=True)
    if kind != "Diffuse":
        image.colorspace_settings.name = "Non-Color"
    return image


def average(asset):
    return (np.asarray(Image.open(download(asset, "Diffuse", "2k", "jpg")).convert("RGB").resize((64, 64))) / 255.) ** 2.2


def nodes_of(name):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    n, link = mat.node_tree.nodes, mat.node_tree.links
    return mat, n, link, next(node for node in n if node.type == "BSDF_PRINCIPLED")


def model(asset, size="1k"):
    """The highest-detail meshes of a scanned model, by name, not yet in the scene."""
    folder = CACHE / f"{asset}-{size}"
    path = folder / f"{asset}.blend"
    if not path.exists():
        files = json.loads(fetch(f"https://api.polyhaven.com/files/{asset}"))["blend"][size]["blend"]
        for name, entry in files["include"].items():
            target = (folder / name).resolve()
            if folder.resolve() not in target.parents:
                raise ValueError(name)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(fetch(entry["url"]))
        path.write_bytes(fetch(files["url"]))
    with bpy.data.libraries.load(str(path)) as (source, wanted):
        wanted.objects = [name for name in source.objects if "_LOD" not in name or name.endswith("_LOD0")]
    found = {}
    for o in wanted.objects:
        if o.type == "MESH":
            found[o.name] = o
            o.name = "set-" + o.name
    return found


def regrade(mat, saturation, tint):
    """Pull the colours of a scan towards those of its new surroundings."""
    n, link = mat.node_tree.nodes, mat.node_tree.links
    if "set-graded" in mat:
        return
    mat["set-graded"] = True
    for photo in [node for node in n if node.type == "TEX_IMAGE" and node.image and "_diff" in node.image.name.lower()]:
        hsv, mix = n.new("ShaderNodeHueSaturation"), n.new("ShaderNodeMix")
        targets = [out.to_socket for out in photo.outputs["Color"].links]
        hsv.inputs["Saturation"].default_value = saturation
        link.new(photo.outputs["Color"], hsv.inputs["Color"])
        mix.data_type, mix.blend_type = "RGBA", "MULTIPLY"
        mix.inputs[0].default_value, mix.inputs[7].default_value = 1, (*tint, 1)
        link.new(hsv.outputs[0], mix.inputs[6])
        for target in targets:
            link.new(mix.outputs[2], target)


def scans(asset, saturation, colour):
    found = {k: o for k, o in model(asset).items() if "geo" not in k and "UV" not in k}
    for o in found.values():
        for mat in o.data.materials:
            regrade(mat, saturation, colour)
    return list(found.values())


def worn(name, colour=None, rough=(.7, .95), bump=1., dirt=.6, streaks=.35, grain=1., metallic=0., splash=0., scanned=(), per_block=True, dust=0.):
    """Weathered surface: tint per block, blotches, rain streaks, dirt in the corners, pits and soft edges.

    scanned = (asset, metres per tile, strength, relief in metres): photographed detail, relative to its own average
    colour so the tint stays in charge, and shifted per block so neighbouring stones never continue one another."""
    mat, n, link, shader = nodes_of(name)
    where = n.new("ShaderNodeNewGeometry").outputs["Position"]

    def noise(scale, detail=6, stretch=None, kind="ShaderNodeTexNoise"):
        tex = n.new(kind)
        tex.inputs["Scale"].default_value = scale
        if "Detail" in tex.inputs:
            tex.inputs["Detail"].default_value = detail
        source = where
        if stretch:
            m = n.new("ShaderNodeVectorMath")
            m.operation, m.inputs[1].default_value = "MULTIPLY", stretch
            link.new(where, m.inputs[0])
            source = m.outputs[0]
        link.new(source, tex.inputs["Vector"])
        return tex.outputs[0]

    def ramp(value, lo, hi, a, b):
        r = n.new("ShaderNodeMapRange")
        for key, v in zip(("From Min", "From Max", "To Min", "To Max"), (lo, hi, a, b)):
            r.inputs[key].default_value = v
        link.new(value, r.inputs["Value"])
        return r.outputs[0]

    def blend(kind, factor, a, b):
        m = n.new("ShaderNodeMix")
        m.data_type, m.blend_type = "RGBA", kind
        for value, socket in ((factor, m.inputs[0]), (a, m.inputs[6]), (b, m.inputs[7])):
            if hasattr(value, "links"):
                link.new(value, socket)
            else:
                socket.default_value = value if np.isscalar(value) else (*value, 1)
        return m.outputs[2]

    def photo(asset, kind, metres):
        shift, place = n.new("ShaderNodeVectorMath"), n.new("ShaderNodeVectorMath")
        shift.operation, shift.inputs[1].default_value = "SCALE", (0, 0, 0)
        shift.inputs["Scale"].default_value = 41.7
        if colour is None and per_block:
            link.new(tint.outputs[0], shift.inputs[0])
        place.operation = "MULTIPLY_ADD"
        link.new(where, place.inputs[0])
        place.inputs[1].default_value = (1 / metres,) * 3
        link.new(shift.outputs[0], place.inputs[2])
        tex = n.new("ShaderNodeTexImage")
        tex.image, tex.projection, tex.projection_blend = scan(asset, kind), "BOX", .15
        link.new(place.outputs[0], tex.inputs["Vector"])
        return tex.outputs[0]

    if colour is None:
        tint = n.new("ShaderNodeVertexColor")
        tint.layer_name = "tint"
        out = tint.outputs[0]
    else:
        out = tuple(colour)
    out = blend("MULTIPLY", 1, out, ramp(noise(.45), .3, .7, .84, 1.10))
    for asset, metres, strength, _ in scanned:
        relative = n.new("ShaderNodeVectorMath")
        relative.operation, relative.inputs[1].default_value = "DIVIDE", average(asset).mean((0, 1))
        link.new(photo(asset, "Diffuse", metres), relative.inputs[0])
        m = blend("MULTIPLY", strength, out, (1, 1, 1))
        link.new(relative.outputs[0], m.node.inputs[7])
        out = m
    out = blend("MULTIPLY", ramp(noise(2.3, 9), .42, .68, 0, .55 * grain), out, (.80, .68, .52))
    out = blend("MULTIPLY", ramp(noise(26, 8), .45, .75, 0, .45 * grain), out, (.62, .55, .47))
    if streaks:
        out = blend("MULTIPLY", ramp(noise(1, 7, (2.6, 2.6, .16)), .50, .74, 0, streaks), out, (.42, .37, .31))
    if splash:  # rising damp and dust near the ground, with an uneven edge
        split, lift = n.new("ShaderNodeSeparateXYZ"), n.new("ShaderNodeMath")
        link.new(where, split.inputs[0])
        lift.operation, lift.use_clamp = "MULTIPLY_ADD", False
        link.new(noise(1.7, 8), lift.inputs[0])
        lift.inputs[1].default_value = -2.6
        link.new(split.outputs[2], lift.inputs[2])
        out = blend("MULTIPLY", ramp(lift.outputs[0], origin[2] - 1.5, origin[2] + .5, splash, 0), out, (.56, .47, .37))
    if dust:  # blown sand that stays behind in patches
        out = blend("MIX", ramp(noise(.8, 9), .44, .72, 0, dust), out, (.47, .375, .255))
    if dirt:
        ao = n.new("ShaderNodeAmbientOcclusion")
        ao.samples, ao.inputs["Distance"].default_value = 6, .22
        out = blend("MIX", ramp(ao.outputs["AO"], .35, .95, dirt, 0), out, (.20, .15, .095))
    link.new(out, shader.inputs["Base Color"])
    link.new(ramp(noise(3.1, 8), .3, .7, *rough), shader.inputs["Roughness"])
    shader.inputs["Metallic"].default_value = metallic
    last = None
    for scale, height, detail in ((5, .012, 6), (38, .0035, 8), (150, .0012, 4)):
        b = n.new("ShaderNodeBump")
        b.inputs["Strength"].default_value, b.inputs["Distance"].default_value = min(1, .8 * bump), height * 3 * bump
        link.new(noise(scale, detail), b.inputs["Height"])
        if last:
            link.new(last, b.inputs["Normal"])
        last = b.outputs[0]
    for asset, metres, _, relief in scanned:
        b = n.new("ShaderNodeBump")
        b.inputs["Strength"].default_value, b.inputs["Distance"].default_value = 1, relief
        link.new(photo(asset, "Displacement", metres), b.inputs["Height"])
        link.new(last, b.inputs["Normal"])
        last = b.outputs[0]
    link.new(last, shader.inputs["Normal"])
    return mat


def greyed(mat, saturation=.25):
    """Take most of the colour out of the photographs in a material made by worn()."""
    tree = mat.node_tree
    for photo in [n for n in tree.nodes if n.type == "TEX_IMAGE" and "Diffuse" in n.image.filepath]:
        plain = tree.nodes.new("ShaderNodeHueSaturation")
        plain.inputs["Saturation"].default_value = saturation
        for target in [out.to_socket for out in photo.outputs["Color"].links]:
            tree.links.new(plain.outputs[0], target)
            if target.node.type == "VECT_MATH":  # worn() divides by the average colour, which is now greyer too
                mean = np.array(target.node.inputs[1].default_value)
                target.node.inputs[1].default_value = mean.mean() + saturation * (mean - mean.mean())
        tree.links.new(photo.outputs["Color"], plain.inputs["Color"])


def leafy(name, colour, back):
    mat, n, link, shader = nodes_of(name)
    shader.inputs["Base Color"].default_value, shader.inputs["Roughness"].default_value = (*colour, 1), .45
    glow = n.new("ShaderNodeBsdfTranslucent")
    glow.inputs[0].default_value = (*back, 1)
    add = n.new("ShaderNodeMixShader")
    add.inputs[0].default_value = .35
    link.new(shader.outputs[0], add.inputs[1])
    link.new(glow.outputs[0], add.inputs[2])
    link.new(add.outputs[0], next(node for node in n if node.type == "OUTPUT_MATERIAL").inputs[0])
    return mat


def cloth(name, colour):
    mat, n, link, shader = nodes_of(name)
    shader.inputs["Base Color"].default_value, shader.inputs["Roughness"].default_value = (*colour, 1), .9
    shader.inputs["Sheen Weight"].default_value = .3
    return mat


def photographed_sky(asset, azimuth, light, backdrop, quantile=.985, size="4k"):
    """A panorama as sky, turned so that its own sun stands at azimuth; the sun itself is cut out and is a lamp."""
    n, link, background = scene.world.node_tree.nodes, scene.world.node_tree.links, city.background
    for old in [o for o in n if o.type not in ("BACKGROUND", "OUTPUT_WORLD")]:
        n.remove(old)
    panorama = bpy.data.images.load(str(download(asset, "hdri", size, "hdr")))
    wide, tall = panorama.size
    pixels = np.empty(wide * tall * 4, np.float32)
    panorama.pixels.foreach_get(pixels)
    shine = pixels.reshape(tall, wide, 4)
    column_ = np.unravel_index(shine[..., :3].sum(-1).argmax(), (tall, wide))[1]
    shine[..., :3] = np.minimum(shine[..., :3], np.quantile(shine[tall // 2:, :, :3], quantile))  # the sun itself is a lamp, lower in the sky
    panorama.pixels.foreach_set(pixels)
    panorama.update()
    sky, turn = n.new("ShaderNodeTexEnvironment"), n.new("ShaderNodeMapping")
    sky.image = panorama
    # in Blender the middle of a panorama lies towards -X, and it runs clockwise
    seen = (1 - (column_ + .5) / wide) * 2 * math.pi
    turn.inputs["Rotation"].default_value = (0, 0, seen - (math.pi / 2 - azimuth))
    link.new(n.new("ShaderNodeTexCoord").outputs["Generated"], turn.inputs["Vector"])
    link.new(turn.outputs[0], sky.inputs["Vector"])
    link.new(sky.outputs[0], background.inputs[0])
    scene.world.cycles.sampling_method, scene.world.cycles.sample_map_resolution = "MANUAL", 1024
    direct, level = n.new("ShaderNodeLightPath"), n.new("ShaderNodeMapRange")
    link.new(direct.outputs["Is Camera Ray"], level.inputs["Value"])
    link.new(level.outputs[0], background.inputs[1])
    level.inputs["To Min"].default_value, level.inputs["To Max"].default_value = light, backdrop


# --- Building blocks ----------------------------------------------------------------------------
class Mesh:
    def __init__(self):
        self.verts, self.faces, self.tints, self.count = [], [], [], 0

    def add(self, verts, faces, tint=(.6, .5, .36)):
        verts, faces = np.asarray(verts, float).reshape(-1, 3), np.asarray(faces)
        self.verts.append(verts)
        self.faces.append(faces + self.count)
        self.tints.append(np.broadcast_to(tint, (len(faces), 3)))
        self.count += len(verts)

    def build(self, name, mat, smooth=False):
        return city.add_mesh("set-" + name, np.concatenate(self.verts) + origin, np.concatenate(self.faces), mat,
                             tints=np.clip(np.concatenate(self.tints), 0, 1), smooth=smooth)


CUBE = np.array([[0, 3, 2, 1], [4, 5, 6, 7], [0, 1, 5, 4], [1, 2, 6, 5], [2, 3, 7, 6], [3, 0, 4, 7]])


def box(mesh, x0, x1, y0, y1, z0, z1, tint=LIMESTONE, bevel=.015):
    """Box with bevelled edges: the bevel is what makes an edge catch the light."""
    c, h = np.array([x0 + x1, y0 + y1, z0 + z1]) / 2, np.array([x1 - x0, y1 - y0, z1 - z0]) / 2
    b = min(bevel, h.min() * .4)
    signs = np.array([[-1, -1, -1], [1, -1, -1], [1, 1, -1], [-1, 1, -1], [-1, -1, 1], [1, -1, 1], [1, 1, 1], [-1, 1, 1]])
    verts = np.concatenate([c + signs * (h - b * (1 - np.eye(3)[k])) for k in range(3)])  # 8 corners, once per axis
    faces = []
    for f in CUBE:
        axis = int(np.argmax(np.ptp(signs[f], axis=0) == 0))
        faces.append(f + 8 * axis)
    for a in range(8):
        for other in range(a + 1, 8):
            differ = np.flatnonzero(signs[a] != signs[other])
            if len(differ) == 1:
                p, q = [k for k in range(3) if k != differ[0]]
                faces.append([a + 8 * p, other + 8 * p, other + 8 * q, a + 8 * q])
    faces += [[a, a + 8, a + 16, a + 24] for a in range(8)]  # the corners: triangles with an extra point on one side
    mesh.add(np.concatenate([verts, (verts[:8] + verts[16:]) / 2]), faces, tint)


def ashlar(mesh, start, u, width, height, course=1.08, colour=LIMESTONE, joint=.012, boss=.022, seed=None):
    """Herodian masonry: every block has a smooth margin around a slightly raised middle."""
    u = np.array([*u, 0.])
    normal, up, start = np.array([u[1], -u[0], 0]), np.array([0, 0, 1.]), np.asarray(start, float)
    rows = max(1, round(height / course))
    course = height / rows
    corners = np.array([[-1, -1], [1, -1], [1, 1], [-1, 1]])
    for row in range(rows):
        edges = [0.]
        while edges[-1] < width:
            edges.append(edges[-1] + course * rng.choice([1.2, 1.6, 2.1, 2.7]) * rng.uniform(.9, 1.1))
        edges = np.array(edges[:-1]) if width - edges[-2] < course * .6 and len(edges) > 2 else np.array(edges)
        edges[-1] = width
        for a, b in zip(edges, edges[1:]):
            half = np.array([b - a, course]) / 2
            mid = start + u * (a + b) / 2 + up * (row + .5) * course
            margin = min(.10, half.min() * .3)
            depth, jitter = rng.normal(0, .004), rng.normal(0, .004, (4, 2))
            rings = [(0, -.09), (joint * .5, -.012), (joint * .5 + .012, 0), (margin, 0), (margin + .022, boss * rng.uniform(.6, 1.3))]
            verts = [mid + (u * (corners[k, 0] * (half[0] - inset) + jitter[k, 0]) + up * (corners[k, 1] * (half[1] - inset) + jitter[k, 1]))
                     + normal * (out + depth) for inset, out in rings for k in range(4)]
            faces = [[4 * r + k, 4 * r + (k + 1) % 4, 4 * r + 4 + (k + 1) % 4, 4 * r + 4 + k] for r in range(len(rings) - 1) for k in range(4)]
            last = 4 * (len(rings) - 1)
            tone = colour * rng.normal(1, .10) * (1 + rng.normal(0, .03, 3))
            mesh.add(verts, faces + [[last, last + 1, last + 2, last + 3]], tone)


def masonry(mesh, x0, x1, y0, y1, z0, z1, faces="ESN", **kind):
    box(mesh, x0 + .08, x1 - .08, y0 + .08, y1 - .08, z0, z1 - .01, LIMESTONE * .5)
    for side, start, u, width in (("E", (x1, y0, z0), (0, 1), y1 - y0), ("S", (x0, y0, z0), (1, 0), x1 - x0),
                                  ("N", (x1, y1, z0), (-1, 0), x1 - x0), ("W", (x0, y1, z0), (0, -1), y1 - y0)):
        if side in faces:
            ashlar(mesh, start, u, width, z1 - z0, **kind)


def moulding(mesh, x0, x1, y0, y1, z, profile, tint=LIMESTONE):
    """Horizontal bands around a block; profile = (height, projection) from bottom to top."""
    for rise, out in profile:
        box(mesh, x0 - out, x1 + out, y0 - out, y1 + out, z, z + rise, tint * rng.normal(1, .02), .012)
        z += rise
    return z


def lathe(mesh, at, profile, sides=40, tint=LIMESTONE, flutes=0):
    a = np.linspace(0, 2 * math.pi, sides, endpoint=False)
    profile = np.asarray(profile, float)
    groove = 1 - (.045 * np.abs(np.sin(a * flutes / 2)) ** .7 if flutes else 0 * a)
    ring = np.stack([np.c_[np.cos(a) * r * groove, np.sin(a) * r * groove, np.full(sides, h)] for r, h in profile])
    k = np.arange(sides)
    faces = [np.stack([i * sides + k, i * sides + (k + 1) % sides, (i + 1) * sides + (k + 1) % sides, (i + 1) * sides + k], -1) for i in range(len(profile) - 1)]
    mesh.add(ring + np.asarray(at, float), np.concatenate(faces), tint)


def tube(mesh, points, radius, sides=10, tint=(.5, .4, .3)):
    points = np.asarray(points, float)
    radius = np.broadcast_to(radius, len(points))
    d = np.gradient(points, axis=0)
    d /= np.linalg.norm(d, axis=1)[:, None]
    side = np.cross(d, [.31, .27, .91] if abs(d[:, 2]).mean() < .8 else [.9, .4, .1])
    side /= np.linalg.norm(side, axis=1)[:, None]
    up = np.cross(d, side)
    a = np.linspace(0, 2 * math.pi, sides, endpoint=False)
    ring = points[:, None] + (side[:, None] * np.cos(a)[None, :, None] + up[:, None] * np.sin(a)[None, :, None]) * radius[:, None, None]
    k = np.arange(sides)
    mesh.add(ring, np.concatenate([np.stack([i * sides + k, i * sides + (k + 1) % sides, (i + 1) * sides + (k + 1) % sides, (i + 1) * sides + k], -1)
                                   for i in range(len(points) - 1)]), tint)


def column(mesh, x, y, z, height, r, tint=WHITE):
    lathe(mesh, (x, y, z), [(r * 1.30, 0), (r * 1.34, .10), (r * 1.22, .17), (r * 1.10, .20), (r * 1.18, .28), (r * 1.02, .34)], tint=tint)
    t = np.linspace(0, 1, 9)
    lathe(mesh, (x, y, z), np.c_[r * (1 - .14 * t ** 1.6), .34 + t * (height - .34 - .42)], 80, tint, flutes=20)
    lathe(mesh, (x, y, z + height - .42), [(r * .87, 0), (r * .94, .05), (r * .90, .07), (r * 1.22, .24)], tint=tint)
    box(mesh, x - r * 1.28, x + r * 1.28, y - r * 1.28, y + r * 1.28, z + height - .18, z + height, tint)


def merlons(trim, x0, x1, y0, y1, z, tint=LIMESTONE):
    for along in np.arange(y0, y1 - .5, 1.65):
        for x in (x1 - .45, x0):
            box(trim, x, x + .45, along, min(along + .95, y1), z, z + 1.0, tint * rng.normal(1, .04), .03)
    for along in np.arange(x0 + 1.65, x1 - 1., 1.65):
        for y in (y1 - .45, y0):
            box(trim, along, min(along + .95, x1), y, y + .45, z, z + 1.0, tint * rng.normal(1, .04), .03)


def turned(target, part, angle, at):
    """Add a part that was built around its own origin, turned and moved into place."""
    c, s = math.cos(angle), math.sin(angle)
    verts = np.concatenate(part.verts) @ np.array([[c, s, 0], [-s, c, 0], [0, 0, 1]]) + at
    target.verts.append(verts)
    target.faces.append(np.concatenate(part.faces) + target.count)
    target.tints.append(np.concatenate(part.tints))
    target.count += len(verts)


def slabs(rects, res, mesh, level=None):
    """Large worn paving stones, no two alike; level(x, y) is the height of the street."""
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
        if level:
            z += level(x, y)
        wobble = .012 * np.exp(-edge / .08)
        x, y = x + wobble * city.noise(y, x, .35, 54), y + wobble * city.noise(x, y, .35, 55)
        tone = LIMESTONE * np.array([.93, .94, .97]) * rng.normal(.97, .085) * (1 + rng.normal(0, .025, 3))
        mesh.add(np.stack([x, y, z], -1), quads, tone)


def palm(x, y, z, tall, wood, leaf):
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
    leaves.build(f"palm-leaves-{x:.0f}-{y:.0f}", leaf)


def herod_towers(wall, trim):
    """The three towers north of the palace, on the spot where the map has them."""
    for lon, size, rise in ((35.22795, 17, 40), (35.2284, 19, 45), (35.22885, 13, 28)):
        c = city.P(lon, 31.77629)
        foot, (x, y) = float(city.height(*c)[0]) - origin[2], c - origin[:2]
        half = size / 2
        masonry(wall, x - half, x + half, y - half, y + half, foot - 2, foot + rise * .62, colour=WHITE, course=1.5, boss=.05, joint=.03)
        t = moulding(trim, x - half, x + half, y - half, y + half, foot + rise * .62, ((.4, .2), (.4, .5), (.3, .8)), WHITE)
        merlons(trim, x - half, x + half, y - half, y + half, t, WHITE)
        half *= .64
        masonry(wall, x - half, x + half, y - half, y + half, t, foot + rise - 2, colour=WHITE, course=1.2, boss=.03, joint=.03)
        t = moulding(trim, x - half, x + half, y - half, y + half, foot + rise - 2, ((.3, .2), (.4, .6)), WHITE)
        merlons(trim, x - half, x + half, y - half, y + half, t, WHITE)


def scatter(name, source, at, scale, sink=0., tilt=0., heading=None):
    """One copy of source per point, with random heading unless given: instanced on small square faces."""
    at, scale = np.asarray(at, float), np.broadcast_to(scale, len(at)).astype(float)
    a = rng.uniform(0, 2 * math.pi, len(at)) if heading is None else np.asarray(heading)
    lean = rng.normal(0, tilt, (len(at), 2))
    centre = at + origin - np.c_[np.zeros((len(at), 2)), sink * scale]
    u = np.c_[np.cos(a), np.sin(a), lean[:, 0]] * scale[:, None] / 2
    v = np.c_[-np.sin(a), np.cos(a), lean[:, 1]] * scale[:, None] / 2
    verts = np.stack([centre - u - v, centre + u - v, centre + u + v, centre - u + v], 1).reshape(-1, 3)
    parent = city.add_mesh("set-" + name, verts, np.arange(len(verts)).reshape(-1, 4), bpy.data.materials["ground"])
    copy = source.copy()
    copy.location, copy.parent = (0, 0, 0), parent
    scene.collection.objects.link(copy)
    parent.instance_type, parent.use_instance_faces_scale = "FACES", True
    parent.show_instancer_for_render = False


# --- The city at night, seen from the Mount of Olives ---------------------------------------------
def glow(name, colour, strength):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    shader = next(node for node in mat.node_tree.nodes if node.type == "BSDF_PRINCIPLED")
    shader.inputs["Base Color"].default_value = (0, 0, 0, 1)
    shader.inputs["Emission Color"].default_value, shader.inputs["Emission Strength"].default_value = (*colour, 1), strength
    return mat


def courses():
    """Masonry on the walls and houses of the map model."""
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


def city_lamps(sight, rng):
    """Dim oil lamps behind some of the windows that face the viewer, who looks in the direction of sight."""
    lamps = []
    for corners in city.houses.v:
        if rng.random() > .16 or corners[4:8, 2].max() - corners[:4, 2].min() < 6:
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


def temple_front():
    """The porch of the sanctuary, pilasters along the porticoes and the fire on the altar."""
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
    details.build("set-temple", city.stone)
    altar = C + ue * 9 + un * -5
    fire = bpy.data.objects.new("set-fire", bpy.data.lights.new("set-fire", "POINT"))
    fire.data.energy, fire.data.color, fire.data.shadow_soft_size = 5200, (1, .46, .14), 2.5
    fire.location = (*altar, top + 9)
    scene.collection.objects.link(fire)


def haze(clear, reach, colour):
    """Haze in the surfaces themselves, from this distance on, so that a frame of a video needs no second render."""
    for material in bpy.data.materials:
        if not material.node_tree:
            continue
        n, link = material.node_tree.nodes, material.node_tree.links
        end = next((o for o in n if o.type == "OUTPUT_MATERIAL" and o.is_active_output), None)
        if not end or not end.inputs["Surface"].links:
            continue
        surface = end.inputs["Surface"].links[0].from_socket
        ray, amount, air, mix = (n.new("ShaderNode" + k) for k in ("LightPath", "Math", "Emission", "MixShader"))
        view, power, less = n.new("ShaderNodeCameraData"), n.new("ShaderNodeMath"), n.new("ShaderNodeMath")
        less.operation, less.inputs[1].default_value = "SUBTRACT", clear
        link.new(view.outputs["View Distance"], less.inputs[0])
        power.operation, power.inputs[0].default_value = "POWER", math.exp(-1 / reach)
        link.new(less.outputs[0], power.inputs[1])
        amount.operation, amount.use_clamp = "SUBTRACT", True
        link.new(ray.outputs["Is Camera Ray"], amount.inputs[0])
        link.new(power.outputs[0], amount.inputs[1])
        air.inputs["Color"].default_value = (*colour, 1)
        link.new(amount.outputs[0], mix.inputs["Fac"])
        link.new(surface, mix.inputs[1])
        link.new(air.outputs[0], mix.inputs[2])
        link.new(mix.outputs[0], end.inputs["Surface"])


def distance(reach):
    """Distance to the camera as an image, 0 to 1 at reach metres and beyond: for haze."""
    probe, n, link, shader = nodes_of("set-distance")
    n.clear()
    emit, divide = n.new("ShaderNodeEmission"), n.new("ShaderNodeMath")
    divide.operation, divide.inputs[1].default_value = "DIVIDE", reach
    link.new(n.new("ShaderNodeCameraData").outputs["View Distance"], divide.inputs[0])
    link.new(divide.outputs[0], emit.inputs["Color"])
    link.new(emit.outputs[0], n.new("ShaderNodeOutputMaterial").inputs["Surface"])
    for old in list(city.background.inputs[0].links):  # the sky is no longer needed, and large
        scene.world.node_tree.links.remove(old)
    layer, view, cycles = scene.view_layers[0], scene.view_settings, scene.cycles
    keep = view.view_transform, view.look, view.exposure, cycles.samples, scene.render.film_transparent
    layer.material_override, view.look = probe, "None"
    view.view_transform, view.exposure, cycles.samples, cycles.use_denoising = "Raw", 0, 12, False
    scene.render.film_transparent, scene.render.image_settings.color_mode = True, "RGBA"
    scene.render.filepath = str(city.texture.parent / "distance.png")
    gc.collect()
    if sys.platform == "linux":  # hand the memory of the first render back before the second one
        ctypes.CDLL("libc.so.6").malloc_trim(0)
    bpy.ops.render.render(write_still=True)
    layer.material_override, view.look = None, "None"
    view.view_transform, view.look, view.exposure, cycles.samples, scene.render.film_transparent = keep
    cycles.use_denoising, scene.render.image_settings.color_mode = True, "RGB"
    image = np.asarray(Image.open(scene.render.filepath).convert("RGBA")) / 255.
    return image[..., 0] * image[..., 3] + 1 - image[..., 3], image[..., 3]
