"""Blender headless script: animate the MaskablePPO debris-removal episode.

Usage:
  blender -b -P blender_mission.py -- <episode.json> <chaser.glb> <debris.glb> <out_dir> <mode>
  mode: "stills" (render key frames as PNG) | "anim" (render full MP4) | "both"

Scene scale: 1 BU = 1000 km. Earth radius = 6.371 BU.
"""
import bpy
import json
import math
import os
import sys

argv = sys.argv[sys.argv.index("--") + 1:]
EPISODE_JSON, CHASER_GLB, DEBRIS_GLB, OUT_DIR, MODE = argv[:5]

KM = 1.0 / 1000.0  # km -> Blender units
EARTH_R = 6371.0 * KM

FPS = 24
INTRO = 120
TRANSFER = 110
PAUSE = 40
OUTRO = 130

with open(EPISODE_JSON, "r", encoding="utf-8") as f:
    EP = json.load(f)

HOPS = EP["trajectory"]
N_HOPS = len(HOPS)
MISSION = N_HOPS * (TRANSFER + PAUSE)
TOTAL = INTRO + MISSION + OUTRO

# ---------------------------------------------------------------- orbital math
def kepler_pos(sma, ecc, inc, raan, argp, nu):
    """Keplerian elements (deg, km) -> ECI position in Blender units."""
    inc, raan, argp, nu = map(math.radians, (inc, raan, argp, nu))
    r = sma * (1.0 - ecc * ecc) / (1.0 + ecc * math.cos(nu))
    xp, yp = r * math.cos(nu), r * math.sin(nu)
    cw, sw = math.cos(argp), math.sin(argp)
    cO, sO = math.cos(raan), math.sin(raan)
    ci, si = math.cos(inc), math.sin(inc)
    x = (cO * cw - sO * ci * sw) * xp + (-cO * sw - sO * ci * cw) * yp
    y = (sO * cw + cO * ci * sw) * xp + (-sO * sw + cO * ci * cw) * yp
    z = (si * sw) * xp + (si * cw) * yp
    return (x * KM, y * KM, z * KM)

def lerp(a, b, t):
    return a + (b - a) * t

def lerp_ang(a, b, t):
    """Interpolate angles (deg) along the shortest arc."""
    d = ((b - a + 180.0) % 360.0) - 180.0
    return a + d * t

def ease(t):
    return t * t * (3.0 - 2.0 * t)  # smoothstep

# Per-frame chaser elements. Build element timeline.
start_el = dict(sma=EP["start_sma_km"], ecc=EP["start_eccentricity"],
                inc=EP["start_inclination_deg"], raan=EP["start_raan_deg"],
                argp=EP["start_arg_periapsis_deg"], nu=EP["start_true_anomaly_deg"])

chaser_pos = {}   # frame -> (x, y, z)
capture_frames = []  # (frame, hop_dict)

cur = dict(start_el)
cur["nu"] = start_el["nu"] - 70.0
for f in range(1, INTRO + 1):
    t = (f - 1) / (INTRO - 1)
    nu = lerp(start_el["nu"] - 70.0, start_el["nu"], t)
    chaser_pos[f] = kepler_pos(cur["sma"], cur["ecc"], cur["inc"], cur["raan"], cur["argp"], nu)
cur["nu"] = start_el["nu"]

frame = INTRO
for hop in HOPS:
    dst = dict(sma=hop["to_sma"], ecc=hop["to_ecc"], inc=hop["to_inc"],
               raan=hop["to_raan"], argp=hop["to_arg_p"], nu=hop["to_nu"])
    # transfer: elements morph, nu sweeps one extra revolution to arrival anomaly
    dnu = ((dst["nu"] - cur["nu"] + 180.0) % 360.0) - 180.0
    sweep = 360.0 + dnu
    for i in range(1, TRANSFER + 1):
        t = ease(i / TRANSFER)
        f = frame + i
        chaser_pos[f] = kepler_pos(
            lerp(cur["sma"], dst["sma"], t), lerp(cur["ecc"], dst["ecc"], t),
            lerp_ang(cur["inc"], dst["inc"], t), lerp_ang(cur["raan"], dst["raan"], t),
            lerp_ang(cur["argp"], dst["argp"], t), cur["nu"] + sweep * t)
    frame += TRANSFER
    capture_frames.append((frame, hop))
    # pause: coast on the new orbit
    for i in range(1, PAUSE + 1):
        f = frame + i
        nu = dst["nu"] + 35.0 * (i / PAUSE)
        chaser_pos[f] = kepler_pos(dst["sma"], dst["ecc"], dst["inc"], dst["raan"], dst["argp"], nu)
    frame += PAUSE
    cur = dict(dst)
    cur["nu"] = dst["nu"] + 35.0

