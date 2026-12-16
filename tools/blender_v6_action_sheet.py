#!/usr/bin/env python3
"""
Cloud Blender Cycles Multi-Action Showcase Renderer for V6 Rigged Heroes.
Usage: blender -b --python-exit-code 1 -P tools/blender_v6_action_sheet.py -- <render_hero.glb> <weapons_dir> <out_prefix> <name_tag>
Renders 6 studio shots: face, idle, run, rifle (Colt M4A1), katana (Katana V4), grenade (M69).
"""
import math
import os
import sys
import bpy
from mathutils import Vector

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
HERO_GLB = argv[0]
WPN_DIR  = argv[1]
OUT_PFX  = argv[2]
TAG      = argv[3] if len(argv) > 3 else "HERO"

os.makedirs(os.path.dirname(os.path.abspath(OUT_PFX)), exist_ok=True)

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=HERO_GLB)

scene = bpy.context.scene
scene.render.engine = "CYCLES"
scene.cycles.device = "CPU"
scene.cycles.samples = 24
try:
    scene.cycles.use_denoising = True
except Exception:
    pass
scene.render.image_settings.file_format = "PNG"
scene.render.resolution_x = 420
scene.render.resolution_y = 530
vt_items = [i.identifier for i in scene.view_settings.bl_rna.properties["view_transform"].enum_items]
scene.view_settings.view_transform = "AgX" if "AgX" in vt_items else "Filmic"

arm_obj = next((o for o in bpy.data.objects if o.type == "ARMATURE"), None)
assert arm_obj is not None, "Missing armature in hero GLB"
mount_obj = bpy.data.objects.get("RightHandWeaponMount")

# Gather all actions by name (Blender sometimes strips or keeps names cleanly)
actions_by_name = {a.name: a for a in bpy.data.actions}

# Import V4 weapons cleanly into separate collections/parents attached to RightHandWeaponMount
def load_weapon(glb_name, offset):
    before = set(bpy.data.objects.keys())
    bpy.ops.import_scene.gltf(filepath=os.path.join(WPN_DIR, glb_name))
    added = [bpy.data.objects[k] for k in bpy.data.objects.keys() if k not in before]
    root = bpy.data.objects.new(f"WPN_{glb_name}", None)
    scene.collection.objects.link(root)
    for o in added:
        if o.parent is None:
            o.parent = root
    if mount_obj is not None:
        root.parent = mount_obj
        root.location = Vector(offset)
        root.rotation_euler = (0.0, 0.0, 0.0)
    elif arm_obj is not None:
        root.parent = arm_obj
        root.parent_type = "BONE"
        root.parent_bone = "mixamorig:RightHand"
        root.location = Vector(offset)
    # Hide initially
    for o in [root] + added:
        o.hide_render = True
        o.hide_viewport = True
    return [root] + added

wpns = {
    "m4a1":    load_weapon("m4a1_v4.glb",    (0.0, 0.04, 0.0)),
    "katana":  load_weapon("katana_v4.glb",  (0.0, 0.02, 0.0)),
    "grenade": load_weapon("grenade_v4.glb", (0.0, 0.01, 0.0)),
}

def show_weapon(wkey):
    for k, objs in wpns.items():
        vis = (k == wkey)
        for o in objs:
            o.hide_render = not vis
            o.hide_viewport = not vis

# Studio backdrop + 3-point lighting
world = bpy.data.worlds.new("StudioWorld")
scene.world = world
world.use_nodes = True
bg = world.node_tree.nodes.get("Background")
if bg:
    bg.inputs[0].default_value = (0.042, 0.058, 0.092, 1.0)
    bg.inputs[1].default_value = 0.95

