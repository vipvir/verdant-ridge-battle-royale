#!/usr/bin/env python3
"""Headless Blender studio character renderer (for GitHub Actions cloud rendering).
Usage: blender -b -P tools/blender_cloud_render.py -- <model.glb> <out_prefix>
Renders crisp PBR Face Closeup, Full Body Front, and 3/4 Back PNGs via Cycles CPU + OIDN,
and inspects skeleton/mesh compatibility metrics into <out_prefix>_info.json.
"""
import json
import math
import os
import sys
import bpy
from mathutils import Vector

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
MODEL_PATH = argv[0] if len(argv) > 0 else "godot_project/assets/characters/male1.glb"
OUT_PREFIX = argv[1] if len(argv) > 1 else "builds/previews/char"

os.makedirs(os.path.dirname(os.path.abspath(OUT_PREFIX)), exist_ok=True)

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=MODEL_PATH)

scene = bpy.context.scene
scene.render.engine = "CYCLES"
scene.cycles.device = "CPU"
scene.cycles.samples = 32
try:
    scene.cycles.use_denoising = True
except Exception:
    pass
scene.render.image_settings.file_format = "PNG"
scene.render.resolution_x = 560
scene.render.resolution_y = 700
vt_items = [i.identifier for i in scene.view_settings.bl_rna.properties["view_transform"].enum_items]
scene.view_settings.view_transform = "AgX" if "AgX" in vt_items else "Filmic"

# Gather mesh stats + world bounding box from evaluated vertices
deps = bpy.context.evaluated_depsgraph_get()
min_v = Vector((1e9, 1e9, 1e9))
max_v = Vector((-1e9, -1e9, -1e9))
vert_count = 0
mesh_verts_world = []

