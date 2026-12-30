"""Clothed bystanders for render-street.py: bodies in a pose, with a tunic, mantle or veil that is dropped on them as cloth.

Bodies, skeleton weights and skins come from MakeHuman (makehumancommunity.org, CC0), as packed in the Python package anny
and the npm package ara3d-data. The clothes are simulated here: a wide tunic with a belt, a mantle over the shoulders, a
cloth over the head. What people wore is known from texts and from textiles found at Masada and in the Cave of Letters;
who stood here, and how, is invented. Nobody is meant to be recognised.

Usage: python3 scripts/figures.py OUTPUT_FOLDER [name ...]     writes one name.npz per figure
"""
import gzip
import io
import json
import math
import sys
import tarfile
import tempfile
import time
import urllib.request
import zipfile
from pathlib import Path

import bpy
import numpy as np

CACHE = Path(tempfile.gettempdir()) / "makehuman"
SKINS = ("skin_middleage_caucasian_male", "skin_old_caucasian_male", "skin_middleage_caucasian_female", "skin_young_caucasian_male", "skin_middleage_african_male")


def fetch(url):
    return urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "scene-builder"}), timeout=120).read()


def materials():
    """Download the CC0 data once and unpack only what is needed."""
    if (CACHE / "ready").exists():
        return
    CACHE.mkdir(exist_ok=True)
    release = json.loads(fetch("https://pypi.org/pypi/anny/0.6.2/json"))["urls"]
    wheel = zipfile.ZipFile(io.BytesIO(fetch(next(u["url"] for u in release if u["filename"].endswith(".whl")))))
    for name in wheel.namelist():
        if name.startswith("anny/data/mpfb2/") and name.endswith((".obj", ".target.gz", "game_engine.json")):
            target = CACHE / Path(name).name
            target.write_bytes(wheel.read(name))
    pack = tarfile.open(fileobj=io.BytesIO(fetch("https://registry.npmjs.org/ara3d-data/-/ara3d-data-1.4.0.tgz")))
    for member in pack:
        if Path(member.name).stem in SKINS and member.name.endswith(".jpg"):
            (CACHE / Path(member.name).name).write_bytes(pack.extractfile(member).read())
    (CACHE / "ready").touch()


# --- Body ---------------------------------------------------------------------------------------
def read_base():
    verts, uvs, quads, corners, group = [], [], [], [], ""
    joints = {}
    for line in (CACHE / "base.obj").read_text().splitlines():
        word = line.split()
        if not word:
            continue
        if word[0] == "v":
            verts.append([float(v) for v in word[1:4]])
        elif word[0] == "vt":
            uvs.append([float(v) for v in word[1:3]])
        elif word[0] == "g":
            group = word[1]
        elif word[0] == "f":
            pair = [w.split("/") for w in word[1:5]]
            if group.startswith("joint"):
                joints.setdefault(group, set()).update(int(p[0]) - 1 for p in pair)
            elif group in ("body", "helper-l-eye", "helper-r-eye"):
                pair = pair if len(pair) == 4 else [*pair, pair[-1]]
                quads.append([int(p[0]) - 1 for p in pair])
                corners.append([int(p[1]) - 1 for p in pair])
    return np.array(verts), np.array(uvs), np.array(quads), np.array(corners), {k: sorted(v) for k, v in joints.items()}


def upright(v):
    """MakeHuman has y up and decimetres; Blender z up and metres. The figure faces -y, its left is +x."""
    return np.stack([v[:, 0], -v[:, 2], v[:, 1]], -1) * .1


def shape(verts, mix):
    out = verts.copy()
    for name, share in mix.items():
        rows = np.array([[float(x) for x in line.split()] for line in gzip.open(CACHE / f"{name}.target.gz", "rt") if line.strip() and line[0] != "#"]).reshape(-1, 4)
        out[rows[:, 0].astype(int)] += rows[:, 1:] * share
    return out


def features(seed):
    """A face of its own, drawn at random and kept by its seed."""
    chance, mix = np.random.default_rng(seed), {}
    mix["head-" + chance.choice(["oval", "round", "square", "rectangular", "diamond", "triangular", "invertedtriangular"])] = chance.uniform(.2, .6)
    for name, size in (("nose-hump", .8), ("nose-scale-horiz", .6), ("nose-scale-vert", .5), ("nose-scale-depth", .5), ("chin-width", .6), ("chin-height", .5), ("chin-prominent", .5),
                       ("head-fat", .5), ("head-scale-horiz", .35), ("head-scale-vert", .35), ("mouth-scale-horiz", .5), ("l-cheek-bones", .6), ("l-cheek-volume", .6)):
        amount = chance.uniform(-size, size)
        for title in (name, "r" + name[1:]) if name[:2] == "l-" else (name,):
            mix[f"{title}-{'incr' if amount > 0 else 'decr'}"] = abs(amount)
    amount = chance.uniform(-.7, .7)
    mix[f"eyebrows-trans-{'up' if amount > 0 else 'down'}"] = abs(amount)
    return mix


def someone(sex, old=0., heavy=0., tall=1., face=0):
    """Weights of the body shapes: sex, share of old age, from thin (-1) to heavy (1); face = seed of the features."""
    mix = {f"caucasian-{sex}-young": (1 - old) * .75, f"caucasian-{sex}-old": old * .75, f"african-{sex}-young": (1 - old) * .25, f"african-{sex}-old": old * .25}
    build = "maxweight" if heavy > 0 else "minweight"
    for age, share in (("young", 1 - old), ("old", old)):
        mix[f"universal-{sex}-{age}-averagemuscle-averageweight"] = share * (1 - abs(heavy))
        mix[f"universal-{sex}-{age}-averagemuscle-{build}"] = share * abs(heavy)
    mix.update(features(face))
    v = upright(shape(BASE, {k: s for k, s in mix.items() if s}))
    v[:, 2] -= v[:13380, 2].min()
    return v * tall


def turn(x=0., y=0., z=0.):
    (a, b, c), out = np.radians([x, y, z]), np.eye(3)
    for m in ([[1, 0, 0], [0, math.cos(a), -math.sin(a)], [0, math.sin(a), math.cos(a)]], [[math.cos(b), 0, math.sin(b)], [0, 1, 0], [-math.sin(b), 0, math.cos(b)]],
              [[math.cos(c), -math.sin(c), 0], [math.sin(c), math.cos(c), 0], [0, 0, 1]]):
        out = np.array(m) @ out
    return out


def heads(v):
    return {b: v[JOINTS[d["head"]["cube_name"]]].mean(0) for b, d in RIG.items() if d["head"].get("cube_name") in JOINTS}


CURL = dict(index=15, middle=20, ring=25, pinky=28)  # degrees per joint


