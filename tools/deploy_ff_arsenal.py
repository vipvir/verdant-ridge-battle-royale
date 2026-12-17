#!/usr/bin/env python3
"""
Deploy ALL 43 Free Fire Weapons with Embedded Dual-Socket Nodes (`RightGrip` origin,
`LeftHandIK`, and `Muzzle`) + Garbage-Collected Clean GLBs -> `godot_project/assets/props/`.
"""
import json
import math
import os
import struct
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ART = "/data/user/0/ai.antigem/files/home/.gemini/antigravity-cli/brain/f1e32080-3014-435a-8663-71e3852f0539"
NORM_DIR = os.path.join(ART, "scratch", "props_dl", "ff_guns_norm")
PROPS_DIR = os.path.join(ROOT, "godot_project", "assets", "props")

sys.path.insert(0, os.path.join(ROOT, "tools"))
sys.path.insert(0, os.path.join(ART, "scratch", "props_dl", "ff_guns"))
import deploy_zelina_hd_game as dz
import find_and_plot_gun_sockets as fps
import retarget_anims as rt


def compact_gun_glb_and_add_sockets(src_glb, dst_glb, wname, sock_info):
    pts, _, _ = fps.read_world_tris_fast(src_glb)
    ys = [p[1] for p in pts]; xs = [p[0] for p in pts]
    rgx, rgy, rgz = sock_info["right_grip"]
    lix, liy, liz = sock_info["left_ik"]
    # Exact muzzle tip along +Y barrel at upper receiver barrel height (~65% height)
    y_muzzle = max(ys) - rgy
    x_muzzle = (min(xs) + 0.65 * (max(xs) - min(xs))) - rgx

    g, b = rt.read_glb(src_glb)
    b = bytearray(b)
    nodes = g.get("nodes", [])

    # Garbage-collect unused meshes/materials/images/accessors/bufferViews (strips vector 2nd gun & kord ammo!)
    used_meshes = {n["mesh"] for n in nodes if "mesh" in n}
    used_mats = set()
    used_accs = set()
    for mi in used_meshes:
        for p in g["meshes"][mi]["primitives"]:
            if "material" in p:
                used_mats.add(p["material"])
            if "indices" in p:
                used_accs.add(p["indices"])
            for ai in p["attributes"].values():
                used_accs.add(ai)

    used_texs = set()
    for mi in used_mats:
        m = g["materials"][mi]
        pbr = m.get("pbrMetallicRoughness", {})
        for k in ("baseColorTexture", "metallicRoughnessTexture"):
            if k in pbr: used_texs.add(pbr[k]["index"])
        for k in ("normalTexture", "occlusionTexture", "emissiveTexture"):
            if k in m: used_texs.add(m[k]["index"])
        sg = m.get("extensions", {}).get("KHR_materials_pbrSpecularGlossiness", {})
        for k in ("diffuseTexture", "specularGlossinessTexture"):
            if k in sg: used_texs.add(sg[k]["index"])
    used_imgs = {g["textures"][ti]["source"] for ti in used_texs if ti < len(g.get("textures", [])) and "source" in g["textures"][ti]}

    # Compact used meshes -> materials -> textures -> images -> accessors consistently!
    g.pop("animations", None)
    mesh_map = {}
    new_meshes = []
    for mi in sorted(used_meshes):
        mesh_map[mi] = len(new_meshes)
        new_meshes.append(g["meshes"][mi])
    g["meshes"] = new_meshes
    for n in nodes:
        if "mesh" in n:
            n["mesh"] = mesh_map[n["mesh"]]
    used_meshes = set(range(len(new_meshes)))

    mat_map = {}
    new_mats = []
    for mi in sorted(used_mats):
        mat_map[mi] = len(new_mats)
        new_mats.append(g["materials"][mi])
    g["materials"] = new_mats
    for msh in g["meshes"]:
        for p in msh["primitives"]:
            if "material" in p:
                p["material"] = mat_map[p["material"]]

    tex_map = {}
    new_texs = []
    for ti in sorted(used_texs):
        if ti < len(g.get("textures", [])):
            tex_map[ti] = len(new_texs)
            new_texs.append(g["textures"][ti])
    g["textures"] = new_texs
    for m in g["materials"]:
        pbr = m.get("pbrMetallicRoughness", {})
        for k in ("baseColorTexture", "metallicRoughnessTexture"):
            if k in pbr and pbr[k]["index"] in tex_map:
                pbr[k]["index"] = tex_map[pbr[k]["index"]]
        for k in ("normalTexture", "occlusionTexture", "emissiveTexture"):
            if k in m and m[k]["index"] in tex_map:
                m[k]["index"] = tex_map[m[k]["index"]]
        sg = m.get("extensions", {}).get("KHR_materials_pbrSpecularGlossiness", {})
        for k in ("diffuseTexture", "specularGlossinessTexture"):
            if k in sg and sg[k]["index"] in tex_map:
                sg[k]["index"] = tex_map[sg[k]["index"]]

    if g.get("images"):
        img_map = {}
        new_imgs = []
        for ii in sorted(used_imgs):
            img_map[ii] = len(new_imgs)
            new_imgs.append(g["images"][ii])
        g["images"] = new_imgs
        for tx in g["textures"]:
            if "source" in tx and tx["source"] in img_map:
                tx["source"] = img_map[tx["source"]]

    # Compact used accessors and remap primitive/skin references cleanly (Godot rejects count==0)
    for mi in used_meshes:
        for p in g["meshes"][mi]["primitives"]:
            for tgt in p.get("targets", []):
                for ai in tgt.values():
                    used_accs.add(ai)
    for sk in g.get("skins", []):
        if "inverseBindMatrices" in sk:
            used_accs.add(sk["inverseBindMatrices"])

    acc_map = {}
    new_accs = []
    for ai in sorted(used_accs):
        acc_map[ai] = len(new_accs)
        new_accs.append(g["accessors"][ai])
    g["accessors"] = new_accs

    for mi in used_meshes:
        for p in g["meshes"][mi]["primitives"]:
            if "indices" in p:
                p["indices"] = acc_map[p["indices"]]
            for ak, av in list(p["attributes"].items()):
                p["attributes"][ak] = acc_map[av]
            for tgt in p.get("targets", []):
                for tk, tv in list(tgt.items()):
                    tgt[tk] = acc_map[tv]
    for sk in g.get("skins", []):
        if "inverseBindMatrices" in sk:
            sk["inverseBindMatrices"] = acc_map[sk["inverseBindMatrices"]]

    g, b = dz.compact_glb_buffers(g, b)

    # Shift entire scene by -RightGrip so (0,0,0) = exact RightHand trigger grip,
    # and attach named Node3D sockets: `LeftHandIK` + `Muzzle`!
    sc_idx = g.get("scene", 0)
    scenes = g.get("scenes", [{"nodes": [0]}])
    old_roots = list(scenes[sc_idx].get("nodes", [0]))

    shift_idx = len(nodes)
    nodes.append({
        "name": "WeaponMeshOrigin",
        "translation": [-float(rgx), -float(rgy), -float(rgz)],
        "children": old_roots,
    })
    ik_idx = len(nodes)
    nodes.append({
        "name": "LeftHandIK",
        "translation": [float(lix - rgx), float(liy - rgy), float(liz - rgz)],
    })
    muz_idx = len(nodes)
    nodes.append({
        "name": "Muzzle",
        "translation": [float(x_muzzle), float(y_muzzle), 0.0],
    })
    root_idx = len(nodes)
    nodes.append({
        "name": "DualSocketRoot",
        "children": [shift_idx, ik_idx, muz_idx],
    })
    scenes[sc_idx]["nodes"] = [root_idx]
    g["nodes"] = nodes

    rt.write_glb(dst_glb, g, b)
    print(f"Deployed {wname:14s}: {os.path.getsize(dst_glb)//1024:5d} KB | L_IK=({lix-rgx:+.2f},{liy-rgy:+.2f}) | Muzzle_Y={y_muzzle:+.2f}")


def main():
    with open(os.path.join(NORM_DIR, "weapon_sockets.json"), "r") as f:
        sockets = json.load(f)

    # Note: Do NOT re-shift an already shifted existing prop twice! Store pristine backup of existing 10 once!
    bak_dir = os.path.join(ART, "scratch", "props_dl", "orig_props_bak")
    os.makedirs(bak_dir, exist_ok=True)
    for wname, sk in sorted(sockets.items()):
        norm_p = os.path.join(NORM_DIR, f"{wname}.glb")
        dst_p = os.path.join(PROPS_DIR, f"{wname}.glb")
        if os.path.exists(norm_p):
            src_p = norm_p
        else:
            bak_p = os.path.join(bak_dir, f"{wname}.glb")
            if not os.path.exists(bak_p) and os.path.exists(dst_p):
                import shutil
                shutil.copy2(dst_p, bak_p)
            src_p = bak_p
        compact_gun_glb_and_add_sockets(src_p, dst_p, wname, sk)

    print("ALL 41 FIREARMS + 2 MELEE (katana, pan) READY IN", PROPS_DIR)


if __name__ == "__main__":
    main()
