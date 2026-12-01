# ===================== SaW pump: 25 s build timelapse (exec'd at the end of pump.py when MODE == "anim") =====================
# scene is already built in the FINISHED pose with the finished camera/light. We record that, then keyframe everything.
import json
FPS = 12; END = 300
OUTDIR = ARG or "frames"; os.makedirs(OUTDIR, exist_ok=True)
sc.render.fps = FPS; sc.frame_start = 1; sc.frame_end = END
EV = {"fps": FPS, "end": END}

def kf(o, path, f, val=None):
    if val is not None:
        setattr(o, path, tuple(val) if isinstance(val, (tuple, list, Vector)) else val)
    o.keyframe_insert(data_path=path, frame=f)

def ksock(sock, f, val):
    sock.default_value = val; sock.keyframe_insert("default_value", frame=f)

def khide(o, f, hidden):
    o.hide_render = hidden; o.keyframe_insert("hide_render", frame=f)

def constant_at(idb, frames):
    ad = getattr(idb, "animation_data", None)
    if not ad or not ad.action: return
    for fc in ad.action.fcurves:
        for kp in fc.keyframe_points:
            if int(round(kp.co.x)) in frames: kp.interpolation = 'CONSTANT'

def sel_only(objs, active=None):
    bpy.ops.object.select_all(action='DESELECT')
    for o_ in objs: o_.hide_viewport = False; o_.hide_set(False); o_.select_set(True)
    bpy.context.view_layer.objects.active = active or objs[0]

def split_loose(name):
    o_ = bpy.data.objects[name]; coll = o_.users_collection[0]
    before = set(coll.objects)
    sel_only([o_]); bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.mesh.separate(type='LOOSE'); bpy.ops.object.mode_set(mode='OBJECT')
    parts = [p for p in coll.objects if p == o_ or (p not in before and p.name.startswith(name))]
    sel_only(parts); bpy.ops.object.origin_set(type='ORIGIN_GEOMETRY', center='BOUNDS')
    return parts