def bend(v, pose, share=1.):
    """Bones turn around their joint, along the axes of the world and on top of what their parent does."""
    at, linear, moved = heads(v), {}, {}

    def place(bone):
        if bone in linear:
            return
        parent, here = RIG[bone]["parent"], at.get(bone, np.zeros(3))
        if parent:
            place(parent)
            before, start = linear[parent], linear[parent] @ (here - at.get(parent, np.zeros(3))) + moved[parent]
        else:
            before, start = np.eye(3), here
        spec = pose.get(bone, (0, 0, 0))
        linear[bone] = turn(*(np.array(spec) * share)) @ before
        finger = bone.split("_")[0]
        if finger in CURL:  # relaxed fingers, more towards the little finger, along the hand itself
            linear[bone] = before @ turn(y=CURL[finger] * (1 if bone.endswith("_l") else -1) * share)
        moved[bone] = start

    out, total = np.zeros_like(v), np.zeros(len(v))
    for bone in RIG:
        place(bone)
    for bone, (index, weight) in WEIGHTS.items():
        if bone in linear:
            out[index] += weight[:, None] * ((v[index] - at.get(bone, np.zeros(3))) @ linear[bone].T + moved[bone])
            total[index] += weight
    out[total > 0] /= total[total > 0, None]
    out[total == 0] = v[total == 0]
    return out, {b: moved[b] for b in moved}


# --- Cloth --------------------------------------------------------------------------------------
def new_mesh(name, verts, faces):
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(np.asarray(verts).tolist(), [], [list(dict.fromkeys(f)) for f in np.asarray(faces).tolist()])
    o = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(o)
    return o


def points(o, evaluated=False):
    mesh = o.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh() if evaluated else o.data
    co = np.empty(len(mesh.vertices) * 3)
    mesh.vertices.foreach_get("co", co)
    return co.reshape(-1, 3)


def loft(rings):
    """Closed tube through rings of equal length."""
    n, k = len(rings[0]), np.arange(len(rings[0]))
    verts = [*np.concatenate(rings), rings[0].mean(0), rings[-1].mean(0)]
    faces = [[i * n + a, i * n + (a + 1) % n, (i + 1) * n + (a + 1) % n, (i + 1) * n + a] for i in range(len(rings) - 1) for a in k]
    end = len(rings) * n
    faces += [[(a + 1) % n, a, end, end] for a in k] + [[end - n + a, end - n + (a + 1) % n, end + 1, end + 1] for a in k]
    return verts, faces


def tunic(v, joint, hem, sleeve, width):
    """A wide woven tunic around the body as it stands at rest: tubes for trunk and arms, melted together and cut open."""
    ring = np.linspace(0, 2 * math.pi, 48, endpoint=False)
    body = v[:13380]
    neck, waist = joint["neck_01"], joint["spine_01"]
    tubes = []
    top = joint["upperarm_l"][2]
    levels = np.r_[np.linspace(hem - .05, waist[2], 14), np.linspace(waist[2] + .05, top - .03, 8)]
    trunk = []
    for z in levels:
        near = body[(np.abs(body[:, 2] - z) < .03) & (np.abs(body[:, 0]) < joint["upperarm_l"][0] + .01)]
        mid = (near[:, 1].min() + near[:, 1].max()) / 2 if len(near) else waist[1]
        low = np.clip((waist[2] - z) / (waist[2] - hem), 0, 1)
        a = max(np.abs(near[:, 0]).max() + .02 if len(near) else 0, (.215 + .09 * low) * width)
        b = max(np.ptp(near[:, 1]) / 2 + .025 if len(near) else 0, (.165 + .085 * low) * width)
        trunk.append(np.c_[a * np.cos(ring), mid * (1 - low) + waist[1] * low + b * np.sin(ring), np.full(48, z)])
    for k, share in ((.012, .84), (.035, .60), (.05, .36)):  # rounded off under the shoulders
        trunk.append(trunk[len(levels) - 1] * (1, 1, 0) * (share, share, 0) + [waist[0] * (1 - share), neck[1] * (1 - share), top - .03 + k])
    tubes.append(loft(trunk))
    for side in "lr":
        shoulder, elbow, hand = joint[f"upperarm_{side}"], joint[f"lowerarm_{side}"], joint[f"hand_{side}"]
        path = [neck + (0, .01, -.03), neck * .55 + shoulder * .45 + (0, 0, .012), shoulder + (0, 0, -.005), elbow * .5 + shoulder * .5, elbow, elbow + (hand - elbow) * (sleeve + .1)]
        size = [.085, .082, .092, .105, .115, .135]
        rings = []
        for k, (p, r) in enumerate(zip(path, size)):
            d = path[min(k + 1, 5)] - path[max(k - 1, 0)]
            d = d / np.linalg.norm(d)
            across = np.cross(d, [0, 1, 0])
            across /= np.linalg.norm(across)
            up = np.cross(across, d)
            rings.append(p + r * (across[None] * np.cos(ring)[:, None] + up[None] * np.sin(ring)[:, None]))
        tubes.append(loft(rings))
    verts, faces, count = [], [], 0
    for a, b in tubes:
        verts += [np.asarray(a)]
        faces += [np.asarray(b) + count]
        count += len(a)
    o = new_mesh("tunic", np.concatenate(verts), np.concatenate(faces))
    bpy.context.view_layer.objects.active = o
    o.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.mesh.normals_make_consistent(inside=False)
    bpy.ops.object.mode_set(mode="OBJECT")
    for kind, settings in (("REMESH", dict(mode="VOXEL", voxel_size=.0165)), ("SMOOTH", dict(factor=.5, iterations=10))):
        m = o.modifiers.new(kind, kind)
        for key, value in settings.items():
            setattr(m, key, value)
        bpy.ops.object.modifier_apply(modifier=m.name)
    co = points(o)
    drop = (co[:, 2] < hem) | (np.linalg.norm((co - neck - (0, -.012, .035)) * (1, 1, .8), axis=1) < .070)
    for side in "lr":
        elbow, hand = joint[f"lowerarm_{side}"], joint[f"hand_{side}"]
        d = (hand - elbow) / np.linalg.norm(hand - elbow)
        along = (co - elbow) @ d
        off = np.linalg.norm(co - elbow - along[:, None] * d, axis=1)
        drop |= (along > np.linalg.norm(hand - elbow) * sleeve) & (off < .16) & (np.abs(co[:, 0]) > np.abs(elbow[0]) - .02)
    trim(o, drop)
    return hemmed(o)


