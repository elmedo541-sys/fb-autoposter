"""Offline tool (run once, needs `pip install bpy`): renders the 3D character motion loops, hair/hat sprites
and room backgrounds that the auto-poster ships in autoposter/assets3d/. GitHub Actions then only composites
these pictures, so a reel with moving 3D characters stays free and fast.

    python tools/make_3d_assets.py [loops|hair|rooms|all]
"""
import json
import math
import os
import sys
from pathlib import Path

import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "autoposter"))
import blender_scene as BS  # noqa: E402  (sets, materials, primitives)

OUT = Path(__file__).resolve().parents[1] / "autoposter" / "assets3d"
RAW = Path(os.environ.get("RAW3D", "/tmp/raw3d"))
FPS = 12
CW, CH = 768, 1248
MASK = {"shirt": (1, 0, 0), "pants": (0, 1, 0), "skin": (0, 0, 1)}


# ------------------------------------------------------------------ poses for each loop
def ease(x):
    return 0.5 - 0.5 * math.cos(math.pi * max(0.0, min(1.0, x)))


def pose(loop, i, n):
    """Pose parameters of frame i of n (arms/legs in degrees forward, spread sideways, body z lift, head)."""
    t = i / n
    s = math.sin(2 * math.pi * t)
    p = dict(arms=[4 * s, -4 * s], spread=[3, 3], legs=[0, 0], z=0.012 * (1 + s), nod=0, tilt=0, turn=0,
             hold=[None, None], stool=False)
    if loop == "talk":
        p["arms"] = [6, 25 + 30 * ease(abs(s))]; p["spread"] = [4, 12 + 10 * s]; p["nod"] = 4 * s
    elif loop in ("walk", "run"):
        a = 30 if loop == "walk" else 48
        p["legs"] = [a * s, -a * s]; p["arms"] = [-0.8 * a * s, 0.8 * a * s]; p["turn"] = 55
        p["z"] = (0.05 if loop == "walk" else 0.12) * abs(math.cos(2 * math.pi * t))
    elif loop == "give":
        k = ease(min(1, t * 2.5)) if t < 0.7 else ease((1 - t) / 0.3)
        p["arms"] = [5, 10 + 75 * k]; p["hold"] = [None, "money"]; p["nod"] = 6 * k
    elif loop == "count":
        p["arms"] = [62, 52 + 14 * ease(abs(math.sin(4 * math.pi * t)))]; p["hold"] = ["money", "money"]
        p["nod"] = 12; p["spread"] = [-12, -14]
    elif loop == "celebrate":
        j = abs(math.sin(math.pi * t * 2))
        p["z"] = 0.38 * j; p["arms"] = [150 + 20 * j, 150 + 20 * j]; p["spread"] = [20, 20]
        p["legs"] = [15 * j, -15 * j]
    elif loop == "wave":
        p["arms"] = [4, 165]; p["spread"] = [3, 15 + 25 * ease(abs(s))]; p["tilt"] = 4 * s
    elif loop == "sad":
        p["nod"] = 14 + 3 * s; p["arms"] = [2, 2]; p["spread"] = [1, 1]; p["tilt"] = 6 * math.sin(4 * math.pi * t)
        p["z"] = 0.0
    elif loop == "think":
        p["arms"] = [8, 150]; p["spread"] = [3, -38]; p["tilt"] = -8 + 3 * s; p["nod"] = -4
    elif loop == "point":
        p["arms"] = [4, 88 + 6 * s]; p["spread"] = [3, 10]
    elif loop == "angry":
        st = abs(math.sin(2 * math.pi * t * 2))
        p["arms"] = [25, 25]; p["spread"] = [28, 28]; p["z"] = 0.06 * st; p["legs"] = [12 * st, 0]; p["nod"] = 6
    elif loop == "sit":
        p["legs"] = [90, 90]; p["z"] = -0.45; p["arms"] = [40 + 5 * s, 40 - 5 * s]; p["stool"] = True
    elif loop == "wallet":  # looks into an (empty) wallet
        p["arms"] = [58, 64]; p["spread"] = [-16, -18]; p["hold"] = [None, "wallet"]; p["nod"] = 16 + 3 * s
        p["tilt"] = 5 * math.sin(4 * math.pi * t)
    elif loop == "scroll":  # looks at the phone screen in front of him
        p["arms"] = [20, 70]; p["spread"] = [-4, -14]; p["hold"] = [None, "screen"]; p["nod"] = 14 + 2 * s
        p["tilt"] = 3 * math.sin(2 * math.pi * t)
    elif loop == "carry":
        p["arms"] = [55, 55]; p["spread"] = [-8, -8]; p["hold"] = [None, "box"]; p["z"] = 0.015 * (1 + s)
    elif loop == "phone":
        p["arms"] = [6, 150]; p["spread"] = [3, -25]; p["hold"] = [None, "phone"]; p["tilt"] = 7; p["nod"] = 3 * s
    return p