for obj in bpy.data.objects:
    if obj.type != "MESH":
        continue
    ev = obj.evaluated_get(deps)
    me = ev.to_mesh()
    vert_count += len(me.vertices)
    M = ev.matrix_world
    step = max(1, len(me.vertices) // 6000)
    for i, v in enumerate(me.vertices):
        wv = M @ v.co
        for k in range(3):
            if wv[k] < min_v[k]: min_v[k] = wv[k]
            if wv[k] > max_v[k]: max_v[k] = wv[k]
        if i % step == 0:
            mesh_verts_world.append(wv)
    ev.to_mesh_clear()

# Armature info
bones = []
for obj in bpy.data.objects:
    if obj.type == "ARMATURE":
        bones = [b.name for b in obj.data.bones]
        break

h = max(0.2, max_v.z - min_v.z)
cx = 0.5 * (min_v.x + max_v.x)
cy = 0.5 * (min_v.y + max_v.y)
z0 = min_v.z

# Auto-detect character facing direction:
# 1) Best: Armature Eye/Facial bone offset from Head/Neck in world XY (100% immune to pose/hair)
# 2) Fallback: Foot toes vs ankles in XY, default -Y
fwd = Vector((0.0, -1.0, 0.0))
arm_obj = next((o for o in bpy.data.objects if o.type == "ARMATURE"), None)
eye_found = False
if arm_obj:
    Mw = arm_obj.matrix_world
    head_pt = None
    eye_pts = []
    for b in arm_obj.data.bones:
        bn = b.name.lower()
        wp = Mw @ b.head_local
        if ("head" in bn and "share" not in bn and "end" not in bn and "top" not in bn) and head_pt is None:
            head_pt = wp
        elif "eye" in bn and "brow" not in bn and "lid" not in bn and "occl" not in bn and "share" not in bn:
            eye_pts.append(wp)
    if head_pt is not None and eye_pts:
        ec = sum(eye_pts, Vector((0, 0, 0))) / len(eye_pts)
        dxy = Vector((ec.x - head_pt.x, ec.y - head_pt.y, 0.0))
        if dxy.length > 0.005:
            dxy.normalize()
            if abs(dxy.y) >= abs(dxy.x):
                fwd = Vector((0.0, 1.0 if dxy.y > 0 else -1.0, 0.0))
            else:
                fwd = Vector((1.0 if dxy.x > 0 else -1.0, 0.0, 0.0))
            eye_found = True

if not eye_found:
    foot_pts = [v for v in mesh_verts_world if z0 + 0.005 * h <= v.z <= z0 + 0.055 * h]
    shin_pts = [v for v in mesh_verts_world if z0 + 0.12 * h <= v.z <= z0 + 0.25 * h]
    if foot_pts and shin_pts:
        fm = Vector((sum(v.x for v in foot_pts)/len(foot_pts), sum(v.y for v in foot_pts)/len(foot_pts), 0.0))
        sm = Vector((sum(v.x for v in shin_pts)/len(shin_pts), sum(v.y for v in shin_pts)/len(shin_pts), 0.0))
        dxy = fm - sm
        if dxy.length > 0.015 * h:
            dxy.normalize()
            if abs(dxy.y) >= abs(dxy.x):
                fwd = Vector((0.0, 1.0 if dxy.y > 0 else -1.0, 0.0))
            else:
                fwd = Vector((1.0 if dxy.x > 0 else -1.0, 0.0, 0.0))

right = Vector((-fwd.y, fwd.x, 0.0))

# Compute head X/Y centroid specifically so closeup frames face perfectly even in asymmetric poses
head_pts = [v for v in mesh_verts_world if v.z >= z0 + 0.84 * h]
hx = sum(v.x for v in head_pts) / len(head_pts) if head_pts else cx
hy = sum(v.y for v in head_pts) / len(head_pts) if head_pts else cy

# Fix harsh plastic roughness or hidden cornea/eye-occlusion alpha if CC3/Reallusion style
for mat in bpy.data.materials:
    mn = mat.name.lower()
    if any(t in mn for t in ("cornea", "tearline", "eye_occlusion")):
        mat.use_nodes = True
        bsdf = mat.node_tree.nodes.get("Principled BSDF")
        if bsdf and "Alpha" in bsdf.inputs:
            bsdf.inputs["Alpha"].default_value = 0.0
    if mat.use_nodes:
        for nd in mat.node_tree.nodes:
            if nd.type == "BSDF_PRINCIPLED":
                if "Alpha" in nd.inputs and nd.inputs["Alpha"].default_value == 0.0 and not any(t in mn for t in ("cornea", "tearline", "occlusion")):
                    nd.inputs["Alpha"].default_value = 1.0

# Studio world backdrop & 3-point lighting scaled cleanly to character height
world = bpy.data.worlds.new("StudioWorld")
scene.world = world
world.use_nodes = True
bg = world.node_tree.nodes.get("Background")
if bg:
    bg.inputs[0].default_value = (0.045, 0.06, 0.095, 1.0)
    bg.inputs[1].default_value = 0.9

def add_area(name, loc, target, energy, size, color=(1, 1, 1)):
    ld = bpy.data.lights.new(name=name, type="AREA")
    ld.energy = energy
    ld.size = size
    ld.color = color
    lo = bpy.data.objects.new(name, ld)
    scene.collection.objects.link(lo)
    lo.location = Vector(loc)
    direction = Vector(target) - lo.location
    lo.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()

mid = Vector((cx, cy, z0 + h * 0.55))
head_center = Vector((hx, hy, z0 + h * 0.905))
sc2 = (h / 1.7) ** 2
add_area("KeyLight",  mid + fwd * (1.45 * h) + right * (0.95 * h) + Vector((0, 0, 0.85 * h)), mid, energy=130 * sc2, size=1.4 * (h/1.7), color=(1.0, 0.96, 0.92))
add_area("FillLight", mid + fwd * (1.20 * h) - right * (1.15 * h) + Vector((0, 0, 0.30 * h)), mid, energy=65 * sc2, size=1.8 * (h/1.7), color=(0.86, 0.92, 1.0))
add_area("RimLight",  mid - fwd * (1.45 * h) - right * (0.45 * h) + Vector((0, 0, 0.80 * h)), mid, energy=105 * sc2, size=1.2 * (h/1.7), color=(0.78, 0.88, 1.0))

cam_d = bpy.data.cameras.new("StudioCam")
cam_o = bpy.data.objects.new("StudioCam", cam_d)
scene.collection.objects.link(cam_o)
scene.camera = cam_o

def render_shot(suffix, loc, target, lens=55):
    cam_d.lens = lens
    cam_d.clip_start = max(0.01, h * 0.005)
    cam_d.clip_end = max(1000.0, h * 25.0)
    cam_o.location = Vector(loc)
    direction = Vector(target) - cam_o.location
    cam_o.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    out_p = f"{OUT_PREFIX}_{suffix}.png"
    scene.render.filepath = out_p
    bpy.ops.render.render(write_still=True)
    print("Rendered:", out_p)

# 1. Face closeup (framing chin to top of hair clearly)
render_shot("face", head_center + fwd * (0.42 * h) + right * (0.07 * h) + Vector((0, 0, 0.01 * h)), head_center, lens=78)
# 2. Full body 3/4 front
render_shot("front", Vector((cx, cy, z0 + h * 0.52)) + fwd * (1.72 * h) + right * (0.36 * h) + Vector((0, 0, 0.08 * h)), Vector((cx, cy, z0 + h * 0.50)), lens=48)
# 3. Full body 3/4 back
render_shot("back", Vector((cx, cy, z0 + h * 0.52)) - fwd * (1.72 * h) - right * (0.45 * h) + Vector((0, 0, 0.08 * h)), Vector((cx, cy, z0 + h * 0.50)), lens=48)

info = {
    "model": os.path.basename(MODEL_PATH),
    "height_units": round(float(h), 4),
    "vertices": int(vert_count),
    "bones_count": len(bones),
    "sample_bones": bones[:18],
    "fwd_axis": [round(float(x), 3) for x in fwd],
}
with open(f"{OUT_PREFIX}_info.json", "w") as fj:
    json.dump(info, fj, indent=2)
print("Info:", json.dumps(info))