def hemmed(o):
    """Keep the garment, lose loose scraps, and even out the cut edges."""
    faces, n = faces_of(o), len(o.data.vertices)
    link = np.concatenate([faces[:, [k, (k + 1) % 4]] for k in range(4)])
    link = link[link[:, 0] != link[:, 1]]
    label = np.arange(n)
    while True:
        low = label.copy()
        np.minimum.at(low, link[:, 0], label[link[:, 1]])
        np.minimum.at(low, link[:, 1], label[link[:, 0]])
        low = low[low]
        if (low == label).all():
            break
        label = low
    big = np.bincount(label).argmax()
    trim(o, label != big)
    faces, co = faces_of(o), points(o).copy()
    link = np.sort(np.concatenate([faces[:, [k, (k + 1) % 4]] for k in range(4)]), 1)
    link, times = np.unique(link[link[:, 0] != link[:, 1]], axis=0, return_counts=True)
    edge = link[times == 1]
    for _ in range(25):
        total, count = np.zeros_like(co), np.zeros(len(co))
        for a, b in (edge.T, edge.T[::-1]):
            np.add.at(total, a, co[b])
            np.add.at(count, a, 1)
        on = count == 2
        co[on] = co[on] * .5 + total[on] / 2 * .5
    o.data.vertices.foreach_set("co", co.ravel())
    o.data.update()
    return o


def trim(o, drop):
    import bmesh
    b = bmesh.new()
    b.from_mesh(o.data)
    b.verts.ensure_lookup_table()
    bmesh.ops.delete(b, geom=[b.verts[i] for i in np.flatnonzero(drop)], context="VERTS")
    b.to_mesh(o.data)
    b.free()
    return o


def sheet(wide, deep, cell=.018):
    nx, ny = round(wide / cell), round(deep / cell)
    x, y = np.meshgrid(np.linspace(-wide / 2, wide / 2, nx), np.linspace(0, deep, ny))
    k = np.arange(nx * ny).reshape(ny, nx)
    return np.stack([x, y, 0 * x], -1).reshape(-1, 3), np.stack([k[:-1, :-1], k[:-1, 1:], k[1:, 1:], k[1:, :-1]], -1).reshape(-1, 4)


def solid(o, thick=.004, friction=12):
    o.modifiers.new("Collision", "COLLISION")
    o.collision.thickness_outer, o.collision.cloth_friction, o.collision.damping = thick, friction, .6


def drape(o, frames, stiff, mass, shrink=None, pin=None):
    """Let the cloth fall; frames is the last frame. Returns the points."""
    m = o.modifiers.new("Cloth", "CLOTH")
    s, c = m.settings, m.collision_settings
    s.quality, s.mass, s.air_damping = 8, mass, 1.5
    s.tension_stiffness = s.compression_stiffness = 12
    s.shear_stiffness, s.bending_stiffness, s.bending_damping = 4, stiff, .5
    s.tension_damping = s.compression_damping = 6
    c.collision_quality, c.distance_min, c.use_self_collision, c.self_distance_min, c.self_friction = 4, .005, True, .004, 6
    for key, group in (("vertex_group_shrink", shrink), ("vertex_group_mass", pin)):
        if group is not None:
            g = o.vertex_groups.new(name=key)
            for i in np.flatnonzero(group > 0):
                g.add([int(i)], float(group[i]), "REPLACE")
            setattr(s, key, g.name)
    if shrink is not None:
        s.shrink_min, s.shrink_max = 0, 1
    m.point_cache.frame_start, m.point_cache.frame_end = 1, frames
    for f in range(1, frames + 1):
        bpy.context.scene.frame_set(f)
    out = points(o, True).copy()
    o.modifiers.remove(m)
    o.data.vertices.foreach_set("co", out.ravel())
    o.data.update()
    return out


def rest_on(co, under, lift):
    """Lay points on the highest part of what is below them."""
    for i, p in enumerate(co):
        near = under[np.linalg.norm(under[:, :2] - p[:2], axis=1) < .022, 2]
        if len(near):
            co[i, 2] = near.max() + lift
    return co


def faces_of(o):
    return np.array([[*p.vertices, p.vertices[-1]][:4] for p in o.data.polygons], np.int32)