LOOPS = {"idle": 16, "talk": 16, "walk": 12, "run": 8, "give": 16, "count": 16, "celebrate": 12, "wave": 12,
         "sad": 16, "think": 16, "point": 12, "angry": 12, "sit": 16, "phone": 16, "wallet": 16, "carry": 12, "scroll": 16}


# ------------------------------------------------------------------ body without hair/face
def body(p, mask=False):
    def m(kind, color, rough=0.7):
        if mask:
            return BS.mat("m_" + kind, MASK.get(kind, (0, 0, 0)), 1.0, emit=MASK.get(kind, (0, 0, 0)), strength=1.0)
        return BS.mat(kind, color, rough)
    skin, shirt, pants = m("skin", (1.0, 0.82, 0.62), 0.5), m("shirt", (0.85, 0.85, 0.85), 0.8), m("pants", (0.85, 0.85, 0.85), 0.8)
    box = BS.box
    parts = []
    z0 = p["z"]
    head = box((0, 0, z0 + 1.95), (0.9, 0.8, 0.8), skin, 0.18)
    bpy.ops.object.empty_add(location=(0, 0, z0 + 1.95)); hc = bpy.context.object; hc.name = "HEADC"
    bpy.ops.object.empty_add(location=(0, 0, z0 + 1.55)); neck = bpy.context.object
    BS.parent([head, hc], neck)
    neck.rotation_euler = (math.radians(p["nod"]), math.radians(p["tilt"]), 0)
    parts += [neck, box((0, 0, z0 + 1.05), (1.0, 0.55, 1.0), shirt, 0.06)]
    for i, side in enumerate((-1, 1)):
        a = box((side * 0.72, 0, z0 + 1.55), (0.42, 0.45, 0.95), shirt, 0.08, top_pivot=True,
                rot=(math.radians(-p["arms"][i]), math.radians(side * p["spread"][i]), 0))
        parts.append(a)
        # hand
        h = box((side * 0.72, 0, z0 + 0.62), (0.4, 0.43, 0.14), skin, 0.06)
        bpy.ops.object.empty_add(location=(side * 0.72, 0, z0 + 1.55)); e = bpy.context.object
        items = [h]
        hold = p["hold"][i]
        if hold == "money":
            items.append(box((side * 0.72, -0.3, z0 + 0.58), (0.62, 0.03, 0.34), m("money", (0.45, 0.75, 0.4), 0.5), 0.01))
        elif hold == "wallet":
            br = m("wallet", (0.4, 0.22, 0.1), 0.6)
            a1 = box((side * 0.72 - 0.17, -0.34, z0 + 0.62), (0.36, 0.05, 0.42), br, 0.02); a1.rotation_euler = (0, 0, 0.35)
            a2 = box((side * 0.72 + 0.17, -0.34, z0 + 0.62), (0.36, 0.05, 0.42), br, 0.02); a2.rotation_euler = (0, 0, -0.35)
            inner = box((side * 0.72, -0.4, z0 + 0.64), (0.5, 0.02, 0.36), m("wallet_in", (0.62, 0.42, 0.25), 0.7), 0.01)
            items += [a1, a2, inner]
        elif hold == "box":
            items.append(box((0, -0.5, z0 + 0.62), (0.9, 0.6, 0.6), m("box", (0.72, 0.52, 0.32), 0.8), 0.03))
            items.append(box((0, -0.5, z0 + 0.62), (0.92, 0.12, 0.62), m("tape", (0.85, 0.75, 0.5), 0.5)))
        elif hold == "screen":
            items.append(box((side * 0.72, -0.34, z0 + 0.62), (0.4, 0.06, 0.66), m("phone", (0.08, 0.08, 0.1), 0.2), 0.03))
            items.append(box((side * 0.72, -0.38, z0 + 0.62), (0.34, 0.02, 0.56),
                             m("screen", (1.0, 0.55, 0.2), 0.2), 0.02))
        elif hold == "phone":
            items.append(box((side * 0.72, -0.26, z0 + 0.6), (0.26, 0.05, 0.46), m("phone", (0.08, 0.08, 0.1), 0.2), 0.02))
        BS.parent(items, e); e.rotation_euler = a.rotation_euler
        parts.append(e)
    for i, side in enumerate((-1, 1)):
        parts.append(box((side * 0.25, 0, z0 + 0.75), (0.48, 0.5, 0.9), pants, 0.06, top_pivot=True,
                         rot=(math.radians(-p["legs"][i]), 0, 0)))
        parts.append(box((side * 0.25, -0.04, z0 + 0.75 - 0.86), (0.5, 0.56, 0.1), m("shoe", (0.15, 0.12, 0.12), 0.5), 0.04,
                         top_pivot=False))
        # shoes follow the leg
        sh = parts[-1]; bpy.ops.object.empty_add(location=(side * 0.25, 0, z0 + 0.75)); e = bpy.context.object
        BS.parent([sh], e); e.rotation_euler = (math.radians(-p["legs"][i]), 0, 0); parts.append(e)
    if p["stool"]:
        st = m("stool", (0.6, 0.38, 0.2), 0.5)
        parts.append(box((0, 0.15, 0.48), (0.95, 0.8, 0.1), st, 0.03))
        for sx in (-0.38, 0.38):
            parts.append(box((sx, 0.15, 0.22), (0.1, 0.1, 0.5), st))
    bpy.ops.object.empty_add(location=(0, 0, 0)); root = bpy.context.object
    BS.parent(parts, root)
    root.rotation_euler = (0, 0, math.radians(p["turn"]))
    return hc