def pop(o_, f, grow=3, drop=0.0):
    s0 = o_.scale.copy(); p0 = o_.location.copy()
    kf(o_, "scale", 1, (0, 0, 0)); kf(o_, "scale", max(1, f - 1), (0, 0, 0))
    kf(o_, "scale", f + grow // 2 if grow > 1 else f, s0 * 1.15); kf(o_, "scale", f + grow, s0)
    if drop:
        kf(o_, "location", max(1, f - 1), p0 + Vector((0, 0, drop))); kf(o_, "location", f + grow // 2, p0); kf(o_, "location", f + grow, p0)

def grow_from(o_, base, f, dur=8):
    sel_only([o_]); sc.cursor.location = base; bpy.ops.object.origin_set(type='ORIGIN_CURSOR')
    s0 = o_.scale.copy()
    kf(o_, "scale", 1, (s0.x, s0.y, 0)); kf(o_, "scale", f, (s0.x, s0.y, 0))
    kf(o_, "scale", f + dur - 2, (s0.x, s0.y, s0.z * 1.07)); kf(o_, "scale", f + dur, s0)

# ------------------------------------------------ record the finished state
FIN_COW_LOC = o_cow.location.copy(); FIN_COW_ROT = o_cow.rotation_euler.copy(); FIN_PITCH = fp
FIN = dict(cam=cam.matrix_world.copy(), lens=cam_d.lens, sx=cam_d.shift_x, sy=cam_d.shift_y, focus=cam_d.dof.focus_distance,
           fstop=cam_d.dof.aperture_fstop, fo=fo.matrix_world.copy(), ro=ro.matrix_world.copy())
FIN_TGT = tgt.copy()

# ------------------------------------------------ opening camera (same recipe as the approved frame-0 still)
OP_TGT = Vector((E("OPCTX", "2.6"), TY + E("OPCTY", "-0.3"), E("OPCTZ", "1.9")))
o_cow.location = COW_POS; o_cow.rotation_euler = Euler((0, 0, math.radians(-90 + E("OPCOWYAW", "12"))))
pose_cow(head_pitch=16, head_roll=-9, head_yaw=16, ear_droop=42, lid=-8, lid_tilt=22, tear=True)
bpy.context.view_layer.update()
eyew_op = EYES[1][0].matrix_world.translation.copy()
orbit(OP_TGT, E("OPCAZ", "-46"), E("OPCEL", "21"), E("OPCD", "14.5"), E("OPLENS", "54")); cam_d.shift_y = 0.0; cam_d.shift_x = 0.045
bpy.context.view_layer.update()
OPC = dict(cam=cam.matrix_world.copy(), lens=cam_d.lens, sx=cam_d.shift_x, sy=cam_d.shift_y, focus=(eyew_op - cam.location).length, fstop=0.13)
OP_FO = Matrix.Translation(cam.location + Vector((14, -4, 12))); OP_RO = Matrix.Translation(Vector((COW_POS.x + 6, COW_POS.y + 10, 9)))
# opening tweezers pose (computed in the opening camera)
TWSC = 1.25
op_tip = view_point(0.3, 0.86, (eyew_op - cam.location).length * 0.85)
op_hd = Vector((-0.35, 0.3, 1.0)).normalized()

def cam_key(f, C_, push=0.0, target=None):
    m = C_["cam"].copy()
    if push:
        fwd = -(m.to_3x3() @ Vector((0, 0, 1)))
        m = Matrix.Translation(fwd * push) @ m
    cam.matrix_world = m; cam.rotation_mode = 'XYZ'
    loc, rot, _ = m.decompose(); cam.location = loc; cam.rotation_euler = rot.to_euler('XYZ')
    cam_d.lens = C_["lens"]; cam_d.shift_x = C_["sx"]; cam_d.shift_y = C_["sy"]
    cam_d.dof.focus_distance = max(0.5, C_["focus"] - push); cam_d.dof.aperture_fstop = C_["fstop"]
    kf(cam, "location", f); kf(cam, "rotation_euler", f)
    for p_ in ("lens", "shift_x", "shift_y"): cam_d.keyframe_insert(p_, frame=f)
    cam_d.dof.keyframe_insert("focus_distance", frame=f); cam_d.dof.keyframe_insert("aperture_fstop", frame=f)

# ------------------------------------------------ tweezers keys
tw.rotation_mode = 'QUATERNION'; _lastq = [None]
def tw_key(f, tip, hd, cam_loc, g=0.62, scale=TWSC):
    vdir = (tip - cam_loc).normalized()
    pose_tweez_static(tip + hd * 0.05, hd, vdir, g, scale=scale)
    loc, q, s = tw.matrix_world.decompose()
    if _lastq[0] is not None and q.dot(_lastq[0]) < 0: q.negate()
    _lastq[0] = q
    tw.location = loc; tw.rotation_quaternion = q; tw.scale = s
    kf(tw, "location", f); kf(tw, "rotation_quaternion", f); kf(tw, "scale", f)
    for o_, sg in tw_arms: o_.keyframe_insert("rotation_euler", frame=f)
hide_coll("30_tools", False)
for o_ in C["30_tools"].all_objects: o_.hide_render = False

# first stone carried in the opening shot
bm = bmesh.new(); rock_blob(bm, (0, 0, 0), 0.3, 0.75, seed=3.3)
st1 = new_obj("30_first_stone", mesh_from_bm("stone1", bm, [M["stone"]]), C["30_tools"]); add_rnd_attr(st1.data, [0.5] * len(st1.data.vertices)); box_uv(st1, 1.0)
op_cam_loc = OPC["cam"].translation
for f, up in ((1, 1.4), (14, 0.5), (36, 0.0)):
    tip = op_tip + op_hd * up
    tw_key(f, tip, op_hd, op_cam_loc, g=0.62)
    kf(st1, "location", f, tip + op_hd * 0.45)
khide(st1, 1, False); khide(st1, 37, True)

# ------------------------------------------------ cow poses
def cow_key(f, loc, yaw, **pp):
    o_cow.location = loc; o_cow.rotation_euler = Euler((0, 0, math.radians(yaw)))
    pose_cow(**pp); kf(o_cow, "location", f); kf(o_cow, "rotation_euler", f)
    kf(o_head, "rotation_euler", f); kf(o_tail, "rotation_euler", f); kf(o_tt, "rotation_euler", f)
    for o_e, sx in EARS: kf(o_e, "rotation_euler", f)
    for o_e, o_l, sx, c, R, fwd in EYES:
        kf(o_l, "rotation_euler", f); o_e.keyframe_insert("hide_render", frame=f); o_l.keyframe_insert("hide_render", frame=f)
    for o_ in LOWLIDS + BACKLIDS: kf(o_, "rotation_euler", f); o_.keyframe_insert("hide_render", frame=f)
    for o_ in HAPPY: o_.keyframe_insert("hide_render", frame=f)
    o_tear.keyframe_insert("hide_render", frame=f)
SAD = dict(head_pitch=16, head_roll=-9, head_yaw=16, ear_droop=42, lid=-8, lid_tilt=22, tear=True)
OPYAW = -90 + E("OPCOWYAW", "12"); FINYAW = math.degrees(FIN_COW_ROT.z)

# ------------------------------------------------ timeline
CUT = 37
# well: shaft + water appear, stones row by row (front first)
wst = split_loose("05_well_stones")
wst.sort(key=lambda o_: (round(o_.location.z / 0.4), (math.atan2(o_.location.y - WY, o_.location.x - WX) + math.pi / 2) % (2 * math.pi)))
for nm in ("05_well_shaft", "05_well_water"):
    khide(bpy.data.objects[nm], 1, True); khide(bpy.data.objects[nm], 40, False)
S0, S1 = 40, 112; EV["stones"] = []
for i, o_ in enumerate(wst):
    f = S0 + int(i * (S1 - S0) / len(wst)); pop(o_, f, 3, drop=0.6); EV["stones"].append(f)
lid = split_loose("05_well_lid"); lid.sort(key=lambda o_: o_.location.y); EV["lid"] = []
for i, o_ in enumerate(lid):
    f = 114 + i * 2; pop(o_, f, 3, drop=0.5); EV["lid"].append(f)
pump_o = bpy.data.objects["06_pump"]; grow_from(pump_o, PB, 128, 10); EV["pump"] = 128
rf = split_loose("07_roof_frame"); rf.sort(key=lambda o_: (o_.location.z, o_.location.x)); EV["roof_frame"] = []
for i, o_ in enumerate(rf):
    f = 140 + int(i * 16 / len(rf)); pop(o_, f, 3); EV["roof_frame"].append(f)
sh = split_loose("07_roof_shingles"); sh.sort(key=lambda o_: (round(o_.location.z, 1), o_.location.y)); EV["shingles"] = []
for i, o_ in enumerate(sh):
    f = 157 + int(i * 44 / len(sh)); pop(o_, f, 2, drop=0.25)
    if i % 6 == 0: EV["shingles"].append(f)

# tweezers pecking through the build (finished camera)
fin_cam_loc = FIN["cam"].translation
hd_b = Vector((0.45, 0.2, 1.0)).normalized()
targets = [(f, o_) for f, o_ in zip(EV["stones"], wst)][::5] + [(f, o_) for f, o_ in zip(EV["lid"], lid)][::2]
targets += [(128, None)] + [(f, o_) for f, o_ in zip(EV["roof_frame"], rf)][::3] + [(f, o_) for f, o_ in zip([157 + int(i * 44 / len(sh)) for i in range(len(sh))], sh)][::18]
targets.sort(key=lambda t: t[0])
used = {CUT}; tw_key(CUT, wst[0].location + hd_b * 3.0, hd_b, fin_cam_loc, g=0.9); last_f = CUT
for f, o_ in targets:
    p = (o_.location if o_ is not None else PB + Vector((0, 0, 2.2))).copy()
    if f - 2 <= last_f: continue
    tw_key(f - 2, p + Vector((0, 0, 1.0)), hd_b, fin_cam_loc, g=0.9); tw_key(f, p + Vector((0, 0, 0.12)), hd_b, fin_cam_loc, g=0.6)
    used.update((f - 2, f)); last_f = f
last = max(used); tw_key(last + 3, wst[0].location + hd_b * 2.0 + Vector((0, 0, 2)), hd_b, fin_cam_loc, g=0.9)
tw_key(206, wst[0].location + hd_b * 9.0 + Vector((0, 0, 6)), hd_b, fin_cam_loc, g=0.9)
constant_at(tw, {36}); [constant_at(o_, {36}) for o_, sg in tw_arms]

# water
WATER_ON = 206; EV["water"] = WATER_ON
stream = bpy.data.objects["08_water_stream"]; sel_only([stream]); sc.cursor.location = SPOUT_TIP; bpy.ops.object.origin_set(type='ORIGIN_CURSOR')
pop(stream, WATER_ON, 4)
for nm in ("08_splash", "08_foam"): sel_only([bpy.data.objects[nm]]); sc.cursor.location = SPLASH; bpy.ops.object.origin_set(type='ORIGIN_CURSOR'); pop(bpy.data.objects[nm], WATER_ON + 4, 3)
wt = bpy.data.objects["08_water_trough"]; dz = -(WATER_Z - 0.5)
khide(wt, 1, True); khide(wt, WATER_ON + 4, False)
kf(wt, "location", WATER_ON + 4, (0, 0, dz)); kf(wt, "location", WATER_ON + 34, (0, 0, 0))
for nm in ("08_trough_floor_wet", "08_sunken_pebbles"): khide(bpy.data.objects[nm], 1, True); khide(bpy.data.objects[nm], WATER_ON + 4, False)
for nm in ("04_trough_straw", "04_trough_dust"): khide(bpy.data.objects[nm], 1, False); khide(bpy.data.objects[nm], WATER_ON + 4, True)
ksock(wet.outputs[0], 1, 0.0); ksock(wet.outputs[0], WATER_ON + 2, 0.0); ksock(wet.outputs[0], WATER_ON + 30, E("WETAMT", "0.85"))
EV["splash"] = WATER_ON + 4

# cow: sad (with little sobs) -> looks up at the water -> walks over -> drinks happily
for f in (1, 12, 24, CUT - 1, CUT, 100, 160, 205):
    pp = dict(SAD); pp["head_pitch"] = 16 + (2 if f in (12, 100) else 0); pp["tail_swing"] = 0
    cow_key(f, COW_POS, OPYAW, **pp)
EV["moo_sad"] = [3, 100]
LOOK = 212; EV["cow_look"] = LOOK
cow_key(LOOK, COW_POS, OPYAW - 6, head_pitch=0, head_roll=4, head_yaw=4, ear_droop=8, lid=-60, lid_tilt=0, tear=False, tail_swing=15)
cow_key(LOOK + 6, COW_POS, OPYAW - 6, head_pitch=2, head_roll=-3, head_yaw=2, ear_droop=4, lid=-60, lid_tilt=0, tear=False, tail_swing=-15)
W0, W1 = 222, 240
for k, f in enumerate(range(W0, W1 + 1, 3)):
    t = (f - W0) / (W1 - W0); loc = COW_POS.lerp(FIN_COW_LOC, t) + Vector((0, 0, 0.06 if k % 2 else 0))
    cow_key(f, loc, OPYAW + (FINYAW - OPYAW) * t, head_pitch=4 + (FIN_PITCH - 4) * t * 0.5, head_roll=0, head_yaw=8 * t, ear_droop=6, lid=-60, lid_tilt=0, tear=False, tail_swing=12 * (1 if k % 2 else -1))
EV["steps"] = list(range(W0, W1 + 1, 3))
HAPPY_F = 243; EV["happy"] = HAPPY_F; EV["drink"] = []
for k, f in enumerate(range(HAPPY_F, END + 1, 6)):
    bob = 3.0 if k % 2 else -1.5
    cow_key(f, FIN_COW_LOC, FINYAW, head_pitch=FIN_PITCH + bob, head_roll=0, head_yaw=18, ear_droop=4, lid=35, lid_tilt=-6, tear=False, low_lid=31, happy=True, tail_swing=20 * (1 if k % 2 else -1))
    if k % 2: EV["drink"].append(f)

# ------------------------------------------------ light: opening day -> golden (finished) -> evening, window on
OPS = dict(el=34, az=-55, e=4.2, col=(1.0, 0.86, 0.68), bgc=srgb("d9c4a8"), bgs=0.55, fill=500, fcol=(0.85, 0.9, 1.0), rim=300, rcol=(1.0, 0.85, 0.65), expo=0.0)
DAY = dict(el=26, az=-50, e=4.8, col=(1.0, 0.8, 0.6), bgc=srgb("e2bf9c"), bgs=0.6, fill=600, fcol=(0.82, 0.84, 1.0), rim=380, rcol=(1.0, 0.75, 0.5), expo=0.15)
GOLD = dict(el=11, az=-48, e=5.5, col=(1.0, 0.66, 0.4), bgc=srgb("e9b892"), bgs=0.6, fill=650, fcol=(0.78, 0.74, 1.0), rim=450, rcol=(1.0, 0.6, 0.35), expo=0.25)
EVE = dict(el=5, az=-46, e=2.6, col=(1.0, 0.5, 0.28), bgc=srgb("8a7a9c"), bgs=0.32, fill=330, fcol=(0.55, 0.6, 1.0), rim=300, rcol=(0.7, 0.6, 1.0), expo=0.3)
def light_key(f, L_):
    set_sun(L_["el"], L_["az"], L_["e"], L_["col"], 3.0)
    kf(sun, "rotation_euler", f); sun_d.keyframe_insert("energy", frame=f); sun_d.keyframe_insert("color", frame=f)
    ksock(bg.inputs[0], f, (*L_["bgc"], 1)); ksock(bg.inputs[1], f, L_["bgs"])
    fd.energy = L_["fill"]; fd.color = L_["fcol"]; rd.energy = L_["rim"]; rd.color = L_["rcol"]
    for d_ in (fd, rd): d_.keyframe_insert("energy", frame=f); d_.keyframe_insert("color", frame=f)
    sc.view_settings.exposure = L_["expo"]; sc.view_settings.keyframe_insert("exposure", frame=f)
light_key(1, OPS); light_key(CUT - 1, OPS); light_key(CUT, DAY); light_key(170, DAY); light_key(235, GOLD); light_key(285, EVE)
for o_, Mo, Mf in ((fo, OP_FO, FIN["fo"]), (ro, OP_RO, FIN["ro"])):
    tgt_op = OP_TGT
    o_.matrix_world = Mo; o_.rotation_euler = (tgt_op - Mo.translation).to_track_quat('-Z', 'Y').to_euler(); kf(o_, "location", 1); kf(o_, "rotation_euler", 1)
    kf(o_, "location", CUT - 1); kf(o_, "rotation_euler", CUT - 1)
    o_.matrix_world = Mf; kf(o_, "location", CUT); kf(o_, "rotation_euler", CUT)
win = bpy.data.objects["03_house_window"]; WIN_ON = 255; EV["window"] = WIN_ON
for f, v in ((1, 0.0), (WIN_ON - 1, 0.0), (WIN_ON + 4, 1.0)):
    win["light"] = v; win.keyframe_insert('["light"]', frame=f)
for nm, full in (("house_inside", E("INSIDE_W", "250")), ("window_spill", E("SPILL_W", "18"))):
    ld_ = bpy.data.lights[nm]
    for f, v in ((1, 0.0), (WIN_ON - 1, 0.0), (WIN_ON + 4, full)): ld_.energy = v; ld_.keyframe_insert("energy", frame=f)

# ------------------------------------------------ camera: frame-0 close-up -> wide build (slow drift) -> push-in on the drinking cow
cam_key(1, OPC, push=-0.6); cam_key(CUT - 1, OPC, push=0.5)
cam_key(CUT, FIN, push=-1.5); cam_key(205, FIN, push=0.5); cam_key(245, FIN, push=1.5)
CLOSE = dict(FIN); m = FIN["cam"].copy(); tgt_c = FIN_COW_LOC.lerp(SPLASH, 0.45) + Vector((0, 0, 1.0))
fwd = -(m.to_3x3() @ Vector((0, 0, 1))); dist = (tgt_c - m.translation).dot(fwd)
CLOSE["cam"] = Matrix.Translation(fwd * dist * 0.3) @ m; CLOSE["focus"] = FIN["focus"] - dist * 0.3; CLOSE["fstop"] = FIN["fstop"] * 0.8
cam_key(END, CLOSE)
for idb in (cam, cam_d, sun, sun_d, fd, rd, fo, ro, wd.node_tree, sc.view_settings if hasattr(sc.view_settings, "animation_data") else None, sc):
    if idb is not None: constant_at(idb, {CUT - 1})
if cam_d.dof.id_data: constant_at(cam_d, {CUT - 1})

# ------------------------------------------------ render
r.threads_mode = 'AUTO'
cy.use_denoising = True
try: cy.denoiser = 'OPENIMAGEDENOISE'
except Exception: pass
cy.samples = SAMP
with open(os.path.join(OUTDIR, "events.json"), "w") as fh: json.dump(EV, fh)
s0 = int(os.environ.get("START", "1")); s1 = int(os.environ.get("END", str(END)))
sc.frame_start = s0; sc.frame_end = s1
r.filepath = os.path.join(os.path.abspath(OUTDIR), "")
print("ANIM render", s0, s1, "stones", len(wst), "shingles", len(sh), flush=True)
bpy.ops.render.render(animation=True)
print("ANIM DONE", flush=True)