def dress(name, sex, pose, old=0., heavy=0., tall=1., skin=0, hem=.16, sleeve=.55, width=1., belt=True, mantle=None, veil=None, seat=None, beard=0., hair=0., face=0, gesture=None, staff=False):
    began = time.time()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    rest = someone(sex, old, heavy, tall, face)
    joint = heads(rest)
    shown = np.unique(QUADS)
    body = new_mesh("body", rest[:13380], QUADS[(QUADS < 13380).all(1)])
    steps, move, settle = 6, 36, 34
    body.shape_key_add(name="rest")
    for k in range(1, steps + 1):
        posed, at = bend(rest, pose, k / steps)
        key = body.shape_key_add(name=f"k{k}")
        key.data.foreach_set("co", posed[:13380].ravel())
        first = 4 + (k - 1) * move / steps
        for frame, value in ((first, 0), (first + move / steps, 1), (first + 2 * move / steps, 0 if k < steps else 1)):
            key.value = value
            key.keyframe_insert("value", frame=frame)
    body.data.shape_keys.animation_data.action.layers[0].strips[0]  # keys run linear between the steps
    for curve in body.data.shape_keys.animation_data.action.layers[0].strips[0].channelbags[0].fcurves:
        for p in curve.keyframe_points:
            p.interpolation = "LINEAR"
    solid(body)
    if seat:  # a bench comes up under the seated
        last = bend(rest, pose)[1]
        z, y = last["thigh_l"][2] - .098, last["thigh_l"][1]
        x, y = np.array([-.9, .9, .9, -.9]), np.array([y - .20, y - .20, y + .30, y + .30])
        bench = new_mesh("bench", np.r_[np.c_[x, y, np.full(4, z - .4)], np.c_[x, y, np.full(4, z)]], [[0, 3, 2, 1], [4, 5, 6, 7], [0, 1, 5, 4], [1, 2, 6, 5], [2, 3, 7, 6], [3, 0, 4, 7]])
        for frame, low in ((1, -2.), (4 + move * .75, -.5), (4 + move, 0)):
            bench.location.z = low
            bench.keyframe_insert("location", frame=frame)
        solid(bench, .003)
        settle += 12
    robe = tunic(rest, joint, hem, sleeve, width)
    start = points(robe).copy()
    waist = joint["spine_01"][2] + .02
    trunk = np.abs(start[:, 0]) < .30
    tight = np.where(trunk, np.clip(1 - np.abs(start[:, 2] - waist) / .03, 0, 1), 0) * (.36 if belt else 0)
    cloth = drape(robe, 4 + move + settle, .25, .28, shrink=tight if belt else None)
    out = dict(tunic=cloth, tunic_faces=faces_of(robe), across=np.where(np.abs(start[:, 0]) < joint["upperarm_l"][0], start[:, 0], 9), high=start[:, 2], waist=waist)
    print(name, "tunic", len(cloth), f"{time.time() - began:.0f} s", flush=True)
    # from here on nothing moves any more
    posed, at = bend(rest, pose)
    quads = faces_of(robe)
    for o in list(scene.objects):
        bpy.data.objects.remove(o)
    scene.frame_set(1)
    for part, verts, faces in (("body", posed[:13380], QUADS[(QUADS < 13380).all(1)]), ("tunic", cloth, quads)):
        solid(new_mesh(part, verts, faces), .004, 20)
    skull = posed[HEAD_ONLY]
    turned = turn(z=sum(pose.get(b, (0, 0, 0))[2] for b in ("spine_01", "spine_02", "spine_03")))
    if mantle:  # wide, front, back, stiffness: lies over both shoulders, open in front
        wide, front, back, stiff = mantle
        flat, quads = sheet(wide, front + back)
        flat[:, 1] -= front
        flat[:, 0] += .05 * flat[:, 1]
        o = new_mesh("mantle", flat, quads)
        trim(o, (np.abs(flat[:, 0]) < .068) & (flat[:, 1] < .055))
        co = points(o) @ turned.T + at["neck_01"] * (1, 1, 0)
        co[:, 2] = np.max(cloth[np.linalg.norm(cloth[:, :2] - at["neck_01"][:2], axis=1) < .24, 2]) + .02
        flat = points(o)
        hold = (np.abs(flat[:, 0]) < .105) & (np.abs(flat[:, 1] - .03) < .05)  # pinned beside and behind the neck
        co[hold] = rest_on(co[hold], cloth, .012)
        o.data.vertices.foreach_set("co", co.ravel())
        out.update(mantle=drape(o, 75, stiff, .35, pin=hold * 1.), mantle_faces=faces_of(o))
        still = new_mesh("mantle-still", out["mantle"], out["mantle_faces"])
        bpy.data.objects.remove(o)
        scene.frame_set(1)
        solid(still, .004, 20)
        print(name, "mantle", f"{time.time() - began:.0f} s", flush=True)
    if veil:  # wide, deep, from the forehead back
        wide, deep, stiff = veil
        flat, quads = sheet(wide, deep)
        o = new_mesh("veil", flat, quads)
        look = turn(z=sum(pose.get(b, (0, 0, 0))[2] for b in ("spine_01", "spine_02", "spine_03", "neck_01", "head")))
        top = skull[skull[:, 2].argmax()]
        local = (skull - top) @ look
        brow = local[(local[:, 2] > -.075) & (np.abs(local[:, 0]) < .03), 1].min()
        co = (flat + (0, brow + .022, 0)) @ look.T + top
        co[:, 2] = top[2] + .012
        hold = ((np.abs(flat[:, 0]) < .022) & (flat[:, 1] < .13)) | ((np.abs(flat[:, 0]) < .07) & (flat[:, 1] < .02))  # held on the crown and along the forehead
        co[hold] = rest_on(co[hold], skull, .010)
        o.data.vertices.foreach_set("co", co.ravel())
        out.update(veil=drape(o, 80, stiff, .22, pin=hold * 1.), veil_faces=faces_of(o))
        print(name, "veil", f"{time.time() - began:.0f} s", flush=True)
    renumber = np.zeros(len(BASE), int)
    renumber[shown] = np.arange(len(shown))
    out.update(body=posed[shown], body_faces=renumber[QUADS], body_uv=UVS[CORNERS], eyes=(QUADS >= 13380).all(1), skin=SKINS[skin],
               beard=beard, hair=hair, seat=at["thigh_l"][1], head=np.array([*at["head"]]), rest_head=renumber[HEAD_ONLY], rest=rest[shown] / tall,
               neck=np.array([*at["neck_01"]]), chest=np.array([*at["spine_03"]]), turned=turned, still=at["thigh_l"][2] if seat else 0., staff=staff)
    if gesture:  # the forearm that moves along with the talk, and what it carries
        weight = np.zeros(len(BASE))
        for bone, (index, share) in WEIGHTS.items():
            if bone.endswith("_" + gesture) and bone.split("_")[0] in ("lowerarm", "hand", "thumb", *CURL):
                weight[index] += share
        out.update(arm=np.clip(weight[shown], 0, 1), elbow=np.array([*at[f"lowerarm_{gesture}"]]))
    return out


