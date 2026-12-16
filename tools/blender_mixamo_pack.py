#!/usr/bin/env python3
"""
Blender headless packer: imports all Mixamo FBX animation clips in <fbx_dir>,
attaches them cleanly as named actions on a single canonical Mixamo armature,
and exports one unified <out_raw_glb> containing every clip.

Usage: blender -b --python-exit-code 1 -P tools/blender_mixamo_pack.py -- <fbx_dir> <out_raw_glb>
"""
import glob
import os
import sys
import bpy

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
FBX_DIR = argv[0]
OUT_GLB = argv[1]

fbx_files = sorted(glob.glob(os.path.join(FBX_DIR, "*.fbx")))
assert len(fbx_files) > 0, f"No FBX files found in {FBX_DIR}"
print(f"Found {len(fbx_files)} Mixamo FBX files in {FBX_DIR}")

bpy.ops.wm.read_factory_settings(use_empty=True)

# Import the first FBX to establish the base Mixamo X-Bot armature
first_fbx = fbx_files[0]
first_name = os.path.splitext(os.path.basename(first_fbx))[0]
def import_fbx_clean(fpath):
    if hasattr(bpy.ops.wm, "fbx_import"):
        bpy.ops.wm.fbx_import(filepath=fpath)
        return
    try:
        from io_scene_fbx import import_fbx
    except ImportError:
        import glob as _g
        for p in _g.glob("/usr/lib/blender/*/scripts/addons*") + ["/usr/lib/blender/scripts/addons_core"]:
            if p not in sys.path:
                sys.path.append(p)
        from io_scene_fbx import import_fbx
    class _Op:
        def report(self, *a, **kw):
            pass
    import_fbx.load(_Op(), bpy.context, filepath=fpath, use_anim=True, use_custom_normals=True)

import_fbx_clean(first_fbx)

base_arm = next((o for o in bpy.data.objects if o.type == "ARMATURE"), None)
assert base_arm is not None, f"No Armature found in {first_fbx}"
base_arm.name = "MixamoBaseArmature"

actions_map = {}
if base_arm.animation_data and base_arm.animation_data.action:
    act0 = base_arm.animation_data.action
    act0.name = first_name
    act0.use_fake_user = True
    actions_map[first_name] = act0

# Import remaining FBXs cleanly: steal each Action, delete temp armatures/objects
for fpath in fbx_files[1:]:
    cname = os.path.splitext(os.path.basename(fpath))[0]
    before_objs = set(bpy.data.objects.keys())
    before_acts = set(bpy.data.actions.keys())

    import_fbx_clean(fpath)

    new_objs = [bpy.data.objects[k] for k in bpy.data.objects.keys() if k not in before_objs]
    new_acts = [bpy.data.actions[k] for k in bpy.data.actions.keys() if k not in before_acts]

    chosen_act = None
    for o in new_objs:
        if o.type == "ARMATURE" and o.animation_data and o.animation_data.action:
            chosen_act = o.animation_data.action
            break
    if chosen_act is None and new_acts:
        chosen_act = new_acts[0]

    if chosen_act is not None:
        chosen_act.name = cname
        chosen_act.use_fake_user = True
        actions_map[cname] = chosen_act
    else:
        print(f"WARNING: No animation action found in {fpath}")

    for o in new_objs:
        bpy.data.objects.remove(o, do_unlink=True)

print(f"Collected {len(actions_map)} actions: {sorted(actions_map.keys())}")

# Push every action onto its own named NLA track so glTF exporter writes every clip
if base_arm.animation_data is None:
    base_arm.animation_data_create()
base_arm.animation_data.action = None
for tr in list(base_arm.animation_data.nla_tracks):
    base_arm.animation_data.nla_tracks.remove(tr)

for cname, act in sorted(actions_map.items()):
    tr = base_arm.animation_data.nla_tracks.new()
    tr.name = cname
    f0 = int(round(act.frame_range[0]))
    strip = tr.strips.new(cname, f0, act)
    strip.action = act
    if hasattr(strip, "action_slot") and hasattr(act, "slots") and len(act.slots) > 0:
        strip.action_slot = act.slots[0]

# Deselect all except base_arm
bpy.ops.object.select_all(action="DESELECT")
base_arm.select_set(True)
bpy.context.view_layer.objects.active = base_arm

os.makedirs(os.path.dirname(os.path.abspath(OUT_GLB)), exist_ok=True)
rna_props = bpy.ops.export_scene.gltf.get_rna_type().properties
kw = {
    "filepath": OUT_GLB,
    "export_format": "GLB",
    "export_animations": True,
    "export_force_sampling": True,
}
if "export_animation_mode" in rna_props:
    kw["export_animation_mode"] = "NLA_TRACKS"
if "export_nla_strips" in rna_props:
    kw["export_nla_strips"] = True
if "export_nla_strips_merged_animation_name" in rna_props:
    kw["export_nla_strips_merged_animation_name"] = ""
if "export_bake_animation" in rna_props:
    kw["export_bake_animation"] = True

bpy.ops.export_scene.gltf(**kw)
print(f"Exported unified Mixamo raw GLB: {OUT_GLB} ({os.path.getsize(OUT_GLB)//1024} KB)")
