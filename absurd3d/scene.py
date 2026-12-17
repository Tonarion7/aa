import bpy, math, sys, json
from mathutils import Vector

FPS = 30
TL = json.load(open("/tmp/work/timeline.json"))
def F(t): return int(round(t * FPS))
LS = [F(s["start"]) for s in TL]; LE = [F(s["end"]) for s in TL]
END = F(TL[-1]["end"] + 1.1)

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.render.fps = FPS
sc.frame_start = 0; sc.frame_end = END

# ---------- materials / primitives ----------
MATS = {}
def mat(name, rgb, rough=0.85, emit=0.0, alpha=1.0):
    key = name
    if key in MATS: return MATS[key]
    m = bpy.data.materials.new(name); m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*rgb, 1)
    b.inputs["Roughness"].default_value = rough
    if emit:
        b.inputs["Emission Color"].default_value = (*rgb, 1)
        b.inputs["Emission Strength"].default_value = emit
    if alpha < 1:
        b.inputs["Alpha"].default_value = alpha
    MATS[key] = m; return m

def srgb(h):
    h = h.lstrip('#'); c = [int(h[i:i+2], 16) / 255 for i in (0, 2, 4)]
    return tuple(((x + 0.055) / 1.055) ** 2.4 if x > 0.04045 else x / 12.92 for x in c)

def setm(o, m):
    o.data.materials.clear(); o.data.materials.append(m)

def bevel(o, w=0.03, seg=3):
    md = o.modifiers.new("b", "BEVEL"); md.width = w; md.segments = seg
    md.limit_method = 'NONE'

def box(name, loc, size, m, bev=0.03, parent=None):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc)
    o = bpy.context.object; o.name = name; o.scale = size
    bpy.ops.object.transform_apply(scale=True)
    setm(o, m)
    if bev: bevel(o, min(bev, min(size) / 2.2))
    if parent: par(o, parent)
    return o

