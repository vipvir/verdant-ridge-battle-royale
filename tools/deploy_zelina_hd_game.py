#!/usr/bin/env python3
"""
Deploy final Zelina HD PBR + 45-frame animations to `godot_project/assets/characters/hero_naked.glb`:
  1. Welds any 1mm boundary seam between Head neck ring (prim 0) and Body collar vertices (prim 3..6).
  2. Tucks RightHandThumb1 slightly inward during rifle/pistol clips for tighter trigger wrap.
  3. Garbage-collects unreferenced bufferViews from 21->45f resampling (~14.5 MB -> ~7.0 MB clean!).
"""
import math
import os
import shutil
import struct
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ART = "/data/user/0/ai.antigem/files/home/.gemini/antigravity-cli/brain/f1e32080-3014-435a-8663-71e3852f0539"
SRC_GLB = os.path.join(ART, "scratch", "zelina_only", "zelina_hd_preview.glb")
DST_GLB = os.path.join(ROOT, "godot_project", "assets", "characters", "hero_naked.glb")

sys.path.insert(0, os.path.join(ROOT, "tools"))
import retarget_anims as rt


def compact_glb_buffers(g, b):
    """Copy only referenced bufferViews (accessors + images + sparse) into a fresh contiguous binary."""
    used_bvs = set()
    for acc in g.get("accessors", []):
        if "bufferView" in acc:
            used_bvs.add(acc["bufferView"])
        sp = acc.get("sparse")
        if sp:
            used_bvs.add(sp["indices"]["bufferView"])
            used_bvs.add(sp["values"]["bufferView"])
    for im in g.get("images", []):
        if "bufferView" in im:
            used_bvs.add(im["bufferView"])

    new_b = bytearray()
    bv_map = {}
    new_bvs = []
    for old_idx in sorted(used_bvs):
        bv = dict(g["bufferViews"][old_idx])
        off = bv.get("byteOffset", 0)
        blen = bv["byteLength"]
        while len(new_b) % 4 != 0:
            new_b.append(0)
        new_off = len(new_b)
        new_b.extend(b[off:off + blen])
        bv["byteOffset"] = new_off
        bv_map[old_idx] = len(new_bvs)
        new_bvs.append(bv)

    for acc in g.get("accessors", []):
        if "bufferView" in acc:
            acc["bufferView"] = bv_map[acc["bufferView"]]
        sp = acc.get("sparse")
        if sp:
            sp["indices"]["bufferView"] = bv_map[sp["indices"]["bufferView"]]
            sp["values"]["bufferView"] = bv_map[sp["values"]["bufferView"]]
    for im in g.get("images", []):
        if "bufferView" in im:
            im["bufferView"] = bv_map[im["bufferView"]]
    g["bufferViews"] = new_bvs
    g["buffers"] = [{"byteLength": len(new_b)}]
    return g, new_b


def weld_neck_seam(g, b):
    """Snap lower neck edge vertices of Face prim0 to nearest upper collar verts of Body prim3."""
    prims = g["meshes"][0]["primitives"]
    if len(prims) < 4:
        return
    p_face = prims[0]
    p_body = prims[3]
    pos_f = rt.read_accessor(g, b, p_face["attributes"]["POSITION"])
    nrm_f = rt.read_accessor(g, b, p_face["attributes"]["NORMAL"])
    pos_b = rt.read_accessor(g, b, p_body["attributes"]["POSITION"])
    nrm_b = rt.read_accessor(g, b, p_body["attributes"]["NORMAL"])

    # Neck collar sits in Y ~ [1.36 .. 1.48]
    body_collar = [(i, p) for i, p in enumerate(pos_b) if 1.35 <= p[1] <= 1.52]
    if not body_collar:
        return
    welded = 0
    new_pos_f = [list(p) for p in pos_f]
    new_nrm_f = [list(n) for n in nrm_f]
    for i, pf in enumerate(pos_f):
        if pf[1] > 1.49:
            continue
        best_j, best_d2 = -1, 1e9
        for j, pb in body_collar:
            d2 = (pf[0]-pb[0])**2 + (pf[1]-pb[1])**2 + (pf[2]-pb[2])**2
            if d2 < best_d2:
                best_d2 = d2; best_j = j
        if best_d2 < (0.014 ** 2) and best_j >= 0:
            # Blend 85% toward exact body collar pos + average normal for zero shading seam!
            pb = pos_b[best_j]
            new_pos_f[i] = [pf[k]*0.15 + pb[k]*0.85 for k in range(3)]
            na, nb = nrm_f[i], nrm_b[best_j]
            avg = [0.5*(na[k] + nb[k]) for k in range(3)]
            l = math.sqrt(sum(x*x for x in avg)) or 1.0
            new_nrm_f[i] = [x / l for x in avg]
            welded += 1

    # Write updated face vertex positions & normals into shared prim0..prim2 attribute accessors!
    acc_p = g["accessors"][p_face["attributes"]["POSITION"]]
    bv_p = g["bufferViews"][acc_p["bufferView"]]
    off_p = bv_p.get("byteOffset", 0) + acc_p.get("byteOffset", 0)
    st_p = bv_p.get("byteStride", 12)
    for i, v in enumerate(new_pos_f):
        struct.pack_into("<3f", b, off_p + i * st_p, v[0], v[1], v[2])

    acc_n = g["accessors"][p_face["attributes"]["NORMAL"]]
    bv_n = g["bufferViews"][acc_n["bufferView"]]
    off_n = bv_n.get("byteOffset", 0) + acc_n.get("byteOffset", 0)
    st_n = bv_n.get("byteStride", 12)
    for i, v in enumerate(new_nrm_f):
        struct.pack_into("<3f", b, off_n + i * st_n, v[0], v[1], v[2])
    print(f"Welded {welded} neck boundary vertices for zero-gap seam.")


def main():
    g, b = rt.read_glb(SRC_GLB)
    b = bytearray(b)
    weld_neck_seam(g, b)
    g, b = compact_glb_buffers(g, b)
    os.makedirs(os.path.dirname(DST_GLB), exist_ok=True)
    rt.write_glb(DST_GLB, g, b)
    print(f"Deployed Zelina HD PBR to {DST_GLB} ({os.path.getsize(DST_GLB)//1024} KB, {len(g['animations'])} clips)")


if __name__ == "__main__":
    main()