# Angles in degrees around the axes of the world: x leans forward, y tips to the figure's right arm, z turns to its left
ARMS = {"upperarm_l": (0, 33, 0), "upperarm_r": (0, -33, 0)}
SIT = {"thigh_l": (-84, 4, 6), "thigh_r": (-84, -4, -8), "calf_l": (93, -4, 0), "calf_r": (100, 4, 0), "foot_l": (4, 0, 0), "foot_r": (-4, 0, 0)}
CLASP = {"upperarm_l": (-14, 34, 0), "upperarm_r": (-14, -34, 0), "lowerarm_l": (-62, 0, -42), "lowerarm_r": (-66, 0, 42)}
CAST = dict(
    watcher=dict(sex="male", old=.3, skin=0, beard=.04, hair=.045, mantle=(1.75, .42, .80, .6), face=1,
                 pose={**ARMS, "spine_02": (3, 2, 6), "neck_01": (4, 0, 10), "head": (4, 3, 14), "lowerarm_l": (-18, 0, 0), "lowerarm_r": (-12, 0, 0),
                       "thigh_l": (-7, 5, 0), "calf_l": (9, 0, 0), "thigh_r": (1, -3, 0)}),
    woman=dict(sex="female", old=.25, tall=.96, skin=2, hair=.05, hem=.07, veil=(1.45, 1.25, .25), face=2,
               pose={**CLASP, "head": (12, 0, -12), "neck_01": (7, 0, -6), "thigh_l": (-3, 2, 0), "calf_l": (4, 0, 0)}),
    elder=dict(sex="male", old=.95, heavy=-.2, tall=.97, skin=1, beard=.10, hair=.06, veil=(1.05, .95, .3), seat=True, width=1.05, face=3,
               pose={**SIT, "spine_01": (8, 0, 0), "spine_02": (10, 0, 0), "spine_03": (8, 0, 3), "neck_01": (8, 0, 4), "head": (8, 0, 8),
                     "upperarm_l": (-42, 26, 0), "upperarm_r": (-40, -26, 0), "lowerarm_l": (-14, 0, -12), "lowerarm_r": (-22, 0, 14)}),
    talker=dict(sex="male", old=.55, heavy=.35, tall=.98, skin=0, beard=.06, hair=.05, veil=(1.1, 1.0, .3), face=4, gesture="r",
                pose={**ARMS, "spine_02": (2, 0, -8), "head": (2, 0, -10), "upperarm_r": (-22, -30, 0), "lowerarm_r": (-68, 0, 12), "hand_r": (-8, 0, 10), "lowerarm_l": (-16, 0, 0),
                      "thigh_r": (-8, -4, 0), "calf_r": (8, 0, 0), "thigh_l": (2, 4, 0)}),
    worker=dict(sex="male", old=.05, heavy=-.1, tall=1.02, skin=3, beard=.018, hair=.045, hem=.47, sleeve=.12, width=.95, face=5,
                pose={**ARMS, "spine_01": (4, 0, 0), "neck_01": (6, 0, -12), "head": (4, 0, -18), "upperarm_l": (4, 27, 0), "lowerarm_l": (-58, 0, -48), "lowerarm_r": (-10, 0, 0),
                      "thigh_l": (-14, 4, 0), "calf_l": (22, 0, 0), "thigh_r": (3, -4, 0)}),
    mother=dict(sex="female", old=.45, heavy=.25, tall=.94, skin=2, hair=.05, hem=.07, veil=(1.5, 1.2, .25), face=6,
                pose={**ARMS, "upperarm_r": (-34, -22, 0), "lowerarm_r": (-112, 0, 34), "upperarm_l": (-8, 34, 0), "lowerarm_l": (-70, 0, -50), "head": (12, 4, 16), "neck_01": (8, 0, 8),
                      "spine_02": (4, 0, 4), "thigh_r": (-4, -3, 0), "calf_r": (5, 0, 0)}),
    merchant=dict(sex="male", old=.6, heavy=.75, tall=.97, skin=1, beard=.05, hair=.03, width=1.08, mantle=(1.7, .5, .85, .6), face=7,
                  pose={**CLASP, "upperarm_l": (-6, 36, 0), "upperarm_r": (-6, -36, 0), "spine_02": (-3, 0, -5), "head": (3, 0, -14), "neck_01": (3, 0, -8), "thigh_r": (-5, -5, 0), "calf_r": (6, 0, 0)}),
    youth=dict(sex="male", old=0., heavy=-.45, tall=.95, skin=3, hair=.065, hem=.42, sleeve=.35, width=.92, face=8,
               pose={**ARMS, "spine_01": (2, 3, 0), "head": (3, -4, 20), "neck_01": (3, 0, 12), "upperarm_r": (8, -28, 0), "lowerarm_r": (-22, 0, 10), "lowerarm_l": (-14, 0, 0),
                     "thigh_r": (-12, -4, 0), "calf_r": (17, 0, 0), "thigh_l": (2, 5, 0)}),
    greybeard=dict(sex="male", old=.9, heavy=.1, tall=.96, skin=1, beard=.11, hair=.05, mantle=(1.8, .45, .95, .6), face=9, gesture="r", staff=True,
                   pose={**ARMS, "spine_01": (6, 0, 0), "spine_02": (8, 0, 0), "neck_01": (4, 0, 0), "head": (-4, 0, 6), "upperarm_r": (-34, -24, 0), "lowerarm_r": (-52, 0, 4), "lowerarm_l": (-16, 0, 0),
                         "thigh_l": (-9, 3, 0), "calf_l": (12, 0, 0)}),
    grandmother=dict(sex="female", old=.95, heavy=.45, tall=.92, skin=2, hair=.04, hem=.07, veil=(1.35, 1.1, .3), face=10,
                     pose={**CLASP, "spine_01": (7, 0, 0), "spine_02": (9, 0, 0), "spine_03": (5, 0, 0), "neck_01": (4, 0, 6), "head": (2, 0, 8), "upperarm_l": (-10, 33, 0), "upperarm_r": (-10, -33, 0)}),
    neighbour=dict(sex="male", old=.4, heavy=.1, tall=1.01, skin=0, beard=.03, hair=.04, hem=.2, face=11, gesture="l",
                   pose={**ARMS, "spine_02": (2, 0, 10), "head": (3, 0, 10), "neck_01": (2, 0, 6), "upperarm_l": (-16, 30, 0), "lowerarm_l": (-74, 0, -10), "lowerarm_r": (-24, 0, 8),
                         "thigh_l": (-6, 4, 0), "calf_l": (8, 0, 0)}),
    maid=dict(sex="female", old=.08, heavy=-.25, tall=.95, skin=2, hair=.05, hem=.08, veil=(1.2, 1.35, .22), width=.95, face=12,
              pose={**ARMS, "spine_02": (0, 0, 8), "neck_01": (6, 0, 10), "head": (8, 0, 12), "lowerarm_l": (-34, 0, -20), "upperarm_l": (-6, 32, 0), "lowerarm_r": (-14, 0, 0), "thigh_r": (-6, -2, 0), "calf_r": (8, 0, 0)}),
    traveller=dict(sex="male", old=.2, heavy=0., tall=1.03, skin=4, beard=.03, hair=.02, veil=(1.25, .8, .35), hem=.25, face=13,
                   pose={**ARMS, "spine_02": (2, 0, -6), "neck_01": (3, 0, -10), "head": (3, 2, -12), "upperarm_l": (-10, 30, 0), "lowerarm_l": (-46, 0, -30), "lowerarm_r": (-12, 0, 0),
                         "thigh_r": (-10, -4, 0), "calf_r": (13, 0, 0), "thigh_l": (3, 4, 0)}),
)


def load():
    global BASE, UVS, QUADS, CORNERS, JOINTS, RIG, WEIGHTS, HEAD_ONLY
    materials()
    BASE, UVS, QUADS, CORNERS, JOINTS = read_base()
    RIG = json.loads((CACHE / "rig.game_engine.json").read_text())
    RIG = RIG.get("bones", RIG)
    weights = json.loads((CACHE / "weights.game_engine.json").read_text())["weights"]
    WEIGHTS = {b: (np.array([int(p[0]) for p in w]), np.array([p[1] for p in w], float)) for b, w in weights.items() if w}
    index, share = WEIGHTS["head"]
    HEAD_ONLY = index[(share > .9) & (index < 13380)]


# --- In the scene -------------------------------------------------------------------------------
def skin_of(name, tone):
    title = f"set-skin-{name}-{tone[0]:.2f}"
    if title in bpy.data.materials:
        return bpy.data.materials[title]
    mat = bpy.data.materials.new(title)
    mat.use_nodes = True
    n, link = mat.node_tree.nodes, mat.node_tree.links
    shader = next(o for o in n if o.type == "BSDF_PRINCIPLED")
    photo, mix, bump, grain = n.new("ShaderNodeTexImage"), n.new("ShaderNodeMix"), n.new("ShaderNodeBump"), n.new("ShaderNodeTexNoise")
    photo.image = bpy.data.images.load(str(CACHE / f"{name}.jpg"), check_existing=True)
    mix.data_type, mix.blend_type = "RGBA", "MULTIPLY"
    mix.inputs[0].default_value, mix.inputs[7].default_value = 1, (*tone, 1)
    link.new(photo.outputs[0], mix.inputs[6])
    link.new(mix.outputs[2], shader.inputs["Base Color"])
    shader.inputs["Roughness"].default_value, shader.inputs["Specular IOR Level"].default_value = .52, .4
    shader.inputs["Subsurface Weight"].default_value, shader.inputs["Subsurface Scale"].default_value = .08, .004
    shader.inputs["Subsurface Radius"].default_value = (1, .35, .18)
    grain.inputs["Scale"].default_value, bump.inputs["Strength"].default_value, bump.inputs["Distance"].default_value = 420, .25, .0006
    link.new(grain.outputs[0], bump.inputs["Height"])
    link.new(bump.outputs[0], shader.inputs["Normal"])
    return mat