def sph(name, loc, r, m, scale=(1, 1, 1), parent=None, seg=24):
    bpy.ops.mesh.primitive_uv_sphere_add(radius=r, location=loc, segments=seg, ring_count=seg // 2)
    o = bpy.context.object; o.name = name; o.scale = scale
    bpy.ops.object.shade_smooth()
    setm(o, m)
    if parent: par(o, parent)
    return o

def cyl(name, loc, r, d, m, parent=None, verts=32, rot=(0, 0, 0), r2=None):
    if r2 is None:
        bpy.ops.mesh.primitive_cylinder_add(radius=r, depth=d, location=loc, vertices=verts, rotation=rot)
    else:
        bpy.ops.mesh.primitive_cone_add(radius1=r, radius2=r2, depth=d, location=loc, vertices=verts, rotation=rot)
    o = bpy.context.object; o.name = name
    bpy.ops.object.shade_smooth()
    try: o.data.shade_smooth_by_angle(angle=math.radians(40))
    except Exception: pass
    setm(o, m)
    if parent: par(o, parent)
    return o

def empty(name, loc, parent=None):
    o = bpy.data.objects.new(name, None); o.location = loc
    sc.collection.objects.link(o)
    if parent: par(o, parent)
    return o

def par(child, parent):
    bpy.context.view_layer.update()
    mw = child.matrix_world.copy()
    child.parent = parent
    child.matrix_world = mw

def text(name, body, loc, size, m, rot=(math.radians(90), 0, 0)):
    cu = bpy.data.curves.new(name, "FONT"); cu.body = body
    cu.size = size; cu.extrude = size * 0.08; cu.bevel_depth = size * 0.02
    cu.align_x = 'CENTER'; cu.align_y = 'CENTER'
    o = bpy.data.objects.new(name, cu); sc.collection.objects.link(o)
    o.location = loc; o.rotation_euler = rot
    o.data.materials.append(m)
    return o

def key(o, path, f, val, interp=None):
    setattr(o, path, val)
    o.keyframe_insert(data_path=path, frame=f)

def set_interp(o, kind='LINEAR'):
    ad = o.animation_data
    if ad and ad.action:
        try:
            curves = ad.action.fcurves
        except AttributeError:
            curves = []
            for layer in ad.action.layers:
                for strip in layer.strips:
                    for cb in strip.channelbags: curves += list(cb.fcurves)
        for fc in curves:
            for k in fc.keyframe_points: k.interpolation = kind

# ---------- palette ----------
GREEN = mat("green", srgb("2e9b3c"), 0.7)
WHITE = mat("white", srgb("f4f4f2"), 0.6)
SKIN = mat("skin", srgb("e9b48e"), 0.6)
HAIR = mat("hair", srgb("1c1c1c"), 0.5)
EYE = mat("eye", srgb("111111"), 0.3)
SHOE = mat("shoe", srgb("2f5fbf"), 0.6)
WALL = mat("wall", srgb("f2ead8"), 0.9)
WALL2 = mat("wall2", srgb("cfe3e0"), 0.9)
FLOOR = mat("floor", srgb("e9d2b4"), 0.9)
RUG = mat("rug", srgb("bfe0dc"), 0.95)
WOOD = mat("wood", srgb("d9b48a"), 0.8)
GRASS = mat("grass", srgb("b7e0a6"), 0.95)
PATH = mat("path", srgb("eeeae0"), 0.95)
WATER = mat("water", srgb("9fd3ee"), 0.15)
LEMON = mat("lemon", srgb("ffd83a"), 0.5)
LIME = mat("lime", srgb("7dc42e"), 0.5)
RED = mat("red", srgb("e8443a"), 0.5)
YEL = mat("yel", srgb("ffd23f"), 0.4)
CLOUD = mat("cloud", srgb("ffffff"), 0.95)
SKYB = mat("skyb", srgb("cfe6f5"), 0.9)
BULB = mat("bulb", srgb("fff1b8"), 0.3, emit=6.0)
PASTELS = [mat(f"p{i}", srgb(c), 0.9) for i, c in enumerate(
    ["f6d6d6", "d8e8f6", "f3ecd2", "dff0e2", "e6dcf3", "f9e2c8", "eef1f4"])]

# ---------- character ----------
def make_char(prefix, loc):
    root = empty(prefix + "root", loc)
    x, y, z = loc
    for s in (-1, 1):
        box(prefix + f"leg{s}", (x + s * 0.11, y, z + 0.47), (0.17, 0.2, 0.82), GREEN, parent=root)
        box(prefix + f"legstripe{s}", (x + s * 0.198, y, z + 0.47), (0.012, 0.06, 0.8), WHITE, bev=0, parent=root)
        box(prefix + f"shoe{s}", (x + s * 0.11, y - 0.04, z + 0.05), (0.18, 0.3, 0.1), SHOE, parent=root)
    hip = empty(prefix + "hip", (x, y, z + 0.88), parent=root)
    box(prefix + "torso", (x, y, z + 1.17), (0.46, 0.27, 0.62), GREEN, bev=0.06, parent=hip)
    box(prefix + "zip", (x, y - 0.137, z + 1.17), (0.02, 0.01, 0.6), WHITE, bev=0, parent=hip)
    neck = cyl(prefix + "neck", (x, y, z + 1.52), 0.06, 0.1, SKIN, parent=hip)
    head = empty(prefix + "headp", (x, y, z + 1.55), parent=hip)
    sph(prefix + "head", (x, y, z + 1.68), 0.14, SKIN, scale=(1, 0.95, 1.12), parent=head)
    sph(prefix + "hair", (x, y + 0.02, z + 1.73), 0.145, HAIR, scale=(1.03, 1.0, 0.85), parent=head)
    for s in (-1, 1):
        sph(prefix + f"eye{s}", (x + s * 0.05, y - 0.128, z + 1.67), 0.016, EYE, parent=head, seg=12)
        sph(prefix + f"ear{s}", (x + s * 0.14, y, z + 1.66), 0.03, SKIN, parent=head, seg=12)
    sph(prefix + "nose", (x, y - 0.14, z + 1.64), 0.02, SKIN, parent=head, seg=12)
    arms = {}
    for s in (-1, 1):
        sh = empty(prefix + f"sh{s}", (x + s * 0.3, y, z + 1.43), parent=hip)
        box(prefix + f"arm{s}", (x + s * 0.3, y, z + 1.15), (0.12, 0.13, 0.58), GREEN, parent=sh)
        box(prefix + f"armstripe{s}", (x + s * 0.362, y, z + 1.15), (0.012, 0.05, 0.56), WHITE, bev=0, parent=sh)
        sph(prefix + f"hand{s}", (x + s * 0.3, y, z + 0.83), 0.06, SKIN, parent=sh, seg=12)
        arms[s] = sh
    return dict(root=root, hip=hip, head=head, armL=arms[-1], armR=arms[1])

def make_sheep(name, loc, s=1.0):
    root = empty(name, loc)
    x, y, z = loc
    for dx, dy, dz, r in [(0, 0, 0.55, 0.32), (0.22, 0, 0.6, 0.26), (-0.22, 0, 0.6, 0.26),
                          (0, 0.15, 0.7, 0.24), (0, -0.15, 0.7, 0.24), (0.1, 0, 0.8, 0.22), (-0.12, 0, 0.78, 0.22)]:
        sph(name + "wool", (x + dx, y + dy, z + dz), r, CLOUD, parent=root, seg=16)
    box(name + "face", (x + 0.48, y, z + 0.75), (0.24, 0.2, 0.26), HAIR, bev=0.06, parent=root)
    for sy in (-1, 1):
        sph(name + "eye", (x + 0.6, y + sy * 0.06, z + 0.8), 0.025, WHITE, parent=root, seg=10)
        box(name + "ear", (x + 0.42, y + sy * 0.15, z + 0.82), (0.06, 0.14, 0.04), HAIR, bev=0.015, parent=root)
    for dx in (-0.18, 0.18):
        for dy in (-0.12, 0.12):
            box(name + "leg", (x + dx, y + dy, z + 0.17), (0.07, 0.07, 0.34), HAIR, bev=0.02, parent=root)
    root.scale = (s, s, s)
    return root

def tree(loc, h=1.6):
    x, y, z = loc
    cyl("trunk", (x, y, z + h * 0.2), 0.08, h * 0.4, WOOD, verts=8)
    cyl("leaf", (x, y, z + h * 0.6), h * 0.32, h * 0.7, GRASS if h < 0 else mat("tree", srgb("8fcf8a"), 0.9), verts=8, r2=0)

# ---------- world / light ----------
world = bpy.data.worlds.new("w"); sc.world = world; world.use_nodes = True
bg = world.node_tree.nodes["Background"]
bg.inputs[0].default_value = (*srgb("c9dbe6"), 1); bg.inputs[1].default_value = 1.1
bpy.ops.object.light_add(type='SUN', rotation=(math.radians(50), math.radians(10), math.radians(-35)))
sun = bpy.context.object; sun.data.energy = 3.2; sun.data.angle = math.radians(12)
sun.data.color = srgb("fff4e6")

# ================= SCENE A: bedroom (x=0) =================
A = Vector((0, 0, 0))
box("floorA", (0, 2, -0.05), (12, 12, 0.1), FLOOR, bev=0)
cyl("rugA", (0.3, 0.6, 0.005), 1.6, 0.01, RUG, verts=48)
box("wallA_back", (0, 3.5, 2), (12, 0.1, 4), WALL, bev=0)
box("wallA_left", (-3.2, 1, 2), (0.1, 8, 4), WALL2, bev=0)
for i in range(-14, 15):
    box("stripe", (i * 0.2, 3.44, 2.4), (0.05, 0.01, 2.6), mat("wstripe", srgb("e5dcc4"), 0.9), bev=0)
box("wainscot", (0, 3.43, 0.5), (12, 0.04, 1.0), WALL2, bev=0)
# picture frames
for fx, fz, c in [(-1.6, 2.4, "f6c9c9"), (-0.4, 2.6, "bcd9f2")]:
    box("frame", (fx, 3.42, fz), (0.8, 0.05, 0.6), WOOD, bev=0.01)
    box("art", (fx, 3.39, fz), (0.62, 0.02, 0.44), mat("art" + c, srgb(c), 0.9), bev=0)
# bookshelf
box("shelf", (1.8, 3.2, 1.1), (1.2, 0.45, 2.2), WOOD, bev=0.02)
for r in range(4):
    for b in range(9):
        box("book", (1.32 + b * 0.115, 3.0, 0.35 + r * 0.5), (0.09, 0.3, 0.36 + (b % 3) * 0.04),
            PASTELS[(b + r) % 7], bev=0.005)
# bed
box("bedframe", (-1.6, 1.6, 0.25), (1.6, 2.4, 0.5), WOOD, bev=0.04)
box("mattress", (-1.6, 1.6, 0.6), (1.5, 2.3, 0.25), WHITE, bev=0.08)
box("blanket", (-1.6, 1.2, 0.75), (1.55, 1.5, 0.08), mat("blanket", srgb("a9c8ef"), 0.9), bev=0.04)
box("pillow", (-1.6, 2.45, 0.8), (1.0, 0.4, 0.16), WHITE, bev=0.07)
# lamp on nightstand
box("stand", (0.0, 2.9, 0.3), (0.5, 0.45, 0.6), WOOD, bev=0.02)
cyl("lampA_shade", (0.0, 2.9, 0.95), 0.18, 0.25, mat("shadeA", srgb("fff4d6"), 0.9), r2=0.12)
cyl("lampA_pole", (0.0, 2.9, 0.7), 0.02, 0.3, WOOD)
# small fence for sheep
for i in range(5):
    box("fence", (0.9, 0.2 + i * 0.25, 0.25), (0.06, 0.06, 0.5), WHITE, bev=0.01)
box("fencebar", (0.9, 0.7, 0.4), (0.04, 1.2, 0.06), WHITE, bev=0.01)

chA = make_char("A_", (0.0, 0.6, 0))
chA["root"].rotation_euler = (0, 0, math.radians(-12))
qm = text("qmark", "?", (0.02, 0.5, 2.15), 0.5, YEL)
# question mark pop during line 0
key(qm, "scale", 0, (0, 0, 0)); key(qm, "scale", 6, (1.2, 1.2, 1.2)); key(qm, "scale", 10, (1, 1, 1))
key(qm, "scale", LE[0], (1, 1, 1)); key(qm, "scale", LE[0] + 4, (0, 0, 0))
# head tilt + scratching head
hA = chA["head"]
key(hA, "rotation_euler", 0, (0, 0, 0)); key(hA, "rotation_euler", 10, (0, math.radians(14), 0))
key(hA, "rotation_euler", LE[0], (0, math.radians(14), 0)); key(hA, "rotation_euler", LE[0] + 6, (0, 0, 0))
aR = chA["armR"]
key(aR, "rotation_euler", 0, (0, 0, 0)); key(aR, "rotation_euler", 8, (0, math.radians(-150), 0))
for k in range(8, LE[0], 6):
    key(aR, "rotation_euler", k + 3, (0, math.radians(-160), 0)); key(aR, "rotation_euler", k + 6, (0, math.radians(-148), 0))
key(aR, "rotation_euler", LE[0] + 4, (0, math.radians(-10), 0))
# pointing at sheep during line 1
aL = chA["armL"]
key(aL, "rotation_euler", LS[1], (0, 0, 0)); key(aL, "rotation_euler", LS[1] + 5, (math.radians(-80), 0, math.radians(-30)))
key(aL, "rotation_euler", LE[1], (math.radians(-80), 0, math.radians(-30)))
# sheep jumping over the fence
for i in range(3):
    sh = make_sheep(f"sheepA{i}", (2.0, 0.7, 0), 0.5)
    f0 = LS[1] + i * 9
    key(sh, "location", 0, (2.2, 0.7, 0)); key(sh, "location", f0, (2.2, 0.7, 0))
    key(sh, "location", f0 + 7, (0.9, 0.7, 0.75)); key(sh, "location", f0 + 14, (-0.2, 0.7, 0))
    key(sh, "location", f0 + 16, (-0.4, 0.7, -2))
    sh.rotation_euler = (0, 0, math.radians(180))

# ================= SCENE B: park (x=100) =================
OX = 100
box("groundB", (OX, 4, -0.05), (60, 60, 0.1), GRASS, bev=0)
box("pathB", (OX, -1, 0.0), (30, 2.2, 0.02), PATH, bev=0)
cyl("pondB", (OX + 1.2, 4.5, 0.01), 3.2, 0.03, WATER, verts=64)
import random
random.seed(4)
for i in range(16):
    bx = OX - 16 + i * 2.1 + random.uniform(-0.3, 0.3)
    h = random.uniform(5, 13)
    b = box("bldg", (bx, 18 + random.uniform(-1, 2), h / 2), (1.8, 1.8, h), PASTELS[i % 7], bev=0.05)
    for wz in range(1, int(h) - 1, 2):
        box("win", (bx, 18 - 0.92 + random.uniform(-1, 2) * 0, wz + 0.5), (1.3, 0.02, 0.25),
            mat("win", srgb("dfe9f1"), 0.4), bev=0)
for tx in [-7, -5, -2.5, 3.5, 6, 8, -9, 10]:
    tree((OX + tx, 10 + random.uniform(-1, 1), 0), random.uniform(1.4, 2.2))
for tx in [-6, 6.5]:
    box("hedge", (OX + tx, 2, 0.3), (2.0, 0.6, 0.6), mat("hedge", srgb("8fcf8a"), 0.95), bev=0.2)

chB = make_char("B_", (OX + 1.0, 0.0, 0))
chB["root"].rotation_euler = (0, 0, math.radians(-35))
big = make_sheep("bigsheep", (OX - 1.5, 0.6, 0), 2.2)
big.rotation_euler = (0, 0, math.radians(-15))
# lemon / lime in right hand (character's -X side faces the sheep -> use armL)
handpos = (OX + 0.75, -0.3, 1.2)
lemon = sph("lemon", (0, 0, 0), 0.11, LEMON, scale=(1.35, 1, 1))
lime = sph("lime", (0, 0, 0), 0.08, LIME, scale=(1.15, 1, 1))
aBL = chB["armL"]
lemon.parent = aBL; lime.parent = aBL
lemon.location = (-0.3, 0, -0.63 + 0.0); lime.location = (-0.3, 0, -0.63)
# local location in arm-pivot space: pivot at shoulder, hand at -0.6 below
lemon.location = (0, 0, -0.66); lime.location = (0, 0, -0.66)
lemon.matrix_parent_inverse.identity(); lime.matrix_parent_inverse.identity()
# need world offset of pivot: easier to set parent inverse as pivot world inverse of rest
s3, e3 = LS[3], LE[3]
key(aBL, "rotation_euler", s3, (0, 0, 0)); key(aBL, "rotation_euler", s3 + 6, (math.radians(-85), 0, math.radians(20)))
key(aBL, "rotation_euler", LE[5], (math.radians(-85), 0, math.radians(20)))
key(lemon, "scale", 0, (0, 0, 0)); key(lemon, "scale", s3 + 2, (0, 0, 0)); key(lemon, "scale", s3 + 7, (1.35, 1, 1))
key(lemon, "scale", LS[4], (1.35, 1, 1)); key(lemon, "scale", LS[4] + 3, (0, 0, 0))
key(lime, "scale", 0, (0, 0, 0)); key(lime, "scale", LS[4] + 1, (0, 0, 0)); key(lime, "scale", LS[4] + 5, (1.15, 1, 1))
key(lime, "scale", LS[4] + 26, (1.15, 1, 1)); key(lime, "scale", LS[4] + 30, (0, 0, 0))
key(lemon, "scale", LS[4] + 30, (0, 0, 0)); key(lemon, "scale", LS[4] + 35, (1.35, 1, 1))
key(lemon, "scale", LS[5] + 14, (1.35, 1, 1)); key(lemon, "scale", LS[5] + 18, (0, 0, 0))
# head shake "no" on lime
hB = chB["head"]
key(hB, "rotation_euler", LS[4], (0, 0, 0))
for k in range(4):
    key(hB, "rotation_euler", LS[4] + 6 + k * 5, (0, 0, math.radians(25 if k % 2 == 0 else -25)))
key(hB, "rotation_euler", LS[4] + 28, (0, 0, 0))
# sheep -> fountain
fount = empty("fountain", (OX - 1.5, 0.6, 0))
cyl("f_base", (OX - 1.5, 0.6, 0.25), 1.4, 0.5, WHITE, verts=48, parent=fount)
cyl("f_water1", (OX - 1.5, 0.6, 0.48), 1.25, 0.06, WATER, verts=48, parent=fount)
cyl("f_col", (OX - 1.5, 0.6, 1.1), 0.18, 1.3, WHITE, verts=24, parent=fount)
cyl("f_bowl", (OX - 1.5, 0.6, 1.75), 0.75, 0.25, WHITE, verts=48, r2=0.3, rot=(math.pi, 0, 0), parent=fount)
cyl("f_water2", (OX - 1.5, 0.6, 1.88), 0.68, 0.03, WATER, verts=48, parent=fount)
cyl("f_top", (OX - 1.5, 0.6, 2.2), 0.1, 0.7, WHITE, verts=16, parent=fount)
sph("f_spray", (OX - 1.5, 0.6, 2.65), 0.28, WATER, scale=(1, 1, 1.4), parent=fount)
for a in range(8):
    ang = a * math.pi / 4
    sph("f_drop", (OX - 1.5 + 0.55 * math.cos(ang), 0.6 + 0.55 * math.sin(ang), 1.6), 0.07, WATER, scale=(1, 1, 2), parent=fount, seg=10)
s5 = LS[5]
key(big, "scale", 0, (2.2, 2.2, 2.2)); key(big, "scale", s5 + 8, (2.2, 2.2, 2.2))
key(big, "scale", s5 + 12, (2.6, 2.6, 1.6)); key(big, "scale", s5 + 18, (0, 0, 0))
key(fount, "scale", 0, (0, 0, 0)); key(fount, "scale", s5 + 16, (0, 0, 0))
key(fount, "scale", s5 + 24, (1.12, 1.12, 1.12)); key(fount, "scale", s5 + 28, (1, 1, 1))
# bow to fountain (line 6)
hipB = chB["hip"]; s6 = LS[6]
key(hipB, "rotation_euler", s6, (0, 0, 0)); key(hipB, "rotation_euler", s6 + 8, (math.radians(40), 0, 0))
key(hipB, "rotation_euler", s6 + 30, (math.radians(40), 0, 0)); key(hipB, "rotation_euler", s6 + 38, (0, 0, 0))
# root turn to face fountain on line 6
rB = chB["root"]
key(rB, "rotation_euler", s6 - 1, (0, 0, math.radians(-35))); key(rB, "rotation_euler", s6, (0, 0, math.radians(-75)))

# ================= SCENE C: kitchen + fridge escalator (x=200) =================
OX = 200
box("floorC", (OX, 2, -0.05), (14, 14, 0.1), mat("tile", srgb("eef0f2"), 0.6), bev=0)
for i in range(-6, 7):
    for j in range(-4, 9):
        if (i + j) % 2 == 0:
            box("tile2", (OX + i * 0.8, j * 0.8, 0.002), (0.8, 0.8, 0.004), mat("tile2", srgb("d9e6ee"), 0.6), bev=0)
box("wallC", (OX, 5, 3), (14, 0.1, 6), mat("wallC", srgb("f7e4e4"), 0.9), bev=0)
box("counter", (OX + 3.2, 4.4, 0.5), (3.0, 1.0, 1.0), WHITE, bev=0.03)
box("countertop", (OX + 3.2, 4.4, 1.03), (3.1, 1.05, 0.06), WOOD, bev=0.01)
box("counterL", (OX - 3.4, 4.4, 0.5), (2.6, 1.0, 1.0), WHITE, bev=0.03)
box("counterLtop", (OX - 3.4, 4.4, 1.03), (2.7, 1.05, 0.06), WOOD, bev=0.01)
for i in range(3):
    box("cab", (OX + 2.2 + i * 1.0, 4.85, 2.6), (0.95, 0.3, 0.9), mat("cab", srgb("cfe6df"), 0.8), bev=0.02)
# fridge (huge, open), with escalator inside going up through the roof
FX = OX
box("fr_back", (FX, 4.5, 2.6), (2.2, 0.1, 5.2), WHITE, bev=0.02)
box("fr_L", (FX - 1.1, 3.8, 2.6), (0.1, 1.5, 5.2), WHITE, bev=0.02)
box("fr_R", (FX + 1.1, 3.8, 2.6), (0.1, 1.5, 5.2), WHITE, bev=0.02)
box("fr_inner", (FX, 4.43, 2.6), (2.1, 0.02, 5.1), mat("frin", srgb("dff1ff"), 0.4, emit=0.6), bev=0)
for sx in (-1, 1):
    for k, hz in enumerate([1.2, 2.2, 3.2]):
        box("frshelf", (FX + sx * 0.88, 3.8, hz), (0.36, 1.3, 0.04), mat("glass", srgb("e6f4fb"), 0.2), bev=0)
        for b in range(3):
            c = ["f6c443", "e86a5c", "7cc4e8", "a6d86a"][(b + k + (sx > 0)) % 4]
            cyl("bottle", (FX + sx * 0.88, 3.4 + b * 0.35, hz + 0.17), 0.07, 0.3, mat("bt" + c, srgb(c), 0.4), verts=12)
box("fr_top", (FX, 3.8, 5.25), (2.3, 1.5, 0.1), WHITE, bev=0.02)
door_p = empty("doorpivot", (FX + 1.15, 3.05, 0))
box("fr_door", (FX + 1.15 + 1.1, 3.0, 2.6), (2.2, 0.12, 5.2), WHITE, bev=0.03, parent=door_p)
box("fr_handle", (FX + 1.15 + 2.0, 2.9, 2.6), (0.06, 0.08, 1.2), mat("handle", srgb("b9c3cc"), 0.3), bev=0.01, parent=door_p)
door_p.rotation_euler = (0, 0, math.radians(-30))
# escalator: inclined steps from front-low to back-high
esc = empty("esc", (FX, 0, 0))
n = 14
for i in range(n):
    yy = 1.4 + i * 0.22; zz = 0.1 + i * 0.36
    box("step", (FX, yy, zz), (1.4, 0.24, 0.08), mat("step", srgb("aab4bd"), 0.4), bev=0.01, parent=esc)
for s in (-1, 1):
    bpy.ops.mesh.primitive_cube_add(size=1)
    rail = bpy.context.object; rail.name = "rail"
    L = math.hypot(n * 0.22, n * 0.36)
    rail.scale = (0.08, L, 0.25); rail.location = (FX + s * 0.75, 1.4 + n * 0.11, 0.9 + n * 0.18)
    rail.rotation_euler = (math.atan2(0.36, 0.22) - math.pi / 2 + math.pi / 2 - math.atan2(0.22, 0.36) + math.atan2(0.36, 0.22), 0, 0)
    rail.rotation_euler = (math.atan2(0.36, 0.22), 0, 0)
    rail.rotation_euler = (math.atan2(0.36 * 1.0, 0.22) , 0, 0)
    setm(rail, mat("rail", srgb("2b2f33"), 0.5))
    rail.rotation_euler = (math.atan(0.36 / 0.22), 0, 0)
    # cube's long axis is Y; rotate about X so Y aligns with (0,0.22,0.36)
    rail.rotation_euler = (math.atan2(0.36, 0.22), 0, 0)
chC = make_char("C_", (FX, 0.6, 0))
rC = chC["root"]
rC.rotation_euler = (0, 0, math.radians(180))
s7, s8 = LS[7], LS[8]
key(rC, "rotation_euler", s7 + 15, (0, 0, math.radians(180)))
key(rC, "rotation_euler", s7 + 22, (0, 0, math.radians(0)))
# face fridge first (back to camera) then turn to camera; then ride up backwards (facing camera) on escalator
key(rC, "location", s8 - 8, (FX, 0.6, 0)); key(rC, "location", s8, (FX, 1.45, 0.12))
key(rC, "location", LE[8] + 2, (FX, 1.45 + 9 * 0.22, 0.12 + 9 * 0.36))
# wave while riding
aCR = chC["armR"]
key(aCR, "rotation_euler", s8, (0, 0, 0))
for k in range(0, LE[8] - s8, 6):
    key(aCR, "rotation_euler", s8 + k + 3, (0, math.radians(-155), 0)); key(aCR, "rotation_euler", s8 + k + 6, (0, math.radians(-130), 0))

# ================= SCENE D: above the clouds, asleep (x=300) =================
OX = 300
for i in range(26):
    random.seed(100 + i)
    cx, cy = random.uniform(-6, 6), random.uniform(-1, 12)
    cz = random.uniform(-0.6, 0.2) if (abs(cx) > 2.2 or cy > 4) else random.uniform(-1.6, -1.0)
    sph("cloud", (OX + cx, cy, cz), random.uniform(0.8, 1.8), CLOUD, scale=(1.4, 1, 0.6), seg=16)
box("bedD", (OX, 1.45, 0.4), (1.5, 2.5, 0.3), WOOD, bev=0.05)
box("mattD", (OX, 1.45, 0.62), (1.45, 2.4, 0.18), WHITE, bev=0.07)
box("blanketD", (OX, 0.85, 1.04), (1.5, 1.3, 0.12), mat("blanket", srgb("a9c8ef"), 0.9), bev=0.05)
box("pillowD", (OX, 2.35, 0.78), (0.9, 0.4, 0.16), WHITE, bev=0.07)
chD = make_char("D_", (OX, 1.5, 0))
rD = chD["root"]
rD.location = (OX, 0.5, 0.86); rD.rotation_euler = (math.radians(-90), 0, 0)
# eyes closed: squash eyes
for o in bpy.data.objects:
    if o.name.startswith("D_eye"): o.scale = (1.4, 1, 0.25)
zs = []
for i, (dx, dz, sz) in enumerate([(0, 0, 0.3), (0.35, 0.45, 0.4), (0.75, 0.95, 0.5)]):
    z = text(f"z{i}", "Z", (OX + 0.3 + dx, 2.3, 1.4 + dz), sz, mat("zcol", srgb("6aa7e8"), 0.5))
    key(z, "scale", 0, (0, 0, 0)); key(z, "scale", LS[9] + 6 + i * 7, (0, 0, 0)); key(z, "scale", LS[9] + 11 + i * 7, (1, 1, 1))
    key(z, "location", LS[9] + 11 + i * 7, z.location[:]); key(z, "location", LE[9] + 3, (z.location.x + 0.2, z.location.y, z.location.z + 0.35))
# sun-ish moon
sph("moon", (OX + 3.5, 12, 6), 1.2, mat("moon", srgb("fff3b0"), 0.5, emit=2.0))

# ================= SCENE E: you are a lamp (x=400) =================
OX = 400
box("floorE", (OX, 2, -0.05), (12, 12, 0.1), FLOOR, bev=0)
box("wallE", (OX, 3.5, 2), (12, 0.1, 4), WALL, bev=0)
for i in range(-14, 15):
    box("stripe", (OX + i * 0.2, 3.44, 2.4), (0.05, 0.01, 2.6), mat("wstripe", srgb("e5dcc4"), 0.9), bev=0)
box("wainscotE", (OX, 3.43, 0.5), (12, 0.04, 1.0), WALL2, bev=0)
cyl("rugE", (OX, 0.6, 0.005), 1.4, 0.01, RUG, verts=48)
lamp = empty("lamp", (OX, 0.6, 0))
cyl("l_base", (OX, 0.6, 0.05), 0.35, 0.1, GREEN, parent=lamp)
cyl("l_pole", (OX, 0.6, 0.85), 0.04, 1.6, WHITE, parent=lamp)
cyl("l_shade", (OX, 0.6, 1.85), 0.5, 0.7, GREEN, r2=0.3, parent=lamp)
cyl("l_shadeS1", (OX, 0.6, 1.6), 0.47, 0.06, WHITE, parent=lamp)
sph("l_hair", (OX, 0.62, 2.22), 0.31, HAIR, scale=(1, 1, 0.45), parent=lamp)
for s in (-1, 1):
    sph("l_eye", (OX + s * 0.13, 0.6 - 0.42, 1.95), 0.035, EYE, parent=lamp, seg=12)
    sph("l_blush", (OX + s * 0.24, 0.6 - 0.37, 1.83), 0.05, mat("blush", srgb("f2a0a0"), 0.8), scale=(1.4, 0.4, 0.7), parent=lamp, seg=12)
sph("l_bulb", (OX, 0.6, 1.5), 0.16, BULB, parent=lamp)
bpy.ops.object.light_add(type='POINT', location=(OX, 0.4, 1.5))
pl = bpy.context.object; pl.data.energy = 0; pl.data.color = srgb("ffe7a8")
s10 = LS[10]
key(pl.data, "energy", s10 + 18, 0); key(pl.data, "energy", s10 + 24, 180)
BULBN = BULB.node_tree.nodes["Principled BSDF"].inputs["Emission Strength"]
BULBN.default_value = 0.2; BULBN.keyframe_insert("default_value", frame=s10 + 18)
BULBN.default_value = 8.0; BULBN.keyframe_insert("default_value", frame=s10 + 24)
key(lamp, "scale", s10, (0.9, 0.9, 1.15)); key(lamp, "scale", s10 + 5, (1.05, 1.05, 0.95)); key(lamp, "scale", s10 + 9, (1, 1, 1))
for k in range(s10 + 24, END, 14):
    key(lamp, "rotation_euler", k, (0, math.radians(4), 0)); key(lamp, "rotation_euler", k + 7, (0, math.radians(-4), 0))
# chair & plant for context
box("plantpot", (OX + 1.7, 1.6, 0.3), (0.5, 0.5, 0.6), mat("pot", srgb("e8b9a0"), 0.9), bev=0.05)
sph("plant", (OX + 1.7, 1.6, 0.95), 0.45, mat("tree", srgb("8fcf8a"), 0.9), seg=12)

# ================= CAMERA =================
cam_d = bpy.data.cameras.new("cam"); cam_d.lens = 30
cam = bpy.data.objects.new("cam", cam_d); sc.collection.objects.link(cam); sc.camera = cam
tgt = empty("tgt", (0, 0, 0))
con = cam.constraints.new("TRACK_TO"); con.target = tgt; con.track_axis = 'TRACK_NEGATIVE_Z'; con.up_axis = 'UP_Y'

def shot(f0, f1, c0, t0, c1=None, t1=None, lens0=30, lens1=None):
    c1 = c1 or c0; t1 = t1 or t0; lens1 = lens1 or lens0
    key(cam, "location", f0, c0); key(cam, "location", f1, c1)
    key(tgt, "location", f0, t0); key(tgt, "location", f1, t1)
    key(cam_d, "lens", f0, lens0); key(cam_d, "lens", f1, lens1)

# A wide bedroom
shot(0, LS[1] - 1, (1.2, -4.2, 2.6), (-0.1, 1.2, 1.2), (1.0, -3.7, 2.5), (-0.1, 1.2, 1.2), 28)
shot(LS[1], LS[2] - 1, (2.6, -3.6, 2.2), (0.3, 0.9, 1.0), (2.4, -3.3, 2.1), (0.3, 0.9, 1.0), 28)
# close-up "mistake"
shot(LS[2], LS[3] - 1, (0.15, -1.3, 1.75), (0.0, 0.6, 1.55), (0.12, -1.1, 1.72), (0.0, 0.6, 1.55), 35)
# park
shot(LS[3], LS[5] - 1, (OX - 300 + 100 + 2.6, -6.4, 2.4) if False else (102.4, -6.2, 2.3), (99.9, 0.6, 1.3), (102.0, -5.6, 2.2), (99.9, 0.6, 1.3), 30)
shot(LS[5], LS[6] - 1, (100.5, -7.2, 2.8), (99.4, 0.6, 1.5), (100.5, -6.6, 2.7), (99.4, 0.6, 1.6), 30)
shot(LS[6], LS[7] - 1, (103.8, -3.6, 2.0), (99.8, 0.6, 1.2), (103.4, -3.3, 2.0), (99.8, 0.6, 1.2), 30)
# kitchen
shot(LS[7], LS[8] - 1, (200.9, -5.6, 2.4), (200.0, 3.0, 2.3), (200.8, -5.0, 2.4), (200.0, 3.0, 2.3), 24)
shot(LS[8], LS[9] - 1, (200.6, -3.6, 2.0), (200.0, 1.6, 1.5), (200.6, -1.6, 4.0), (200.0, 3.6, 4.1), 24)
# clouds
shot(LS[9], LS[10] - 1, (300.8, -2.6, 3.6), (300.0, 1.5, 0.9), (300.6, -2.1, 3.3), (300.0, 1.5, 0.9), 28)
# lamp
shot(LS[10], END, (400.0, -3.6, 1.7), (400.0, 0.6, 1.4), (400.0, -2.6, 1.75), (400.0, 0.6, 1.55), 30)

for o in bpy.data.objects:
    set_interp(o, 'BEZIER')
set_interp(cam, 'LINEAR'); set_interp(tgt, 'LINEAR')
ad = cam_d.animation_data
set_interp(cam_d, 'LINEAR')

# ---------- render settings ----------
sc.render.engine = 'CYCLES'
sc.cycles.device = 'CPU'
sc.cycles.samples = int(sys.argv[sys.argv.index("--samples") + 1]) if "--samples" in sys.argv else 24
sc.cycles.use_denoising = True
sc.cycles.max_bounces = 4; sc.cycles.diffuse_bounces = 2; sc.cycles.glossy_bounces = 1; sc.cycles.transmission_bounces = 1
sc.render.use_persistent_data = True
sc.render.resolution_x = 720; sc.render.resolution_y = 1280
sc.render.resolution_percentage = int(sys.argv[sys.argv.index("--pct") + 1]) if "--pct" in sys.argv else 100
sc.view_settings.view_transform = 'Standard'
sc.view_settings.look = 'None'
sc.view_settings.exposure = 0.15
sc.render.image_settings.file_format = 'PNG'

if "--stills" in sys.argv:
    frames = [int(x) for x in sys.argv[sys.argv.index("--stills") + 1].split(",")]
    for f in frames:
        sc.frame_set(f); sc.render.filepath = f"/tmp/work/still_{f:04d}.png"
        bpy.ops.render.render(write_still=True)
else:
    a = int(sys.argv[sys.argv.index("--range") + 1]); b = int(sys.argv[sys.argv.index("--range") + 2])
    sc.frame_start = a; sc.frame_end = b
    sc.render.filepath = "/tmp/work/frames/"
    bpy.ops.render.render(animation=True)
print("END", END)