def studio(mask=False):
    sc = bpy.context.scene
    w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True
    w.node_tree.nodes["Background"].inputs[0].default_value = (0, 0, 0, 1) if mask else (0.9, 0.85, 0.75, 1)
    w.node_tree.nodes["Background"].inputs[1].default_value = 0 if mask else 0.35
    if not mask:
        def area(loc, energy, size, color, target=(0, 0, 1.3)):
            bpy.ops.object.light_add(type="AREA", location=loc); l = bpy.context.object
            l.data.energy = energy; l.data.size = size; l.data.color = color
            d = Vector(target) - Vector(loc); l.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
        area((3.0, -4.0, 4.0), 650, 3.0, (1.0, 0.88, 0.72))
        area((-3.5, -3.5, 2.5), 220, 3.0, (0.85, 0.9, 1.0))
        area((0, 3, 3.5), 260, 3.0, (1.0, 0.95, 0.85))
    bpy.ops.object.camera_add(location=(0, -9, 1.55)); cam = bpy.context.object; sc.camera = cam
    cam.rotation_euler = (math.radians(90), 0, 0); cam.data.lens = 80
    r = sc.render; r.engine = "CYCLES"; sc.cycles.device = "CPU"; r.film_transparent = True
    sc.cycles.samples = 1 if mask else 20; sc.cycles.use_denoising = not mask; sc.cycles.max_bounces = 3
    if mask:
        sc.cycles.filter_width = 0.01
    r.resolution_x, r.resolution_y, r.resolution_percentage = CW, CH, 100
    sc.view_settings.view_transform = "Standard"; sc.view_settings.exposure = 0 if mask else -0.3
    r.image_settings.color_mode = "RGBA"
    return cam


def head_info(cam, hc):
    sc = bpy.context.scene
    c = hc.matrix_world.translation
    right = cam.matrix_world.to_quaternion() @ Vector((1, 0, 0))
    a = world_to_camera_view(sc, cam, c); b = world_to_camera_view(sc, cam, c + right * 0.45)
    return {"x": round(a.x * CW, 1), "y": round((1 - a.y) * CH, 1), "r": round((b.x - a.x) * CW, 1)}