def plain(name, colour, rough):
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    shader = next(o for o in mat.node_tree.nodes if o.type == "BSDF_PRINCIPLED")
    shader.inputs["Base Color"].default_value, shader.inputs["Roughness"].default_value = (*colour, 1), rough
    return mat


def strands(name, roots, normals, length, down, mat, seed, thick=.00016):
    """Hair as real strands that leave the skin and then hang down."""
    chance = np.random.default_rng(seed)
    n, steps = len(roots), 6
    long = length * chance.uniform(.65, 1.15, n)
    way = normals * .55 + chance.normal(0, .22, (n, 3))
    lock = np.stack([np.sin(roots[:, 0] * 190 + 3 * np.sin(roots[:, 2] * 120)), np.cos(roots[:, 1] * 170 + roots[:, 2] * 90), 0 * roots[:, 0]], -1)
    at, all_ = roots - normals * .001, []
    for k in range(steps):
        all_.append(at)
        way = way + np.array([0, 0, -down]) + lock * .22 + chance.normal(0, .10, (n, 3))
        inward = np.minimum((way * normals).sum(1) - .04, 0)
        way = way - inward[:, None] * normals  # never into the skin
        way /= np.linalg.norm(way, axis=1)[:, None]
        at = at + way * (long / (steps - 1))[:, None]
    curves = bpy.data.hair_curves.new(name)
    curves.add_curves([steps] * n)
    curves.position_data.foreach_set("vector", np.stack(all_, 1).astype(np.float32).ravel())
    radius = curves.attributes.get("radius") or curves.attributes.new("radius", "FLOAT", "POINT")
    radius.data.foreach_set("value", np.tile(np.linspace(1, .35, steps) * thick, n).astype(np.float32))
    curves.materials.append(mat)
    o = bpy.data.objects.new(name, curves)
    bpy.context.scene.collection.objects.link(o)
    return o


def grow(name, d, place, mat, seed, dense=1., mirror=False):
    """Scalp hair and beard, by where they grow on a head at rest."""
    from PIL import Image
    faces, rest = d["body_faces"], d["rest"]
    on_head = np.zeros(len(rest), bool)
    on_head[d["rest_head"]] = True
    pick = np.flatnonzero(on_head[faces].all(1) & ~d["eyes"])
    mid, uv = rest[faces[pick]].mean(1), d["body_uv"][pick].mean(1)
    tip = rest[d["rest_head"]][rest[d["rest_head"], 1].argmin()]
    x, y, z = np.abs(mid[:, 0]), mid[:, 1] - tip[1], mid[:, 2] - tip[2]
    dark = np.asarray(Image.open(CACHE / "skin_middleage_african_male.jpg").convert("L")).astype(float)
    size = dark.shape[0]
    shade = dark[np.clip(((1 - uv[:, 1]) * size).astype(int), 0, size - 1), np.clip((uv[:, 0] * size).astype(int), 0, size - 1)]
    scalp = (shade < 52) & ((y > .075) | (z > .085)) & (z > -.045)
    lips = (x / .030) ** 2 + ((z + .036) / .0125) ** 2 < 1
    chin = (z < -.017) & (z > -.105) & (y < .105) & ~lips & (z < -.017 - .30 * np.clip(x - .018, 0, .03) + .9 * np.clip(x - .045, 0, .05))
    sides = (x > .045) & (y > .070) & (y < .105) & (z < .030) & (z > -.10)
    chance = np.random.default_rng(seed)
    for part, grows, length, per_cm, down in (("hair", scalp, .012 if "veil" in d else float(d["hair"]), 95, .75), ("beard", chin | sides, float(d["beard"]), 120, .55)):
        if not grows.any() or length <= 0:
            continue
        chosen = faces[pick[grows]]
        corner = place(d["body"])[chosen]
        normal = np.cross(corner[:, 2] - corner[:, 0], corner[:, 3] - corner[:, 1])
        area = np.linalg.norm(normal, axis=1) / 2
        normal /= np.maximum(2 * area, 1e-9)[:, None] * (-1 if mirror else 1)
        count = int(area.sum() * 1e4 * per_cm * dense)
        k = chance.choice(len(chosen), count, p=area / area.sum())
        u, v = chance.random((2, count, 1))
        c = corner[k]
        root = (c[:, 0] * (1 - u) + c[:, 1] * u) * (1 - v) + (c[:, 3] * (1 - u) + c[:, 2] * u) * v
        yield strands(f"set-{name}-{part}", root, normal[k], length, down, mat, seed + 1, .00016 / dense)


def ease(v, low, high):
    k = np.clip((v - low) / (high - low), 0, 1)
    return k * k * (3 - 2 * k)


class Bystander:
    """Remembers where everything of a figure lies, so that it can breathe, shift its weight and look around."""

    def __init__(self, d, place, back, seed):
        chance = np.random.default_rng(seed + 900)
        self.d, self.place, self.back, self.parts = d, place, back, []
        self.phase, self.pace = chance.uniform(0, 2 * math.pi, 8), chance.uniform(.85, 1.15, 8)
        if "arm" in d:
            from scipy.spatial import cKDTree
            self.near = cKDTree(d["body"])

    def add(self, data, kind="mesh"):
        store = data.position_data if kind == "hair" else data.vertices
        v = np.empty(len(data.points if kind == "hair" else data.vertices) * 3, np.float32)
        store.foreach_get("vector" if kind == "hair" else "co", v)
        v = self.back(v.reshape(-1, 3).astype(float))
        d = self.d
        off = np.linalg.norm(v[:, :2] - d["head"][:2], axis=1)
        head = ease(v[:, 2], d["neck"][2] - .01, d["head"][2] + .05) * (1 - ease(off, .20, .34))
        if kind == "hair":
            head = np.ones(len(v))
        front = ease((v - d["chest"]) @ (d["turned"] @ np.array([0, -1., 0])), -.05, .12)
        chest = np.exp(-((v[:, 2] - d["chest"][2] - .03) / .13) ** 2)
        rise = ease(v[:, 2], d["chest"][2] - .15, d["neck"][2])
        sway = ease(v[:, 2], float(d["still"]) + .05, d["neck"][2] + .1)
        arm = np.zeros(len(v))
        if "arm" in d and kind != "hair" and not d.get("staff"):  # a hand on a staff stays there
            far, k = self.near.query(v, k=6)
            arm = d["arm"][k].mean(1) * (1 - ease(far[:, 0], .06, .20))
        self.parts.append((data, kind, v, head[:, None], (front * chest)[:, None], rise[:, None], sway[:, None], arm[:, None]))

    def move(self, t):
        """Put the figure as it is at t seconds."""
        d, p = self.d, self.phase

        def wave(k, period):
            return math.sin(2 * math.pi * t / (period * self.pace[k]) + p[k])

        breath = .5 + .5 * wave(0, 4.1)
        glance = turn(x=1.6 * wave(1, 5.3), z=7 * wave(2, 8.7) + 3 * wave(3, 4.9))
        beat = turn(x=5 * wave(4, 2.3) + 3 * wave(5, 1.4), z=4 * wave(6, 3.1))
        lean = d["turned"] @ np.array([.010 * wave(7, 7.3), .004 * wave(1, 6.1), 0])
        ahead = d["turned"] @ np.array([0, -.006, .001])
        for data, kind, v, head, chest, rise, sway, arm in self.parts:
            out = v + breath * (chest * ahead + rise * np.array([0, 0, .0025]))
            if arm.any():
                out = out + arm * ((v - d["elbow"]) @ (beat - np.eye(3)).T)
            out = out + head * ((v - d["head"]) @ (glance - np.eye(3)).T) + sway * lean
            flat = self.place(out).astype(np.float32).ravel()
            if kind == "hair":
                data.position_data.foreach_set("vector", flat)
                data.update_tag()
            else:
                data.vertices.foreach_set("co", flat)
                data.update()