for i in range(1, OUTRO + 1):
    f = frame + i
    nu = cur["nu"] + 90.0 * (i / OUTRO)
    chaser_pos[f] = kepler_pos(cur["sma"], cur["ecc"], cur["inc"], cur["raan"], cur["argp"], nu)

# ---------------------------------------------------------------- scene reset
scene = bpy.context.scene
for obj in list(bpy.data.objects):
    bpy.data.objects.remove(obj, do_unlink=True)

scene.frame_start, scene.frame_end = 1, TOTAL
scene.render.fps = FPS
scene.render.resolution_x = 1920
scene.render.resolution_y = 1080

try:
    scene.render.engine = "BLENDER_EEVEE_NEXT"
except TypeError:
    scene.render.engine = "BLENDER_EEVEE"
if hasattr(scene, "eevee"):
    scene.eevee.taa_render_samples = 24

bpy.context.preferences.edit.keyframe_new_interpolation_type = "LINEAR"

def keyf(obj, path, frame):
    obj.keyframe_insert(path, frame=frame)

def emission_mat(name, color, strength):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    em = nt.nodes.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = (*color, 1.0)
    em.inputs["Strength"].default_value = strength
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    nt.links.new(em.outputs["Emission"], out.inputs["Surface"])
    return mat

# ---------------------------------------------------------------- world: stars
world = bpy.data.worlds.new("Space")
scene.world = world
world.use_nodes = True
wn = world.node_tree
wn.nodes.clear()
out = wn.nodes.new("ShaderNodeOutputWorld")
bg_stars = wn.nodes.new("ShaderNodeBackground")
bg_dark = wn.nodes.new("ShaderNodeBackground")
bg_dark.inputs["Color"].default_value = (0.002, 0.003, 0.006, 1.0)
bg_dark.inputs["Strength"].default_value = 1.0
tex = wn.nodes.new("ShaderNodeTexVoronoi")
tex.voronoi_dimensions = "4D"
tex.inputs["Scale"].default_value = 220.0
tex.inputs["Randomness"].default_value = 1.0
less = wn.nodes.new("ShaderNodeMath")
less.operation = "LESS_THAN"
less.inputs[1].default_value = 0.035
mult = wn.nodes.new("ShaderNodeMath")
mult.operation = "MULTIPLY"
mult.inputs[1].default_value = 18.0
wn.links.new(tex.outputs["Distance"], less.inputs[0])
wn.links.new(less.outputs["Value"], mult.inputs[0])
wn.links.new(mult.outputs["Value"], bg_stars.inputs["Strength"])
bg_stars.inputs["Color"].default_value = (0.85, 0.9, 1.0, 1.0)
lp = wn.nodes.new("ShaderNodeLightPath")
mix = wn.nodes.new("ShaderNodeMixShader")
wn.links.new(lp.outputs["Is Camera Ray"], mix.inputs["Fac"])
wn.links.new(bg_dark.outputs["Background"], mix.inputs[1])
wn.links.new(bg_stars.outputs["Background"], mix.inputs[2])
wn.links.new(mix.outputs["Shader"], out.inputs["Surface"])

# ---------------------------------------------------------------- lights
sun = bpy.data.objects.new("Sun", bpy.data.lights.new("Sun", type="SUN"))
sun.data.energy = 4.5
sun.data.angle = 0.02
sun.rotation_euler = (math.radians(55), math.radians(10), math.radians(-35))
scene.collection.objects.link(sun)

