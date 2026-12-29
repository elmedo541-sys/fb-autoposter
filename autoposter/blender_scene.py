"""Runs inside Blender's Python (the free `bpy` package): builds simple 3D sets and blocky cartoon people and
renders one still per shot. Called by render3d.py as: python blender_scene.py job.json"""
import json
import math
import os
import sys

import bpy
from mathutils import Vector

FACES = {}
_m = {}
def mat(name, color, rough=0.6, emit=None, img=None, strength=1.0):
    key = (name, tuple(color), img)
    if key in _m: return _m[key]
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; b = nt.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*color, 1); b.inputs["Roughness"].default_value = rough
    if emit:
        b.inputs["Emission Color"].default_value = (*emit, 1); b.inputs["Emission Strength"].default_value = strength
    if img:
        t = nt.nodes.new("ShaderNodeTexImage"); t.image = bpy.data.images.load(img)
        nt.links.new(t.outputs["Color"], b.inputs["Base Color"]); nt.links.new(t.outputs["Alpha"], b.inputs["Alpha"])
    _m[key] = m
    return m

def box(loc, size, m, bevel=0.0, rot=(0, 0, 0), top_pivot=False):
    bpy.ops.mesh.primitive_cube_add(location=(0, 0, 0))
    o = bpy.context.object
    for v in o.data.vertices:
        v.co.x *= size[0] / 2; v.co.y *= size[1] / 2; v.co.z *= size[2] / 2
        if top_pivot: v.co.z -= size[2] / 2
    o.location = loc; o.rotation_euler = rot
    if bevel:
        md = o.modifiers.new("b", "BEVEL"); md.width = bevel; md.segments = 4
    o.data.materials.append(m); bpy.ops.object.shade_smooth()
    return o

def sphere(loc, r, m, scale=(1, 1, 1)):
    bpy.ops.mesh.primitive_uv_sphere_add(location=loc, radius=r, segments=24, ring_count=12)
    o = bpy.context.object; o.scale = scale; o.data.materials.append(m); bpy.ops.object.shade_smooth(); return o