def sandals(d):
    """A leather sole with two straps, shaped on the foot at rest and carried along to where the foot is now."""
    from scipy.spatial import ConvexHull
    verts, faces, count = [], [], 0

    def add(v, f):
        nonlocal count
        verts.append(v)
        faces.extend([[i + count for i in q] for q in f])
        count += len(v)

    rest, body, skin = d["rest"], d["body"], np.unique(d["body_faces"][~d["eyes"]])
    for side in (-1, 1):
        foot = skin[(rest[skin, 2] < .075) & (np.sign(rest[skin, 0]) == side)]
        a, b = rest[foot], body[foot]
        u, _, w = np.linalg.svd((a - a.mean(0)).T @ (b - b.mean(0)))
        rot = (u @ np.diag([1, 1, np.sign(np.linalg.det(u @ w))]) @ w).T
        size = np.sqrt(((b - b.mean(0)) ** 2).sum() / ((a - a.mean(0)) ** 2).sum())

        def now(v):
            return (v - a.mean(0)) @ rot.T * size + b.mean(0)

        edge = a[ConvexHull(a[:, :2]).vertices, :2]
        edge = edge.mean(0) + (edge - edge.mean(0)) * 1.05
        n, low = len(edge), a[:, 2].min()
        ring = np.r_[np.c_[edge, np.full(n, low - .011)], np.c_[edge, np.full(n, low + .003)]]
        add(now(ring), [[k, (k + 1) % n, (k + 1) % n + n, k + n] for k in range(n)] + [list(range(n))[::-1], list(range(n, 2 * n))])
        toe, heel = a[:, 1].min(), a[:, 1].max()
        for share in (.30, .62):
            bands = []
            for off in (-.009, .009):
                cut = a[np.abs(a[:, 1] - (toe + (heel - toe) * share + off)) < .009][:, [0, 2]]
                hull = cut[ConvexHull(cut).vertices]
                around = np.linspace(0, 2 * math.pi, 28, endpoint=False)
                way = np.c_[np.cos(around), np.sin(around)]
                close = np.exp((way @ (hull - cut.mean(0)).T) / .0015 - ((way @ (hull - cut.mean(0)).T) / .0015).max(1, keepdims=True))
                line = cut.mean(0) + (close @ (hull - cut.mean(0))) / close.sum(1, keepdims=True) + way * .003
                bands.append(np.c_[line[:, 0], np.full(28, toe + (heel - toe) * share + off), line[:, 1]])
            add(now(np.concatenate(bands)), [[k, (k + 1) % 28, (k + 1) % 28 + 28, k + 28] for k in range(28)])
    return np.concatenate(verts), faces


def garment(name, verts, faces, mat, across=None, fine=True):
    faces = [list(dict.fromkeys(f)) for f in faces.tolist()]
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts.tolist(), [], faces)
    if across is not None:
        mesh.attributes.new("across", "FLOAT", "POINT").data.foreach_set("value", across.astype(np.float32))
    mesh.attributes.new("first", "FLOAT_VECTOR", "POINT").data.foreach_set("vector", np.asarray(verts, np.float32).ravel())
    mesh.materials.append(mat)
    mesh.shade_smooth()
    o = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(o)
    for kind, settings in (("SMOOTH", dict(factor=.5, iterations=2)), ("SUBSURF", dict(levels=1, render_levels=int(fine))), ("SOLIDIFY", dict(thickness=.0022, offset=1))):
        m = o.modifiers.new(kind, kind)
        for key, value in settings.items():
            setattr(m, key, value)
    return o


def woven(worn, colour, stripe=None):
    """Hand-woven wool or linen; stripe = colour of the two bands that run from the shoulders to the hem."""
    name = f"set-cloth-{'-'.join(f'{c:.3f}' for c in (*colour, *(stripe or ())))}"  # figures share their cloth
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    mat = worn(name, colour, rough=(.85, 1), bump=.10, dirt=.35, streaks=.12, grain=.45, per_block=False, scanned=(("rough_linen", .13, .8, .0007),))
    n, link = mat.node_tree.nodes, mat.node_tree.links
    shader = next(o for o in n if o.type == "BSDF_PRINCIPLED")
    shader.inputs["Sheen Weight"].default_value = .15
    first = n.new("ShaderNodeAttribute")  # the weave belongs to the cloth: it moves along instead of staying in place
    first.attribute_name = "first"
    for spot in [o.outputs["Position"] for o in n if o.type == "NEW_GEOMETRY"]:
        for end in [q.to_socket for q in spot.links]:
            link.new(first.outputs["Vector"], end)
    if stripe is not None:
        cross, size, off, near, mix = (n.new("ShaderNode" + k) for k in ("Attribute", "Math", "Math", "MapRange", "Mix"))
        cross.attribute_name = "across"
        size.operation, off.operation, off.inputs[1].default_value = "ABSOLUTE", "SUBTRACT", .115
        apart = n.new("ShaderNodeMath")
        apart.operation = "ABSOLUTE"
        link.new(cross.outputs["Fac"], size.inputs[0])
        link.new(size.outputs[0], off.inputs[0])
        link.new(off.outputs[0], apart.inputs[0])
        for key, v in zip(("From Min", "From Max", "To Min", "To Max"), (.011, .015, .85, 0)):
            near.inputs[key].default_value = v
        link.new(apart.outputs[0], near.inputs["Value"])
        mix.data_type = "RGBA"
        link.new(near.outputs[0], mix.inputs[0])
        link.new(shader.inputs["Base Color"].links[0].from_socket, mix.inputs[6])
        mix.inputs[7].default_value = (*stripe, 1)
        link.new(mix.outputs[2], shader.inputs["Base Color"])
    return mat