fill = bpy.data.objects.new("Fill", bpy.data.lights.new("Fill", type="SUN"))
fill.data.energy = 0.65
fill.data.color = (0.5, 0.65, 1.0)
fill.rotation_euler = (math.radians(-60), math.radians(-30), math.radians(140))
scene.collection.objects.link(fill)

# ---------------------------------------------------------------- Earth
bpy.ops.mesh.primitive_uv_sphere_add(radius=EARTH_R, segments=96, ring_count=64)
earth = bpy.context.active_object
earth.name = "Earth"
bpy.ops.object.shade_smooth()
emat = bpy.data.materials.new("EarthMat")
emat.use_nodes = True
nt = emat.node_tree
bsdf = nt.nodes["Principled BSDF"]
noise = nt.nodes.new("ShaderNodeTexNoise")
noise.inputs["Scale"].default_value = 2.6
noise.inputs["Detail"].default_value = 9.0
noise.inputs["Roughness"].default_value = 0.62
ramp = nt.nodes.new("ShaderNodeValToRGB")
ramp.color_ramp.elements[0].position = 0.0
ramp.color_ramp.elements[0].color = (0.008, 0.045, 0.16, 1.0)   # ocean
ramp.color_ramp.elements[1].position = 0.52
ramp.color_ramp.elements[1].color = (0.008, 0.045, 0.16, 1.0)
e2 = ramp.color_ramp.elements.new(0.58)
e2.color = (0.05, 0.14, 0.04, 1.0)                              # land
e3 = ramp.color_ramp.elements.new(0.75)
e3.color = (0.13, 0.11, 0.06, 1.0)
nt.links.new(noise.outputs["Fac"], ramp.inputs["Fac"])
nt.links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
bsdf.inputs["Roughness"].default_value = 0.42
earth.data.materials.append(emat)
earth.rotation_euler = (0, 0, 0)
keyf(earth, "rotation_euler", 1)
earth.rotation_euler = (0, 0, 0.35)
keyf(earth, "rotation_euler", TOTAL)

# atmosphere shell
bpy.ops.mesh.primitive_uv_sphere_add(radius=EARTH_R * 1.03, segments=64, ring_count=48)
atmo = bpy.context.active_object
atmo.name = "Atmosphere"
bpy.ops.object.shade_smooth()
amat = bpy.data.materials.new("AtmoMat")
amat.use_nodes = True
ant = amat.node_tree
ant.nodes.clear()
aout = ant.nodes.new("ShaderNodeOutputMaterial")
aem = ant.nodes.new("ShaderNodeEmission")
aem.inputs["Color"].default_value = (0.18, 0.45, 1.0, 1.0)
atr = ant.nodes.new("ShaderNodeBsdfTransparent")
amix = ant.nodes.new("ShaderNodeMixShader")
alw = ant.nodes.new("ShaderNodeLayerWeight")
alw.inputs["Blend"].default_value = 0.28
apow = ant.nodes.new("ShaderNodeMath")
apow.operation = "POWER"
apow.inputs[1].default_value = 3.5
ant.links.new(alw.outputs["Facing"], apow.inputs[0])
ant.links.new(apow.outputs["Value"], amix.inputs["Fac"])
ant.links.new(atr.outputs["BSDF"], amix.inputs[1])
ant.links.new(aem.outputs["Emission"], amix.inputs[2])
ant.links.new(amix.outputs["Shader"], aout.inputs["Surface"])
amat.blend_method = "BLEND"
amat.use_backface_culling = True
atmo.data.materials.append(amat)

# ---------------------------------------------------------------- orbit rings
def make_ring(name, el, color, strength=2.2, depth=0.012):
    pts = [kepler_pos(el["sma_km"], el["eccentricity"], el["inclination_deg"],
                      el["raan_deg"], el["arg_periapsis_deg"], nu)
           for nu in range(0, 361, 4)]
    cd = bpy.data.curves.new(name, type="CURVE")
    cd.dimensions = "3D"
    sp = cd.splines.new("POLY")
    sp.points.add(len(pts) - 1)
    for p, (x, y, z) in zip(sp.points, pts):
        p.co = (x, y, z, 1.0)
    sp.use_cyclic_u = True
    cd.bevel_depth = depth
    obj = bpy.data.objects.new(name, cd)
    mat = emission_mat(name + "_mat", color, strength)
    obj.data.materials.append(mat)
    scene.collection.objects.link(obj)
    return obj, mat

