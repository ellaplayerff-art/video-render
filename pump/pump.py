"""VILLAGE HAND-PUMP WELL miniature + thirsty chibi cow (SaW Short) - built only with code (Blender 4.3.2).
blender -b -P pump.py -- blend                 -> pump.blend (finished pose, finished camera)
blender -b -P pump.py -- opening OUT.png       -> frame 0: sad chibi cow at the empty trough, no well/pump yet (close-up)
blender -b -P pump.py -- finished OUT.png      -> finished: well + pump + roof, water pouring, cow drinking, window glowing, sunset
env: RX RY SAMP
Helpers copied from our cabin/treehouse builds (helpers_from_cabin.py); cow fur/eye approach adapted from our chibi cat (treehouse body_cat.py)."""
import bpy, bmesh, math, random, sys, os
from mathutils import Vector, Matrix, Euler, noise
from mathutils.bvhtree import BVHTree
HERE = os.path.dirname(os.path.abspath(__file__)); TEX = os.path.join(HERE, "tex") if os.path.isdir(os.path.join(HERE, "tex")) else HERE
argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else ["blend"]
MODE = argv[0]; ARG = argv[1] if len(argv) > 1 else ""
POSE = "opening" if MODE == "opening" else "finished"
SAMP = int(os.environ.get("SAMP", "48")); RX, RY = int(os.environ.get("RX", "540")), int(os.environ.get("RY", "960"))
def E(k, d): return float(os.environ.get(k, d))
random.seed(11)
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
exec(open(os.path.join(HERE, "helpers_from_cabin.py")).read())
# noise_mat copied from our treehouse/japan body_shared.py
def noise_mat(name, c1, c2, scale=8.0, rough=0.8, coords="Object", stretch=(1, 1, 1), lo=0.35, hi=0.65, bump=0.0):
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree; N = nt.nodes; L = nt.links
    b = N["Principled BSDF"]; b.inputs["Roughness"].default_value = rough
    tc = N.new("ShaderNodeTexCoord"); mp = N.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = stretch
    L.new(tc.outputs[coords], mp.inputs["Vector"])
    nz = N.new("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = scale; nz.inputs["Detail"].default_value = 6.0
    L.new(mp.outputs[0], nz.inputs["Vector"])
    cr = N.new("ShaderNodeValToRGB"); cr.color_ramp.elements[0].position = lo; cr.color_ramp.elements[1].position = hi
    cr.color_ramp.elements[0].color = (*srgb(c1), 1); cr.color_ramp.elements[1].color = (*srgb(c2), 1)
    L.new(nz.outputs["Fac"], cr.inputs[0]); L.new(cr.outputs[0], b.inputs["Base Color"])
    if bump:
        bp = N.new("ShaderNodeBump"); bp.inputs["Strength"].default_value = bump; L.new(nz.outputs["Fac"], bp.inputs["Height"]); L.new(bp.outputs[0], b.inputs["Normal"])
    return m
def rnd(a, b): return random.uniform(a, b)
def ss(e0, e1, x):
    t = max(0.0, min(1.0, (x - e0) / (e1 - e0))); return t * t * (3 - 2 * t)
def lerp(a, b, t): return a + (b - a) * t
def basis(X, Y, Z): return Matrix((X, Y, Z)).transposed().to_4x4()
def bm_beam(bm, a, b, r, mi=0, seg=8, r2=None, up=Vector((0, 0, 1))):
    a, b = Vector(a), Vector(b); Z = (b - a); Lz = Z.length; Z.normalize()
    X = up.cross(Z); X = X.normalized() if X.length > 1e-5 else Vector((1, 0, 0)); Y = Z.cross(X)
    res = bmesh.ops.create_cone(bm, cap_ends=True, segments=seg, radius1=r, radius2=r if r2 is None else r2, depth=1.0); vs = res["verts"]
    bmesh.ops.transform(bm, matrix=Matrix.Translation((a + b) / 2) @ basis(X, Y, Z) @ Matrix.Diagonal((1, 1, Lz, 1)), verts=vs)
    for f in {f for v in vs for f in v.link_faces}: f.material_index = mi; f.smooth = True
    return vs
def _catmull(pts, n_per=6):
    """smooth Catmull-Rom resample of a polyline (keeps end points)"""
    P = [Vector(p) for p in pts]
    if len(P) < 3: return [P[0].lerp(P[-1], i / (n_per * 2)) for i in range(n_per * 2 + 1)]
    Q = [P[0] * 2 - P[1]] + P + [P[-1] * 2 - P[-2]]; out = []
    for i in range(1, len(Q) - 2):
        p0, p1, p2, p3 = Q[i - 1], Q[i], Q[i + 1], Q[i + 2]
        for k in range(n_per):
            t = k / n_per; t2 = t * t; t3 = t2 * t
            out.append(0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t2 + (-p0 + 3 * p1 - 3 * p2 + p3) * t3))
    out.append(P[-1]); return out
def bm_tube(bm, pts, radii, mi=0, seg=12, n_per=6, cap0=True, cap1=True, smooth=True):
    """one continuous smooth swept tube (no beaded joints): Catmull-Rom path, parallel-transport frames, rounded end caps.
    radii: one per control point (interpolated) or a function r(t)."""
    path = _catmull(pts, n_per); n = len(path)
    if callable(radii): rf = radii
    else:
        R_ = list(radii)
        def rf(t, R_=R_):
            x = t * (len(R_) - 1); i = min(int(x), len(R_) - 2); f = x - i; return R_[i] * (1 - f) + R_[i + 1] * f
    T = [(path[min(i + 1, n - 1)] - path[max(i - 1, 0)]).normalized() for i in range(n)]
    up = Vector((0, 0, 1)) if abs(T[0].z) < 0.9 else Vector((1, 0, 0))
    X = up.cross(T[0]).normalized(); frames = []
    for i in range(n):
        if i:
            X = X - T[i] * X.dot(T[i]); X = X.normalized() if X.length > 1e-6 else frames[-1][0]
        frames.append((X, T[i].cross(X).normalized()))
    rings = []; vs_all = []
    def ring(c, X_, Y_, r):
        rr = [bm.verts.new(c + (X_ * math.cos(a) + Y_ * math.sin(a)) * r) for a in [j / seg * 6.283185 for j in range(seg)]]
        vs_all.extend(rr); return rr
    def capring(i, sgn):
        X_, Y_ = frames[i]; r0 = rf(i / (n - 1)); out = []
        for k in (1, 2, 3):
            a = k / 4 * math.pi / 2; out.append(ring(path[i] + T[i] * sgn * r0 * math.sin(a), X_, Y_, r0 * math.cos(a)))
        tip = bm.verts.new(path[i] + T[i] * sgn * r0); vs_all.append(tip); return out, tip
    for i in range(n): X_, Y_ = frames[i]; rings.append(ring(path[i], X_, Y_, max(1e-4, rf(i / (n - 1)))))
    def stitch(ra, rb):
        for j in range(seg):
            f = bm.faces.new((ra[j], ra[(j + 1) % seg], rb[(j + 1) % seg], rb[j])); f.material_index = mi; f.smooth = smooth
    for ra, rb in zip(rings, rings[1:]): stitch(ra, rb)
    for flag, i, sgn in ((cap0, 0, -1), (cap1, n - 1, 1)):
        if not flag:
            f = bm.faces.new(rings[i][::-1] if sgn < 0 else rings[i]); f.material_index = mi; continue
        cr, tip = capring(i, sgn); chain = [rings[i]] + cr
        for ra, rb in zip(chain, chain[1:]):
            if sgn > 0: stitch(ra, rb)
            else: stitch(rb, ra)
        last = chain[-1]
        for j in range(seg):
            f = bm.faces.new((last[j], last[(j + 1) % seg], tip) if sgn > 0 else (last[(j + 1) % seg], last[j], tip)); f.material_index = mi; f.smooth = smooth
    return vs_all
def box_uv(o, scale=1.0):
    me = o.data; bm = bmesh.new(); bm.from_mesh(me); uv = bm.loops.layers.uv.verify()
    for f in bm.faces:
        n = f.normal; ax = max(range(3), key=lambda i: abs(n[i]))
        for lp in f.loops:
            co = lp.vert.co
            lp[uv].uv = (co.x * scale, co.y * scale) if ax == 2 else ((co.x * scale, co.z * scale) if ax == 1 else (co.y * scale, co.z * scale))
    bm.to_mesh(me); bm.free()
C = {}
for cn in ("00_set", "01_ground", "02_bg", "03_house", "04_trough", "05_well", "06_pump", "07_roof", "08_water", "09_cow", "30_tools"):
    c_ = bpy.data.collections.new(cn); sc.collection.children.link(c_); C[cn] = c_
M = {}
def nodes(m): return m.node_tree.nodes, m.node_tree.links, m.node_tree.nodes["Principled BSDF"]
def add_rnd_attr(me, per_vertex_vals):
    a = me.attributes.new("rnd", 'FLOAT', 'POINT'); a.data.foreach_set("value", per_vertex_vals)

# =============================================================== GROUND: cracked dry earth (procedural)
def earth_mat(name):
    m = bpy.data.materials.new(name); m.use_nodes = True; N, L, b = nodes(m)
    tc = N.new("ShaderNodeTexCoord")
    dn = N.new("ShaderNodeTexNoise"); dn.inputs["Scale"].default_value = 0.35; dn.inputs["Detail"].default_value = 3
    L.new(tc.outputs["Object"], dn.inputs["Vector"])
    dm = N.new("ShaderNodeVectorMath"); dm.operation = 'MULTIPLY_ADD'; dm.inputs[1].default_value = (0.55, 0.55, 0.55)
    L.new(dn.outputs["Color"], dm.inputs[0]); L.new(tc.outputs["Object"], dm.inputs[2])
    def vor(scale, w):
        v = N.new("ShaderNodeTexVoronoi"); v.feature = 'DISTANCE_TO_EDGE'; v.inputs["Scale"].default_value = scale
        v.inputs["Randomness"].default_value = 0.9; L.new(dm.outputs[0], v.inputs["Vector"])
        mr = N.new("ShaderNodeMapRange"); mr.inputs["From Min"].default_value = 0.0; mr.inputs["From Max"].default_value = w
        mr.inputs["To Min"].default_value = 1.0; mr.inputs["To Max"].default_value = 0.0; L.new(v.outputs["Distance"], mr.inputs["Value"])
        return v, mr
    v1, c1 = vor(E("CRACK1", "1.25"), E("CRW1", "0.028"))        # main crack network (plates ~2 units)
    v2, c2 = vor(E("CRACK2", "3.4"), 0.018)          # fine hairline cracks
    c2m = N.new("ShaderNodeMath"); c2m.operation = 'MULTIPLY'; c2m.inputs[1].default_value = 0.45; L.new(c2.outputs[0], c2m.inputs[0])
    cmax = N.new("ShaderNodeMath"); cmax.operation = 'MAXIMUM'; L.new(c1.outputs[0], cmax.inputs[0]); L.new(c2m.outputs[0], cmax.inputs[1])
    # crack visibility fades out far from the clearing (outer ground = softer dusty soil)
    ln = N.new("ShaderNodeVectorMath"); ln.operation = 'LENGTH'; L.new(tc.outputs["Object"], ln.inputs[0])
    fade = N.new("ShaderNodeMapRange"); fade.inputs["From Min"].default_value = E("CRFADE0", "16"); fade.inputs["From Max"].default_value = E("CRFADE1", "26")
    fade.inputs["To Min"].default_value = 1.0; fade.inputs["To Max"].default_value = 0.15; L.new(ln.outputs["Value"], fade.inputs["Value"])
    crack = N.new("ShaderNodeMath"); crack.operation = 'MULTIPLY'; L.new(cmax.outputs[0], crack.inputs[0]); L.new(fade.outputs[0], crack.inputs[1])
    # plate colour: tan earth with mottling; plate edges slightly lighter (dried, curled lips)
    cn = N.new("ShaderNodeTexNoise"); cn.inputs["Scale"].default_value = 1.2; cn.inputs["Detail"].default_value = 8; L.new(tc.outputs["Object"], cn.inputs["Vector"])
    cr = N.new("ShaderNodeValToRGB"); e = cr.color_ramp.elements
    e[0].position = 0.35; e[0].color = (*srgb(os.environ.get("EARTH0", "94714f")), 1); e[1].position = 0.68; e[1].color = (*srgb(os.environ.get("EARTH1", "c8a47c")), 1)
    L.new(cn.outputs["Fac"], cr.inputs[0])
    lip = N.new("ShaderNodeMapRange"); lip.inputs["From Min"].default_value = 0.025; lip.inputs["From Max"].default_value = 0.07
    lip.inputs["To Min"].default_value = 0.12; lip.inputs["To Max"].default_value = 0.0; L.new(v1.outputs["Distance"], lip.inputs["Value"])
    lipc = N.new("ShaderNodeMix"); lipc.data_type = 'RGBA'; lipc.blend_type = 'SCREEN'; L.new(lip.outputs[0], lipc.inputs[0])
    L.new(cr.outputs[0], lipc.inputs[6]); lipc.inputs[7].default_value = (*srgb("e2bf95"), 1)
    mx = N.new("ShaderNodeMix"); mx.data_type = 'RGBA'; L.new(crack.outputs[0], mx.inputs[0]); L.new(lipc.outputs[2], mx.inputs[6]); mx.inputs[7].default_value = (*srgb(os.environ.get("CRACKC", "4e3220")), 1)
    # wet patch (finished pose): darker, glossier earth around the trough splash point
    at = N.new("ShaderNodeVectorMath"); at.operation = 'DISTANCE'; L.new(tc.outputs["Object"], at.inputs[0]); at.inputs[1].default_value = (0, 0, 0)
    m["wet_node"] = at.name
    wn = N.new("ShaderNodeTexNoise"); wn.inputs["Scale"].default_value = 0.9; L.new(tc.outputs["Object"], wn.inputs["Vector"])
    wd = N.new("ShaderNodeMath"); wd.operation = 'MULTIPLY_ADD'; wd.inputs[1].default_value = 1.6; L.new(wn.outputs["Fac"], wd.inputs[0]); L.new(at.outputs["Value"], wd.inputs[2])
    wr = N.new("ShaderNodeMapRange"); wr.inputs["From Min"].default_value = 1.6; wr.inputs["From Max"].default_value = 2.6
    wr.inputs["To Min"].default_value = 1.0; wr.inputs["To Max"].default_value = 0.0; L.new(wd.outputs[0], wr.inputs["Value"])
    wv = N.new("ShaderNodeValue"); wv.name = "WET"; wv.outputs[0].default_value = 0.0
    wet = N.new("ShaderNodeMath"); wet.operation = 'MULTIPLY'; L.new(wr.outputs[0], wet.inputs[0]); L.new(wv.outputs[0], wet.inputs[1])
    dk = N.new("ShaderNodeMix"); dk.data_type = 'RGBA'; dk.blend_type = 'MULTIPLY'; L.new(wet.outputs[0], dk.inputs[0]); L.new(mx.outputs[2], dk.inputs[6]); dk.inputs[7].default_value = (0.42, 0.33, 0.27, 1)
    L.new(dk.outputs[2], b.inputs["Base Color"])
    ro = N.new("ShaderNodeMapRange"); ro.inputs["To Min"].default_value = 0.92; ro.inputs["To Max"].default_value = 0.25; L.new(wet.outputs[0], ro.inputs["Value"]); L.new(ro.outputs[0], b.inputs["Roughness"])
    # bump: plates up, cracks down + fine grain
    fg = N.new("ShaderNodeTexNoise"); fg.inputs["Scale"].default_value = 14; fg.inputs["Detail"].default_value = 6; L.new(tc.outputs["Object"], fg.inputs["Vector"])
    hsum = N.new("ShaderNodeMath"); hsum.operation = 'MULTIPLY_ADD'; hsum.inputs[1].default_value = -1.0; L.new(crack.outputs[0], hsum.inputs[0])
    fgs = N.new("ShaderNodeMath"); fgs.operation = 'MULTIPLY'; fgs.inputs[1].default_value = 0.12; L.new(fg.outputs["Fac"], fgs.inputs[0]); L.new(fgs.outputs[0], hsum.inputs[2])
    bp = N.new("ShaderNodeBump"); bp.inputs["Strength"].default_value = E("EBUMP", "0.6"); bp.inputs["Distance"].default_value = 0.04
    L.new(hsum.outputs[0], bp.inputs["Height"]); L.new(bp.outputs[0], b.inputs["Normal"])
    b.inputs["Specular IOR Level"].default_value = 0.3
    return m