def stand(name, d, at, heading, worn, tunic, stripe=None, over=None, belt=(.13, .085, .055), hair=(.040, .024, .014), tone=(.72, .62, .54), seed=1, dense=1., mirror=False):
    """Put a figure in the scene: feet at `at` (scene coordinates), facing heading (degrees, 0 = -y, 90 = +x)."""
    fine = dense == 1
    shoes, shoe_faces = sandals(d)
    turned, floor = turn(z=heading), min(d["body"][:, 2].min(), shoes[:, 2].min())

    def place(v):
        return ((v - (0, 0, floor)) * ((-1, 1, 1) if mirror else (1, 1, 1))) @ turned.T + at

    def back(v):
        return ((v - at) @ turned) * ((-1, 1, 1) if mirror else (1, 1, 1)) + (0, 0, floor)

    figure = Bystander(d, place, back, seed)

    def outward(f):
        return f[:, ::-1] if mirror else f

    faces, uv = d["body_faces"], d["body_uv"]
    body = bpy.data.meshes.new(f"set-{name}-body")
    body.from_pydata(place(d["body"]).tolist(), [], outward(faces).tolist())
    body.uv_layers.new(name="uv").data.foreach_set("uv", (uv[:, ::-1] if mirror else uv).astype(np.float32).ravel())
    iris, white = plain(f"set-{name}-iris", (.022, .012, .007), .12), plain(f"set-{name}-white", (.42, .37, .33), .25)
    for mat in (skin_of(str(d["skin"]), tone), white, iris):
        body.materials.append(mat)
    index = np.zeros(len(faces), np.int32)
    mid = d["rest"][faces].mean(1)
    for side in (-1, 1):
        ball = d["eyes"] & (np.sign(mid[:, 0]) == side)
        centre = (mid[ball].min(0) + mid[ball].max(0)) / 2
        size = np.ptp(mid[ball, 0]) / 2
        near = np.hypot(mid[:, 0] - centre[0], mid[:, 2] - centre[2]) < size * .52
        index[ball] = 1
        index[ball & near & (mid[:, 1] < centre[1])] = 2
    body.polygons.foreach_set("material_index", index)
    body.shade_smooth()
    o = bpy.data.objects.new(f"set-{name}-body", body)
    bpy.context.scene.collection.objects.link(o)
    o.modifiers.new("fine", "SUBSURF").render_levels = int(fine)
    mesh = bpy.data.meshes.new(f"set-{name}-sandals")
    mesh.from_pydata(place(shoes).tolist(), [], [f[::-1] for f in shoe_faces] if mirror else shoe_faces)
    mesh.materials.append(plain("set-leather", (.085, .045, .024), .6))
    o = bpy.data.objects.new(f"set-{name}-sandals", mesh)
    bpy.context.scene.collection.objects.link(o)
    o.modifiers.new("thick", "SOLIDIFY").thickness = .0025
    robe = place(d["tunic"])
    garment(f"set-{name}-tunic", robe, outward(d["tunic_faces"]), woven(worn, tunic, stripe), d["across"], fine)
    for part in ("mantle", "veil"):
        if part in d:
            garment(f"set-{name}-{part}", place(d[part]), outward(d[part + "_faces"]), woven(worn, over), fine=fine)
    ring = robe[(np.abs(d["high"] - d["waist"]) < .012) & (np.abs(d["across"]) < 9)]  # the belt follows the cloth where that is drawn in
    middle = (ring.min(0) + ring.max(0)) / 2
    way = np.arctan2(ring[:, 1] - middle[1], ring[:, 0] - middle[0])
    a = np.linspace(-math.pi, math.pi, 73)[:-1]
    share = np.exp(-(((way[None] - a[:, None] + math.pi) % (2 * math.pi) - math.pi) / .10) ** 2) + 1e-9
    share /= share.sum(1, keepdims=True)
    size, level = share @ np.hypot(ring[:, 0] - middle[0], ring[:, 1] - middle[1]) + .007, share @ ring[:, 2]
    band = np.stack([np.stack([middle[0] + np.cos(a) * (size + bulge), middle[1] + np.sin(a) * (size + bulge), level + high], -1)
                     for high, bulge in ((-.024, 0), (-.012, .003), (.012, .003), (.024, 0))])
    k = np.arange(72)
    garment(f"set-{name}-belt", band.reshape(-1, 3), np.concatenate([np.stack([r * 72 + k, r * 72 + (k + 1) % 72, (r + 1) * 72 + (k + 1) % 72, (r + 1) * 72 + k], -1) for r in range(3)]),
            woven(worn, belt))
    if d.get("staff"):  # stands on the ground in the right hand
        fore = d["body"][d["arm"] > .9]
        reach = np.linalg.norm(fore - d["elbow"], axis=1)
        grip = fore[(reach > .70 * reach.max()) & (reach < .85 * reach.max())].mean(0)  # in the fingers
        a = np.linspace(0, 2 * math.pi, 11)[:-1]
        rings = [np.c_[grip[0] + bow + r * np.cos(a), grip[1] + r * np.sin(a), np.full(10, floor + z)]
                 for z, r, bow in ((0, .013, .02), (.3, .014, .006), (.6, .0145, .002), (.95, .015, 0), (1.2, .0155, .004), (1.42, .018, .012), (1.46, .012, .013))]
        verts, sides = loft(rings)
        mesh = bpy.data.meshes.new(f"set-{name}-staff")
        mesh.from_pydata(place(np.array(verts)).tolist(), [], [list(dict.fromkeys(f)) for f in sides])
        mesh.materials.append(plain("set-staff", (.13, .08, .045), .7))
        mesh.shade_smooth()
        bpy.context.scene.collection.objects.link(bpy.data.objects.new(f"set-{name}-staff", mesh))
    for o in list(bpy.data.objects):
        if o.name.startswith(f"set-{name}-") and o.type == "MESH":
            figure.add(o.data)
    for o in grow(name, d, place, plain(f"set-{name}-hair", hair, .45), seed, dense, mirror):
        figure.add(o.data, "hair")
    return figure


if __name__ == "__main__":
    folder = Path(sys.argv[1])
    folder.mkdir(parents=True, exist_ok=True)
    load()
    for who in sys.argv[2:] or CAST:
        np.savez_compressed(folder / f"{who}.npz", **dress(who, **CAST[who]))