captured_ids = [h["target_id"] for h in HOPS]
ring_mats = {}
for t in EP["targets"]:
    col = (0.45, 0.5, 0.62) if t["id"] in captured_ids else (0.3, 0.32, 0.4)
    _, mat = make_ring(f"ring_{t['id']}", t, col, strength=1.2)
    ring_mats[t["id"]] = mat

start_ring_el = dict(sma_km=start_el["sma"], eccentricity=start_el["ecc"],
                     inclination_deg=start_el["inc"], raan_deg=start_el["raan"],
                     arg_periapsis_deg=start_el["argp"])
make_ring("ring_start", start_ring_el, (0.1, 0.9, 0.45), strength=2.0)

# ring turns green when its target is captured
for cf, hop in capture_frames:
    mat = ring_mats[hop["target_id"]]
    em = mat.node_tree.nodes["Emission"]
    em.inputs["Color"].default_value = (0.45, 0.5, 0.62, 1.0)
    em.inputs["Color"].keyframe_insert("default_value", frame=cf - 4)
    em.inputs["Strength"].keyframe_insert("default_value", frame=cf - 4)
    em.inputs["Color"].default_value = (0.05, 1.0, 0.35, 1.0)
    em.inputs["Strength"].default_value = 4.0
    em.inputs["Color"].keyframe_insert("default_value", frame=cf + 6)
    em.inputs["Strength"].keyframe_insert("default_value", frame=cf + 6)

# ---------------------------------------------------------------- GLB import
def import_glb(path, name, size):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=path)
    new = [o for o in bpy.data.objects if o not in before]
    root = bpy.data.objects.new(name, None)
    scene.collection.objects.link(root)
    meshes = [o for o in new if o.type == "MESH"]
    from mathutils import Vector
    corners = [o.matrix_world @ Vector(c) for o in meshes for c in o.bound_box]
    lo = [min(c[i] for c in corners) for i in range(3)]
    hi = [max(c[i] for c in corners) for i in range(3)]
    maxdim = max(hi[i] - lo[i] for i in range(3)) or 1.0
    ctr = [(hi[i] + lo[i]) / 2.0 for i in range(3)]
    for o in new:
        if o.parent is None:
            o.parent = root
            o.location = [o.location[i] - ctr[i] for i in range(3)]
    root.scale = (size / maxdim,) * 3
    return root

chaser = import_glb(CHASER_GLB, "Chaser", 0.55)
debris_protos = []
for t in EP["targets"]:
    if not debris_protos:
        proto = import_glb(DEBRIS_GLB, "Debris_0", 0.38)
        debris_protos.append(proto)
    else:
        proto = debris_protos[0].copy()
        proto.name = f"Debris_{t['id']}"
        scene.collection.objects.link(proto)
        for ch in debris_protos[0].children_recursive:
            cc = ch.copy()
            cc.parent = proto if ch.parent == debris_protos[0] else cc.parent
            scene.collection.objects.link(cc)
        debris_protos.append(proto)

debris_objs = {}
for t, dob in zip(EP["targets"], debris_protos):
    pos = kepler_pos(t["sma_km"], t["eccentricity"], t["inclination_deg"],
                     t["raan_deg"], t["arg_periapsis_deg"], t["true_anomaly_deg"])
    dob.location = pos
    dob.rotation_euler = (t["id"] * 0.7, t["id"] * 1.3, 0)
    keyf(dob, "rotation_euler", 1)
    dob.rotation_euler = (t["id"] * 0.7 + 2.5, t["id"] * 1.3 + 3.5, 1.5)
    keyf(dob, "rotation_euler", TOTAL)
    debris_objs[t["id"]] = dob