def cyl(loc, r, h, m, verts=32, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_cylinder_add(location=loc, radius=r, depth=h, vertices=verts, rotation=rot)
    o = bpy.context.object; o.data.materials.append(m); bpy.ops.object.shade_smooth(); return o

def parent(objs, e):
    for p in objs:
        p.parent = e; p.matrix_parent_inverse = e.matrix_world.inverted()

# ---------------------------------------------------------------- rooms
def kitchen():
    wall = mat("wall", (0.95, 0.72, 0.35))
    box((0, 0, -0.05), (14, 14, 0.1), mat("floor", (0.55, 0.32, 0.18), 0.4))
    box((0, 3, 4), (14, 0.2, 9), wall); box((-3.5, 0, 4), (0.2, 14, 9), mat("wall2", (0.9, 0.66, 0.33)))
    box((3.6, 0, 4), (0.2, 14, 9), mat("wall2", (0.9, 0.66, 0.33))); box((0, 0, 5.2), (14, 14, 0.1), mat("ceil", (0.95, 0.9, 0.8)))
    box((-0.9, 2.88, 2.6), (2.2, 0.08, 1.8), mat("frame", (0.95, 0.95, 0.95), 0.3), 0.03)
    box((-0.9, 2.84, 2.6), (1.9, 0.04, 1.5), mat("sky", (0.6, 0.85, 1.0), emit=(0.6, 0.85, 1.0)))
    for x in (-2.15, 0.35):
        box((x, 2.75, 2.5), (0.45, 0.1, 2.2), mat("curt", (1, 1, 1), 0.9), 0.05)
    red = mat("fridge", (0.9, 0.25, 0.18), 0.35)
    box((2.4, 2.2, 1.3), (1.3, 1.0, 2.6), red, 0.12)
    for z in (1.1, 2.2):
        box((1.95, 1.66, z), (0.06, 0.06, 0.45), mat("gold", (0.9, 0.7, 0.2), 0.2), 0.02)
    for i, (x, z, c) in enumerate(((2.7, 2.3, (1, .8, .1)), (2.2, 2.4, (.2, .7, .5)), (2.9, 1.5, (.2, .5, .9)))):
        cyl((x, 1.67, z), 0.08, 0.04, mat(f"mag{i}", c, 0.3), rot=(math.pi / 2, 0, 0))
    box((-2.2, 2.75, 3.9), (1.8, 0.4, 0.08), mat("wood2", (0.6, 0.38, 0.2)), 0.02)
    for i, x in enumerate((-2.8, -2.3, -1.8)):
        cyl((x, 2.75, 4.12), 0.16, 0.36, mat(f"jar{i}", ((0.9, .6, .2), (.95, .3, .3), (.4, .7, .4))[i], 0.3))
    # door on the left wall
    box((-3.38, 0.6, 1.25), (0.08, 1.2, 2.5), mat("door", (0.55, 0.3, 0.15), 0.5), 0.03)
    sphere((-3.3, 0.15, 1.2), 0.07, mat("gold", (0.9, 0.7, 0.2), 0.2))

def table(with_food=True, money=0, jar=False):
    box((0.2, -1.0, 0.85), (3.4, 1.6, 0.12), mat("tablewood", (0.75, 0.5, 0.3), 0.4), 0.03)
    for x in (-1.3, 1.7):
        for y in (-1.6, -0.4):
            box((x, y, 0.4), (0.12, 0.12, 0.8), mat("tablewood", (0.75, 0.5, 0.3), 0.4))
    if with_food:
        cyl((0.0, -1.2, 0.95), 0.42, 0.04, mat("plate", (0.97, 0.97, 0.97), 0.2), 48)
        for k in range(4):
            cyl((0.0, -1.2, 1.0 + k * 0.07), 0.3, 0.065, mat("pancake", (0.9, 0.6, 0.25), 0.5), 48)
        cyl((0.85, -1.05, 1.1), 0.16, 0.36, mat("mug", (0.97, 0.97, 0.95), 0.2))
    for k in range(money):
        o = box((-0.75 + k * 0.06, -1.15, 0.93 + k * 0.006), (0.5, 0.25, 0.005), mat("money", (0.45, 0.75, 0.4), 0.5))
        o.rotation_euler = (0, 0, 0.25 * k - 0.3)
    if jar:
        cyl((-0.9, -0.9, 1.25), 0.3, 0.7, mat("glass", (0.85, 0.95, 1.0), 0.05))
        cyl((-0.9, -0.9, 1.05), 0.28, 0.3, mat("coins", (0.95, 0.75, 0.2), 0.25))
        cyl((-0.9, -0.9, 1.63), 0.31, 0.08, mat("lid", (0.85, 0.25, 0.2), 0.4))

# ---------------------------------------------------------------- people
skin = None
def person(p):
    x, y, z = p.get("pos", (0, 0, 0)); s = p.get("scale", 1.0)
    shirt, hair = tuple(p.get("shirt", (0.2, 0.4, 0.8))), tuple(p.get("hair", (0.1, 0.07, 0.05)))
    parts = []
    head = box((x, y, z + 1.95 * s), (0.9 * s, 0.8 * s, 0.8 * s), skin, 0.18 * s)
    bpy.ops.mesh.primitive_plane_add(size=0.8 * s, location=(x, y - 0.405 * s, z + 1.93 * s), rotation=(math.pi / 2, 0, 0))
    fp = bpy.context.object; fp.data.materials.append(mat("face", (1, 1, 1), 0.6, img=FACES[p.get("face", "happy")]))
    hm = mat("hair", hair, 0.6)
    hp = []
    style = p.get("hairstyle", "fluffy")
    blobs = ((0, 0, .42, .38), (-.3, -.1, .35, .25), (.3, -.1, .35, .25), (-.15, -.32, .32, .2),
             (.18, -.33, .3, .2), (0, .25, .3, .35), (-.4, .1, .15, .2), (.4, .1, .15, .2))
    if style == "long":
        blobs += ((-.45, .05, -.15, .22), (.45, .05, -.15, .22), (-.42, .15, -.4, .2), (.42, .15, -.4, .2), (0, .35, -.2, .35))
    if style == "short":
        blobs = ((0, 0, .4, .4), (0, .2, .3, .38), (-.25, -.25, .35, .2), (.25, -.25, .35, .2))
    if style == "bald":
        blobs = ((-.45, .1, .05, .14), (.45, .1, .05, .14))
    for (hx, hy, hz, r) in blobs:
        hp.append(sphere((x + hx * s, y + hy * s, z + (1.95 + hz) * s), r * s, hm, (1.15, 1, 0.75)))
    if p.get("cap"):
        hp.append(sphere((x, y, z + 2.33 * s), 0.47 * s, mat("cap", tuple(p["cap"]), 0.6), (1, 1, 0.55)))
        hp.append(box((x, y - 0.5 * s, z + 2.27 * s), (0.7 * s, 0.45 * s, 0.05 * s), mat("cap", tuple(p["cap"]), 0.6), 0.02))
    if p.get("salakot"):
        bpy.ops.mesh.primitive_cone_add(location=(x, y, z + 2.55 * s), radius1=0.95 * s, depth=0.45 * s, vertices=32)
        o = bpy.context.object; o.data.materials.append(mat("salakot", (0.8, 0.6, 0.3), 0.8)); hp.append(o)
    if p.get("chef"):
        hp.append(cyl((x, y, z + 2.6 * s), 0.42 * s, 0.6 * s, mat("chef", (1, 1, 1), 0.7)))
    if p.get("suitcase"):
        parts.append(box((x + 0.95 * s, y - 0.1, z + 0.45 * s), (0.6 * s, 0.3 * s, 0.8 * s), mat("case", (0.2, 0.35, 0.7), 0.4), 0.05))
    if p.get("stool"):
        parts.append(box((x, y + 0.1, z + 0.55 * s), (0.9 * s, 0.8 * s, 0.1 * s), mat("stool", (0.6, 0.38, 0.2), 0.5), 0.03))
        for sx in (-0.35, 0.35):
            parts.append(box((x + sx * s, y + 0.1, z + 0.25 * s), (0.1 * s, 0.1 * s, 0.6 * s), mat("stool", (0.6, 0.38, 0.2), 0.5)))
    bpy.ops.object.empty_add(location=(x, y, z + 1.55 * s)); neck = bpy.context.object
    parent([head, fp] + hp, neck)
    neck.rotation_euler = (math.radians(p.get("nod", 0)), math.radians(p.get("tilt", 0)), math.radians(p.get("look", 0)))
    sm = mat("shirt", shirt, 0.8)
    torso = box((x, y, z + 1.05 * s), (1.0 * s, 0.55 * s, 1.0 * s), sm, 0.06 * s)
    if p.get("stripe"):
        box((x, y - 0.28 * s, z + 1.05 * s), (1.01 * s, 0.02 * s, 0.18 * s), mat("stripe", tuple(p["stripe"]), 0.8))
        parts.append(bpy.context.object)
    parts += [torso, neck]
    arms = p.get("arms", (0, 0)); spread = p.get("spread", (0, 0))
    for i, side in enumerate((-1, 1)):
        a = box((x + side * 0.72 * s, y, z + 1.55 * s), (0.42 * s, 0.45 * s, 0.95 * s), sm, 0.08 * s, top_pivot=True,
                rot=(math.radians(-arms[i]), math.radians(side * spread[i]), 0))
        parts.append(a)
        hand = p.get("hold", [None, None])[i]
        if hand:
            # object at the end of the arm
            bpy.ops.object.empty_add(location=(x + side * 0.72 * s, y, z + 1.55 * s)); e = bpy.context.object
            if hand == "money":
                it = box((x + side * 0.72 * s, y - 0.3 * s, z + 0.6 * s), (0.6 * s, 0.03 * s, 0.32 * s), mat("money", (0.45, 0.75, 0.4), 0.5))
            elif hand == "phone":
                it = box((x + side * 0.72 * s, y - 0.25 * s, z + 0.6 * s), (0.25 * s, 0.04 * s, 0.45 * s), mat("phone", (0.1, 0.1, 0.12), 0.2), 0.02)
            else:  # wallet
                it = box((x + side * 0.72 * s, y - 0.2 * s, z + 0.6 * s), (0.4 * s, 0.1 * s, 0.3 * s), mat("wallet", (0.35, 0.2, 0.1), 0.6), 0.03)
            parent([it], e); e.rotation_euler = a.rotation_euler
            parts.append(e)
    legs = p.get("legs", (0, 0))
    for i, side in enumerate((-1, 1)):
        parts.append(box((x + side * 0.25 * s, y, z + 0.75 * s), (0.48 * s, 0.5 * s, 0.9 * s), mat("pants", (0.2, 0.25, 0.45), 0.8),
                         0.06 * s, top_pivot=True, rot=(math.radians(-legs[i]), 0, 0)))
    bpy.ops.object.empty_add(location=(x, y, z)); root = bpy.context.object
    parent(parts, root)
    root.rotation_euler = (0, 0, math.radians(p.get("turn", 0)))



def outdoor():
    box((0, 0, -0.05), (40, 40, 0.1), mat("grass", (0.35, 0.6, 0.25), 0.8))
    box((0, 0.6, -0.01), (40, 2.2, 0.04), mat("dirt", (0.75, 0.6, 0.42), 0.9))
    houses = (((-4.2, 6), (0.45, 0.65, 0.85), (0.35, 0.45, 0.6)), ((-0.6, 7), (0.85, 0.6, 0.35), (0.75, 0.3, 0.2)),
              ((3.2, 6.5), (0.5, 0.75, 0.55), (0.3, 0.4, 0.75)), ((6.8, 7.5), (0.9, 0.85, 0.6), (0.6, 0.25, 0.2)))
    for (x, y), wallc, roofc in houses:
        box((x, y, 1.3), (3.0, 2.6, 2.6), mat("hw", wallc, 0.8))
        r = box((x, y, 2.9), (3.4, 3.0, 0.25), mat("roof", roofc, 0.5), 0.02); r.rotation_euler = (0.12, 0, 0)
        box((x, y - 1.31, 0.9), (0.8, 0.05, 1.8), mat("door", (0.55, 0.3, 0.15), 0.5))
        box((x + 0.95, y - 1.31, 1.6), (0.7, 0.05, 0.6), mat("win", (0.6, 0.85, 1.0), 0.2))
    for x, y in ((-6.5, 3.5), (5.2, 3.5), (-2.4, 9.5), (1.6, 10)):
        cyl((x, y, 2.0), 0.15, 4.0, mat("trunk", (0.5, 0.33, 0.2), 0.8), rot=(0.08, 0, 0))
        for a in range(6):
            ang = a * math.pi / 3
            l = box((x + math.cos(ang) * 0.8, y + math.sin(ang) * 0.8, 3.9), (1.7, 0.45, 0.06), mat("leaf", (0.2, 0.55, 0.2), 0.7))
            l.rotation_euler = (0, -0.35, ang)
    for x in (-8, -2, 4, 10):
        sphere((x, 14, 1.5), 2.4, mat("bush", (0.25, 0.5, 0.22), 0.8), (1.4, 1, 1))

def store():
    kitchen_walls((0.9, 0.85, 0.65))
    box((0, 0.2, 0.55), (4.2, 1.0, 1.1), mat("counter", (0.85, 0.55, 0.3), 0.5), 0.04)
    box((0, 0.2, 1.12), (4.4, 1.1, 0.06), mat("countertop", (0.95, 0.95, 0.9), 0.3), 0.02)
    cols = ((0.9, .3, .2), (.95, .8, .2), (.2, .5, .9), (.3, .75, .4), (.9, .5, .7))
    for row in range(4):
        box((0, 2.75, 0.9 + row * 0.8), (5.5, 0.5, 0.06), mat("shelf", (0.6, 0.38, 0.2), 0.5))
        for k in range(11):
            box((-2.5 + k * 0.5, 2.7, 1.13 + row * 0.8), (0.32, 0.3, 0.4), mat(f"item{(k + row) % 5}", cols[(k + row) % 5], 0.4), 0.03)
    for k in range(5):
        cyl((-1.6 + k * 0.4, 0.1, 1.3), 0.13, 0.3, mat(f"candy{k}", cols[k], 0.1))
    box((0, 2.85, 4.4), (4.5, 0.1, 0.7), mat("banner", (0.95, 0.45, 0.1), 0.5), 0.03)

def office():
    kitchen_walls((0.82, 0.88, 0.95))
    for x in (-1.6, 1.6):
        box((x, 1.2, 0.75), (2.2, 1.1, 0.08), mat("desk", (0.95, 0.95, 0.95), 0.3), 0.02)
        box((x, 1.4, 1.15), (0.9, 0.06, 0.6), mat("monitor", (0.1, 0.1, 0.15), 0.2), 0.03)
        box((x, 1.36, 1.15), (0.8, 0.02, 0.5), mat("screen", (0.3, 0.6, 0.95), 0.2, emit=(0.3, 0.6, 0.95)))
        for lx in (-0.95, 0.95):
            box((x + lx, 1.2, 0.36), (0.08, 0.9, 0.72), mat("deskleg", (0.6, 0.6, 0.65), 0.3))
    sphere((2.9, 2.4, 0.5), 0.45, mat("plant", (0.25, 0.6, 0.3), 0.7))

def kitchen_walls(color):
    box((0, 0, -0.05), (14, 14, 0.1), mat("floor", (0.55, 0.32, 0.18), 0.4))
    box((0, 3, 4), (14, 0.2, 9), mat("wallx", color)); box((-3.5, 0, 4), (0.2, 14, 9), mat("wallx2", tuple(c * 0.93 for c in color)))
    box((3.6, 0, 4), (0.2, 14, 9), mat("wallx2", tuple(c * 0.93 for c in color))); box((0, 0, 5.2), (14, 14, 0.1), mat("ceil", (0.95, 0.9, 0.8)))


def render_shot(shot, out, pct, samples):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    _m.clear()
    global skin
    skin = mat("skin", (1.0, 0.82, 0.62), 0.5)
    sc = bpy.context.scene
    place = shot.get("set", "home")
    {"home": kitchen, "outdoor": outdoor, "store": store, "office": office}.get(place, kitchen)()
    if place == "home" and shot.get("table", True):
        table(shot.get("food", True), shot.get("money", 0), shot.get("jar", False))
    for p in shot["people"]:
        person(p)
    w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True
    sky = (0.55, 0.75, 1.0) if place == "outdoor" else (0.9, 0.85, 0.75)
    w.node_tree.nodes["Background"].inputs[0].default_value = (*sky, 1)
    w.node_tree.nodes["Background"].inputs[1].default_value = 1.0 if place == "outdoor" else 0.25

    def area(loc, energy, size, color=(1, 1, 1), target=(0, 0, 1)):
        bpy.ops.object.light_add(type="AREA", location=loc); l = bpy.context.object
        l.data.energy = energy; l.data.size = size; l.data.color = color
        d = Vector(target) - Vector(loc); l.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
    if place == "outdoor":
        bpy.ops.object.light_add(type="SUN", location=(0, 0, 10)); sun = bpy.context.object
        sun.data.energy = 3.5; sun.rotation_euler = (math.radians(50), 0, math.radians(-30)); sun.data.angle = 0.2
    else:
        area((-0.9, 1.5, 3.0), 300, 2.0, (0.75, 0.88, 1.0), (0, -1, 1))
        area((3.0, -4.0, 4.0), 550, 3.0, (1.0, 0.86, 0.7), (0, 0, 1))
        area((-3.0, -4.0, 2.5), 160, 3.0, (1.0, 0.95, 0.9), (0, 0, 1.2))
        area((2.5, -7.5, 2.4), 200, 4.0, (1.0, 0.92, 0.8), (0, -1, 1.5))
    c = shot["camera"]
    bpy.ops.object.camera_add(location=c["pos"]); cam = bpy.context.object; sc.camera = cam
    d = Vector(c["target"]) - cam.location; cam.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
    cam.data.lens = c.get("lens", 30)
    cam.data.dof.use_dof = True; cam.data.dof.focus_distance = c.get("focus", d.length); cam.data.dof.aperture_fstop = c.get("f", 4)
    r = sc.render; r.engine = "CYCLES"; sc.cycles.device = "CPU"; sc.cycles.samples = samples
    sc.cycles.use_denoising = True; sc.cycles.max_bounces = 4
    r.resolution_x, r.resolution_y, r.resolution_percentage = 1080, 1920, pct
    sc.view_settings.view_transform = "Standard"; sc.view_settings.exposure = -0.55
    r.filepath = str(out); bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
    job = json.loads(open(sys.argv[1]).read())
    FACES.update(job["faces"])
    for item in job["shots"]:
        if os.path.exists(item["out"]):
            continue
        render_shot(item["shot"], item["out"], job.get("pct", 66), job.get("samples", 24))
        print("RENDERED", item["out"], flush=True)