M["earth"] = earth_mat("cracked_earth")
GSIZE = 140.0
bm = bmesh.new(); bmesh.ops.create_grid(bm, x_segments=220, y_segments=220, size=GSIZE / 2)
for v in bm.verts:
    x, y = v.co.x, v.co.y; r = math.hypot(x, y)
    h = 0.35 * noise.noise(Vector((x * 0.05, y * 0.05, 1.3))) + 0.12 * noise.noise(Vector((x * 0.2, y * 0.2, 4.0)))
    v.co.z = h * ss(10, 22, r) - 0.02 * ss(0, 12, r) + 1.5 * ss(26, 60, r) * (0.5 + 0.5 * noise.noise(Vector((x * 0.03, y * 0.03, 7.0))))
for f in bm.faces: f.smooth = True
GROUND = new_obj("01_ground", mesh_from_bm("ground", bm, [M["earth"]]), C["01_ground"])
_gbvh = BVHTree.FromObject(GROUND, bpy.context.evaluated_depsgraph_get())
def gz(x, y):
    h = _gbvh.ray_cast(Vector((x, y, 50)), Vector((0, 0, -1))); return h[0].z if h[0] else 0.0

# =============================================================== small scatter: pebbles, dry grass tufts, moss cushions
def pebble_mat():
    m = bpy.data.materials.new("pebble"); m.use_nodes = True; N, L, b = nodes(m)
    at = N.new("ShaderNodeAttribute"); at.attribute_name = "rnd"
    cr = N.new("ShaderNodeValToRGB"); e = cr.color_ramp.elements
    # v2: natural river/field pebbles - varied greys and browns, no near-white (read as white dots in round 1)
    e[0].position = 0.0; e[0].color = (*srgb("4a423a"), 1); e[1].position = 1.0; e[1].color = (*srgb("847a6c"), 1)
    for pos_, hx_ in ((0.18, "6a5a4a"), (0.36, "7a746c"), (0.52, "5c5650"), (0.68, "8a6e52"), (0.84, "6c6860")): e.new(pos_).color = (*srgb(hx_), 1)
    cr.color_ramp.interpolation = 'LINEAR'
    nz = N.new("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = 9; tc = N.new("ShaderNodeTexCoord"); L.new(tc.outputs["Object"], nz.inputs["Vector"])
    ad = N.new("ShaderNodeMath"); ad.operation = 'MULTIPLY_ADD'; ad.inputs[1].default_value = 0.12; L.new(nz.outputs["Fac"], ad.inputs[0]); L.new(at.outputs["Fac"], ad.inputs[2])
    L.new(ad.outputs[0], cr.inputs[0]); L.new(cr.outputs[0], b.inputs["Base Color"]); b.inputs["Roughness"].default_value = 0.78
    bp = N.new("ShaderNodeBump"); bp.inputs["Strength"].default_value = 0.25; L.new(nz.outputs["Fac"], bp.inputs["Height"]); L.new(bp.outputs[0], b.inputs["Normal"])
    return m
M["pebble"] = pebble_mat()
def rock_blob(bm, c, r, flat_=0.6, seed=0.0, sub=2, mi=0):
    res = bmesh.ops.create_icosphere(bm, subdivisions=sub, radius=1.0); vs = res["verts"]
    for v in vs:
        d = v.co.normalized(); k = 1 + 0.22 * noise.noise(d * 1.7 + Vector((seed, seed * 1.3, 0))) + 0.06 * noise.noise(d * 5 + Vector((seed, 0, 2)))
        v.co = Vector((d.x * r * k, d.y * r * k * rnd(0.8, 1.1), d.z * r * k * flat_)) + Vector(c)
    for f in {f for v in vs for f in v.link_faces}: f.smooth = True; f.material_index = mi
    return vs
PEBBLE_KEEP_OUT = []          # (x, y, radius) areas where the scene props stand
def free_spot(x, y, pad=0.0):
    return all(math.hypot(x - a, y - b_) > r_ + pad for a, b_, r_ in PEBBLE_KEEP_OUT)
def scatter_pebbles(n, rmin, rmax, area, seed):
    random.seed(seed); bm = bmesh.new(); rv = []; k = 0; tries = 0
    while k < n and tries < n * 30:
        tries += 1; x = rnd(*area[0]); y = rnd(*area[1])
        if not free_spot(x, y, 0.4): continue
        r = rmin + (rmax - rmin) * random.random() ** 2.2
        vs = rock_blob(bm, (x, y, gz(x, y) + r * 0.25), r, rnd(0.45, 0.7), seed=k * 1.7)
        rr = random.random(); rv.extend([rr] * len(vs)); k += 1
    me = mesh_from_bm("pebbles", bm, [M["pebble"]]); add_rnd_attr(me, rv)
    return new_obj("01_pebbles", me, C["01_ground"])
M["grass"] = vcol_mat("dry_grass", rough=0.7, sss=0.0)
_gb = M["grass"].node_tree.nodes["Principled BSDF"]; _gb.inputs["Subsurface Weight"].default_value = 0.0
_gb.inputs["Transmission Weight"].default_value = 0.0
def grass_tuft(bm, cols, c, n=16, h=1.0, spread=0.5, palette=None, seed=0):
    random.seed(seed)
    for i in range(n):
        a = rnd(0, 6.283); lean = rnd(0.15, 0.8); hh = h * rnd(0.55, 1.15); w = rnd(0.035, 0.06) * h
        base = Vector(c) + Vector((math.cos(a), math.sin(a), 0)) * rnd(0, 0.12 * h)
        d = Vector((math.cos(a) * lean, math.sin(a) * lean, 1.0)).normalized()
        side = Vector((-math.sin(a), math.cos(a), 0)) * w
        segs = 5; prev = None; col = random.choice(palette)
        for s in range(segs + 1):
            t = s / segs; p = base + d * hh * t + Vector((math.cos(a), math.sin(a), 0)) * (spread * hh * t * t) + Vector((0, 0, -0.25 * hh * t * t * lean))
            ww = (1 - t) ** 0.8
            vl = bm.verts.new(p - side * ww); vr = bm.verts.new(p + side * ww + Vector((0, 0, 0.002)))
            cols.extend([col, col])
            if prev: f = bm.faces.new((prev[0], prev[1], vr, vl)); f.smooth = True
            prev = (vl, vr)
def make_grass(spots, name="01_dry_grass"):
    bm = bmesh.new(); cols = []
    pal = [(0.62, 0.48, 0.2), (0.5, 0.42, 0.17), (0.72, 0.6, 0.3), (0.36, 0.38, 0.13), (0.55, 0.5, 0.22)]
    pal = [tuple(srgb("%02x%02x%02x" % tuple(int(c * 255) for c in p))) for p in pal]
    for k, (x, y, h) in enumerate(spots): grass_tuft(bm, cols, (x, y, gz(x, y) - 0.03), n=int(14 + 8 * h), h=h, spread=0.25, palette=pal, seed=k * 13 + 5)
    me = mesh_from_bm(name, bm, [M["grass"]])
    a = me.attributes.new("col", 'FLOAT_COLOR', 'POINT'); a.data.foreach_set("color", [x for c in cols for x in (*c, 1.0)])
    o = new_obj(name, me, C["01_ground"]); o.modifiers.new("sol", 'SOLIDIFY').thickness = 0.01
    return o
M["moss"] = noise_mat("moss_cushion", "4f5a22", "8a8a3a", scale=5.0, rough=0.85, bump=0.5)
_mb = M["moss"].node_tree.nodes["Principled BSDF"]; _mb.inputs["Sheen Weight"].default_value = 0.5; _mb.inputs["Sheen Tint"].default_value = (0.8, 0.9, 0.5, 1)
def make_moss(spots):
    bm = bmesh.new()
    for k, (x, y, r) in enumerate(spots):
        for j in range(3):
            a = j * 2.1 + k; ox, oy = math.cos(a) * r * 0.45, math.sin(a) * r * 0.45
            rr = r * rnd(0.55, 0.85); vs = rock_blob(bm, (x + ox, y + oy, gz(x + ox, y + oy) - rr * 0.15), rr, 0.55, seed=k * 3 + j, sub=3)
            for v in vs: v.co += v.co.normalized() * 0.0
    o = new_obj("01_moss", mesh_from_bm("moss", bm, [M["moss"]]), C["01_ground"])
    d = o.modifiers.new("disp", 'DISPLACE'); t = bpy.data.textures.new("mossn", 'CLOUDS'); t.noise_scale = 0.08; d.texture = t; d.strength = 0.08; d.mid_level = 0.5
    return o

# =============================================================== BACKGROUND: garden foliage (blurred by DOF) + bokeh glints
def foliage_mat(name, c1, c2):
    m = noise_mat(name, c1, c2, scale=2.2, rough=0.55, bump=0.6); N, L, b = nodes(m)
    b.inputs["Subsurface Weight"].default_value = 0.25; b.inputs["Subsurface Radius"].default_value = (0.4, 0.8, 0.2); b.inputs["Subsurface Scale"].default_value = 0.3
    b.inputs["Specular IOR Level"].default_value = 0.6
    return m
M["fol_a"] = foliage_mat("foliage_a", "2e4a1a", "6f8a2c"); M["fol_b"] = foliage_mat("foliage_b", "40561c", "9a9a3a"); M["fol_c"] = foliage_mat("foliage_c", "26401c", "577a2a")
def leaf_bush(bm, c, r, mi, seed, n=26):
    random.seed(seed)
    for i in range(n):
        d = Vector((rnd(-1, 1), rnd(-1, 1), rnd(-0.2, 1))).normalized()
        p = Vector(c) + Vector((d.x * r, d.y * r * 0.8, d.z * r * 0.9)) * rnd(0.3, 1.0)
        L_ = r * rnd(0.22, 0.38); X = Vector((rnd(-1, 1), rnd(-1, 1), rnd(-0.3, 0.6))).normalized(); Y = d.cross(X).normalized() if d.cross(X).length > 0.1 else Vector((0, 0, 1))
        vs = [bm.verts.new(p + X * L_ * math.cos(a) + Y * L_ * 0.45 * math.sin(a) * (1 - 0.35 * math.cos(a)) + d * 0.05 * L_ * math.sin(2 * a)) for a in [j / 10 * 6.283 for j in range(10)]]
        f = bm.faces.new(vs); f.material_index = mi; f.smooth = True
def build_background():
    bm = bmesh.new(); random.seed(5)
    # ring of shrubs behind and around the clearing
    for k in range(70):
        a = rnd(-0.2, math.pi + 0.2) if k < 55 else rnd(math.pi, 2 * math.pi)
        rad = rnd(23, 40) if k < 55 else rnd(30, 45)
        x, y = math.cos(a) * rad * 1.2, math.sin(a) * rad + 6
        if y < -12: continue
        r = rnd(2.5, 6.0) * (1 + 0.4 * ss(25, 40, rad))
        leaf_bush(bm, (x, y, gz(x, y) + r * 0.5), r, k % 3, seed=k, n=int(40 + r * 8))
    o = new_obj("02_garden_shrubs", mesh_from_bm("shrubs", bm, [M["fol_a"], M["fol_b"], M["fol_c"]]), C["02_bg"])
    o.modifiers.new("sol", 'SOLIDIFY').thickness = 0.03
    # tall soft backdrop (dark foliage wall) so no void shows above the shrubs
    bm = bmesh.new(); bmesh.ops.create_grid(bm, x_segments=40, y_segments=20, size=1)
    for v in bm.verts:
        x, z = v.co.x * 120, (v.co.y + 1) * 30
        v.co = Vector((x, 62 + 4 * noise.noise(Vector((x * 0.05, 0, z * 0.05))), z - 2))
    o2 = new_obj("02_backdrop", mesh_from_bm("backdrop", bm, [foliage_mat("backdrop_foliage", "1b2c12", "4c6420")]), C["02_bg"])
    # bokeh glints: tiny warm emitters among the leaves (sun sparkles), become soft discs out of focus
    M["glint"] = bpy.data.materials.new("bokeh_glint"); M["glint"].use_nodes = True
    N, L, b = nodes(M["glint"]); b.inputs["Base Color"].default_value = (0, 0, 0, 1); b.inputs["Emission Color"].default_value = (*srgb("ffd890"), 1)
    b.inputs["Emission Strength"].default_value = E("GLINTS", "14")
    bm = bmesh.new(); random.seed(21)
    for k in range(int(E("NGLINT", "130"))):
        a = rnd(0.25, math.pi - 0.25); rad = rnd(22, 40); x, y = math.cos(a) * rad * 1.2, math.sin(a) * rad + 6
        bm_sphere(bm, (x, y, gz(x, y) + rnd(2, 11)), rnd(0.12, 0.3), 0, sub=1)
    o3 = new_obj("02_bokeh_glints", mesh_from_bm("glints", bm, [M["glint"]]), C["02_bg"])
    for o_ in (o3,):
        o_.visible_shadow = False; o_.visible_diffuse = False; o_.visible_glossy = False
build_background()

# =============================================================== LAYOUT
TX, TY, TL, TW, TH = E("TX", "1.0"), E("TY", "-0.4"), 6.0, 2.3, 1.42          # trough centre / length (x) / width / top height
HX, HY = E("HX", "2.6"), E("HY", "10.5")                                    # house centre
WATER_Z = 1.12
G0 = gz(TX, TY)
# well sits behind the trough's left half; the pump spout reaches forward over the back board (stacked in depth for the vertical frame)
SPLASH = Vector((TX - TL / 2 + E("SPLX", "1.5"), TY + E("SPLY", "0.32"), G0 + WATER_Z))
PD = Vector((E("PDX", "0.42"), -0.9, 0)).normalized()
WR = 1.65; PUMPOX = E("PUMPOX", "1.05"); SPS = E("SPS", "1.12")
_D = PUMPOX + 1.36 * SPS + 0.07 + E("DRIFT", "0.28")
WX, WY = SPLASH.x - PD.x * _D, SPLASH.y - PD.y * _D
print("LAYOUT well", round(WX, 2), round(WY, 2), "front edge y", round(WY - WR, 2), "trough back y", round(TY + TW / 2, 2))
PEBBLE_KEEP_OUT += [(TX, TY, 3.4), (WX, WY, 2.6), (HX, HY, 6.5), (TX + 4.5, TY + 0.5, 2.6)]

# =============================================================== materials
def weathered(name, c0, c1, uvs=0.35, warm=False):
    """fine_grained_wood (Poly Haven CC0) luminance -> sun-bleached grey-brown ramp (as our walnut_mat remap), per-plank variation kept"""
    m = pbr(name, "fine_grained_wood", uvscale=uvs, rough_mul=1.15, nrm_str=0.9, rnd_attr="rnd", var=0.16); N, L, b = nodes(m)
    d = [n for n in N if n.type == 'TEX_IMAGE' and "diff" in n.image.name][0]
    bw = N.new("ShaderNodeRGBToBW"); L.new(d.outputs["Color"], bw.inputs[0])
    mr = N.new("ShaderNodeMapRange"); mr.inputs["From Min"].default_value = E("WFMIN", "0.0"); mr.inputs["From Max"].default_value = E("WFMAX", "0.09"); L.new(bw.outputs[0], mr.inputs["Value"])
    cr = N.new("ShaderNodeValToRGB"); e = cr.color_ramp.elements; e[0].color = (*srgb(c0), 1); e[1].color = (*srgb(c1), 1)
    L.new(mr.outputs[0], cr.inputs[0])
    mx = [n for n in N if n.type == 'MIX' and n.blend_type == 'MULTIPLY'][-1]       # per-plank variation multiply
    L.new(cr.outputs[0], mx.inputs[6])
    if warm:                                   # v2: warmer trough - per-plank hue/sat shift + long darker streaks along the grain
        at = [n for n in N if n.type == 'ATTRIBUTE'][0]
        hm = N.new("ShaderNodeMapRange"); hm.inputs["To Min"].default_value = 0.475; hm.inputs["To Max"].default_value = 0.52; L.new(at.outputs["Fac"], hm.inputs["Value"])
        sm = N.new("ShaderNodeMapRange"); sm.inputs["To Min"].default_value = 0.7; sm.inputs["To Max"].default_value = 1.05; L.new(at.outputs["Fac"], sm.inputs["Value"])
        hs = N.new("ShaderNodeHueSaturation"); L.new(hm.outputs[0], hs.inputs["Hue"]); L.new(sm.outputs[0], hs.inputs["Saturation"])
        L.new(cr.outputs[0], hs.inputs["Color"])
        tc = N.new("ShaderNodeTexCoord"); mp = N.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = (0.35, 5.0, 5.0); L.new(tc.outputs["Object"], mp.inputs["Vector"])
        nz = N.new("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = 1.6; nz.inputs["Detail"].default_value = 6; L.new(mp.outputs[0], nz.inputs["Vector"])
        st = N.new("ShaderNodeMapRange"); st.inputs["From Min"].default_value = 0.35; st.inputs["From Max"].default_value = 0.65; st.inputs["To Min"].default_value = 0.72; st.inputs["To Max"].default_value = 1.12
        L.new(nz.outputs["Fac"], st.inputs["Value"])
        mm = N.new("ShaderNodeMix"); mm.data_type = 'RGBA'; mm.blend_type = 'MULTIPLY'; mm.inputs[0].default_value = 1.0
        cmb = N.new("ShaderNodeCombineXYZ"); [L.new(st.outputs[0], cmb.inputs[i]) for i in range(3)]
        L.new(hs.outputs[0], mm.inputs[6]); L.new(cmb.outputs[0], mm.inputs[7]); L.new(mm.outputs[2], mx.inputs[6])
    return m
M["wood_trough"] = weathered("wood_trough", os.environ.get("TW0", "553c2a"), os.environ.get("TW1", "b48a62"), warm=True)
M["wood_lid"] = weathered("wood_lid", "6e5c48", "c9b08f")
M["wood_dark"] = weathered("wood_dark", "40322a", "8a7560", 0.4)
M["shingle"] = pbr("shingle", "weathered_brown_planks", uvscale=0.9, tint="e8cfb0", hsv=(0.5, 0.8, E("SHINGV", "1.5")), rough_mul=1.0, nrm_str=1.0, rnd_attr="rnd", var=0.22)
M["stone"] = pbr("well_stone", "rock_wall_08", uvscale=0.45, tint="e6dccb", rough_mul=1.0, nrm_str=1.2, rnd_attr="rnd", var=0.2, hsv=(0.5, 0.7, 1.05))
M["well_dark"] = flat("well_inside", "1a1410", 0.9)
M["well_water"] = flat("well_water", "0b0f10", 0.05, coat=0.0)
M["iron"] = noise_mat("iron_pump", "26221f", "3a332c", scale=6.0, rough=0.42, bump=0.15)
def rustify(m):
    N, L, b = nodes(m); b.inputs["Metallic"].default_value = 0.75
    tc = N.new("ShaderNodeTexCoord"); nz = N.new("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = 4.0; nz.inputs["Detail"].default_value = 9
    L.new(tc.outputs["Object"], nz.inputs["Vector"])
    mr = N.new("ShaderNodeMapRange"); mr.inputs["From Min"].default_value = 0.56; mr.inputs["From Max"].default_value = 0.68; L.new(nz.outputs["Fac"], mr.inputs["Value"])
    old = b.inputs["Base Color"].links[0].from_socket
    mx = N.new("ShaderNodeMix"); mx.data_type = 'RGBA'; L.new(mr.outputs[0], mx.inputs[0]); L.new(old, mx.inputs[6]); mx.inputs[7].default_value = (*srgb("7a3f1c"), 1)
    L.new(mx.outputs[2], b.inputs["Base Color"])
    mt = N.new("ShaderNodeMapRange"); mt.inputs["To Min"].default_value = 0.75; mt.inputs["To Max"].default_value = 0.0; L.new(mr.outputs[0], mt.inputs["Value"]); L.new(mt.outputs[0], b.inputs["Metallic"])
    rr = N.new("ShaderNodeMapRange"); rr.inputs["To Min"].default_value = 0.42; rr.inputs["To Max"].default_value = 0.85; L.new(mr.outputs[0], rr.inputs["Value"]); L.new(rr.outputs[0], b.inputs["Roughness"])
    return m
rustify(M["iron"])
def water_mat(name, white=0.1, rings=None):
    m = bpy.data.materials.new(name); m.use_nodes = True; N, L, b = nodes(m)
    b.inputs["Base Color"].default_value = (*srgb(os.environ.get("WATERC", "d6eef2")), 1); b.inputs["Roughness"].default_value = 0.03
    b.inputs["Transmission Weight"].default_value = 1.0; b.inputs["IOR"].default_value = 1.33; b.inputs["Specular IOR Level"].default_value = 0.8
    out = N["Material Output"]
    if white > 0:
        df = N.new("ShaderNodeBsdfDiffuse"); df.inputs["Color"].default_value = (0.9, 0.95, 1.0, 1) if rings is None else (*srgb(os.environ.get("TWAQUA", "6fb2b4")), 1)
        fr = N.new("ShaderNodeLayerWeight"); fr.inputs["Blend"].default_value = 0.35
        mm = N.new("ShaderNodeMath"); mm.operation = 'MULTIPLY' if rings is None else 'MULTIPLY_ADD'; mm.inputs[1].default_value = white * 4; mm.inputs[2].default_value = white * 3; L.new(fr.outputs["Facing"], mm.inputs[0])
        mm.use_clamp = True
        ms = N.new("ShaderNodeMixShader"); L.new(mm.outputs[0], ms.inputs[0]); L.new(b.outputs[0], ms.inputs[1]); L.new(df.outputs[0], ms.inputs[2]); L.new(ms.outputs[0], out.inputs["Surface"])
    tc = N.new("ShaderNodeTexCoord"); nz = N.new("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = 3.0; L.new(tc.outputs["Object"], nz.inputs["Vector"])
    h = nz.outputs["Fac"]
    if rings is not None:
        mp = N.new("ShaderNodeMapping"); mp.inputs["Location"].default_value = (-rings[0], -rings[1], 0); L.new(tc.outputs["Object"], mp.inputs["Vector"])
        wv = N.new("ShaderNodeTexWave"); wv.wave_type = 'RINGS'; wv.inputs["Scale"].default_value = 1.6; wv.inputs["Distortion"].default_value = 1.0; L.new(mp.outputs[0], wv.inputs["Vector"])
        ln = N.new("ShaderNodeVectorMath"); ln.operation = 'LENGTH'; L.new(mp.outputs[0], ln.inputs[0])
        fd = N.new("ShaderNodeMapRange"); fd.inputs["From Min"].default_value = 0.2; fd.inputs["From Max"].default_value = 3.0; fd.inputs["To Min"].default_value = 1.0; fd.inputs["To Max"].default_value = 0.1
        L.new(ln.outputs["Value"], fd.inputs["Value"])
        wm = N.new("ShaderNodeMath"); wm.operation = 'MULTIPLY'; L.new(wv.outputs["Fac"], wm.inputs[0]); L.new(fd.outputs[0], wm.inputs[1])
        ad = N.new("ShaderNodeMath"); ad.operation = 'MULTIPLY_ADD'; ad.inputs[1].default_value = 0.3; L.new(nz.outputs["Fac"], ad.inputs[0]); L.new(wm.outputs[0], ad.inputs[2]); h = ad.outputs[0]
    bp = N.new("ShaderNodeBump"); bp.inputs["Strength"].default_value = 0.25; bp.inputs["Distance"].default_value = 0.05; L.new(h, bp.inputs["Height"]); L.new(bp.outputs[0], b.inputs["Normal"])
    return m
M["water_stream"] = water_mat("water_stream", white=E("STREAMW", "0.09"))
M["foam"] = flat("foam", "f4f8fa", 0.5); M["foam"].node_tree.nodes["Principled BSDF"].inputs["Subsurface Weight"].default_value = 0.4
M["plaster"] = None
def mudbrick_mat(name):
    m = bpy.data.materials.new(name); m.use_nodes = True; N, L, b = nodes(m)
    tc = N.new("ShaderNodeTexCoord"); mp = N.new("ShaderNodeMapping"); L.new(tc.outputs["Object"], mp.inputs["Vector"])
    # bricks laid in the XZ / YZ planes: use x+y as horizontal coordinate
    sx = N.new("ShaderNodeSeparateXYZ"); L.new(tc.outputs["Object"], sx.inputs[0])
    hz = N.new("ShaderNodeMath"); hz.operation = 'ADD'; L.new(sx.outputs["X"], hz.inputs[0]); L.new(sx.outputs["Y"], hz.inputs[1])
    cb = N.new("ShaderNodeCombineXYZ"); L.new(hz.outputs[0], cb.inputs["X"]); L.new(sx.outputs["Z"], cb.inputs["Y"])
    br = N.new("ShaderNodeTexBrick"); br.inputs["Scale"].default_value = 1.0; br.inputs["Brick Width"].default_value = 0.95; br.inputs["Row Height"].default_value = 0.42
    br.inputs["Mortar Size"].default_value = 0.035; br.inputs["Mortar Smooth"].default_value = 0.4; br.offset = 0.5
    br.inputs["Color1"].default_value = (*srgb("9b6a42"), 1); br.inputs["Color2"].default_value = (*srgb("b07c50"), 1); br.inputs["Mortar"].default_value = (*srgb("6a4a32"), 1)
    L.new(cb.outputs[0], br.inputs["Vector"])
    nz = N.new("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = 0.8; nz.inputs["Detail"].default_value = 8; L.new(tc.outputs["Object"], nz.inputs["Vector"])
    pl = N.new("ShaderNodeValToRGB"); e = pl.color_ramp.elements; e[0].position = 0.3; e[0].color = (*srgb("a3734a"), 1); e[1].position = 0.75; e[1].color = (*srgb("caa074"), 1)
    L.new(nz.outputs["Fac"], pl.inputs[0])
    worn = N.new("ShaderNodeMapRange"); worn.inputs["From Min"].default_value = 0.56; worn.inputs["From Max"].default_value = 0.6; L.new(nz.outputs["Fac"], worn.inputs["Value"])
    nz2 = N.new("ShaderNodeTexNoise"); nz2.inputs["Scale"].default_value = 0.35; L.new(tc.outputs["Object"], nz2.inputs["Vector"])
    w2 = N.new("ShaderNodeMapRange"); w2.inputs["From Min"].default_value = 0.52; w2.inputs["From Max"].default_value = 0.6; L.new(nz2.outputs["Fac"], w2.inputs["Value"])
    wm = N.new("ShaderNodeMath"); wm.operation = 'MAXIMUM'; L.new(worn.outputs[0], wm.inputs[0]); L.new(w2.outputs[0], wm.inputs[1])
    mx = N.new("ShaderNodeMix"); mx.data_type = 'RGBA'; L.new(wm.outputs[0], mx.inputs[0]); L.new(pl.outputs[0], mx.inputs[6]); L.new(br.outputs["Color"], mx.inputs[7])
    L.new(mx.outputs[2], b.inputs["Base Color"]); b.inputs["Roughness"].default_value = 0.92
    fg = N.new("ShaderNodeTexNoise"); fg.inputs["Scale"].default_value = 9; fg.inputs["Detail"].default_value = 8; L.new(tc.outputs["Object"], fg.inputs["Vector"])
    mh = N.new("ShaderNodeMath"); mh.operation = 'MULTIPLY'; L.new(br.outputs["Fac"], mh.inputs[0]); L.new(wm.outputs[0], mh.inputs[1])
    hh = N.new("ShaderNodeMath"); hh.operation = 'MULTIPLY_ADD'; hh.inputs[1].default_value = -0.6; L.new(mh.outputs[0], hh.inputs[0]); L.new(fg.outputs["Fac"], hh.inputs[2])
    bp = N.new("ShaderNodeBump"); bp.inputs["Strength"].default_value = 0.5; bp.inputs["Distance"].default_value = 0.05; L.new(hh.outputs[0], bp.inputs["Height"]); L.new(bp.outputs[0], b.inputs["Normal"])
    return m
M["mud"] = mudbrick_mat("mud_brick_plaster")
M["window"] = light_mat("window_glow", "3a1c08", os.environ.get("WINC", "ff7400"), strength=E("WINS", "0.85"))
M["interior"] = flat("house_interior", "3a2416", 0.9)
M["clay"] = noise_mat("terracotta", "9a4e2c", "c27448", scale=3, rough=0.75, bump=0.2)
M["straw"] = flat("straw", "c9a45a", 0.7)
M["dust"] = noise_mat("trough_dust", "8d6c4c", "b08a62", scale=5, rough=0.95, bump=0.3)

# =============================================================== TROUGH (weathered planks)
def plank(bm, rv, c, s, yaw=0.0, mi=0, tilt=(0, 0)):
    vs = bm_box(bm, c, s, mi, Euler((tilt[0], tilt[1], yaw)))
    rr = random.random(); rv.extend([rr] * len(vs)); return vs
def build_trough():
    random.seed(3); bm = bmesh.new(); rv = []; z0 = G0
    for sx_ in (-1, 1): plank(bm, rv, (TX + sx_ * (TL / 2 - 0.65), TY, z0 + 0.13), (0.55, TW + 0.35, 0.26), yaw=rnd(-0.03, 0.03), mi=1)
    plank(bm, rv, (TX, TY, z0 + 0.35), (TL - 0.35, TW - 0.3, 0.18))
    ph = 0.56
    for sy_ in (-1, 1):
        for k in range(2):
            plank(bm, rv, (TX + rnd(-0.06, 0.06), TY + sy_ * (TW / 2 - 0.09), z0 + 0.27 + ph / 2 + k * (ph + 0.025)), (TL + rnd(-0.05, 0.08), 0.18, ph), yaw=rnd(-0.008, 0.008), tilt=(rnd(-0.01, 0.01), 0))
    for sx_ in (-1, 1):
        plank(bm, rv, (TX + sx_ * (TL / 2 - 0.24), TY, z0 + 0.27 + ph + 0.0125), (0.18, TW - 0.36, 2 * ph + 0.025))
    o = new_obj("04_trough", mesh_from_bm("trough", bm, [M["wood_trough"], M["wood_dark"]]), C["04_trough"]); add_rnd_attr(o.data, rv)
    box_uv(o, 1.0); bv = o.modifiers.new("bv", 'BEVEL'); bv.width = 0.035; bv.segments = 2
    # nail heads on the long sides
    bm = bmesh.new()
    for sy_ in (-1, 1):
        for sx_ in (-1, 1):
            for k in range(2): bm_sphere(bm, (TX + sx_ * (TL / 2 - 0.24), TY + sy_ * (TW / 2 + 0.005), z0 + 0.55 + k * 0.58), 0.045, 0, sub=1, sc_=(1, 0.5, 1))
    new_obj("04_trough_nails", mesh_from_bm("nails", bm, [M["iron"]]), C["04_trough"])
    # dry trough floor: dust layer + a few straw bits (opening); hidden by the water in the finished pose
    bm = bmesh.new(); bm_box(bm, (TX, TY, z0 + 0.45), (TL - 0.75, TW - 0.4, 0.02))
    new_obj("04_trough_dust", mesh_from_bm("tdust", bm, [M["dust"]]), C["04_trough"])
    bm = bmesh.new(); random.seed(8)
    for k in range(int(E("NSTRAW", "16"))):
        x = TX + rnd(-TL / 2 + 0.6, TL / 2 - 0.6); y = TY + rnd(-TW / 2 + 0.35, TW / 2 - 0.35); a = rnd(0, 6.28); l = rnd(0.3, 0.7)
        bm_beam(bm, (x - math.cos(a) * l / 2, y - math.sin(a) * l / 2, z0 + 0.475), (x + math.cos(a) * l / 2, y + math.sin(a) * l / 2, z0 + 0.475 + rnd(0, 0.04)), 0.018, 0, seg=5)
    new_obj("04_trough_straw", mesh_from_bm("straw", bm, [M["straw"]]), C["04_trough"])
build_trough()

# =============================================================== WELL: dry-stone ring, inner shaft, plank lid
def stone_block(bm, c, tang, rad, w, d, h, seed, mi=0):
    res = bmesh.ops.create_icosphere(bm, subdivisions=3, radius=1.0); vs = res["verts"]
    X = tang.normalized(); Y = rad.normalized(); Z = Vector((0, 0, 1))
    for v in vs:
        p = v.co.normalized(); q = Vector([math.copysign(abs(a) ** 0.42, a) for a in p])     # rounded box (superellipsoid)
        k = 1 + 0.07 * noise.noise(p * 2.2 + Vector((seed, seed * 0.7, 3))) + 0.025 * noise.noise(p * 7 + Vector((seed, 1, 0)))
        v.co = Vector(c) + (X * q.x * w + Y * q.y * d + Z * q.z * h) * 0.5 * k
    for f in {f for v in vs for f in v.link_faces}: f.smooth = True; f.material_index = mi
    return vs
WELL_TOP = 0.0
def build_well():
    global WELL_TOP
    random.seed(17); bm = bmesh.new(); rv = []; z = gz(WX, WY) - 0.05; rows = 5; rh = 0.47
    for r_ in range(rows):
        n = int(2 * math.pi * WR / 0.66); off = (r_ % 2) * 0.5 + rnd(-0.1, 0.1)
        for i in range(n):
            a = (i + off) / n * 2 * math.pi + rnd(-0.03, 0.03); ca, sa = math.cos(a), math.sin(a)
            rr = WR - 0.26 + rnd(-0.03, 0.03); c = (WX + ca * rr, WY + sa * rr, z + rh * 0.5 + rnd(-0.02, 0.02))
            vs = stone_block(bm, c, Vector((-sa, ca, 0)), Vector((ca, sa, 0)), 2 * math.pi * WR / n * rnd(0.86, 0.98), 0.52, rh * rnd(0.86, 0.98), r_ * 31 + i)
            q = random.random(); rv.extend([q] * len(vs))
        z += rh
    n = int(2 * math.pi * WR / 0.82)                       # cap row: flatter, deeper stones
    for i in range(n):
        a = (i + 0.3) / n * 2 * math.pi; ca, sa = math.cos(a), math.sin(a); rr = WR - 0.27
        vs = stone_block(bm, (WX + ca * rr, WY + sa * rr, z + 0.15), Vector((-sa, ca, 0)), Vector((ca, sa, 0)), 2 * math.pi * WR / n * 0.95, 0.66, 0.3, 300 + i)
        q = random.random(); rv.extend([q] * len(vs))
    WELL_TOP = z + 0.3
    o = new_obj("05_well_stones", mesh_from_bm("well_stones", bm, [M["stone"]]), C["05_well"]); add_rnd_attr(o.data, rv); box_uv(o, 1.0)
    # inner shaft + dark water far down
    bm = bmesh.new(); res = bmesh.ops.create_cone(bm, cap_ends=False, segments=32, radius1=WR - 0.5, radius2=WR - 0.5, depth=WELL_TOP + 1.5)
    bmesh.ops.translate(bm, vec=(WX, WY, (WELL_TOP - 1.5) / 2 - 0.1), verts=res["verts"]); bmesh.ops.reverse_faces(bm, faces=bm.faces[:])
    new_obj("05_well_shaft", mesh_from_bm("shaft", bm, [M["well_dark"]]), C["05_well"])
    bm = bmesh.new(); bm_cyl(bm, (WX, WY, -0.9), WR - 0.48, 0.02, 0, seg=32)
    new_obj("05_well_water", mesh_from_bm("wwater", bm, [M["well_water"]]), C["05_well"])
    # plank lid on the rim (pump stands on it)
    bm = bmesh.new(); rv = []; pw = 0.5; rl = WR - 0.12; random.seed(4)
    for k in range(-3, 4):
        y = k * pw; half = math.sqrt(max(0.05, rl * rl - (abs(y) + pw * 0.5 * (1 if k else 0)) ** 2))
        plank(bm, rv, (WX + rnd(-0.03, 0.03), WY + y, WELL_TOP + 0.07), (2 * half, pw - 0.05, 0.14), yaw=rnd(-0.006, 0.006), mi=0)
    o = new_obj("05_well_lid", mesh_from_bm("lid", bm, [M["wood_trough"], M["wood_dark"]]), C["05_well"]); add_rnd_attr(o.data, rv); box_uv(o, 1.0)
    o.modifiers.new("bv", 'BEVEL').width = 0.025
build_well()
LID_TOP = WELL_TOP + 0.14

# =============================================================== IRON HAND PUMP
PB = Vector((WX, WY, LID_TOP)) + PD * PUMPOX
def build_pump():
    bm = bmesh.new(); Z = Vector((0, 0, 1)); B = PB
    bm_cyl(bm, B + Z * 0.06, 0.44, 0.12, seg=24)
    for k in range(4):
        a = k * math.pi / 2 + 0.4; bm_sphere(bm, B + Vector((math.cos(a) * 0.34, math.sin(a) * 0.34, 0.13)), 0.05, sub=1)
    bm_cyl(bm, B + Z * 0.95, 0.24, 1.66, seg=24)
    for zz, rr, hh in ((0.22, 0.31, 0.12), (0.62, 0.28, 0.06), (1.78, 0.33, 0.12)): bm_cyl(bm, B + Z * zz, rr, hh, seg=24)
    bm_cyl(bm, B + Z * 2.12, 0.29, 0.6, seg=24, r2=0.27)
    bm_cyl(bm, B + Z * 2.45, 0.33, 0.08, seg=24)
    bm_sphere(bm, B + Z * 2.49, 0.27, sub=3, sc_=(1, 1, 0.55)); bm_sphere(bm, B + Z * 2.66, 0.06, sub=1)
    # spout: horizontal then curving down, flared mouth
    P = [B + Z * 1.58 + PD * 0.1, B + Z * 1.6 + PD * 0.6 * SPS, B + Z * 1.55 + PD * 1.0 * SPS, B + Z * 1.38 + PD * 1.27 * SPS, B + Z * 1.16 + PD * 1.36 * SPS]
    global SPOUT_TIP, SPOUT_DIR
    for i, (a, b_) in enumerate(zip(P, P[1:])):
        bm_beam(bm, a, b_, 0.12 + 0.01 * i, 0, seg=16); bm_sphere(bm, b_, 0.12 + 0.01 * i, sub=2)
    SPOUT_DIR = (P[-1] - P[-2]).normalized(); SPOUT_TIP = P[-1] + SPOUT_DIR * 0.06
    bm_beam(bm, P[-1] - SPOUT_DIR * 0.02, P[-1] + SPOUT_DIR * 0.07, 0.165, 0, seg=16)
    bm_beam(bm, B + Z * 1.46 + PD * 0.18, B + Z * 1.5 + PD * 0.4, 0.15, 0, seg=16)        # collar where spout meets body
    # handle: fulcrum lug on the top front, long curved lever sweeping back and up, ball grip
    piv = B + Z * 2.4 - PD * 0.05
    bm_box(bm, B + Z * 2.32 + PD * 0.3, (0.16, 0.16, 0.3), 0, Euler((0, 0, math.atan2(PD.y, PD.x))))
    LD = (Matrix.Rotation(math.radians(E("LEVROT", "55")), 3, 'Z') @ (-PD)).normalized(); LR = E("LEVRISE", "0.85")
    lev = [B + Z * 2.45 + PD * 0.4, B + Z * 2.62 - PD * 0.05, B + Z * (2.62 + 0.3 * LR) + LD * 0.48, B + Z * (2.62 + 0.62 * LR) + LD * 0.95, B + Z * (2.62 + LR) + LD * 1.38]
    bm_tube(bm, lev, [0.095, 0.09, 0.085, 0.082, 0.08], 0, seg=14)
    bm_sphere(bm, lev[-1] + (lev[-1] - lev[-2]).normalized() * 0.08, 0.13, sub=2)
    bm_beam(bm, B + Z * 2.45 + PD * 0.05, B + Z * 2.66 + PD * 0.08, 0.05, 0, seg=8)
    o = new_obj("06_pump", mesh_from_bm("pump", bm, [M["iron"]]), C["06_pump"])
    for p in o.data.polygons: p.use_smooth = True
    o.modifiers.new("ws", 'WEIGHTED_NORMAL')
build_pump()

# =============================================================== ROOF over the well (posts, beams, braces, shingles)
RIDGE_Z = E("RIDGEZ", "9.2"); EAVE_Z = RIDGE_Z - 2.1; EAVE_DX = E("EAVEDX", "1.8"); POST_DY = WR + 0.25; ROOF_DY = POST_DY + E("ROOFOV", "0.1")
def build_roof():
    random.seed(23); bm = bmesh.new(); rv = []
    zb = gz(WX, WY) - 0.1; ang = math.atan2(2.1, EAVE_DX); ta = math.tan(ang); ca = math.cos(ang)
    def plane(dx): return RIDGE_Z + 0.2 - ta * abs(dx)
    for sy_ in (-1, 1):
        y = WY + sy_ * POST_DY
        plank(bm, rv, (WX, y, (zb + RIDGE_Z) / 2), (0.3, 0.3, RIDGE_Z - zb), yaw=rnd(-0.02, 0.02))
        for sx_ in (-1, 1):                                                       # rafters (top just under the shingles)
            a = Vector((WX, y, plane(0) - 0.17 / ca)); b_ = Vector((WX + sx_ * (EAVE_DX + 0.15), y, plane(EAVE_DX + 0.15) - 0.17 / ca))
            d = b_ - a; plank(bm, rv, (a + b_) / 2, (d.length, 0.2, 0.22), tilt=(0, math.atan2(-d.z, d.x)))
            p0 = Vector((WX + sx_ * 0.12, y, RIDGE_Z - 2.3)); p1 = Vector((WX + sx_ * 1.25, y, plane(1.25) - 0.3 / ca))   # knee brace
            d = p1 - p0; plank(bm, rv, (p0 + p1) / 2, (d.length, 0.16, 0.16), tilt=(0, math.atan2(-d.z, d.x)))
    plank(bm, rv, (WX, WY, plane(0) - 0.2), (0.24, 2 * ROOF_DY + 0.1, 0.26))      # ridge beam
    for sx_ in (-1, 1): plank(bm, rv, (WX + sx_ * (EAVE_DX - 0.3), WY, plane(EAVE_DX - 0.3) - 0.12 / ca), (0.18, 2 * ROOF_DY - 0.2, 0.16), tilt=(0, sx_ * ang))   # purlins
    o = new_obj("07_roof_frame", mesh_from_bm("roof_frame", bm, [M["wood_dark"]]), C["07_roof"]); add_rnd_attr(o.data, rv); box_uv(o, 1.0)
    o.modifiers.new("bv", 'BEVEL').width = 0.03
    # shingles: rows from eave up to ridge on both slopes, staggered, butts lifted
    bm = bmesh.new(); rv = []; slope_len = math.hypot(EAVE_DX + 0.45, 2.1 * (EAVE_DX + 0.45) / EAVE_DX)
    ang = math.atan2(2.1, EAVE_DX); nrow = int(slope_len / 0.3) + 1; sw = 0.46
    for sx_ in (-1, 1):
        for r_ in range(nrow):
            t = r_ * 0.3; along = slope_len - 0.25 - t                              # distance from ridge to the shingle centre
            if along < 0.2: along = 0.2
            cx = WX + sx_ * math.cos(ang) * along; cz = RIDGE_Z + 0.2 - math.sin(ang) * along + 0.03 * (nrow - r_) * 0 + 0.0
            ns = int(2 * ROOF_DY / sw) + 1; off = (r_ % 2) * sw * 0.5
            for i in range(ns):
                y = WY - ROOF_DY + off + i * sw + rnd(-0.03, 0.03)
                if y > WY + ROOF_DY + 0.1: continue
                w = sw * rnd(0.86, 0.97); L_ = 0.6 * rnd(0.93, 1.05)
                vs = bm_box(bm, (cx, y, cz), (L_, w, 0.06), 0, Euler((rnd(-0.03, 0.03), sx_ * (ang - 0.08) + rnd(-0.02, 0.02), rnd(-0.03, 0.03))))
                q = random.random(); rv.extend([q] * len(vs))
    # ridge cap boards
    for sx_ in (-1, 1):
        vs = bm_box(bm, (WX + sx_ * 0.17, WY, RIDGE_Z + 0.36), (0.42, 2 * ROOF_DY + 0.3, 0.07), 0, Euler((0, sx_ * ang, 0))); rv.extend([0.3] * len(vs))
    o = new_obj("07_roof_shingles", mesh_from_bm("shingles", bm, [M["shingle"]]), C["07_roof"]); add_rnd_attr(o.data, rv); box_uv(o, 1.0)
    o.modifiers.new("bv", 'BEVEL').width = 0.015
build_roof()
_rr = Matrix.Translation((WX, WY, 0)) @ Matrix.Rotation(math.radians(math.degrees(math.atan2(PD.y, PD.x)) + E("ROOFROT", "0")), 4, 'Z') @ Matrix.Translation((-WX, -WY, 0))
for o_ in C["07_roof"].objects: o_.matrix_world = _rr @ o_.matrix_world

# =============================================================== HOUSE: small mud-brick house, plank roof, vigas, door, glowing window
HW, HD, HH = E("HOUSEW", "7.6"), 5.2, E("HOUSEH", "4.4")
def build_house():
    random.seed(41); bm = bmesh.new(); z0 = gz(HX, HY) - 0.2; fy = HY - HD / 2; t = 0.5
    def seg(x0, x1, za, zb_, y=fy, d=t):
        bm_box(bm, (HX + (x0 + x1) / 2, y + d / 2, z0 + (za + zb_) / 2), (x1 - x0, d, zb_ - za))
    DX0, DX1, DZ = -2.2, -0.7, 3.0; WX0, WX1, WZ0, WZ1 = 1.0, 2.6, 1.75, 3.15
    seg(-HW / 2, DX0, 0, HH); seg(DX0, DX1, DZ, HH); seg(DX1, WX0, 0, HH); seg(WX0, WX1, 0, WZ0); seg(WX0, WX1, WZ1, HH); seg(WX1, HW / 2, 0, HH)
    bm_box(bm, (HX, HY + HD / 2 - t / 2, z0 + HH / 2), (HW, t, HH))
    for sx_ in (-1, 1): bm_box(bm, (HX + sx_ * (HW / 2 - t / 2), HY, z0 + HH / 2), (t, HD, HH))
    bm_box(bm, (HX, HY, z0 + HH + 0.15), (HW + 0.1, HD + 0.1, 0.3))             # parapet band
    bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=3, use_grid_fill=True)
    for v in bm.verts:                                                         # hand-plastered lumpy walls, slight inward lean
        p = v.co; v.co += Vector((noise.noise(p * 0.6), noise.noise(p * 0.6 + Vector((3, 1, 0))), 0)) * 0.06
        lean = (p.z - z0) / HH * 0.12
        v.co.x -= math.copysign(lean, p.x - HX) * ss(HW / 2 - 1, HW / 2, abs(p.x - HX))
    o = new_obj("03_house_walls", mesh_from_bm("house", bm, [M["mud"]]), C["03_house"])
    bv = o.modifiers.new("bv", 'BEVEL'); bv.width = 0.08; bv.segments = 3
    # interior back faces (dark warm), floor
    bm = bmesh.new(); bm_box(bm, (HX, HY, z0 + 0.05), (HW - 1.0, HD - 1.0, 0.1)); new_obj("03_house_floor", mesh_from_bm("hfloor", bm, [M["interior"]]), C["03_house"])
    # door (planks) + frame; window frame + mullions + glowing pane
    bm = bmesh.new(); rv = []
    for k in range(4):
        w = (DX1 - DX0) / 4; plank(bm, rv, (HX + DX0 + w * (k + 0.5), fy + 0.25, z0 + DZ / 2), (w - 0.03, 0.12, DZ - 0.05))
    for zz in (0.8, DZ - 0.7): plank(bm, rv, (HX + (DX0 + DX1) / 2, fy + 0.17, z0 + zz), (DX1 - DX0 - 0.15, 0.08, 0.22), mi=1)
    plank(bm, rv, (HX + (DX0 + DX1) / 2, fy - 0.04, z0 + DZ + 0.12), (DX1 - DX0 + 0.5, 0.2, 0.26), mi=1)       # lintel
    plank(bm, rv, (HX + (WX0 + WX1) / 2, fy - 0.04, z0 + WZ1 + 0.1), (WX1 - WX0 + 0.5, 0.22, 0.22), mi=1)
    plank(bm, rv, (HX + (WX0 + WX1) / 2, fy - 0.08, z0 + WZ0 - 0.07), (WX1 - WX0 + 0.4, 0.34, 0.14), mi=1)      # sill
    for xx in (WX0 + 0.06, WX1 - 0.06): plank(bm, rv, (HX + xx, fy + 0.1, z0 + (WZ0 + WZ1) / 2), (0.12, 0.2, WZ1 - WZ0), mi=1)
    plank(bm, rv, (HX + (WX0 + WX1) / 2, fy + 0.12, z0 + (WZ0 + WZ1) / 2), (0.08, 0.12, WZ1 - WZ0), mi=1)
    plank(bm, rv, (HX + (WX0 + WX1) / 2, fy + 0.12, z0 + (WZ0 + WZ1) / 2), (WX1 - WX0, 0.12, 0.08), mi=1)
    o = new_obj("03_house_wood", mesh_from_bm("hwood", bm, [M["wood_dark"], M["wood_dark"]]), C["03_house"]); add_rnd_attr(o.data, rv); box_uv(o, 1.0)
    o.modifiers.new("bv", 'BEVEL').width = 0.02
    bm = bmesh.new(); bm_box(bm, (HX + (WX0 + WX1) / 2, fy + 0.22, z0 + (WZ0 + WZ1) / 2), (WX1 - WX0, 0.03, WZ1 - WZ0))
    ow = new_obj("03_house_window", mesh_from_bm("hwin", bm, [M["window"]]), C["03_house"]); ow["light"] = 1.0
    global WIN_POS; WIN_POS = Vector((HX + (WX0 + WX1) / 2, fy, z0 + (WZ0 + WZ1) / 2))
    # roof: planks front->back, single pitch, overhang + round viga ends under the eave
    bm = bmesh.new(); rv = []; zf, zb_ = z0 + HH + 0.45, z0 + HH + 1.25; yf, yb = fy - 1.0, HY + HD / 2 + 0.6
    ang = math.atan2(zb_ - zf, yb - yf); L_ = math.hypot(zb_ - zf, yb - yf); x = HX - HW / 2 - 0.7
    plank(bm, rv, ((HX), (yf + yb) / 2, (zf + zb_) / 2 - 0.12), (HW + 1.3, L_, 0.1), tilt=(ang, 0), mi=1)        # sheathing under the shingles
    D_ = Vector((0, math.cos(ang), math.sin(ang))); RS = E("HSHROW", "0.34"); SW_ = E("HSHW", "0.5"); nrow_ = int(L_ / RS) + 1
    for r_ in range(nrow_):                                   # rows laid from the back (top) to the front eave so front butts overlap
        along = L_ - 0.35 - r_ * RS
        if along < 0.3: along = 0.3
        cen = Vector((0, yf, zf)) + D_ * along; off = (r_ % 2) * SW_ * 0.5 + rnd(-0.08, 0.08); x = HX - HW / 2 - 0.75 + off - SW_
        while x < HX + HW / 2 + 0.75:
            w = SW_ * rnd(0.82, 0.97); ln_ = 0.62 * rnd(0.92, 1.06)
            xc = max(HX - HW / 2 - 0.7 + w / 2, min(HX + HW / 2 + 0.7 - w / 2, x + w / 2))
            plank(bm, rv, (xc, cen.y, cen.z + 0.06), (w, ln_, 0.055), tilt=(ang - 0.07 + rnd(-0.025, 0.025), rnd(-0.03, 0.03)), yaw=rnd(-0.03, 0.03), mi=0); x += SW_
    for k in range(7):
        xx = HX - HW / 2 + 0.7 + k * (HW - 1.4) / 6; _vv = bm_beam(bm, (xx, fy + 0.3, z0 + HH - 0.25), (xx + rnd(-0.05, 0.05), fy - 0.75 - rnd(0, 0.15), z0 + HH - 0.25 + rnd(-0.05, 0.05)), 0.17, 1, seg=10); rv.extend([random.random()] * len(_vv))
    o = new_obj("03_house_roof", mesh_from_bm("hroof", bm, [M["shingle"], M["wood_dark"]]), C["03_house"]); add_rnd_attr(o.data, rv); box_uv(o, 1.0)
    o.modifiers.new("bv", 'BEVEL').width = 0.012
    # two terracotta pots by the wall
    bm = bmesh.new()
    for (px, py, s_) in ((HX - HW / 2 + 0.9, fy - 0.9, 1.0), (HX - HW / 2 + 2.0, fy - 0.7, 0.75)):
        prof = [(0.0, 0.0), (0.35, 0.0), (0.55, 0.25), (0.62, 0.6), (0.5, 0.95), (0.3, 1.1), (0.33, 1.22), (0.28, 1.24), (0.24, 1.12)]
        ring = []
        for (r_, h_) in prof:
            ring.append([bm.verts.new((px + r_ * s_ * math.cos(a), py + r_ * s_ * math.sin(a), gz(px, py) - 0.05 + h_ * s_)) for a in [j / 24 * 6.283 for j in range(24)]])
        for ra, rb in zip(ring, ring[1:]):
            for j in range(24): f = bm.faces.new((ra[j], ra[(j + 1) % 24], rb[(j + 1) % 24], rb[j])); f.smooth = True
    new_obj("03_house_pots", mesh_from_bm("pots", bm, [M["clay"]]), C["03_house"])
    # interior warm light behind the window
    ld = bpy.data.lights.new("house_inside", 'POINT'); ld.energy = E("INSIDE_W", "250"); ld.color = (1.0, 0.5, 0.15); ld.shadow_soft_size = 0.8
    lo = new_obj("03_house_light", ld, C["03_house"]); lo.location = (WIN_POS.x - 0.3, HY + 0.5, WIN_POS.z + 0.3)
    ld2 = bpy.data.lights.new("window_spill", 'AREA'); ld2.energy = E("SPILL_W", "18"); ld2.color = (1.0, 0.5, 0.15); ld2.size = 1.6
    lo2 = new_obj("03_window_spill", ld2, C["03_house"]); lo2.location = (WIN_POS.x, fy - 0.35, WIN_POS.z); lo2.rotation_euler = Euler((math.radians(-90), 0, 0)); ld2.spread = math.radians(70)
build_house()

# =============================================================== WATER: trough surface, stream from the spout, splash
def build_water():
    bm = bmesh.new(); bmesh.ops.create_grid(bm, x_segments=30, y_segments=12, size=1.0)
    for v in bm.verts: v.co = Vector((TX + v.co.x * (TL / 2 - 0.36), TY + v.co.y * (TW / 2 - 0.19), G0 + WATER_Z))
    M["water_trough"] = water_mat("water_trough", white=E("TWWHITE", "0.0"), rings=(SPLASH.x, SPLASH.y))
    _wb = M["water_trough"].node_tree.nodes["Principled BSDF"]; _wb.inputs["Base Color"].default_value = (*srgb(os.environ.get("TWBASE", "d8efe6")), 1)
    _wb.inputs["Roughness"].default_value = 0.015
    ow_ = new_obj("08_water_trough", mesh_from_bm("wtrough", bm, [M["water_trough"]]), C["08_water"]); ow_.visible_shadow = False
    # v2: what you see THROUGH the clear water - wet, darker wood floor tinted by depth + a few sunken pebbles and a leaf
    M["wet_floor"] = weathered("trough_floor_wet", os.environ.get("WF0", "6a5240"), os.environ.get("WF1", "c4a582"), warm=True); _N, _L, _b = nodes(M["wet_floor"])
    _mm = _N.new("ShaderNodeMix"); _mm.data_type = 'RGBA'; _mm.blend_type = 'MULTIPLY'; _mm.inputs[0].default_value = 1.0
    _src = _b.inputs["Base Color"].links[0].from_socket; _L.new(_src, _mm.inputs[6]); _mm.inputs[7].default_value = (*srgb(os.environ.get("DEEPC", "a2c6d6")), 1)
    _L.new(_mm.outputs[2], _b.inputs["Base Color"]); _b.inputs["Roughness"].default_value = 0.6
    bm = bmesh.new(); rv = []
    plank(bm, rv, (TX, TY, G0 + 0.455), (TL - 0.75, TW - 0.4, 0.03))
    zl0, zl1 = G0 + 0.46, G0 + WATER_Z - 0.01                                    # wet liner on the inner walls below the water line
    for sy_ in (-1, 1): plank(bm, rv, (TX, TY + sy_ * (TW / 2 - 0.195), (zl0 + zl1) / 2), (TL - 0.62, 0.02, zl1 - zl0))
    for sx_ in (-1, 1): plank(bm, rv, (TX + sx_ * (TL / 2 - 0.345), TY, (zl0 + zl1) / 2), (0.02, TW - 0.4, zl1 - zl0))
    of_ = new_obj("08_trough_floor_wet", mesh_from_bm("tfloor", bm, [M["wet_floor"]]), C["08_water"]); add_rnd_attr(of_.data, rv); box_uv(of_, 1.0)
    random.seed(61); bm = bmesh.new(); rv2 = []
    for k in range(int(E("NSUNK", "9"))):
        x = TX + rnd(-TL / 2 + 0.7, TL / 2 - 0.7); y = TY + rnd(-TW / 2 + 0.4, TW / 2 - 0.4); r = rnd(0.07, 0.16)
        vs = rock_blob(bm, (x, y, G0 + 0.47 + r * 0.3), r, rnd(0.45, 0.65), seed=k * 2.3 + 40); rv2.extend([random.random()] * len(vs))
    op_ = new_obj("08_sunken_pebbles", mesh_from_bm("sunk", bm, [M["pebble"]]), C["08_water"]); add_rnd_attr(op_.data, rv2)
    # the low sun leaves the trough bed in full shadow: give the bed + sunken pebbles a faint self-glow of their own tint
    # (stand-in for light scattered in the water; noise-free, unlike a light-linked fill which sparkled at our sample counts)
    for m_ in (M["wet_floor"],):
        _N, _L, _b = nodes(m_); _L.new(_b.inputs["Base Color"].links[0].from_socket, _b.inputs["Emission Color"]); _b.inputs["Emission Strength"].default_value = E("UWGLOW", "1.1")
    # water surface: clear (transparent, unrefracted -> clean) when looked into, glossy reflective at grazing angles, faint aqua tint
    wm_ = M["water_trough"]; N, L, b = nodes(wm_); out = N["Material Output"]
    b.inputs["Transmission Weight"].default_value = 0.0; b.inputs["Base Color"].default_value = (*srgb(os.environ.get("TWDEEP", "1b3d48")), 1); b.inputs["Roughness"].default_value = 0.02
    b.inputs["Specular IOR Level"].default_value = 1.0; b.inputs["IOR"].default_value = 1.33
    tr = N.new("ShaderNodeBsdfTransparent"); tr.inputs["Color"].default_value = (*srgb(os.environ.get("TWTINT", "dcedf3")), 1)
    lw = N.new("ShaderNodeLayerWeight"); lw.inputs["Blend"].default_value = E("TWBLEND", "0.45")
    mr = N.new("ShaderNodeMapRange"); mr.inputs["To Min"].default_value = E("TWCLR0", "0.16"); mr.inputs["To Max"].default_value = E("TWCLR1", "0.72"); L.new(lw.outputs["Facing"], mr.inputs["Value"])
    mr2 = N.new("ShaderNodeMath"); mr2.operation = 'SUBTRACT'; mr2.inputs[0].default_value = 1.0; L.new(mr.outputs[0], mr2.inputs[1])
    ms = N.new("ShaderNodeMixShader"); L.new(mr2.outputs[0], ms.inputs[0]); L.new(b.outputs[0], ms.inputs[1]); L.new(tr.outputs[0], ms.inputs[2])
    for l_ in list(out.inputs["Surface"].links): L.remove(l_)
    L.new(ms.outputs[0], out.inputs["Surface"])
    # stream: ballistic arc from the spout mouth to the splash point, gently wobbling tube
    p0 = SPOUT_TIP; p1 = SPLASH + Vector((0, 0, 0.02)); v0 = SPOUT_DIR
    pts = []; n = 26
    for i in range(n + 1):
        t = i / n; h = (p0 - (p1 * 1)).z
        p = p0.lerp(Vector((p1.x, p1.y, p0.z)), t ** 0.9) + Vector((0, 0, -(p0.z - p1.z) * t ** 1.55))
        pts.append(p)
    bm = bmesh.new(); rings = []
    for i, p in enumerate(pts):
        t = i / n; T = (pts[min(i + 1, n)] - pts[max(i - 1, 0)]).normalized()
        X = Vector((0, 0, 1)).cross(T); X = X.normalized() if X.length > 1e-4 else Vector((1, 0, 0)); Y = T.cross(X).normalized()
        r = E("STREAMR", "0.165") * (1 - 0.22 * t) * (1 + 0.25 * ss(0.85, 1.0, t))
        ring = []
        for j in range(14):
            a = j / 14 * 6.283; w = 1 + 0.12 * noise.noise(Vector((t * 9, a, 2.0))) + 0.05 * math.sin(a * 3 + t * 20)
            ring.append(bm.verts.new(p + (X * math.cos(a) + Y * math.sin(a)) * r * w))
        rings.append(ring)
    for ra, rb in zip(rings, rings[1:]):
        for j in range(14): f = bm.faces.new((ra[j], ra[(j + 1) % 14], rb[(j + 1) % 14], rb[j])); f.smooth = True
    bm.faces.new(rings[0][::-1]); bm.faces.new(rings[-1])
    new_obj("08_water_stream", mesh_from_bm("stream", bm, [M["water_stream"]]), C["08_water"])
    # splash crown droplets + foam ring + ripple tori
    bm = bmesh.new(); random.seed(51)
    for k in range(14):
        a = k / 14 * 6.283 + rnd(-0.2, 0.2); rr = rnd(0.16, 0.32); hh = rnd(0.05, 0.3)
        bm_sphere(bm, SPLASH + Vector((math.cos(a) * rr, math.sin(a) * rr, hh)), rnd(0.03, 0.06), 0, sub=2, sc_=(1, 1, 1.3))
    for k in range(9):
        a = rnd(0, 6.283); rr = rnd(0.35, 0.8); hh = rnd(0.2, 0.7)
        bm_sphere(bm, SPLASH + Vector((math.cos(a) * rr, math.sin(a) * rr * 0.7, hh)), rnd(0.025, 0.045), 0, sub=2)
    for rr in (0.45, 0.9, 1.4):
        res = bmesh.ops.create_circle(bm, cap_ends=False, segments=40, radius=rr)
        for v in res["verts"]: v.co += SPLASH + Vector((0, 0, 0.005))
    # v2: splash crown - short tapered jets thrown up and out around the impact + extra flying droplets
    random.seed(57)
    for k in range(int(E("NCROWN", "18"))):
        a = k / 18 * 6.283 + rnd(-0.12, 0.12); r0 = rnd(0.14, 0.22); h_ = rnd(0.18, 0.5); out_ = rnd(0.12, 0.3)
        p0 = SPLASH + Vector((math.cos(a) * r0, math.sin(a) * r0, 0.0)); p1 = p0 + Vector((math.cos(a) * out_ * 0.5, math.sin(a) * out_ * 0.5, h_ * 0.7)); p2 = p0 + Vector((math.cos(a) * out_, math.sin(a) * out_, h_))
        bm_tube(bm, [p0, p1, p2], [0.05, 0.03, 0.016], 0, seg=8, n_per=3)
        bm_sphere(bm, p2 + Vector((math.cos(a) * 0.06, math.sin(a) * 0.06, 0.07)), rnd(0.022, 0.04), 0, sub=2)
    for k in range(14):
        a = rnd(0, 6.283); rr = rnd(0.3, 0.95); hh = rnd(0.15, 0.85)
        bm_sphere(bm, SPLASH + Vector((math.cos(a) * rr, math.sin(a) * rr * 0.8, hh)), rnd(0.02, 0.045), 0, sub=2)
    bm_sphere(bm, SPLASH + Vector((0, 0, 0.03)), 0.26, 0, sub=3, sc_=(1, 1, 0.35))        # impact dome
    o = new_obj("08_splash", mesh_from_bm("splash", bm, [M["water_stream"]]), C["08_water"])
    bm = bmesh.new(); bmesh.ops.create_circle(bm, cap_ends=True, segments=32, radius=E("FOAMR", "0.55")); bmesh.ops.translate(bm, vec=SPLASH + Vector((0, 0, 0.012)), verts=bm.verts[:])
    M["foam2"] = bpy.data.materials.new("foam_ring"); M["foam2"].use_nodes = True; N, L, b = nodes(M["foam2"])
    tc = N.new("ShaderNodeTexCoord"); nz = N.new("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = 18; L.new(tc.outputs["Object"], nz.inputs["Vector"])
    mr = N.new("ShaderNodeMapRange"); mr.inputs["From Min"].default_value = 0.5; mr.inputs["From Max"].default_value = 0.6; L.new(nz.outputs["Fac"], mr.inputs["Value"])
    b.inputs["Base Color"].default_value = (0.95, 0.97, 1.0, 1); b.inputs["Roughness"].default_value = 0.4; L.new(mr.outputs[0], b.inputs["Alpha"])
    new_obj("08_foam", mesh_from_bm("foam", bm, [M["foam2"]]), C["08_water"])
    # ripples as thin tori on the surface
    bm = bmesh.new()
    for rr in (0.5, 0.95, 1.45):
        res = bmesh.ops.create_cone(bm, cap_ends=False, segments=48, radius1=rr, radius2=rr, depth=0.01)
    bm.free()
build_water()
GRASS_SPOTS = [(-1.6, -5.2, 0.8), (3.6, -4.4, 0.6), (6.8, -6.2, 0.9), (-4.6, -3.6, 0.7), (0.8, -7.2, 0.5), (-7.5, -3.0, 0.9), (8.6, 3.2, 1.1), (-9.5, 4.5, 1.2), (4.0, -6.5, 0.7), (-3.2, -6.0, 0.6), (9.5, -2.5, 0.8), (-6.0, 8.0, 1.0), (7.5, 8.5, 1.1), (-1.5, 6.8, 0.6), (11, 6, 1.3), (-11, 0.5, 1.2)]
MOSS_SPOTS = [(-3.0, -7.6, 0.45), (5.4, -8.0, 0.5), (-8.6, -1.2, 0.55), (7.2, -4.5, 0.45), (-5.0, 6.4, 0.5), (9.2, 5.4, 0.6), (-10.5, 7.5, 0.7), (2.0, -8.5, 0.5)]
GRASS_SPOTS += [(-2.9, -2.9, 0.75), (5.2, -2.7, 0.65), (-4.2, 1.2, 0.8), (7.4, -0.8, 0.85), (-1.0, -4.2, 0.55), (2.6, -3.6, 0.5)]   # v2: a few more dry tufts near the props
make_grass(GRASS_SPOTS); make_moss(MOSS_SPOTS)
scatter_pebbles(int(E("NPEB", "60")), 0.06, 0.32, ((-13, 13), (-10, 10)), 77)

# =============================================================== CHIBI COW (same recipe as our chibi tabby cat: metaball body/head,
# per-vertex painted fur colours, sheen+subsurface fur material, big glossy eyes with 2 catchlights, eyelid caps for sad/closed)
COWS = E("COWS", "1.0")
def S(v): return Vector(v) * COWS
COW_TAN, COW_DARK, COW_CREAM, COW_WHITE = srgb(os.environ.get("COWC", "c4844e")), srgb("8e5432"), srgb("f0d6b0"), srgb("f3ebdf")
COW_MUZ, COW_HOOF = srgb("efbfae"), srgb("4a3428")
def fur_mat(name):
    m = bpy.data.materials.new(name); m.use_nodes = True; N, L, b = nodes(m)
    at = N.new("ShaderNodeAttribute"); at.attribute_name = "fur"
    tc = N.new("ShaderNodeTexCoord"); nz = N.new("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = 30.0; nz.inputs["Detail"].default_value = 3.0
    L.new(tc.outputs["Object"], nz.inputs["Vector"])
    mr = N.new("ShaderNodeMapRange"); mr.inputs["To Min"].default_value = 0.92; mr.inputs["To Max"].default_value = 1.05; L.new(nz.outputs["Fac"], mr.inputs["Value"])
    mu = N.new("ShaderNodeVectorMath"); mu.operation = 'SCALE'; L.new(at.outputs["Color"], mu.inputs[0]); L.new(mr.outputs[0], mu.inputs["Scale"])
    L.new(mu.outputs[0], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.62; b.inputs["Specular IOR Level"].default_value = 0.3
    b.inputs["Sheen Weight"].default_value = E("COWSHEEN", "0.3"); b.inputs["Sheen Roughness"].default_value = 0.45; b.inputs["Sheen Tint"].default_value = (1.0, 0.75, 0.5, 1)
    b.inputs["Subsurface Weight"].default_value = 0.12; b.inputs["Subsurface Radius"].default_value = (1.0, 0.45, 0.25); b.inputs["Subsurface Scale"].default_value = 0.08
    nz2 = N.new("ShaderNodeTexNoise"); nz2.inputs["Scale"].default_value = 90.0; nz2.inputs["Detail"].default_value = 2.0; L.new(tc.outputs["Object"], nz2.inputs["Vector"])
    bp = N.new("ShaderNodeBump"); bp.inputs["Strength"].default_value = 0.12; bp.inputs["Distance"].default_value = 0.01
    L.new(nz2.outputs["Fac"], bp.inputs["Height"]); L.new(bp.outputs[0], b.inputs["Normal"])
    return m
M["cowfur"] = fur_mat("cow_fur")
M["cowpink"] = flat("cow_ear_pink", "eba3a0", 0.55); _eb = M["cowpink"].node_tree.nodes["Principled BSDF"]
_eb.inputs["Sheen Weight"].default_value = 0.5; _eb.inputs["Subsurface Weight"].default_value = 0.3; _eb.inputs["Subsurface Radius"].default_value = (1.0, 0.3, 0.2); _eb.inputs["Subsurface Scale"].default_value = 0.05
M["nostril"] = flat("cow_nostril", "7a3c3c", 0.4, coat=0.3)
M["horn"] = noise_mat("cow_horn", "e9dcc0", "f7efdc", scale=4, rough=0.35, stretch=(1, 1, 3)); M["horn"].node_tree.nodes["Principled BSDF"].inputs["Coat Weight"].default_value = 0.3
M["glint"] = M.get("glint")
M["eyeglint"] = flat("cow_eye_glint", "ffffff", 0.2); _gb = M["eyeglint"].node_tree.nodes["Principled BSDF"]
_gb.inputs["Emission Color"].default_value = (1, 1, 1, 1); _gb.inputs["Emission Strength"].default_value = E("EGLINT", "5.0")
M["tear"] = flat("tear", "d8eeff", 0.04, coat=1.0); M["tear"].node_tree.nodes["Principled BSDF"].inputs["Transmission Weight"].default_value = 0.35
EYE_EXT = (E("EYEW", "0.32"), 0.16, E("EYEH", "0.37"))
def eye_mat(name):
    m = bpy.data.materials.new(name); m.use_nodes = True; N, L, b = nodes(m)
    tc = N.new("ShaderNodeTexCoord"); sp = N.new("ShaderNodeSeparateXYZ"); L.new(tc.outputs["Object"], sp.inputs[0])
    dx = N.new("ShaderNodeMath"); dx.operation = 'DIVIDE'; L.new(sp.outputs["X"], dx.inputs[0]); dx.inputs[1].default_value = EYE_EXT[0] * COWS
    dz = N.new("ShaderNodeMath"); dz.operation = 'DIVIDE'; L.new(sp.outputs["Z"], dz.inputs[0]); dz.inputs[1].default_value = EYE_EXT[2] * COWS
    dz2 = N.new("ShaderNodeMath"); dz2.operation = 'ADD'; L.new(dz.outputs[0], dz2.inputs[0]); dz2.inputs[1].default_value = 0.06    # iris sits a touch low (cute)
    cx = N.new("ShaderNodeCombineXYZ"); L.new(dx.outputs[0], cx.inputs["X"]); L.new(dz2.outputs[0], cx.inputs["Y"])
    ln = N.new("ShaderNodeVectorMath"); ln.operation = 'LENGTH'; L.new(cx.outputs[0], ln.inputs[0])
    cr = N.new("ShaderNodeValToRGB"); e = cr.color_ramp.elements
    e[0].position = 0.0; e[0].color = (*srgb("050303"), 1); e[1].position = 0.95; e[1].color = (*srgb("0a0605"), 1)
    e.new(0.36).color = (*srgb("070404"), 1); e.new(0.44).color = (*srgb("4a2612"), 1); e.new(0.6).color = (*srgb("7a4a22"), 1); e.new(0.74).color = (*srgb("1c0e08"), 1)
    L.new(ln.outputs["Value"], cr.inputs[0]); L.new(cr.outputs[0], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.12; b.inputs["Coat Weight"].default_value = 1.0; b.inputs["Coat Roughness"].default_value = 0.03; b.inputs["Specular IOR Level"].default_value = 0.7
    return m
M["coweye"] = eye_mat("cow_eye")

def mball_mesh(name, elems, res=0.03, thresh=0.6):
    mb = bpy.data.metaballs.new(name + "MB"); mb.resolution = res * COWS; mb.render_resolution = res * COWS; mb.threshold = thresh
    for el in elems:
        e = mb.elements.new(); e.type = 'ELLIPSOID'; e.co = S(el[0]); e.radius = 1.0; e.stiffness = 2.0
        sz = S(el[1]) / 0.575; e.size_x, e.size_y, e.size_z = sz.x, sz.y, sz.z
        if len(el) > 2: e.rotation = el[2].to_quaternion()
    o = bpy.data.objects.new("mbtmp" + name, mb); sc.collection.objects.link(o); bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get(); me = bpy.data.meshes.new_from_object(o.evaluated_get(dg))
    bpy.data.objects.remove(o); bpy.data.metaballs.remove(mb); me.name = name; return me
def paint(me, fn, name="fur"):
    vals = []
    for v in me.vertices: vals.extend((*fn(v.co / COWS), 1.0))
    a = me.color_attributes.new(name, 'FLOAT_COLOR', 'POINT'); a.data.foreach_set("color", vals)
def cmix(a, b, t): return tuple(a[i] + (b[i] - a[i]) * t for i in range(3))
def nz3(p, s, o=0.0): return noise.noise(Vector((p[0] * s + o, p[1] * s + o * 0.7, p[2] * s - o * 0.3)))

# ---------------- body (origin on the ground under the barrel, front = -Y)
BODY_EL = [((0, 0.35, 1.72), (1.08, 1.5, 0.92)),                  # barrel
           ((0, -0.6, 1.78), (0.9, 0.72, 0.85)),                    # chest
           ((0, 1.3, 1.82), (1.0, 0.75, 0.84)),                     # rump
           ((0, -1.05, 2.2), (0.62, 0.55, 0.62)),                   # neck
           ((-0.52, -0.72, 0.62), (0.31, 0.31, 0.64)), ((0.52, -0.72, 0.62), (0.31, 0.31, 0.64)),      # front legs
           ((-0.56, 1.32, 0.62), (0.33, 0.33, 0.64)), ((0.56, 1.32, 0.62), (0.33, 0.33, 0.64))]        # hind legs
me_body = mball_mesh("cow_body", BODY_EL)
for v in me_body.vertices:
    if v.co.z < 0.02 * COWS: v.co.z = 0.0
def body_col(p):
    x, y, z = p; c = COW_TAN
    c = cmix(c, cmix(COW_TAN, COW_DARK, 0.5), 0.5 * ss(1.6, 2.6, z) * ss(-0.5, 0.8, y))                # darker back line
    belly = ss(1.25, 0.9, z + 0.12 * nz3(p, 2, 1.0)) * ss(0.7, 0.95, z) * (1 - ss(0.75, 1.0, abs(x)))
    c = cmix(c, COW_CREAM, 0.85 * belly)
    sock = ss(0.62, 0.42, z + 0.05 * nz3(p, 6, 2.0)); c = cmix(c, COW_WHITE, sock)                         # white socks
    c = cmix(c, COW_HOOF, ss(0.27, 0.2, z))                                                             # hooves
    # two soft cream patches on the flanks
    for (px, py, pz, r) in ((1.0, 0.6, 1.75, 0.5), (-1.0, 0.0, 1.6, 0.42)):
        d = math.sqrt((x - px) ** 2 * 0.6 + (y - py) ** 2 + (z - pz) ** 2) + 0.15 * nz3(p, 3, px)
        c = cmix(c, COW_CREAM, 0.9 * ss(r, r - 0.12, d))
    return c
paint(me_body, body_col); me_body.materials.append(M["cowfur"]); smooth_all(me_body)
o_cow = new_obj("09_cow", me_body, C["09_cow"])

# ---------------- head (pivot at the neck)
PIVH = Vector((0, -1.2, 2.35))
HEAD_EL = [((0, -1.85, 3.08), (1.05, 0.9, 0.92)),                 # cranium (big chibi head)
           ((0, -2.52, 2.36), (0.84, 0.62, 0.56)),                 # muzzle
           ((-0.52, -2.08, 2.72), (0.5, 0.5, 0.46)), ((0.52, -2.08, 2.72), (0.5, 0.5, 0.46))]     # cheeks
me_head = mball_mesh("cow_head", HEAD_EL, res=E("HEADRES", "0.02"))
def head_col(p):
    x, y, z = p.x, p.y, p.z; c = COW_TAN
    c = cmix(c, cmix(COW_TAN, COW_DARK, 0.4), 0.5 * ss(3.4, 3.95, z))
    d = (x / 0.86) ** 2 + ((y + 2.62) / 0.62) ** 2 + ((z - 2.33) / 0.6) ** 2                         # pink-cream muzzle
    c = cmix(c, COW_MUZ, 1 - ss(0.8, 1.05, d + 0.05 * nz3(p, 8, 1.0)))
    bl = (x / (0.12 + 0.13 * ss(3.45, 3.85, z))) ** 2 + ((z - 3.68) / 0.3) ** 2                       # white forehead blaze
    if y < -1.9: c = cmix(c, COW_WHITE, (1 - ss(0.55, 1.25, bl + 0.06 * nz3(p, 7, 2.0))) * ss(-1.9, -2.1, y))
    return c
paint(me_head, head_col); me_head.materials.append(M["cowfur"]); smooth_all(me_head)
_hbvh = BVHTree.FromPolygons([v.co.copy() for v in me_head.vertices], [tuple(p.vertices) for p in me_head.polygons])
def head_hit(x, z, d=Vector((0, 1, 0)), y0=-6.0):
    h = _hbvh.ray_cast(S((x, y0, z)), d); return (h[0] / COWS, Vector(h[1])) if h[0] is not None else (None, None)
me_head.transform(Matrix.Translation(-S(PIVH)))
o_head = new_obj("09_cow_head", me_head, C["09_cow"]); o_head.parent = o_cow; o_head.location = S(PIVH)
def child(o_, parent, loc_world_design):
    o_.parent = parent; o_.location = S(loc_world_design) - S(PIVH); return o_

# ---------------- eyes (each its own object in its eye frame: X right, Y into the head, Z up) + catchlights + lids
EYE_X, EYE_Z = E("EYEX", "0.47"), E("EYEZ", "3.22")
EYES = []; LOWLIDS = []; BACKLIDS = []
for sx in (-1, 1):
    hp, hn = head_hit(sx * EYE_X, EYE_Z)
    fwd = (Vector((0, -1, 0)) * 0.7 + hn * 0.3).normalized()
    Xa = Vector((0, 0, 1)).cross(fwd).normalized(); Za = fwd.cross(Xa).normalized()
    R = Matrix((Xa, -fwd, Za)).transposed(); c = hp - fwd * 0.06
    bm = bmesh.new(); res = bmesh.ops.create_uvsphere(bm, u_segments=32, v_segments=20, radius=1.0)
    bmesh.ops.transform(bm, matrix=Matrix.Diagonal((EYE_EXT[0] * COWS, EYE_EXT[1] * COWS, EYE_EXT[2] * COWS, 1)), verts=res["verts"])
    for f in bm.faces: f.smooth = True
    for (gx, gz_, gr) in ((-0.3, E("GLZ", "0.1"), 0.075), (0.3, -0.38, 0.036)):
        lp = Vector((gx * EYE_EXT[0], 0, gz_ * EYE_EXT[2])); ly = -EYE_EXT[1] * math.sqrt(max(0.0, 1 - gx * gx - gz_ * gz_)) - 0.006
        r2 = bmesh.ops.create_uvsphere(bm, u_segments=12, v_segments=8, radius=1.0)
        bmesh.ops.transform(bm, matrix=Matrix.Translation(S((lp.x, ly, lp.z))) @ Matrix.Diagonal((gr * COWS, gr * 0.3 * COWS, gr * COWS, 1)), verts=r2["verts"])
        for f in {f for v in r2["verts"] for f in v.link_faces}: f.material_index = 1; f.smooth = True
    o_e = new_obj("09_cow_eye_" + ("l" if sx < 0 else "r"), mesh_from_bm("cow_eye", bm, [M["coweye"], M["eyeglint"]]), C["09_cow"])
    o_e.parent = o_head; o_e.rotation_mode = 'QUATERNION'; o_e.rotation_quaternion = R.to_quaternion(); o_e.location = S(c) - S(PIVH)
    # lid: upper dome cap slightly bigger than the eye, hinged on the eye's X axis
    bm = bmesh.new(); res = bmesh.ops.create_uvsphere(bm, u_segments=32, v_segments=16, radius=1.0)
    for v in res["verts"]:
        if v.co.z < 0.04: v.co.z = 0.04
    bmesh.ops.transform(bm, matrix=Matrix.Diagonal(((EYE_EXT[0] + 0.045) * COWS, (EYE_EXT[1] + 0.07) * COWS, (EYE_EXT[2] + 0.055) * COWS, 1)), verts=bm.verts[:])
    for f in bm.faces: f.smooth = True
    # dark lash line along the visible (front) half of the lid's cut edge
    rx_, ry_, rz_ = (EYE_EXT[0] + 0.045) * COWS, (EYE_EXT[1] + 0.07) * COWS, 0.04 * (EYE_EXT[2] + 0.055) * COWS
    lp_ = [Vector((rx_ * math.cos(a), ry_ * math.sin(a) - 0.004 * COWS, rz_)) for a in [math.pi + 0.18 + k * (math.pi - 0.36) / 16 for k in range(17)]]
    _lr = E("LASHR", "0.02") * COWS
    bm_tube(bm, lp_, lambda t: _lr * (0.55 + 0.45 * math.sin(math.pi * t) ** 0.5), 1, seg=10, n_per=4)      # v2: one smooth swept lash line, tapered ends
    me_ = mesh_from_bm("cow_lid", bm, [M["cowfur"], M["nostril"] if False else M.setdefault("lash", flat("cow_lash", "2a1810", 0.5))])
    me_.color_attributes.new("fur", 'FLOAT_COLOR', 'POINT').data.foreach_set("color", [*cmix(COW_TAN, COW_DARK, 0.55), 1.0] * len(me_.vertices))
    o_l = new_obj("09_cow_lid_" + ("l" if sx < 0 else "r"), me_, C["09_cow"]); o_l.parent = o_e; o_l.rotation_mode = 'XYZ'
    bm2 = bmesh.new(); r2_ = bmesh.ops.create_uvsphere(bm2, u_segments=32, v_segments=16, radius=1.0)       # lower lid (closed/happy pose only)
    for v in r2_["verts"]:
        if v.co.z > -0.04: v.co.z = -0.04
    bmesh.ops.transform(bm2, matrix=Matrix.Diagonal(((EYE_EXT[0] + 0.04) * COWS, (EYE_EXT[1] + 0.06) * COWS, (EYE_EXT[2] + 0.05) * COWS, 1)), verts=bm2.verts[:])
    for f in bm2.faces: f.smooth = True
    me2_ = mesh_from_bm("cow_lid_low", bm2, [M["cowfur"]])
    me2_.color_attributes.new("fur", 'FLOAT_COLOR', 'POINT').data.foreach_set("color", [*cmix(COW_TAN, COW_CREAM, 0.15), 1.0] * len(me2_.vertices))
    o_l2 = new_obj("09_cow_lidlow_" + ("l" if sx < 0 else "r"), me2_, C["09_cow"]); o_l2.parent = o_e; o_l2.rotation_mode = 'XYZ'
    LOWLIDS.append(o_l2)
    me3_ = me_.copy(); o_l3 = new_obj("09_cow_lidback_" + ("l" if sx < 0 else "r"), me3_, C["09_cow"]); o_l3.parent = o_e; o_l3.rotation_mode = 'XYZ'
    o_l3.data = me3_; BACKLIDS.append(o_l3)
    EYES.append((o_e, o_l, sx, c, R, fwd))

# ---------------- nostrils + little mouth
bm = bmesh.new()
for sx in (-1, 1):
    p_, n_ = head_hit(sx * 0.3, 2.42)
    X_ = Vector((0, 0, 1)).cross(-n_).normalized(); Z_ = (-n_).cross(X_).normalized()
    vs = bm_sphere(bm, (0, 0, 0), 1.0, 0, sub=2)
    bmesh.ops.transform(bm, matrix=Matrix.Translation(S(p_ - n_ * 0.02)) @ basis(X_, -n_, Z_) @ Matrix.Diagonal((0.12 * COWS, 0.05 * COWS, 0.075 * COWS, 1)) @ Matrix.Rotation(sx * 0.5, 4, 'Y'), verts=vs)
mpts = []
for k in range(15):
    xx = -0.2 + k * 0.4 / 14; zz = 2.13 + 0.06 * (1 - (xx / 0.2) ** 2) * (-1 if os.environ.get("SMILE", "0") == "1" else 1) * 0.7
    p_, n_ = head_hit(xx, zz); mpts.append(p_ + n_ * 0.005 if p_ is not None else None)
mpts = [m_ for m_ in mpts if m_ is not None]
bm_tube(bm, [S(m_) for m_ in mpts[::2]], lambda t: 0.022 * COWS * (0.6 + 0.4 * math.sin(math.pi * t) ** 0.5), 0, seg=10, n_per=4)
o_face = new_obj("09_cow_face", mesh_from_bm("cow_face", bm, [M["nostril"]]), C["09_cow"]); o_face.parent = o_head
for v in o_face.data.vertices: v.co -= S(PIVH)

# ---------------- horns (small cream nubs), forelock tuft, ears
bm = bmesh.new()
for sx in (-1, 1):
    pts = [Vector((sx * 0.55, -1.72, 3.72)), Vector((sx * 0.74, -1.7, 4.02)), Vector((sx * 0.86, -1.64, 4.26)), Vector((sx * 0.9, -1.58, 4.4))]
    rr = [0.16, 0.13, 0.09, 0.05]
    bm_tube(bm, [S(p_) for p_ in pts], [r_ * COWS for r_ in rr], 0, seg=18, n_per=8, cap0=False)       # v2: one smooth tapered horn, no beaded joints
o_horn = new_obj("09_cow_horns", mesh_from_bm("cow_horns", bm, [M["horn"]]), C["09_cow"]); o_horn.parent = o_head
for v in o_horn.data.vertices: v.co -= S(PIVH)
# v2: small fur tuft = a cluster of soft tapered locks curling forward (round 1 metaball patch read as a heart)
bm = bmesh.new(); random.seed(91)
_top = _hbvh.ray_cast(S((0, -1.95, 6.0)), Vector((0, 0, -1)))[0] / COWS
for k in range(int(E("TUFTN", "9"))):
    a = k * 2.39996; rad = 0.12 * math.sqrt((k + 0.5) / 9)
    bx, by = math.cos(a) * rad, math.sin(a) * rad * 0.8
    hb = _hbvh.ray_cast(S((bx, _top.y + by, 6.0)), Vector((0, 0, -1)))[0] / COWS - Vector((0, 0, 0.035))
    outw = Vector((bx, by * 0.6, 0)) * 1.3; Lk = rnd(0.85, 1.15) * E("TUFTL", "1.0")
    pts_ = [hb, hb + Vector((0, 0, 0.13 * Lk)) + outw * 0.25, hb + Vector((0, -0.07, 0.24 * Lk)) + outw * 0.55, hb + Vector((0, -0.18, 0.27 * Lk)) + outw * 0.75, hb + Vector((0, -0.25, 0.2 * Lk)) + outw * 0.85]
    bm_tube(bm, [S(p_) for p_ in pts_], [0.095 * COWS, 0.082 * COWS, 0.062 * COWS, 0.036 * COWS, 0.012 * COWS], 0, seg=10, n_per=4, cap0=False)
me_t = mesh_from_bm("cow_tuft", bm, [M["cowfur"]]); paint(me_t, lambda p: cmix(COW_TAN, COW_DARK, 0.25 + 0.25 * ss(3.9, 4.25, p.z)))
me_t.transform(Matrix.Translation(-S(PIVH))); o_tuft = new_obj("09_cow_tuft", me_t, C["09_cow"]); o_tuft.parent = o_head
EARS = []
for sx in (-1, 1):
    bm = bmesh.new()
    def ear_loft(r0, h0, dy, fy, z0, mi):
        rings_ = []
        for k in range(9):
            hh = k / 8; rr = r0 * math.sin(math.pi * (0.12 + 0.88 * hh)) ** 0.7 * (1 - 0.35 * hh) + 0.01
            rings_.append([bm.verts.new((rr * math.cos(a) * COWS, (dy + rr * fy * math.sin(a)) * COWS, (z0 + hh * h0) * COWS)) for a in [j / 20 * 2 * math.pi for j in range(20)]])
        for ra, rb in zip(rings_, rings_[1:]):
            for j in range(20): f = bm.faces.new((ra[j], ra[(j + 1) % 20], rb[(j + 1) % 20], rb[j])); f.material_index = mi; f.smooth = True
        f = bm.faces.new(rings_[0][::-1]); f.material_index = mi
        tip = bm.verts.new((0, dy * COWS, (z0 + h0 + 0.02) * COWS))
        for j in range(20): f = bm.faces.new((rings_[-1][j], rings_[-1][(j + 1) % 20], tip)); f.material_index = mi; f.smooth = True
    ear_loft(0.3, 0.82, 0.0, 0.4, 0.0, 0)
    ear_loft(0.22, 0.62, -0.07, 0.15, 0.08, 1)
    me_ = mesh_from_bm("cow_ear", bm, [M["cowfur"], M["cowpink"]])
    me_.color_attributes.new("fur", 'FLOAT_COLOR', 'POINT').data.foreach_set("color", [*cmix(COW_TAN, COW_DARK, 0.2), 1.0] * len(me_.vertices))
    o_e = new_obj("09_cow_ear_" + ("l" if sx < 0 else "r"), me_, C["09_cow"]); o_e.parent = o_head
    s_ = o_e.modifiers.new("sub", 'SUBSURF'); s_.levels = s_.render_levels = 1
    o_e.location = S((sx * 0.95, -1.6, 3.42)) - S(PIVH); EARS.append((o_e, sx))
# ---------------- tail with a tuft
bm = bmesh.new(); tp = [Vector(p) for p in ((0, 2.0, 2.3), (0.05, 2.32, 2.05), (0.14, 2.45, 1.6), (0.2, 2.42, 1.15))]
bm_tube(bm, [S(p_) for p_ in tp], [0.08 * COWS, 0.075 * COWS, 0.07 * COWS, 0.07 * COWS], 0, seg=12, n_per=6)
me_tl = mesh_from_bm("cow_tail", bm, [M["cowfur"]]); paint(me_tl, lambda p: COW_TAN)
o_tail = new_obj("09_cow_tail", me_tl, C["09_cow"]); o_tail.parent = o_cow
me_tt = mball_mesh("cow_tailtuft", [((0.21, 2.43, 1.0), (0.17, 0.17, 0.26)), ((0.25, 2.4, 0.85), (0.13, 0.13, 0.15))], res=0.02)
paint(me_tt, lambda p: cmix(COW_DARK, COW_HOOF, 0.3)); me_tt.materials.append(M["cowfur"]); smooth_all(me_tt)
o_tt = new_obj("09_cow_tailtuft", me_tt, C["09_cow"]); o_tt.parent = o_cow
# ---------------- v2: happy closed eyes "^ ^" - soft curved dark arcs on the face (finished pose); eyes + lids hidden then
HAPPY = []
for sx in (-1, 1):
    bm = bmesh.new(); pts_ = []
    HW_, HH_ = E("HAPW", "0.25"), E("HAPH", "0.15")
    for k in range(13):
        u = -1 + 2 * k / 12; xx = sx * EYE_X + u * HW_; zz = EYE_Z - 0.04 + HH_ * (1 - u * u) ** 0.85 - 0.03 * u * sx
        p_, n_ = head_hit(xx, zz)
        if p_ is not None: pts_.append(S(p_ + n_ * 0.02))
    bm_tube(bm, pts_, lambda t: E("HAPR", "0.036") * COWS * (0.5 + 0.5 * math.sin(math.pi * t) ** 0.6), 0, seg=10, n_per=4)
    o_h = new_obj("09_cow_happy_" + ("l" if sx < 0 else "r"), mesh_from_bm("cow_happy", bm, [M["lash"]]), C["09_cow"]); o_h.parent = o_head
    for v in o_h.data.vertices: v.co -= S(PIVH)
    HAPPY.append(o_h)
# ---------------- tear (opening only)
bm = bmesh.new(); _tp, _tn = head_hit(EYE_X + 0.02, EYE_Z - EYE_EXT[2] - 0.1)
tp_ = _tp + _tn * 0.055
bm_sphere(bm, S(tp_), 0.075 * COWS, 0, sub=3, sc_=(0.85, 0.7, 1.15))
bm_sphere(bm, S(tp_ + Vector((0, 0, 0.06))), 0.045 * COWS, 0, sub=2)
o_tear = new_obj("09_cow_tear", mesh_from_bm("tear", bm, [M["tear"]]), C["09_cow"]); o_tear.parent = o_head
for v in o_tear.data.vertices: v.co -= S(PIVH)

def pose_cow(head_pitch=0.0, head_roll=0.0, head_yaw=0.0, ear_droop=10.0, lid=-75.0, lid_tilt=0.0, tail_swing=0.0, tear=False, low_lid=None, happy=False):
    o_head.rotation_euler = Euler((math.radians(head_pitch), math.radians(head_roll), math.radians(head_yaw)))
    for o_e, sx in EARS: o_e.rotation_euler = Euler((math.radians(-10), sx * math.radians(90 + ear_droop), sx * math.radians(-12)))
    for o_e, o_l, sx, c, R, fwd in EYES: o_l.rotation_euler = Euler((math.radians(lid), sx * math.radians(lid_tilt), 0))
    o_tail.rotation_euler = Euler((0, math.radians(tail_swing), 0)); o_tt.rotation_euler = o_tail.rotation_euler
    o_tear.hide_render = not tear; o_tear.hide_viewport = not tear
    for o_l2, (o_e, o_l, sx, c, R, fwd) in zip(LOWLIDS, EYES):
        o_l2.hide_render = o_l2.hide_viewport = low_lid is None
        if low_lid is not None: o_l2.rotation_euler = Euler((math.radians(low_lid), sx * math.radians(lid_tilt), 0))
    for o_l3, (o_e, o_l, sx, c, R, fwd) in zip(BACKLIDS, EYES):
        o_l3.hide_render = o_l3.hide_viewport = low_lid is None
        o_l3.rotation_euler = Euler((math.radians(-25), 0, 0))
    for o_h in HAPPY: o_h.hide_render = o_h.hide_viewport = not happy
    if happy:
        for o_e, o_l, sx, c, R, fwd in EYES:
            for o_ in (o_e, o_l): o_.hide_render = o_.hide_viewport = True
        for o_ in LOWLIDS + BACKLIDS: o_.hide_render = o_.hide_viewport = True
    else:
        for o_e, o_l, sx, c, R, fwd in EYES:
            for o_ in (o_e, o_l): o_.hide_render = o_.hide_viewport = False
bpy.context.view_layer.update()

# =============================================================== PINK TWEEZERS (geometry of the user's kit block, treehouse gate-3 tweaks: TWS 0.2, slim taper, ff8fc4 satin)
TWL = 5.2; TWS = 0.2
M["tweez"] = flat("tweez", os.environ.get("TWC", "ff8fc4"), E("TWROUGH", "0.35"), metal=0.0)
_tb = M["tweez"].node_tree.nodes["Principled BSDF"]; _tb.inputs["Coat Weight"].default_value = 0.15; _tb.inputs["Coat Roughness"].default_value = 0.2
tw = bpy.data.objects.new("30_tweezers", None); C["30_tools"].objects.link(tw); tw_arms = []
for sg in (1, -1):
    bm = bmesh.new(); prof = [(0.0, 0.16), (-0.35, 0.18), (-TWL * 0.55, 0.15), (-TWL * 0.9, 0.08), (-TWL, 0.045)]; vs = []
    for z, w in prof:
        t_ = -z / TWL; w *= 0.5 * (1.0 - 0.35 * t_ * t_)
        w *= E("TWTHIN", "0.62"); th_ = E("TWTHK", "0.034")      # v2: slimmer arms
        vs.append([bm.verts.new((x, y, z)) for x, y in ((-w, -th_), (w, -th_), (w, th_), (-w, th_))])
    for a, b in zip(vs, vs[1:]):
        for k in range(4): bm.faces.new((a[k], a[(k + 1) % 4], b[(k + 1) % 4], b[k]))
    bm.faces.new(vs[0][::-1]); bm.faces.new(vs[-1]); bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    o = new_obj("30_tweezers_arm_" + ("a" if sg > 0 else "b"), mesh_from_bm("twarm", bm, [M["tweez"]]), C["30_tools"])
    bv = o.modifiers.new("bv", 'BEVEL'); bv.width = 0.02; bv.segments = 2
    o.parent = tw; o.location = (0, sg * TWS, TWL); tw_arms.append((o, sg))
bm = bmesh.new(); bm_box(bm, (0, 0, TWL + 0.12), (0.24 * 0.7 * E("TWTHIN", "0.62"), 2 * TWS + 0.06, 0.26))
jb = new_obj("30_tweezers_joint", mesh_from_bm("twj", bm, [M["tweez"]]), C["30_tools"]); jb.parent = tw; jb.modifiers.new("bv", 'BEVEL').width = 0.06
def pose_tweez_static(tip, handle_dir, view_dir, g, scale=1.0, ang=22):
    th = math.asin(max(-0.5, min(0.5, (g / 2 / scale - TWS) / TWL)))
    for o, sg in tw_arms: o.rotation_euler = (sg * th, 0, 0)
    Z = handle_dir.normalized(); Yp = Z.cross(view_dir).normalized(); Yc = (-view_dir + Z * view_dir.dot(Z)).normalized()
    a_ = math.radians(ang); Y = (Yp * math.cos(a_) + Yc * math.sin(a_)).normalized(); X = Y.cross(Z)
    tw.matrix_world = Matrix.Translation(tip) @ Matrix((X, Y, Z)).transposed().to_4x4() @ Matrix.Diagonal((scale, scale, scale, 1))
    return Y

# =============================================================== LIGHT / WORLD / CAMERA
sun_d = bpy.data.lights.new("sun", 'SUN'); sun = new_obj("sun", sun_d, C["00_set"])
wd = bpy.data.worlds.new("world"); sc.world = wd; wd.use_nodes = True; bg = wd.node_tree.nodes["Background"]
fd = bpy.data.lights.new("fill", 'AREA'); fd.size = 25; fo = new_obj("fill", fd, C["00_set"])
rd = bpy.data.lights.new("rim", 'AREA'); rd.size = 12; ro = new_obj("rim", rd, C["00_set"])
cam_d = bpy.data.cameras.new("cam"); cam_d.sensor_fit = 'VERTICAL'; cam_d.sensor_height = 24; cam_d.clip_start = 0.05; cam_d.clip_end = 500
cam_d.dof.use_dof = True; cam_d.dof.aperture_blades = 7; cam_d.dof.aperture_rotation = 0.3
cam = new_obj("camera", cam_d, C["00_set"]); sc.camera = cam
sc.render.resolution_x, sc.render.resolution_y = RX, RY
from bpy_extras.object_utils import world_to_camera_view
def look(pos, target, lens):
    cam.location = Vector(pos); d = Vector(target) - Vector(pos); cam.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler(); cam_d.lens = lens
def orbit(target, az, el, dist, lens):
    a, e = math.radians(az), math.radians(el); t = Vector(target)
    look(t + Vector((math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e))) * dist, t, lens)
def fit_camera(tgt, az, el, pts, lens, top, bot, marg=0.03):
    d_ = 40.0
    for it_ in range(14):
        orbit(tgt, az, el, d_, lens); cam_d.shift_x = cam_d.shift_y = 0.0; bpy.context.view_layer.update()
        pr = [world_to_camera_view(sc, cam, p_) for p_ in pts]
        x0, x1 = min(p_.x for p_ in pr), max(p_.x for p_ in pr); y0, y1 = min(p_.y for p_ in pr), max(p_.y for p_ in pr)
        k_ = max((x1 - x0) / (1 - 2 * marg), (y1 - y0) / (top - bot)); d_ *= (0.35 + 0.65 * k_)
    cam_d.shift_x = ((x0 + x1) / 2 - 0.5) * (RX / RY); cam_d.shift_y = y0 - bot
    bpy.context.view_layer.update(); return d_
def view_point(u, v, depth):
    """world point at frame coords (u,v in 0..1) and camera depth"""
    fr = cam_d.view_frame(scene=sc)                     # tr, br, bl, tl in camera space at z = -dist
    tr, br, bl, tl = fr; p = bl.lerp(br, u).lerp(tl.lerp(tr, u), v); p = p * (depth / -p.z)
    return cam.matrix_world @ p
def set_sun(el, az, energy, col, ang=2.0):
    sun_d.energy = energy; sun_d.color = col; sun_d.angle = math.radians(ang)
    sun.rotation_euler = Euler((math.radians(90 - el), 0, math.radians(az)))
def hide_coll(name, h=True):
    for o_ in C[name].all_objects: o_.hide_render = h; o_.hide_viewport = h
def hide_obj(name, h=True):
    o_ = bpy.data.objects[name]; o_.hide_render = h; o_.hide_viewport = h
COW_POS = Vector((E("COWX", "5.3"), TY + E("COWDY", "0.0"), 0.0)); COW_POS.z = gz(COW_POS.x, COW_POS.y) - 0.02
o_cow.location = COW_POS; o_cow.rotation_euler = Euler((0, 0, math.radians(-90)))
wet = M["earth"].node_tree.nodes["WET"]; M["earth"].node_tree.nodes[M["earth"]["wet_node"]].inputs[1].default_value = (SPLASH.x + 0.3, TY - TW / 2 - 0.9, 0)

if POSE == "opening":
    for cn in ("05_well", "06_pump", "07_roof", "08_water"): hide_coll(cn)
    wet.outputs[0].default_value = 0.0
    bpy.data.objects["03_house_window"]["light"] = E("OPWIN", "0.0")
    bpy.data.lights["house_inside"].energy = 0.0; bpy.data.lights["window_spill"].energy = 0.0
    o_cow.rotation_euler = Euler((0, 0, math.radians(-90 + E("OPCOWYAW", "12"))))
    pose_cow(head_pitch=E("OPPITCH", "16"), head_roll=E("OPROLL", "-9"), head_yaw=E("OPYAW", "16"), ear_droop=E("OPEAR", "42"),
             lid=E("OPLID", "-8"), lid_tilt=E("OPLIDT", "22"), tear=os.environ.get("TEAR", "1") == "1")
    set_sun(E("OPSUNEL", "34"), E("OPSUNAZ", "-55"), E("OPSUN", "4.2"), (1.0, 0.86, 0.68), 2.5)
    bg.inputs[0].default_value = (*srgb("d9c4a8"), 1); bg.inputs[1].default_value = E("OPWORLD", "0.55")
    fd.energy = E("OPFILL", "500"); fd.color = (0.85, 0.9, 1.0); rd.energy = E("OPRIM", "300"); rd.color = (1.0, 0.85, 0.65)
    bpy.context.view_layer.update()
    hw = o_head.matrix_world.translation; eyew = EYES[1][0].matrix_world.translation
    tgt = Vector((E("OPCTX", "2.6"), TY + E("OPCTY", "-0.3"), E("OPCTZ", "1.9")))
    orbit(tgt, E("OPCAZ", "-46"), E("OPCEL", "21"), E("OPCD", "14.5"), E("OPLENS", "54"))
    cam_d.shift_y = E("OPSHY", "0.0"); cam_d.shift_x = E("OPSHX", "0.045")
    bpy.context.view_layer.update()
    cam_d.dof.focus_distance = (eyew - cam.location).length; cam_d.dof.aperture_fstop = E("OPFSTOP", "0.13")
    fo.location = cam.location + Vector((14, -4, 12)); fo.rotation_euler = (Vector(tgt) - fo.location).to_track_quat('-Z', 'Y').to_euler()
    ro.location = Vector((COW_POS.x + 6, COW_POS.y + 10, 9)); ro.rotation_euler = (Vector(tgt) - ro.location).to_track_quat('-Z', 'Y').to_euler()
    sc.view_settings.exposure = E("OPEXPO", "0.0")
    if os.environ.get("TWOP", "1") == "1":                                        # tweezers coming in with the first well stone
        tip = view_point(E("OPTWU", "0.3"), E("OPTWV", "0.86"), (eyew - cam.location).length * E("OPTWD", "0.85"))
        vdir = (tip - cam.location).normalized()
        hd = (Vector((E("OPTWHX", "-0.35"), E("OPTWHY", "0.3"), 1.0))).normalized()
        TWSC = E("TWSCALE", "1.25")
        bm = bmesh.new(); vs = rock_blob(bm, (0, 0, 0), 0.3, 0.75, seed=3.3)
        st = new_obj("30_first_stone", mesh_from_bm("stone1", bm, [M["stone"]]), C["30_tools"]); add_rnd_attr(st.data, [0.5] * len(st.data.vertices)); box_uv(st, 1.0)
        st.location = tip + hd * E("OPSTONE", "0.45")
        pose_tweez_static(tip + hd * 0.05, hd, vdir, E("OPTWG", "0.62"), scale=TWSC)
    else:
        hide_coll("30_tools")
else:
    hide_obj("04_trough_straw"); hide_obj("04_trough_dust"); bpy.data.objects["03_house_window"].visible_diffuse = False
    wet.outputs[0].default_value = E("WETAMT", "0.85")
    o_cow.rotation_euler = Euler((0, 0, math.radians(-90 + E("FCOWYAW", "26"))))
    MUZ = S(Vector((0, -2.52, 2.36))) - S(PIVH)
    MT = Vector((TX + TL / 2 - E("MUZIN", "1.2"), TY - E("MUZDY", "0.2"), G0 + WATER_Z + E("MUZZ", "0.32")))
    fp = 35.0
    for it_ in range(30):
        pose_cow(head_pitch=fp, head_roll=E("FROLL", "0"), head_yaw=E("FYAW", "18"), ear_droop=E("FEAR", "4"), lid=E("FLID", "35"), lid_tilt=E("FLIDT", "-6"), tear=False, low_lid=E("FLOW", "31"), happy=os.environ.get("HAPPY", "1") == "1")
        bpy.context.view_layer.update(); mw = o_head.matrix_world @ MUZ
        o_cow.location += Vector((MT.x - mw.x, MT.y - mw.y, 0)); o_cow.location.z = gz(o_cow.location.x, o_cow.location.y) - 0.02
        bpy.context.view_layer.update(); mw = o_head.matrix_world @ MUZ
        fp = max(5.0, min(75.0, fp + (mw.z - MT.z) * 22))
    print("COW pitch %.1f loc %s muzzle %s" % (fp, tuple(round(c, 2) for c in o_cow.location), tuple(round(c, 2) for c in mw)))
    set_sun(E("SUNEL", "11"), E("SUNAZ", "-48"), E("SUN", "5.5"), (1.0, 0.66, 0.4), 3.0)
    bg.inputs[0].default_value = (*srgb("e9b892"), 1); bg.inputs[1].default_value = E("WORLD", "0.6")
    fd.energy = E("FILL", "650"); fd.color = (0.78, 0.74, 1.0); rd.energy = E("RIM", "450"); rd.color = (1.0, 0.6, 0.35)
    hide_coll("30_tools", os.environ.get("TWFIN", "0") != "1")
    bpy.context.view_layer.update()
    FIT = [Vector((WX + sx * (WR + 0.3), WY + sy * (WR + 0.3), 0)) for sx in (-1, 1) for sy in (-1, 1)] + [Vector((WX, WY, E("FITROOFZ", "6.5")))]
    FIT += [o_cow.matrix_world @ Vector((0, 2.3, 0)), o_cow.matrix_world @ Vector((0, 2.3, 2.6))] + [Vector((TX + sx * TL / 2, TY - TW / 2, 0)) for sx in (-1, 1)]
    tgt = Vector((E("CTX", "0.8"), TY + E("CTY", "0.8"), E("CTZ", "2.0")))
    fit_camera(tgt, E("CAZ", "-14"), E("CEL", "30"), FIT, E("LENS", "55"), E("FTOP", "0.78"), E("FBOT", "0.16"), E("FMARG", "0.01"))
    eyew = EYES[1][0].matrix_world.translation
    cam_d.dof.focus_distance = (Vector((TX + 1.0, TY, 2.0)) - cam.location).length; cam_d.dof.aperture_fstop = E("FSTOP", "0.1")
    fo.location = cam.location + Vector((18, -2, 10)); fo.rotation_euler = (tgt - fo.location).to_track_quat('-Z', 'Y').to_euler()
    ro.location = Vector((WX - 12, WY + 16, 8)); ro.rotation_euler = (tgt - ro.location).to_track_quat('-Z', 'Y').to_euler()
    sc.view_settings.exposure = E("EXPO", "0.25")
print("CAM", tuple(round(c, 2) for c in cam.location), "lens", cam_d.lens, "focus", round(cam_d.dof.focus_distance, 2))

# =============================================================== RENDER SETTINGS
r = sc.render; r.resolution_percentage = 100
r.engine = 'CYCLES'; cy = sc.cycles; cy.samples = SAMP; cy.device = 'CPU'; cy.seed = 7
cy.use_adaptive_sampling = True; cy.adaptive_threshold = E("ADTH", "0.03"); cy.adaptive_min_samples = 16
cy.max_bounces = 6; cy.diffuse_bounces = 3; cy.glossy_bounces = 2; cy.transmission_bounces = 6; cy.transparent_max_bounces = 6
cy.sample_clamp_indirect = 1.5; cy.sample_clamp_direct = 10.0; cy.blur_glossy = 1.0; cy.caustics_reflective = False; cy.caustics_refractive = False
cy.use_denoising = False
r.threads_mode = 'FIXED'; r.threads = 2
sc.view_settings.view_transform = 'AgX'
try: sc.view_settings.look = os.environ.get("LOOK", "AgX - Medium High Contrast")
except Exception: pass
r.image_settings.file_format = 'PNG'; r.film_transparent = False
if MODE == "blend" or os.environ.get("SAVEBLEND", "1") == "1":
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "pump.blend" if POSE == "finished" else "pump_opening.blend"))
if os.environ.get("BORDER"):
    _b = [float(x) for x in os.environ["BORDER"].split(",")]; r.use_border = True; r.use_crop_to_border = True
    r.border_min_x, r.border_max_x, r.border_min_y, r.border_max_y = _b
if os.environ.get("DBGHIDE"):
    for _n in os.environ["DBGHIDE"].split(","): bpy.data.objects[_n].hide_render = True
for o_ in bpy.data.objects:
    if o_.name == "08_water_trough": print("WATER NORMAL", tuple(o_.data.polygons[0].normal))
if MODE in ("opening", "finished") and not os.environ.get("NORENDER"):
    r.filepath = os.path.join(HERE, ARG); bpy.ops.render.render(write_still=True)
if MODE == "anim":
    exec(open(os.path.join(HERE, "pump_anim.py")).read())
print("DONE")