# debris shrink + flash at capture
flash_mat = emission_mat("FlashMat", (0.25, 1.0, 0.5), 10.0)
for cf, hop in capture_frames:
    dob = debris_objs[hop["target_id"]]
    s = dob.scale[0]
    dob.scale = (s,) * 3
    keyf(dob, "scale", cf - 2)
    dob.scale = (0.001,) * 3
    keyf(dob, "scale", cf + 14)
    bpy.ops.mesh.primitive_uv_sphere_add(radius=1.0, segments=24, ring_count=16,
                                         location=dob.location)
    fl = bpy.context.active_object
    fl.name = f"flash_{hop['target_id']}"
    fl.data.materials.append(flash_mat)
    fl.scale = (0.001,) * 3
    keyf(fl, "scale", cf - 4)
    fl.scale = (0.2,) * 3
    keyf(fl, "scale", cf + 4)
    fl.scale = (0.001,) * 3
    keyf(fl, "scale", cf + 16)

# ---------------------------------------------------------------- chaser anim
chaser_empty = bpy.data.objects.new("ChaserEmpty", None)
scene.collection.objects.link(chaser_empty)
chaser.parent = chaser_empty
aim = bpy.data.objects.new("ChaserAim", None)
scene.collection.objects.link(aim)

for f in range(1, TOTAL + 1):
    chaser_empty.location = chaser_pos[f]
    keyf(chaser_empty, "location", f)
    la = chaser_pos[min(f + 6, TOTAL)]
    aim.location = la
    keyf(aim, "location", f)

con = chaser.constraints.new("TRACK_TO")
con.target = aim
con.track_axis = "TRACK_Y"
con.up_axis = "UP_Z"

# growing trail over mission frames
trail_pts = [chaser_pos[f] for f in range(INTRO, INTRO + MISSION + 1)]
tcd = bpy.data.curves.new("Trail", type="CURVE")
tcd.dimensions = "3D"
tsp = tcd.splines.new("POLY")
tsp.points.add(len(trail_pts) - 1)
for p, (x, y, z) in zip(tsp.points, trail_pts):
    p.co = (x, y, z, 1.0)
tcd.bevel_depth = 0.02
tcd.bevel_factor_mapping_end = "SPLINE"
trail = bpy.data.objects.new("Trail", tcd)
trail.data.materials.append(emission_mat("TrailMat", (1.0, 0.42, 0.05), 4.0))
scene.collection.objects.link(trail)
tcd.bevel_factor_end = 0.0
tcd.keyframe_insert("bevel_factor_end", frame=INTRO)
tcd.bevel_factor_end = 1.0
tcd.keyframe_insert("bevel_factor_end", frame=INTRO + MISSION)

# ---------------------------------------------------------------- cameras
ecenter = bpy.data.objects.new("EarthCenter", None)
scene.collection.objects.link(ecenter)

wide_pivot = bpy.data.objects.new("WidePivot", None)
scene.collection.objects.link(wide_pivot)
wide_pivot.rotation_euler = (0, 0, 0)
keyf(wide_pivot, "rotation_euler", 1)
wide_pivot.rotation_euler = (0, 0, 0.85)
keyf(wide_pivot, "rotation_euler", TOTAL)

cam_wide = bpy.data.objects.new("CamWide", bpy.data.cameras.new("CamWide"))
cam_wide.data.lens = 42
cam_wide.location = (0, -33, 13)
cam_wide.parent = wide_pivot
scene.collection.objects.link(cam_wide)
cw = cam_wide.constraints.new("TRACK_TO")
cw.target = ecenter
cw.track_axis = "TRACK_NEGATIVE_Z"
cw.up_axis = "UP_Y"

cam_chase = bpy.data.objects.new("CamChase", bpy.data.cameras.new("CamChase"))
cam_chase.data.lens = 35
scene.collection.objects.link(cam_chase)
# beauty light so the chaser is never a pure backlit silhouette
key_light = bpy.data.objects.new("ChaseKey", bpy.data.lights.new("ChaseKey", type="POINT"))
key_light.data.energy = 900.0
key_light.data.color = (1.0, 0.95, 0.85)
key_light.data.shadow_soft_size = 0.5
key_light.parent = cam_chase
key_light.location = (0.5, 0.5, 0.0)
scene.collection.objects.link(key_light)
cc = cam_chase.constraints.new("TRACK_TO")
cc.target = chaser_empty
cc.track_axis = "TRACK_NEGATIVE_Z"
cc.up_axis = "UP_Y"