# Subtle floor pedestal plane with dark studio matte
bpy.ops.mesh.primitive_circle_add(vertices=48, radius=1.2, location=(0, 0, 0.0))
floor_obj = bpy.context.active_object
floor_mat = bpy.data.materials.new("StudioFloor")
floor_mat.use_nodes = True
bsdf = floor_mat.node_tree.nodes.get("Principled BSDF")
if bsdf:
    bsdf.inputs["Base Color"].default_value = (0.055, 0.075, 0.115, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.55
floor_obj.data.materials.append(floor_mat)

def add_area(name, loc, target, energy, size, color=(1, 1, 1)):
    ld = bpy.data.lights.new(name=name, type="AREA")
    ld.energy = energy
    ld.size = size
    ld.color = color
    lo = bpy.data.objects.new(name, ld)
    scene.collection.objects.link(lo)
    lo.location = Vector(loc)
    lo.rotation_euler = (Vector(target) - lo.location).to_track_quat("-Z", "Y").to_euler()

mid = Vector((0.0, 0.0, 0.92))
add_area("KeyLight",  (1.5, -2.4, 2.3), mid, energy=140, size=1.4, color=(1.0, 0.96, 0.92))
add_area("FillLight", (-1.8, -1.9, 1.4), mid, energy=70,  size=1.8, color=(0.84, 0.91, 1.0))
add_area("RimLight",  (-0.5, 2.3, 2.2), mid, energy=115, size=1.2, color=(0.76, 0.88, 1.0))

cam_d = bpy.data.cameras.new("StudioCam")
cam_d.clip_start = 0.02
cam_d.clip_end = 100.0
cam_o = bpy.data.objects.new("StudioCam", cam_d)
scene.collection.objects.link(cam_o)
scene.camera = cam_o

def eval_head_pos():
    deps = bpy.context.evaluated_depsgraph_get()
    arm_ev = arm_obj.evaluated_get(deps)
    hb = arm_ev.pose.bones.get("mixamorig:Head")
    if hb:
        return arm_ev.matrix_world @ hb.head
    return Vector((0.0, 0.0, 1.52))

def eval_hips_xy():
    deps = bpy.context.evaluated_depsgraph_get()
    arm_ev = arm_obj.evaluated_get(deps)
    hb = arm_ev.pose.bones.get("mixamorig:Hips")
    if hb:
        p = arm_ev.matrix_world @ hb.head
        return Vector((p.x, p.y, 0.88))
    return Vector((0.0, 0.0, 0.88))

def set_pose(anim_name, u):
    act = actions_by_name.get(anim_name)
    if act:
        if arm_obj.animation_data is None:
            arm_obj.animation_data_create()
        arm_obj.animation_data.action = act
        f0, f1 = act.frame_range
        scene.frame_set(int(round(f0 + u * max(0.0, f1 - f0))))
    bpy.context.view_layer.update()

# Canonical character faces +Z in glTF => -Y in Blender!
shots = [
    ("face",    "unarmed_idle",  0.10, None,      "face", (0.14, -0.78, 0.08), 75),
    ("idle",    "unarmed_idle",  0.15, None,      "body", (0.88, -2.75, 0.28), 46),
    ("run",     "unarmed_run",   0.35, None,      "body", (1.25, -2.55, 0.28), 46),
    ("rifle",   "rifle_aim_pro", 0.50, "m4a1",    "body", (1.15, -2.55, 0.25), 46),
    ("katana",  "katana_walk",   0.40, "katana",  "body", (1.05, -2.60, 0.26), 46),
    ("grenade", "grenade_ready", 0.45, "grenade", "body", (0.95, -2.65, 0.26), 46),
]

for suffix, anim, u, wkey, mode, offset, lens in shots:
    set_pose(anim, u)
    show_weapon(wkey)
    bpy.context.view_layer.update()
    if mode == "face":
        hp = eval_head_pos() + Vector((0.0, 0.0, 0.06))
        tgt = hp
        loc = hp + Vector(offset)
    else:
        bp = eval_hips_xy()
        tgt = bp
        loc = bp + Vector(offset)
    cam_d.lens = lens
    cam_o.location = loc
    cam_o.rotation_euler = (tgt - loc).to_track_quat("-Z", "Y").to_euler()
    out_p = f"{OUT_PFX}_{suffix}.png"
    scene.render.filepath = out_p
    bpy.ops.render.render(write_still=True)
    print(f"[{TAG}] Rendered {suffix}: {out_p}")
