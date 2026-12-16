#!/usr/bin/env python3
"""
Normalize & extract Sketchfab weapons, consumables, and tactical accessories
into godot_project/assets/props/:
  - prop_medkit.glb
  - prop_grenade.glb
  - prop_drink.glb
  - prop_tactical_vest.glb
  - prop_holster.glb
  - prop_m4_rifle.glb
"""
import json
import os
import struct
import sys

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRATCH_DIR = "/data/user/0/ai.antigem/files/home/.gemini/antigravity-cli/brain/f1e32080-3014-435a-8663-71e3852f0539/scratch"
OUT_DIR = os.path.join(ROOT_DIR, "godot_project", "assets", "props")

sys.path.insert(0, os.path.join(ROOT_DIR, "tools"))
from prepare_external_glbs import normalize_glb, compute_aabb, _mat_mul, _node_mat, _xform
import retarget_anims as ra


def extract_subset_centered(src_path, dst_path, keep_mesh_nodes, target_height=None, fixed_scale=None, center_y=True):
    g, b = ra.read_glb(src_path)
    nodes = g["nodes"]
    pmap = ra.parent_map(nodes)
    G = ra.eval_globals(nodes, pmap)

    if "animations" in g:
        del g["animations"]
    if "cameras" in g:
        del g["cameras"]

    # Detach all scene roots, attach only kept mesh nodes with baked global transforms
    mins = [1e18]*3
    maxs = [-1e18]*3
    new_root_children = []
    for ni in keep_mesh_nodes:
        n = nodes[ni]
        M = G[ni]  # row-major 4x4
        # Convert row-major M -> column-major glTF matrix
        col_m = [
            M[0][0], M[1][0], M[2][0], 0.0,
            M[0][1], M[1][1], M[2][1], 0.0,
            M[0][2], M[1][2], M[2][2], 0.0,
            M[0][3], M[1][3], M[2][3], 1.0,
        ]
        # Replace node transform cleanly
        for k in ("translation", "rotation", "scale", "skin", "children"):
            n.pop(k, None)
        n["matrix"] = col_m
        new_root_children.append(ni)

        m = g["meshes"][n["mesh"]]
        for pr in m.get("primitives", []):
            acc = g["accessors"][pr["attributes"]["POSITION"]]
            if "min" in acc and "max" in acc:
                lo, hi = acc["min"], acc["max"]
                for sx in (lo[0], hi[0]):
                    for sy in (lo[1], hi[1]):
                        for sz in (lo[2], hi[2]):
                            wx = M[0][0]*sx + M[0][1]*sy + M[0][2]*sz + M[0][3]
                            wy = M[1][0]*sx + M[1][1]*sy + M[1][2]*sz + M[1][3]
                            wz = M[2][0]*sx + M[2][1]*sy + M[2][2]*sz + M[2][3]
                            mins[0] = min(mins[0], wx); mins[1] = min(mins[1], wy); mins[2] = min(mins[2], wz)
                            maxs[0] = max(maxs[0], wx); maxs[1] = max(maxs[1], wy); maxs[2] = max(maxs[2], wz)

    cur_h = max(1e-6, maxs[1] - mins[1])
    s = fixed_scale if fixed_scale is not None else (target_height / cur_h if target_height else 1.0)
    cx = 0.5 * (mins[0] + maxs[0])
    cy = 0.5 * (mins[1] + maxs[1]) if center_y else mins[1]
    cz = 0.5 * (mins[2] + maxs[2])
    wrapper_idx = len(nodes)
    nodes.append({
        "name": "GearRoot",
        "translation": [-s * cx, -s * cy, -s * cz],
        "scale": [s, s, s],
        "children": new_root_children,
    })
    g["scenes"] = [{"nodes": [wrapper_idx]}]
    g["scene"] = 0

    os.makedirs(os.path.dirname(dst_path), exist_ok=True)
    ra.write_glb(dst_path, g, b)
    sz_dims = [round((maxs[i] - mins[i]) * s, 3) for i in range(3)]
    print(f"Wrote {os.path.basename(dst_path)} ({os.path.getsize(dst_path):,} bytes) size={sz_dims}")


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    normalize_glb(
        os.path.join(SCRATCH_DIR, "sk_prop_medkit.glb"),
        os.path.join(OUT_DIR, "prop_medkit.glb"),
        target_height=0.22,
    )
    normalize_glb(
        os.path.join(SCRATCH_DIR, "sk_prop_grenade.glb"),
        os.path.join(OUT_DIR, "prop_grenade.glb"),
        target_height=0.18,
    )
    normalize_glb(
        os.path.join(SCRATCH_DIR, "sk_prop_drink.glb"),
        os.path.join(OUT_DIR, "prop_drink.glb"),
        target_height=0.24,
    )
    # Extract Tactical Combat Vest (node 12) & Drop-Leg Holster (node 4) from vest pack
    extract_subset_centered(
        os.path.join(SCRATCH_DIR, "sk_prop_vestpack.glb"),
        os.path.join(OUT_DIR, "prop_tactical_vest.glb"),
        keep_mesh_nodes=[12],
        target_height=0.48,
        center_y=True,
    )
    extract_subset_centered(
        os.path.join(SCRATCH_DIR, "sk_prop_vestpack.glb"),
        os.path.join(OUT_DIR, "prop_holster.glb"),
        keep_mesh_nodes=[4],
        target_height=0.34,
        center_y=True,
    )
    # Extract M4 Rifle body + trigger + bolt catch + safety (excluding FPS hands)
    extract_subset_centered(
        os.path.join(SCRATCH_DIR, "sk_prop_m4.glb"),
        os.path.join(OUT_DIR, "prop_m4_rifle.glb"),
        keep_mesh_nodes=[76, 79, 81, 83],
        fixed_scale=1.0,
        center_y=True,
    )


if __name__ == "__main__":
    main()