for f in range(1, TOTAL + 1):
    x, y, z = chaser_pos[f]
    r = math.sqrt(x * x + y * y + z * z) or 1.0
    k = (r + 3.0) / r
    cam_chase.location = (x * k, y * k, z * k + 1.0)
    keyf(cam_chase, "location", f)

m = scene.timeline_markers.new("wide_in", frame=1)
m.camera = cam_wide
m = scene.timeline_markers.new("chase", frame=INTRO + 1)
m.camera = cam_chase
m = scene.timeline_markers.new("wide_out", frame=INTRO + MISSION + 1)
m.camera = cam_wide
scene.camera = cam_wide

# ---------------------------------------------------------------- HUD
hud_mat = emission_mat("HudMat", (0.92, 0.96, 1.0), 3.0)
hud_green = emission_mat("HudGreen", (0.15, 1.0, 0.45), 3.0)
hud_orange = emission_mat("HudOrange", (1.0, 0.55, 0.1), 3.0)

def make_text(name, body, parent, loc, size=0.055, mat=None, align="LEFT"):
    tc = bpy.data.curves.new(name, type="FONT")
    tc.body = body
    tc.size = size
    tc.align_x = align
    obj = bpy.data.objects.new(name, tc)
    obj.data.materials.append(mat or hud_mat)
    obj.parent = parent
    obj.location = loc
    scene.collection.objects.link(obj)
    return obj

def show_between(obj, f0, f1):
    for prop in ("hide_render", "hide_viewport"):
        setattr(obj, prop, True)
        obj.keyframe_insert(prop, frame=max(f0 - 1, 1))
        setattr(obj, prop, False)
        obj.keyframe_insert(prop, frame=f0)
        setattr(obj, prop, True)
        obj.keyframe_insert(prop, frame=f1)

# title (wide cam, intro)
title = make_text("Title", "Autonomous Multi-Target Space Debris Removal",
                  cam_wide, (-0.6, 0.26, -1.6), size=0.045)
sub = make_text("Sub", "MaskablePPO policy | Shakti cluster | 8 targets | 12,000 m/s budget",
                cam_wide, (-0.6, 0.2, -1.6), size=0.029, mat=hud_orange)
show_between(title, 4, INTRO)   # frames 1-3 stay clean for the title-slide still
show_between(sub, 4, INTRO)

# outro summary (wide cam)
out1 = make_text("Out1", f"Mission complete: {EP['cleared']}/{EP['total_targets']} targets cleared",
                 cam_wide, (-0.6, 0.26, -1.6), size=0.045, mat=hud_green)
out2 = make_text("Out2",
                 f"Total dV {EP['total_delta_v']:,.0f} m/s of {EP['fuel_budget']:,.0f} | "
                 f"median decision latency 930 us",
                 cam_wide, (-0.6, 0.2, -1.6), size=0.029)
show_between(out1, INTRO + MISSION + 1, TOTAL + 1)
show_between(out2, INTRO + MISSION + 1, TOTAL + 1)

# per-hop HUD (chase cam)
fuel = EP["fuel_budget"]
cleared = 0
for i, hop in enumerate(HOPS):
    f0 = INTRO + i * (TRANSFER + PAUSE) + 1
    f1 = f0 + TRANSFER + PAUSE
    cleared += 1
    line1 = make_text(f"hud1_{i}",
                      f"HOP {i + 1}/{N_HOPS}  >>  {hop['target_name']}",
                      cam_chase, (-0.72, -0.30, -1.6), size=0.045, mat=hud_orange)
    line2 = make_text(f"hud2_{i}",
                      f"dV {hop['delta_v']:,.0f} m/s   |   fuel left {hop['fuel_after']:,.0f} m/s"
                      f"   |   cleared {cleared}/{EP['total_targets']}",
                      cam_chase, (-0.72, -0.36, -1.6), size=0.03)
    show_between(line1, f0, f1)
    show_between(line2, f0, f1)
    cap = make_text(f"cap_{i}", "TARGET CAPTURED", cam_chase,
                    (0.0, -0.2, -1.6), size=0.055, mat=hud_green, align="CENTER")
    cf = INTRO + i * (TRANSFER + PAUSE) + TRANSFER
    show_between(cap, cf, cf + PAUSE - 6)