def render_loops(only=None):
    meta = {"fps": FPS, "size": [CW, CH], "feet_y": None, "loops": {}}
    for loop, n in LOOPS.items():
        if only and loop not in only:
            continue
        frames = []
        for i in range(n):
            p = pose(loop, i, n)
            for mask in (False, True):
                bpy.ops.wm.read_factory_settings(use_empty=True); BS._m.clear()
                hc = body(p, mask); cam = studio(mask)
                out = RAW / loop / f"{i:02d}{'_m' if mask else ''}.png"
                bpy.context.scene.render.filepath = str(out); bpy.ops.render.render(write_still=True)
                if not mask:
                    info = head_info(cam, hc)
                    info.update(tilt=p["tilt"], nod=p["nod"], view="side" if p["turn"] else "front")
                    frames.append(info)
        meta["loops"][loop] = frames
        print("LOOP", loop, flush=True)
    feet = world_to_camera_view(bpy.context.scene, bpy.context.scene.camera, Vector((0, 0, 0)))
    meta["feet_y"] = round((1 - feet.y) * CH, 1)
    old = json.loads((RAW / "loops.json").read_text()) if (RAW / "loops.json").exists() else {"loops": {}}
    old["loops"].update(meta["loops"]); meta["loops"] = old["loops"]
    (RAW / "loops.json").write_text(json.dumps(meta))


# ------------------------------------------------------------------ hair and hats (pasted on the head)
HAIR = {
    "fluffy": ((0, 0, .42, .38), (-.3, -.1, .35, .25), (.3, -.1, .35, .25), (-.15, -.32, .32, .2),
               (.18, -.33, .3, .2), (0, .25, .3, .35), (-.4, .1, .15, .2), (.4, .1, .15, .2)),
    "short": ((0, 0, .4, .4), (0, .2, .3, .38), (-.25, -.25, .35, .2), (.25, -.25, .35, .2)),
    "bald": ((-.45, .1, .05, .14), (.45, .1, .05, .14)),
}
HAIR["long"] = HAIR["fluffy"] + ((-.45, .05, -.15, .22), (.45, .05, -.15, .22), (-.42, .15, -.4, .2),
                                 (.42, .15, -.4, .2), (0, .35, -.2, .35))
HAIR["bun"] = HAIR["short"] + ((0, .25, .62, .24),)


def render_hair():
    meta = {}
    items = [("hair_" + k, k) for k in HAIR] + [("hat_cap", "cap"), ("hat_salakot", "salakot"), ("hat_chef", "chef"),
                                               ("hat_hardhat", "hardhat")]
    for name, kind in items:
        for view, turn in (("front", 0), ("side", 55)):
            bpy.ops.wm.read_factory_settings(use_empty=True); BS._m.clear()
            white = BS.mat("white", (0.85, 0.85, 0.85), 0.6)
            head = BS.box((0, 0, 1.95), (0.9, 0.8, 0.8), white, 0.18)
            head.is_holdout = True
            objs = [head]
            if name.startswith("hair_"):
                for (hx, hy, hz, r) in HAIR[kind]:
                    objs.append(BS.sphere((hx, hy, 1.95 + hz), r, white, (1.15, 1, 0.75)))
            elif kind in ("cap", "hardhat"):
                objs.append(BS.sphere((0, 0, 2.33), 0.47, white, (1, 1, 0.55)))
                objs.append(BS.box((0, -0.5 if kind == "cap" else 0, 2.27), (0.7 if kind == "cap" else 1.1, 0.45 if kind == "cap" else 1.0, 0.05), white, 0.02))
            elif kind == "salakot":
                bpy.ops.mesh.primitive_cone_add(location=(0, 0, 2.55), radius1=0.95, depth=0.45, vertices=32)
                o = bpy.context.object; o.data.materials.append(white); objs.append(o)
            elif kind == "chef":
                objs.append(BS.cyl((0, 0, 2.6), 0.42, 0.6, white))
                objs.append(BS.sphere((0, 0, 2.95), 0.5, white, (1, 1, 0.6)))
            bpy.ops.object.empty_add(location=(0, 0, 1.95)); hc = bpy.context.object
            bpy.ops.object.empty_add(location=(0, 0, 0)); root = bpy.context.object
            BS.parent(objs + [hc], root); root.rotation_euler = (0, 0, math.radians(turn))
            cam = studio(False)
            out = RAW / "hair" / f"{name}_{view}.png"
            bpy.context.scene.render.filepath = str(out); bpy.ops.render.render(write_still=True)
            meta[f"{name}_{view}"] = head_info(cam, hc)
    (RAW / "hair.json").write_text(json.dumps(meta))
    print("HAIR done", flush=True)


