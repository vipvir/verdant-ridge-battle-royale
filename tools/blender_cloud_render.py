#!/usr/bin/env python3
"""Headless Blender studio character renderer (for GitHub Actions cloud rendering).
Usage: blender -b -P tools/blender_cloud_render.py -- <model.glb> <out_prefix>
Renders crisp PBR Face Closeup, Full Body Front, and 3/4 Back PNGs via Cycles CPU + OIDN.
"""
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
scene.cycles.samples = 40
scene.cycles.use_denoising = True
scene.render.image_settings.file_format = "PNG"
scene.render.resolution_x = 720
scene.render.resolution_y = 900
scene.view_settings.view_transform = "AgX" if "AgX" in [i.identifier for i in scene.view_settings.bl_rna.properties["view_transform"].enum_items] else "Filmic"

# Compute world mesh bounding box
min_v = Vector((1e9, 1e9, 1e9))
max_v = Vector((-1e9, -1e9, -1e9))
deps = bpy.context.evaluated_depsgraph_get()
for obj in bpy.data.objects:
    if obj.type != "MESH":
        continue
    for corner in obj.bound_box:
        wc = obj.matrix_world @ Vector(corner)
        for i in range(3):
            min_v[i] = min(min_v[i], wc[i])
            max_v[i] = max(max_v[i], wc[i])

h = max(0.2, max_v.z - min_v.z)
cx = 0.5 * (min_v.x + max_v.x)
cy = 0.5 * (min_v.y + max_v.y)
z0 = min_v.z

# Studio world backdrop & 3-point lighting
world = bpy.data.worlds.new("StudioWorld")
scene.world = world
world.use_nodes = True
bg = world.node_tree.nodes.get("Background")
if bg:
    bg.inputs[0].default_value = (0.045, 0.06, 0.09, 1.0)
    bg.inputs[1].default_value = 0.8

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

mid = (cx, cy, z0 + h * 0.55)
add_area("KeyLight",  (cx + h * 1.1, cy - h * 1.4, z0 + h * 1.4), mid, energy=95 * (h/1.7)**2, size=1.4, color=(1.0, 0.96, 0.92))
add_area("FillLight", (cx - h * 1.3, cy - h * 1.1, z0 + h * 0.8), mid, energy=42 * (h/1.7)**2, size=1.8, color=(0.82, 0.90, 1.0))
add_area("RimLight",  (cx - h * 0.4, cy + h * 1.5, z0 + h * 1.3), mid, energy=70 * (h/1.7)**2, size=1.2, color=(0.75, 0.88, 1.0))

cam_d = bpy.data.cameras.new("StudioCam")
cam_d.lens = 55
cam_o = bpy.data.objects.new("StudioCam", cam_d)
scene.collection.objects.link(cam_o)
scene.camera = cam_o

def render_shot(suffix, loc, target, lens=55):
    cam_d.lens = lens
    cam_o.location = Vector(loc)
    direction = Vector(target) - cam_o.location
    cam_o.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    out_p = f"{OUT_PREFIX}_{suffix}.png"
    scene.render.filepath = out_p
    bpy.ops.render.render(write_still=True)
    print("Rendered:", out_p)

# Shot 1: Face closeup
render_shot("face", (cx + h * 0.08, cy - h * 0.48, z0 + h * 0.89), (cx, cy, z0 + h * 0.88), lens=80)
# Shot 2: Full body front-3/4
render_shot("front", (cx + h * 0.42, cy - h * 1.85, z0 + h * 0.58), (cx, cy, z0 + h * 0.50), lens=50)
# Shot 3: Full body back-3/4
render_shot("back", (cx - h * 0.50, cy + h * 1.85, z0 + h * 0.58), (cx, cy, z0 + h * 0.50), lens=50)