# fuel bar (chase cam, top-left)
bar_bg = bpy.data.meshes.new("barbg")
bar_bg.from_pydata([(0, -0.011, 0), (0.5, -0.011, 0), (0.5, 0.011, 0), (0, 0.011, 0)],
                   [], [(0, 1, 2, 3)])
bar_bg_o = bpy.data.objects.new("BarBG", bar_bg)
bar_bg_o.data.materials.append(emission_mat("BarBGMat", (0.12, 0.14, 0.2), 1.0))
bar_bg_o.parent = cam_chase
bar_bg_o.location = (-0.72, 0.355, -1.6)
scene.collection.objects.link(bar_bg_o)

bar = bpy.data.meshes.new("bar")
bar.from_pydata([(0, -0.008, 0.001), (0.5, -0.008, 0.001), (0.5, 0.008, 0.001), (0, 0.008, 0.001)],
                [], [(0, 1, 2, 3)])
bar_o = bpy.data.objects.new("Bar", bar)
bar_o.data.materials.append(emission_mat("BarMat", (0.15, 1.0, 0.45), 2.5))
bar_o.parent = cam_chase
bar_o.location = (-0.72, 0.355, -1.6)
scene.collection.objects.link(bar_o)
make_text("FuelLbl", "FUEL", cam_chase, (-0.72, 0.375, -1.6), size=0.026)

bar_o.scale = (1.0, 1.0, 1.0)
keyf(bar_o, "scale", INTRO)
frac_prev = 1.0
for i, hop in enumerate(HOPS):
    cf = INTRO + i * (TRANSFER + PAUSE) + TRANSFER
    frac = hop["fuel_after"] / fuel
    bar_o.scale = (frac_prev, 1.0, 1.0)
    keyf(bar_o, "scale", cf - TRANSFER + 4)
    bar_o.scale = (frac, 1.0, 1.0)
    keyf(bar_o, "scale", cf)
    frac_prev = frac

for o in (bar_o, bar_bg_o):
    show_between(o, INTRO + 1, INTRO + MISSION)

# ---------------------------------------------------------------- compositor glare
try:
    scene.use_nodes = True
    ct = scene.node_tree
    ct.nodes.clear()
    rl = ct.nodes.new("CompositorNodeRLayers")
    glare = ct.nodes.new("CompositorNodeGlare")
    glare.glare_type = "BLOOM"
    glare.quality = "MEDIUM"
    glare.mix = -0.35
    comp = ct.nodes.new("CompositorNodeComposite")
    ct.links.new(rl.outputs["Image"], glare.inputs["Image"])
    ct.links.new(glare.outputs["Image"], comp.inputs["Image"])
except Exception as exc:
    print("compositor glare skipped:", exc)

# ---------------------------------------------------------------- render
os.makedirs(OUT_DIR, exist_ok=True)

def render_still(frame, name):
    scene.frame_set(frame)
    scene.render.filepath = os.path.join(OUT_DIR, name)
    scene.render.image_settings.file_format = "PNG"
    bpy.ops.render.render(write_still=True)
    print("STILL:", name)

if MODE in ("stills", "both"):
    render_still(1, "still_clean_wide.png")
    render_still(70, "still_intro_wide.png")
    render_still(INTRO + 60, "still_transfer_chase.png")
    cf = INTRO + 2 * (TRANSFER + PAUSE) + TRANSFER + 4
    render_still(cf, "still_capture.png")
    render_still(INTRO + MISSION + 70, "still_outro_trail.png")

bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT_DIR, "mission_scene.blend"))
print("SCENE SAVED")

if MODE in ("anim", "both"):
    frames_dir = os.path.join(OUT_DIR, "frames")
    os.makedirs(frames_dir, exist_ok=True)
    scene.render.image_settings.file_format = "PNG"
    scene.render.filepath = os.path.join(frames_dir, "frame_")
    bpy.ops.render.render(animation=True)
    print("ANIM DONE")