# ------------------------------------------------------------------ things that the story talks about
def prop_scene(kind):
    M, box, cyl, sphere = BS.mat, BS.box, BS.cyl, BS.sphere
    if kind == "wallet":
        br = M("wallet", (0.42, 0.22, 0.1), 0.55)
        a = box((-0.33, 0, 1.3), (0.65, 0.08, 0.85), br, 0.03); a.rotation_euler = (0, 0, 0.5)
        b = box((0.33, 0, 1.3), (0.65, 0.08, 0.85), br, 0.03); b.rotation_euler = (0, 0, -0.5)
        box((0, -0.12, 1.32), (0.9, 0.03, 0.7), M("in", (0.62, 0.42, 0.25), 0.7), 0.01)
        box((-0.3, -0.16, 1.15), (0.3, 0.02, 0.2), M("coin", (0.9, 0.75, 0.3), 0.3), 0.01)
    elif kind == "money":
        for k in range(6):
            o = box((0.05 * k - 0.1, 0, 0.9 + k * 0.05), (1.3, 0.65, 0.04), M("bill", (0.45, 0.75, 0.42), 0.6), 0.01)
            o.rotation_euler = (math.radians(70), 0, 0.15 * k - 0.3)
        for k in range(4):
            cyl((0.7, -0.3, 0.55 + k * 0.07), 0.22, 0.06, M("coin", (0.92, 0.75, 0.25), 0.3), 32)
    elif kind == "phone":
        box((0, 0, 1.3), (0.8, 0.1, 1.5), M("phonebody", (0.1, 0.1, 0.12), 0.2), 0.08)
        box((0, -0.06, 1.3), (0.7, 0.02, 1.35), M("screen", (0.95, 0.45, 0.2), 0.3, emit=(0.95, 0.45, 0.2), strength=0.6), 0.02)
        for k in range(3):
            box((0, -0.075, 1.75 - k * 0.38), (0.55, 0.01, 0.28), M("item", (1, 1, 1), 0.5, emit=(1, 1, 1), strength=0.5), 0.02)
    elif kind == "parcel":
        box((0, 0, 0.6), (1.2, 0.9, 0.9), M("box", (0.72, 0.52, 0.32), 0.8), 0.03)
        box((0, 0, 0.6), (1.22, 0.16, 0.92), M("tape", (0.86, 0.76, 0.5), 0.5))
        box((0.3, -0.46, 0.75), (0.35, 0.01, 0.25), M("label", (1, 1, 1), 0.5), 0.01)
    elif kind == "piggy":
        pink = M("piggy", (0.95, 0.55, 0.65), 0.35)
        sphere((0, 0, 0.9), 0.65, pink, (1.25, 1, 1))
        sphere((-0.82, 0, 0.95), 0.25, pink, (0.6, 1, 1))
        for x in (-0.4, 0.4):
            for y in (-0.3, 0.3):
                cyl((x, y, 0.3), 0.12, 0.3, pink)
        sphere((-0.35, -0.3, 1.45), 0.13, pink); sphere((-0.35, 0.3, 1.45), 0.13, pink)
        box((0.1, 0, 1.55), (0.3, 0.06, 0.04), M("slot", (0.2, 0.1, 0.1), 0.5))
        for k in range(3):
            cyl((0.15 + k * 0.05, 0, 1.75 + k * 0.12), 0.12, 0.03, M("coin", (0.92, 0.75, 0.25), 0.3), 32, rot=(math.pi / 2, 0, 0))
    elif kind == "receipt":
        box((0, 0, 1.3), (0.9, 0.03, 1.6), M("paper", (0.98, 0.97, 0.92), 0.7), 0.01)
        for k in range(6):
            box((-0.1, -0.02, 1.85 - k * 0.2), (0.5, 0.01, 0.05), M("ink", (0.25, 0.25, 0.3), 0.6))
            box((0.3, -0.02, 1.85 - k * 0.2), (0.15, 0.01, 0.05), M("red", (0.85, 0.2, 0.2), 0.6))
    elif kind == "motorbike":
        red = M("bike", (0.85, 0.15, 0.15), 0.3); blk = M("tire", (0.08, 0.08, 0.08), 0.6)
        for x in (-0.9, 0.9):
            cyl((x, 0, 0.42), 0.42, 0.22, blk, 32, rot=(math.pi / 2, 0, 0))
            cyl((x, 0, 0.42), 0.2, 0.24, M("rim", (0.75, 0.75, 0.8), 0.2), 24, rot=(math.pi / 2, 0, 0))
        box((0, 0, 0.85), (1.6, 0.45, 0.35), red, 0.08)
        box((-0.2, 0, 1.12), (0.9, 0.5, 0.15), M("seat", (0.12, 0.1, 0.1), 0.6), 0.06)
        box((0.85, 0, 1.25), (0.12, 0.12, 0.8), blk, 0.03)
        box((0.85, 0, 1.65), (0.12, 0.8, 0.08), blk, 0.03)
        box((-0.95, 0, 1.25), (0.6, 0.6, 0.45), M("deliverybox", (0.95, 0.65, 0.1), 0.5), 0.05)
    elif kind == "food":
        cyl((0, 0, 0.7), 0.8, 0.06, M("plate", (0.97, 0.97, 0.97), 0.2), 48)
        sphere((-0.15, 0, 0.85), 0.45, M("rice", (0.98, 0.98, 0.95), 0.6), (1, 1, 0.55))
        sphere((0.4, -0.1, 0.82), 0.25, M("ulam", (0.6, 0.3, 0.15), 0.5), (1.2, 1, 0.6))
        sphere((0.3, 0.3, 0.8), 0.2, M("veg", (0.3, 0.65, 0.3), 0.6), (1.2, 1, 0.5))


