import bpy, math, random, sys, os
from mathutils import Vector

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = argv[0] if argv else "stills"
os.makedirs(OUT, exist_ok=True)
random.seed(7)

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene

# ---------- helpers ----------
def mat(name, color, rough=0.6, emit=None, estr=0.0, sss=0.0):
    m = bpy.data.materials.new(name); m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*color, 1)
    b.inputs["Roughness"].default_value = rough
    if sss:
        b.inputs["Subsurface Weight"].default_value = sss
    if emit:
        b.inputs["Emission Color"].default_value = (*emit, 1)
        b.inputs["Emission Strength"].default_value = estr
    return m

def wood_mat(name, c1, c2, scale=6.0, dist=4.0):
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; b = nt.nodes["Principled BSDF"]
    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = (0.5, 14, 1)
    n = nt.nodes.new("ShaderNodeTexNoise"); n.inputs["Scale"].default_value = scale
    n.inputs["Detail"].default_value = 10; n.inputs["Distortion"].default_value = dist * 0.15
    cr = nt.nodes.new("ShaderNodeValToRGB")
    cr.color_ramp.elements[0].position = 0.35; cr.color_ramp.elements[1].position = 0.7
    cr.color_ramp.elements[0].color = (*c1, 1); cr.color_ramp.elements[1].color = (*c2, 1)
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])
    nt.links.new(mp.outputs["Vector"], n.inputs["Vector"])
    nt.links.new(n.outputs["Fac"], cr.inputs["Fac"])
    nt.links.new(cr.outputs["Color"], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.5
    return m

def noise_mat(name, c1, c2, scale=40.0, rough=0.8):
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; b = nt.nodes["Principled BSDF"]
    n = nt.nodes.new("ShaderNodeTexNoise"); n.inputs["Scale"].default_value = scale
    cr = nt.nodes.new("ShaderNodeValToRGB")
    cr.color_ramp.elements[0].color = (*c1, 1); cr.color_ramp.elements[1].color = (*c2, 1)
    nt.links.new(n.outputs["Fac"], cr.inputs["Fac"])
    nt.links.new(cr.outputs["Color"], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = rough
    return m

def put(obj, m, smooth=True):
    obj.data.materials.append(m)
    if smooth:
        for p in obj.data.polygons: p.use_smooth = True
    return obj

def sphere(loc, scale, m, seg=32, name="s"):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=seg, ring_count=seg // 2, location=loc)
    o = bpy.context.object; o.name = name; o.scale = scale
    return put(o, m)

def cyl(loc, r, d, m, rot=(0, 0, 0), v=32, name="c", r2=None):
    if r2 is None:
        bpy.ops.mesh.primitive_cylinder_add(vertices=v, radius=r, depth=d, location=loc, rotation=rot)
    else:
        bpy.ops.mesh.primitive_cone_add(vertices=v, radius1=r, radius2=r2, depth=d, location=loc, rotation=rot)
    o = bpy.context.object; o.name = name
    return put(o, m)

def box(loc, size, m, rot=(0, 0, 0), name="b", bevel=0.0):
    bpy.ops.mesh.primitive_cube_add(location=loc, rotation=rot)
    o = bpy.context.object; o.name = name; o.scale = (size[0] / 2, size[1] / 2, size[2] / 2)
    if bevel:
        bpy.ops.object.transform_apply(scale=True)
        md = o.modifiers.new("bv", "BEVEL"); md.width = bevel; md.segments = 2
    return put(o, m, smooth=False)

def group(name):
    e = bpy.data.objects.new(name, None); sc.collection.objects.link(e); return e

def parent(objs, p):
    for o in objs:
        o.parent = p

# ---------- materials ----------
M = {}
M["table"] = wood_mat("table", (0.16, 0.06, 0.02), (0.55, 0.26, 0.09), 2.5, 9.0)
M["baseSide"] = mat("baseSide", (0.012, 0.012, 0.012), 0.35)
M["soil"] = noise_mat("soil", (0.12, 0.07, 0.03), (0.22, 0.13, 0.06), 30)
M["moss1"] = noise_mat("moss1", (0.18, 0.22, 0.03), (0.42, 0.42, 0.06), 25)
M["moss2"] = noise_mat("moss2", (0.25, 0.3, 0.05), (0.55, 0.5, 0.1), 25)
M["leaf"] = mat("leaf", (0.8, 0.17, 0.01), 0.6)
M["stem"] = noise_mat("stem", (0.78, 0.68, 0.52), (0.92, 0.84, 0.7), 18, 0.7)
M["cap"] = noise_mat("cap", (0.55, 0.03, 0.02), (0.8, 0.07, 0.04), 6, 0.45)
M["dot"] = mat("dot", (0.95, 0.93, 0.88), 0.5)
M["stone"] = noise_mat("stone", (0.32, 0.3, 0.28), (0.55, 0.52, 0.48), 12, 0.75)
M["plank"] = wood_mat("plank", (0.22, 0.11, 0.05), (0.45, 0.25, 0.11), 8, 3)
M["glass_off"] = mat("glass_off", (0.08, 0.06, 0.05), 0.2)
M["glass_on"] = mat("glass_on", (0.15, 0.1, 0.06), 0.3, emit=(1, 0.62, 0.25), estr=12)
M["log"] = noise_mat("log", (0.14, 0.08, 0.04), (0.3, 0.18, 0.08), 14, 0.85)
M["logIn"] = noise_mat("logIn", (0.35, 0.22, 0.1), (0.5, 0.33, 0.16), 20, 0.9)
M["fur"] = noise_mat("fur", (0.82, 0.66, 0.5), (0.95, 0.82, 0.66), 50, 0.7)
M["face"] = mat("face", (0.98, 0.88, 0.78), 0.6, sss=0.2)
M["spike"] = mat("spike", (0.25, 0.15, 0.08), 0.5)
M["eye"] = mat("eye", (0.01, 0.02, 0.06), 0.03)
M["hi"] = mat("hi", (1, 1, 1), 0.2, emit=(1, 1, 1), estr=3)
M["cheek"] = mat("cheek", (1, 0.45, 0.5), 0.6)
M["nose"] = mat("nose", (0.08, 0.04, 0.03), 0.2)
M["pink"] = mat("pink", (1.0, 0.62, 0.72), 0.35)
M["steel"] = mat("steel", (0.8, 0.8, 0.82), 0.2)
M["lampMetal"] = mat("lampMetal", (0.05, 0.05, 0.05), 0.4)
M["lampOn"] = mat("lampOn", (1, 0.8, 0.5), 0.3, emit=(1, 0.7, 0.35), estr=20)
M["tear"] = mat("tear", (0.6, 0.8, 1.0), 0.05, emit=(0.6, 0.8, 1.0), estr=1)
for k in ("steel",):
    M[k].node_tree.nodes["Principled BSDF"].inputs["Metallic"].default_value = 1.0

# ---------- table + diorama base ----------
bpy.ops.mesh.primitive_plane_add(size=30, location=(0, 0, 0))
put(bpy.context.object, M["table"], False)
box((0, 0, 0.13), (2.42, 2.42, 0.26), M["baseSide"], bevel=0.03, name="base")

# moss: displaced rough ground like reference
bpy.ops.mesh.primitive_grid_add(x_subdivisions=260, y_subdivisions=260, size=2.34, location=(0, 0, 0.262))
mg = bpy.context.object; mg.name = "mossGround"
tx = bpy.data.textures.new("clouds", "CLOUDS"); tx.noise_scale = 0.03; tx.noise_depth = 4
dm = mg.modifiers.new("disp", "DISPLACE"); dm.texture = tx; dm.strength = 0.08; dm.mid_level = 0.0
mm = bpy.data.materials.new("moss"); mm.use_nodes = True
nt = mm.node_tree; pb = nt.nodes["Principled BSDF"]
vor = nt.nodes.new("ShaderNodeTexVoronoi"); vor.inputs["Scale"].default_value = 70
nz = nt.nodes.new("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = 18; nz.inputs["Detail"].default_value = 6
mix = nt.nodes.new("ShaderNodeMath"); mix.operation = "MULTIPLY"
cr = nt.nodes.new("ShaderNodeValToRGB")
cr.color_ramp.elements[0].color = (0.05, 0.045, 0.01, 1); cr.color_ramp.elements[1].color = (0.42, 0.36, 0.06, 1)
cr.color_ramp.elements.new(0.5).color = (0.2, 0.18, 0.03, 1)
nt.links.new(vor.outputs["Distance"], mix.inputs[0]); nt.links.new(nz.outputs["Fac"], mix.inputs[1])
nt.links.new(mix.outputs[0], cr.inputs["Fac"]); nt.links.new(cr.outputs["Color"], pb.inputs["Base Color"])
bump = nt.nodes.new("ShaderNodeBump"); bump.inputs["Strength"].default_value = 0.9; bump.inputs["Distance"].default_value = 0.02
nt.links.new(vor.outputs["Distance"], bump.inputs["Height"]); nt.links.new(bump.outputs["Normal"], pb.inputs["Normal"])
pb.inputs["Roughness"].default_value = 0.9
put(mg, mm)
# star-shaped fallen leaves
import bmesh as _bm
def star_leaf(loc, r):
    me = bpy.data.meshes.new("leaf"); bm = _bm.new()
    c = bm.verts.new((0, 0, 0)); pts = []
    for k in range(10):
        a = k / 10 * 2 * math.pi; rr = r if k % 2 == 0 else r * 0.45
        pts.append(bm.verts.new((math.cos(a) * rr, math.sin(a) * rr, 0)))
    for k in range(10):
        bm.faces.new((c, pts[k], pts[(k + 1) % 10]))
    bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new("leaf", me); sc.collection.objects.link(o)
    o.location = loc; o.rotation_euler = (random.uniform(-.4, .4), random.uniform(-.4, .4), random.uniform(0, 6.28))
    o.data.materials.append(M["leaf"]); return o
for i in range(80):
    star_leaf((random.uniform(-1.12, 1.12), random.uniform(-1.12, 1.12), 0.325 + random.uniform(0, 0.02)), random.uniform(0.03, 0.05))
# pebbles path
for i in range(18):
    t = i / 17
    x = 0.1 + 0.45 * t + random.uniform(-0.05, 0.05); y = -0.15 - 0.8 * t + random.uniform(-0.04, 0.04)
    s = random.uniform(0.035, 0.055)
    sphere((x, y, 0.31), (s, s * 1.2, s * 0.45), M["stone"], seg=12, name="pebble")

# lantern post (like reference)
cyl((-0.85, -0.75, 0.38), 0.015, 0.28, M["lampMetal"], name="lampPost")
box((-0.85, -0.75, 0.56), (0.09, 0.09, 0.1), M["lampMetal"], name="lampBox")
lampGlow = sphere((-0.85, -0.75, 0.56), (0.035, 0.035, 0.04), M["lampOn"], name="lampGlow")
bpy.ops.object.light_add(type="POINT", location=(-0.85, -0.75, 0.56))
lampLight = bpy.context.object; lampLight.data.energy = 6; lampLight.data.color = (1, 0.65, 0.3); lampLight.data.shadow_soft_size = 0.05

# ---------- broken rotten log (problem) ----------
LOG = group("LOG")
l1 = cyl((-0.55, 0.55, 0.33), 0.11, 0.5, M["log"], rot=(0, math.radians(90), math.radians(25)), name="log1")
l2 = cyl((-0.85, 0.42, 0.31), 0.1, 0.22, M["log"], rot=(math.radians(20), math.radians(70), math.radians(-30)), name="log2")
for i in range(5):
    sphere((-0.45 + random.uniform(-.2, .2), 0.45 + random.uniform(-.1, .1), 0.26), (0.03, 0.02, 0.012), M["log"], seg=8, name="chip")
parent([l1, l2], LOG)

# ---------- mushroom house (built in stages) ----------
HX, HY = 0.0, 0.25
STONES = []
for i in range(16):
    a = i / 16 * 2 * math.pi
    s = random.uniform(0.075, 0.095)
    STONES.append(sphere((HX + math.cos(a) * 0.33, HY + math.sin(a) * 0.33, 0.3), (s, s * 1.1, s * 0.75), M["stone"], seg=16, name="ringStone"))
for i in range(12):
    a = (i + 0.5) / 12 * 2 * math.pi
    s = random.uniform(0.065, 0.08)
    STONES.append(sphere((HX + math.cos(a) * 0.31, HY + math.sin(a) * 0.31, 0.42), (s, s * 1.1, s * 0.7), M["stone"], seg=16, name="ringStone2"))

WALL = cyl((HX, HY, 0.62), 0.3, 0.6, M["stem"], v=48, name="wall", r2=0.27)
# planks (wood band + door)
BAND = cyl((HX, HY, 0.52), 0.305, 0.05, M["plank"], v=48, name="band")
DOOR = box((HX + 0.07, HY - 0.29, 0.48), (0.17, 0.04, 0.3), M["plank"], rot=(0, 0, 0), name="door", bevel=0.01)
DOORF = box((HX + 0.07, HY - 0.3, 0.64), (0.21, 0.03, 0.035), M["plank"], name="doorTop", bevel=0.005)
DOOROPEN = box((HX + 0.07, HY - 0.29, 0.48), (0.15, 0.02, 0.28), M["glass_on"], name="doorLight")
# round window
WFRAME = cyl((HX - 0.16, HY - 0.235, 0.72), 0.075, 0.03, M["plank"], rot=(math.radians(90), 0, math.radians(-35)), name="winFrame")
WGLASS = cyl((HX - 0.165, HY - 0.245, 0.72), 0.058, 0.03, M["glass_off"], rot=(math.radians(90), 0, math.radians(-35)), name="winGlass")
WGLASS_ON = cyl((HX - 0.165, HY - 0.246, 0.72), 0.058, 0.032, M["glass_on"], rot=(math.radians(90), 0, math.radians(-35)), name="winGlassOn")
bx1 = box((HX - 0.165, HY - 0.262, 0.72), (0.012, 0.01, 0.12), M["plank"], rot=(0, 0, math.radians(-35)), name="winBar1")
bx2 = box((HX - 0.165, HY - 0.262, 0.72), (0.12, 0.01, 0.012), M["plank"], rot=(0, 0, math.radians(-35)), name="winBar2")

# cap
CAP = group("CAP")
bpy.ops.mesh.primitive_uv_sphere_add(segments=64, ring_count=32, location=(0, 0, 0))
cap = bpy.context.object; cap.name = "cap"
import bmesh
bm = bmesh.new(); bm.from_mesh(cap.data)
bmesh.ops.delete(bm, geom=[v for v in bm.verts if v.co.z < -0.15], context="VERTS")
bm.to_mesh(cap.data); bm.free()
cap.scale = (0.55, 0.55, 0.36); put(cap, M["cap"])
sol = cap.modifiers.new("sol", "SOLIDIFY"); sol.thickness = 0.08
cap.parent = CAP
for i in range(22):
    th = random.uniform(0.15, 1.2); ph = random.uniform(0, 2 * math.pi)
    d = Vector((math.sin(th) * math.cos(ph) * 0.55, math.sin(th) * math.sin(ph) * 0.55, math.cos(th) * 0.36))
    s = random.uniform(0.03, 0.06)
    dt = sphere(d, (s, s, s * 0.35), M["dot"], seg=16, name="dot")
    dt.rotation_mode = "QUATERNION"
    dt.rotation_quaternion = Vector((0, 0, 1)).rotation_difference(Vector((d.x / 0.55 ** 2, d.y / 0.55 ** 2, d.z / 0.36 ** 2)).normalized())
    dt.parent = CAP
CAP_POS = Vector((HX, HY, 0.95))
CAP.location = CAP_POS

# ---------- hedgehog ----------
HOG = group("HOG")
body = sphere((0, 0, 0.12), (0.13, 0.15, 0.12), M["fur"], name="body")
face = sphere((0, -0.12, 0.13), (0.085, 0.07, 0.075), M["face"], name="face")
eyes = []
for sx in (-1, 1):
    eyes.append(sphere((0.042 * sx, -0.183, 0.158), (0.027, 0.014, 0.032), M["eye"], name="eye"))
    eyes.append(sphere((0.048 * sx, -0.197, 0.148), (0.004, 0.003, 0.004), M["hi"], name="hi2"))
    eyes.append(sphere((0.034 * sx + 0.005, -0.196, 0.168), (0.007, 0.004, 0.007), M["hi"], name="hi"))
    eyes.append(sphere((0.062 * sx, -0.17, 0.115), (0.018, 0.008, 0.01), M["cheek"], name="cheek"))
    sphere((0.07 * sx, -0.06, 0.03), (0.03, 0.04, 0.02), M["face"], name="foot").parent = HOG
    sphere((0.09 * sx, -0.08, 0.2), (0.02, 0.012, 0.025), M["face"], name="ear").parent = HOG
nose = sphere((0, -0.2, 0.125), (0.014, 0.01, 0.011), M["nose"], name="nose")
spikes = []
for i in range(160):
    th = random.uniform(0.0, 1.9); ph = random.uniform(0, 2 * math.pi)
    n = Vector((math.sin(th) * math.cos(ph), math.sin(th) * math.sin(ph), math.cos(th)))
    if n.y < -0.35:
        continue
    p = Vector((n.x * 0.12, n.y * 0.14, n.z * 0.11 + 0.12))
    bpy.ops.mesh.primitive_cone_add(vertices=6, radius1=0.016, radius2=0.0, depth=0.075, location=p + n * 0.03)
    c = bpy.context.object; c.rotation_mode = "QUATERNION"
    c.rotation_quaternion = Vector((0, 0, 1)).rotation_difference((n + Vector((0, 0.35, 0.1))).normalized())
    put(c, M["spike"]); spikes.append(c)
tear = sphere((0.065, -0.19, 0.12), (0.008, 0.006, 0.012), M["tear"], name="tear")
parent([body, face, nose, tear] + eyes + spikes, HOG)

# ---------- pink tweezers (big, from top-right, like reference) ----------
TW = group("TWEEZERS")
for sx in (-1, 1):
    arm = box((0, 0, 1.5), (0.045, 0.02, 3.0), M["pink"], name="arm", bevel=0.008)
    sc.cursor.location = (0, 0, 0); bpy.ops.object.origin_set(type="ORIGIN_CURSOR")
    arm.parent = TW; arm.location = (0.028 * sx, 0, 0); arm.rotation_euler = (0, math.radians(-0.5 * sx), 0)
TW.rotation_mode = "QUATERNION"
TW.rotation_quaternion = Vector((0, 0, 1)).rotation_difference(Vector((0.55, -0.25, 0.8)).normalized())
# ---------- lights / world / camera ----------
w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True
bg = w.node_tree.nodes["Background"]

bpy.ops.object.light_add(type="AREA", location=(2.2, -2.0, 3.0))
key = bpy.context.object; key.data.size = 1.5
key.rotation_euler = (Vector((0, 0.2, 0.5)) - key.location).to_track_quat("-Z", "Y").to_euler()
bpy.ops.object.light_add(type="AREA", location=(-2.5, 2.5, 2.0))
rim = bpy.context.object; rim.data.size = 2
rim.rotation_euler = (Vector((0, 0.2, 0.5)) - rim.location).to_track_quat("-Z", "Y").to_euler()
bpy.ops.object.light_add(type="POINT", location=(HX + 0.0, HY - 0.05, 0.6))
inner = bpy.context.object; inner.data.energy = 0; inner.data.color = (1, 0.6, 0.25); inner.data.shadow_soft_size = 0.1
bpy.ops.object.light_add(type="POINT", location=(HX - 0.22, HY - 0.4, 0.72))
winL = bpy.context.object; winL.data.energy = 0; winL.data.color = (1, 0.6, 0.25); winL.data.shadow_soft_size = 0.1

bpy.ops.object.camera_add(location=(0.55, -3.3, 2.15))
cam = bpy.context.object; sc.camera = cam
cam.data.lens = 50
target = Vector((0.0, 0.05, 0.5))
cam.rotation_euler = (target - cam.location).to_track_quat("-Z", "Y").to_euler()
cam.data.dof.use_dof = True
cam.data.dof.focus_distance = (target - cam.location).length
cam.data.dof.aperture_fstop = 1.6

# ---------- render settings ----------
sc.render.engine = "CYCLES"
sc.cycles.device = "CPU"
sc.cycles.samples = int(os.environ.get("SAMPLES", "48"))
sc.cycles.use_denoising = True
sc.cycles.max_bounces = 6
sc.render.resolution_x = 1080; sc.render.resolution_y = 1920
sc.render.resolution_percentage = int(os.environ.get("PCT", "50"))
sc.render.film_transparent = False
sc.view_settings.view_transform = "AgX"
sc.view_settings.look = "AgX - Medium High Contrast"
sc.render.image_settings.file_format = "PNG"

def vis(objs, on):
    for o in objs:
        o.hide_render = not on
        for c in o.children_recursive:
            c.hide_render = not on

def camset(loc, tgt, lens, f):
    cam.location = loc; t = Vector(tgt)
    cam.rotation_euler = (t - cam.location).to_track_quat("-Z", "Y").to_euler()
    cam.data.lens = lens; cam.data.dof.focus_distance = (t - cam.location).length; cam.data.dof.aperture_fstop = f

def stage(n):
    # 1 = problem (dusk, broken log, sad hedgehog, empty spot)
    # 2 = building (stones + wall, tweezers lowering cap)
    # 3 = night, done, window glowing, happy hedgehog at door
    house_parts = [WALL, BAND, DOOR, DOORF, WFRAME, WGLASS, bx1, bx2]
    vis(STONES, n >= 2)
    vis(house_parts, n >= 2)
    vis([CAP], n >= 2)
    vis([WGLASS_ON, DOOROPEN], n == 3)
    vis([WGLASS], n == 2)
    vis([DOOR], n == 2)
    vis([tear], n == 1)
    vis([TW], n == 2)
    vis([LOG], True)
    if n == 1:
        HOG.location = (-0.35, 0.15, 0.3); HOG.rotation_euler = (math.radians(12), 0, math.radians(-15))
        camset((-0.05, -1.15, 0.6), (-0.4, 0.2, 0.38), 50, 1.8)
        bg.inputs["Color"].default_value = (0.35, 0.2, 0.12, 1); bg.inputs["Strength"].default_value = 0.06
        key.data.energy = 420; key.data.color = (1, 0.62, 0.35)
        rim.data.energy = 120; rim.data.color = (0.5, 0.55, 1)
        inner.data.energy = 0; winL.data.energy = 0; lampLight.data.energy = 2
    elif n == 2:
        HOG.location = (-0.45, -0.2, 0.3); HOG.rotation_euler = (0, 0, math.radians(30))
        CAP.location = CAP_POS + Vector((0.05, -0.05, 0.35)); CAP.rotation_euler = (math.radians(8), math.radians(-6), 0)
        TW.location = CAP.location + Vector((0.12, -0.08, 0.34))
        camset((0.35, -3.6, 3.4), (0.0, 0.05, 0.35), 35, 4.0)
        bg.inputs["Color"].default_value = (0.3, 0.17, 0.12, 1); bg.inputs["Strength"].default_value = 0.06
        key.data.energy = 330; key.data.color = (1, 0.55, 0.3)
        rim.data.energy = 140; rim.data.color = (0.45, 0.5, 1)
        inner.data.energy = 0; winL.data.energy = 0; lampLight.data.energy = 4
    else:
        HOG.location = (HX + 0.07, HY - 0.43, 0.3); HOG.rotation_euler = (math.radians(-5), 0, math.radians(8))
        CAP.location = CAP_POS; CAP.rotation_euler = (0, 0, 0)
        camset((0.3, -3.0, 2.7), (0.0, 0.1, 0.45), 38, 3.2)
        bg.inputs["Color"].default_value = (0.05, 0.07, 0.18, 1); bg.inputs["Strength"].default_value = 0.08
        key.data.energy = 90; key.data.color = (0.55, 0.6, 1)
        rim.data.energy = 120; rim.data.color = (0.4, 0.5, 1)
        inner.data.energy = 25; winL.data.energy = 8; lampLight.data.energy = 8
    # sad vs happy eyes (squash)
    for e in eyes:
        if e.name.startswith("eye"):
            e.scale.z = 0.02 if n == 1 else 0.032

HOG.scale = (1.35, 1.35, 1.35)
MODE = os.environ.get("MODE", "stills")
for n in ((1, 2, 3) if MODE == "stills" else ()):
    stage(n)
    sc.render.filepath = os.path.join(OUT, f"still_{n}.png")
    bpy.ops.render.render(write_still=True)
    print("RENDERED", n, flush=True)

# ================= ANIMATION (MODE=anim) =================
if MODE == "anim":
    FPS = 12
    sc.render.fps = FPS; sc.frame_start = 1; sc.frame_end = 120
    sc.cycles.samples = int(os.environ.get("SAMPLES", "32"))

    def kf(o, path, f, val, interp=None):
        setattr(o, path, val) if not isinstance(val, (tuple, list, Vector)) else setattr(o, path, tuple(val))
        o.keyframe_insert(data_path=path, frame=f)

    def knode(sock, f, val):
        sock.default_value = val; sock.keyframe_insert("default_value", frame=f)

    def pop(o, f, target, grow=4):
        t = Vector(target)
        kf(o, "scale", 1, (0, 0, 0)); kf(o, "scale", max(1, f - 1), (0, 0, 0))
        kf(o, "scale", f + grow // 2, t * 1.18); kf(o, "scale", f + grow, t)

    def grow_z(o, f, target, dur=6):
        t = Vector(target)
        kf(o, "scale", 1, (t.x, t.y, 0)); kf(o, "scale", f, (t.x, t.y, 0))
        kf(o, "scale", f + dur - 1, (t.x, t.y, t.z * 1.08)); kf(o, "scale", f + dur, t)

    def origin_bottom(o, z):
        sc.cursor.location = (o.location.x, o.location.y, z)
        bpy.ops.object.select_all(action="DESELECT"); o.select_set(True); bpy.context.view_layer.objects.active = o
        bpy.ops.object.origin_set(type="ORIGIN_CURSOR")

    # unused still-only pieces
    for o in (WGLASS,):
        o.hide_render = True
    vis([TW], True); vis([CAP], True); vis(STONES, True); vis([WGLASS_ON], True)

    # --- stones pop in one by one (2-4 s) ---
    stone_frames = []
    for i, st in enumerate(STONES):
        f = 27 + int(i * 0.72)
        pop(st, f, st.scale.copy()); stone_frames.append(f)
    # --- walls / door / window grow (4-5 s) ---
    origin_bottom(WALL, 0.32)
    grow_z(WALL, 47, WALL.scale.copy(), 7)
    for o, f in ((BAND, 52), (DOOR, 54), (DOORF, 56), (WFRAME, 56), (WGLASS_ON, 57), (bx1, 58), (bx2, 58)):
        pop(o, f, o.scale.copy(), 4)
    DOOROPEN.hide_render = False
    kf(DOOROPEN, "scale", 1, (0, 0, 0)); kf(DOOROPEN, "scale", 89, (0, 0, 0)); kf(DOOROPEN, "scale", 92, (1, 1, 1))
    kf(DOOR, "scale", 89, DOOR.scale.copy()); kf(DOOR, "scale", 92, (0, 0, 0))

    # --- tweezers ---
    TOFF = Vector((0.0, 0.0, 0.06))
    out = Vector((1.6, -0.7, 2.4))
    kf(TW, "location", 1, STONES[0].location + out); kf(TW, "location", 25, STONES[0].location + out)
    for i in range(0, len(STONES), 3):
        kf(TW, "location", stone_frames[i], STONES[i].location + TOFF + Vector((0, 0, 0.06)))
    kf(TW, "location", 49, WALL.location + Vector((0.2, -0.25, 0.65)))
    kf(TW, "location", 57, WFRAME.location + Vector((0, -0.05, 0.08)))
    # cap carried in
    c_hi = CAP_POS + Vector((0.1, -0.1, 1.3)); c_lo = CAP_POS + Vector((0, 0, 0.04))
    capT = Vector((0.12, -0.08, 0.34))
    kf(CAP, "location", 1, c_hi + Vector((0, 0, 3))); kf(CAP, "location", 60, c_hi + Vector((0, 0, 1.5)))
    kf(CAP, "location", 64, c_hi); kf(CAP, "location", 77, c_lo); kf(CAP, "location", 80, CAP_POS)
    kf(CAP, "rotation_euler", 64, (math.radians(10), math.radians(-8), 0)); kf(CAP, "rotation_euler", 78, (0, 0, 0))
    kf(CAP, "scale", 79, (1, 1, 1)); kf(CAP, "scale", 81, (1.07, 1.07, 0.9)); kf(CAP, "scale", 84, (1, 1, 1))
    kf(TW, "location", 60, c_hi + Vector((0, 0, 1.5)) + capT)
    kf(TW, "location", 64, c_hi + capT); kf(TW, "location", 77, c_lo + capT); kf(TW, "location", 80, CAP_POS + capT)
    kf(TW, "location", 82, CAP_POS + capT + Vector((0, 0, 0.05)))
    kf(TW, "location", 92, CAP_POS + capT + out)

    # --- hedgehog ---
    P1 = Vector((-0.35, 0.15, 0.3)); P2 = Vector((-0.45, -0.2, 0.3)); P3 = Vector((HX + 0.07, HY - 0.45, 0.3))
    for f in range(1, 25):
        kf(HOG, "location", f, P1 + Vector((0.005 * (1 if f % 2 else -1), 0, 0)))
    kf(HOG, "rotation_euler", 24, (math.radians(12), 0, math.radians(-15)))
    kf(HOG, "location", 25, P2); kf(HOG, "rotation_euler", 25, (0, 0, math.radians(30)))
    kf(HOG, "location", 88, P2); kf(HOG, "rotation_euler", 88, (0, 0, math.radians(30)))
    kf(HOG, "rotation_euler", 90, (0, 0, math.radians(-40)))
    for k, f in enumerate(range(90, 109, 3)):
        t = (f - 90) / 18
        p = P2.lerp(P3, t) + Vector((0, 0, 0.05 if k % 2 else 0))
        kf(HOG, "location", f, p)
    kf(HOG, "location", 109, P3); kf(HOG, "rotation_euler", 109, (math.radians(-5), 0, math.radians(8)))
    kf(HOG, "location", 113, P3 + Vector((0, 0, 0.04))); kf(HOG, "location", 116, P3); kf(HOG, "location", 119, P3 + Vector((0, 0, 0.03)))
    for e in eyes:
        if e.name.startswith("eye"):
            s0 = e.scale.copy()
            kf(e, "scale", 1, (s0.x, s0.y, 0.02)); kf(e, "scale", 86, (s0.x, s0.y, 0.02)); kf(e, "scale", 90, (s0.x, s0.y, 0.034))
    kf(tear, "scale", 1, tear.scale.copy()); kf(tear, "scale", 24, tear.scale.copy()); kf(tear, "scale", 25, (0, 0, 0))

    # --- camera ---
    def camkey(f, loc, tgt, lens, fs):
        camset(loc, tgt, lens, fs)
        cam.keyframe_insert("location", frame=f); cam.keyframe_insert("rotation_euler", frame=f)
        cam.data.keyframe_insert("lens", frame=f)
        cam.data.dof.keyframe_insert("focus_distance", frame=f); cam.data.dof.keyframe_insert("aperture_fstop", frame=f)
    camkey(1, (-0.03, -1.2, 0.62), (-0.38, 0.18, 0.4), 50, 1.8)
    camkey(24, (-0.1, -0.98, 0.55), (-0.38, 0.18, 0.4), 50, 1.8)
    camkey(25, (0.35, -3.6, 3.4), (0.0, 0.05, 0.35), 35, 4.0)
    camkey(84, (0.3, -3.3, 3.1), (0.0, 0.1, 0.4), 35, 4.0)
    camkey(120, (0.22, -2.3, 1.75), (0.03, 0.12, 0.45), 40, 2.6)

    # --- light: dusk -> night ---
    def lightkey(f, bgc, bgs, ke, kc, re, li, wl, lp, ge):
        knode(bg.inputs["Color"], f, (*bgc, 1)); knode(bg.inputs["Strength"], f, bgs)
        key.data.energy = ke; key.data.color = kc; key.data.keyframe_insert("energy", frame=f); key.data.keyframe_insert("color", frame=f)
        rim.data.energy = re; rim.data.keyframe_insert("energy", frame=f)
        inner.data.energy = li; inner.data.keyframe_insert("energy", frame=f)
        winL.data.energy = wl; winL.data.keyframe_insert("energy", frame=f)
        lampLight.data.energy = lp; lampLight.data.keyframe_insert("energy", frame=f)
        knode(M["glass_on"].node_tree.nodes["Principled BSDF"].inputs["Emission Strength"], f, ge)
    rim.data.color = (0.45, 0.5, 1)
    lightkey(1, (0.35, 0.2, 0.12), 0.06, 420, (1, 0.62, 0.35), 120, 0, 0, 2, 0)
    lightkey(60, (0.3, 0.17, 0.12), 0.06, 330, (1, 0.55, 0.3), 140, 0, 0, 4, 0)
    lightkey(88, (0.06, 0.07, 0.18), 0.08, 100, (0.55, 0.6, 1), 120, 0, 0, 8, 0)
    lightkey(92, (0.05, 0.07, 0.18), 0.08, 90, (0.55, 0.6, 1), 120, 25, 8, 8, 12)

    s0 = int(os.environ.get("START", "1")); s1 = int(os.environ.get("END", "120"))
    sc.frame_start = s0; sc.frame_end = s1
    sc.render.filepath = os.path.join(OUT, "")
    bpy.ops.render.render(animation=True)
    print("ANIM DONE", s0, s1, flush=True)