PROPS = ("wallet", "money", "phone", "parcel", "piggy", "receipt", "motorbike", "food")


def render_props():
    meta = {}
    for kind in PROPS:
        bpy.ops.wm.read_factory_settings(use_empty=True); BS._m.clear()
        prop_scene(kind)
        cam = studio(False)
        cam.location = (0, -6.5, 2.2); cam.rotation_euler = (math.radians(80), 0, 0); cam.data.lens = 70
        sc = bpy.context.scene; sc.render.resolution_x = sc.render.resolution_y = 768
        out = RAW / "props" / f"{kind}.png"
        sc.render.filepath = str(out); bpy.ops.render.render(write_still=True)
        meta[kind] = {"handheld": kind in ("wallet", "money", "phone", "receipt")}
    (RAW / "props.json").write_text(json.dumps(meta))
    print("PROPS done", flush=True)


# ------------------------------------------------------------------ rooms
ROOM_CAMS = {"a": ((0, -6.2, 1.9), (0, -2.2, 1.35), 30), "b": ((1.7, -6.0, 2.3), (0.2, -2.2, 1.3), 32)}
STAGE_Y = -2.2


def render_rooms():
    meta = {}
    for place in ("home", "outdoor", "store", "office"):
        for cam_name, (pos, target, lens) in ROOM_CAMS.items():
            shot = {"set": place, "people": [], "food": True, "camera": {"pos": pos, "target": target, "lens": lens, "f": 8}}
            out = RAW / "rooms" / f"{place}_{cam_name}.png"
            BS.render_shot(shot, out, 100, 48)
            sc = bpy.context.scene; cam = sc.camera
            def px(v):
                a = world_to_camera_view(sc, cam, Vector(v)); return a.x * 1080, (1 - a.y) * 1920
            info = {}
            for x in (-2, -1, 0, 1, 2):
                gx, gy = px((x, STAGE_Y, 0)); _, hy = px((x, STAGE_Y, 1))
                info[str(x)] = [round(gx, 1), round(gy, 1), round(gy - hy, 1)]   # ground x, y, px per unit
            meta[f"{place}_{cam_name}"] = info
            print("ROOM", place, cam_name, flush=True)
    (RAW / "rooms.json").write_text(json.dumps(meta))


if __name__ == "__main__":
    what = sys.argv[1] if len(sys.argv) > 1 else "all"
    RAW.mkdir(parents=True, exist_ok=True)
    if what in ("loops", "all"):
        render_loops(sys.argv[2].split(",") if len(sys.argv) > 2 else None)
    if what in ("props", "all"):
        render_props()
    if what in ("hair", "all"):
        render_hair()
    if what in ("rooms", "all"):
        render_rooms()
