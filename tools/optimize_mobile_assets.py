#!/usr/bin/env python3
"""
Mobile GPU Optimizer for Verdant Ridge BR:
  1. Decimates broadleaf_tree.glb (46,236 tris -> ~4,200 tris):
     - Bark mesh: spatial vertex clustering with UV seam preservation
     - Foliage leaf-card mesh: connected-component card thinning (keep 30%, expand cards 1.38x)
  2. Decimates bot_alien_grey.glb (55,016 tris -> ~5,500 tris) preserving skin weights & UV seams.
  3. Re-extracts & garbage-collects unreferenced buffers/images in prop_tactical_vest.glb,
     prop_holster.glb, and prop_m4_rifle.glb so only used meshes & textures remain.
"""
import collections
import math
import os
import struct
import sys

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRATCH_DIR = "/data/user/0/ai.antigem/files/home/.gemini/antigravity-cli/brain/f1e32080-3014-435a-8663-71e3852f0539/scratch"
ASSETS_DIR = os.path.join(ROOT_DIR, "godot_project", "assets")
PROPS_DIR = os.path.join(ASSETS_DIR, "props")

sys.path.insert(0, os.path.join(ROOT_DIR, "tools"))
import retarget_anims as ra


def _v_norm(v):
    l = math.sqrt(v[0]*v[0] + v[1]*v[1] + v[2]*v[2])
    return [v[0]/l, v[1]/l, v[2]/l] if l > 1e-8 else [0.0, 1.0, 0.0]


def _append_vec2(g, b, uvs):
    while len(b) % 4 != 0:
        b.append(0)
    off = len(b)
    for u, v in uvs:
        b.extend(struct.pack("<2f", float(u), float(v)))
    bv = len(g["bufferViews"])
    g["bufferViews"].append({"buffer": 0, "byteOffset": off, "byteLength": len(b) - off})
    acc = {"bufferView": bv, "componentType": 5126, "count": len(uvs), "type": "VEC2"}
    ai = len(g["accessors"])
    g["accessors"].append(acc)
    return ai


def _append_u16_or_u32_indices(g, b, idxs):
    while len(b) % 4 != 0:
        b.append(0)
    off = len(b)
    max_i = max(idxs) if idxs else 0
    if max_i < 65535:
        ctype = 5123
        for v in idxs:
            b.extend(struct.pack("<H", v))
    else:
        ctype = 5125
        for v in idxs:
            b.extend(struct.pack("<I", v))
    bv = len(g["bufferViews"])
    g["bufferViews"].append({"buffer": 0, "byteOffset": off, "byteLength": len(b) - off})
    acc = {"bufferView": bv, "componentType": ctype, "count": len(idxs), "type": "SCALAR"}
    ai = len(g["accessors"])
    g["accessors"].append(acc)
    return ai


def _append_joints_u16(g, b, jids):
    while len(b) % 4 != 0:
        b.append(0)
    off = len(b)
    for j in jids:
        b.extend(struct.pack("<4H", int(j[0]), int(j[1]), int(j[2]), int(j[3])))
    bv = len(g["bufferViews"])
    g["bufferViews"].append({"buffer": 0, "byteOffset": off, "byteLength": len(b) - off})
    acc = {"bufferView": bv, "componentType": 5123, "count": len(jids), "type": "VEC4"}
    ai = len(g["accessors"])
    g["accessors"].append(acc)
    return ai


def _decimate_spatial_cluster(g, b, pr, cell_frac=0.035, preserve_skin=False, uv_buckets=3.0):
    attrs = pr["attributes"]
    pos = ra.read_accessor(g, b, attrs["POSITION"])
    nrm = ra.read_accessor(g, b, attrs["NORMAL"]) if "NORMAL" in attrs else [[0.0, 1.0, 0.0]] * len(pos)
    uv = ra.read_accessor(g, b, attrs["TEXCOORD_0"]) if "TEXCOORD_0" in attrs else [[0.0, 0.0]] * len(pos)
    idxs = ra.read_accessor(g, b, pr["indices"])
    has_skin = preserve_skin and ("JOINTS_0" in attrs) and ("WEIGHTS_0" in attrs)
    jid = ra.read_accessor(g, b, attrs["JOINTS_0"]) if has_skin else None
    jwt = ra.read_accessor(g, b, attrs["WEIGHTS_0"]) if has_skin else None

    mins = [min(p[c] for p in pos) for c in range(3)]
    maxs = [max(p[c] for p in pos) for c in range(3)]
    span = max(1e-5, max(maxs[c] - mins[c] for c in range(3)))
    cell_size = span * cell_frac

    clusters = {}
    v_to_new = [0] * len(pos)
    new_pos, new_nrm, new_uv = [], [], []
    new_jid, new_jwt = [], []

    for vi in range(len(pos)):
        px, py, pz = pos[vi]
        u, v = uv[vi]
        key = (
            int(math.floor(px / cell_size)),
            int(math.floor(py / cell_size)),
            int(math.floor(pz / cell_size)),
            int(math.floor(u * uv_buckets)),
            int(math.floor(v * uv_buckets)),
        )
        ci = clusters.get(key)
        if ci is None:
            ci = len(new_pos)
            clusters[key] = ci
            new_pos.append([0.0, 0.0, 0.0])
            new_nrm.append([0.0, 0.0, 0.0])
            new_uv.append([0.0, 0.0])
            if has_skin:
                new_jid.append(list(jid[vi]))
                new_jwt.append(list(jwt[vi]))
            clusters[("cnt", ci)] = 0
        clusters[("cnt", ci)] += 1
        v_to_new[vi] = ci
        new_pos[ci][0] += px; new_pos[ci][1] += py; new_pos[ci][2] += pz
        new_nrm[ci][0] += nrm[vi][0]; new_nrm[ci][1] += nrm[vi][1]; new_nrm[ci][2] += nrm[vi][2]
        new_uv[ci][0] += u; new_uv[ci][1] += v

    for ci in range(len(new_pos)):
        c = float(clusters[("cnt", ci)])
        new_pos[ci] = [new_pos[ci][0]/c, new_pos[ci][1]/c, new_pos[ci][2]/c]
        new_nrm[ci] = _v_norm(new_nrm[ci])
        new_uv[ci] = [new_uv[ci][0]/c, new_uv[ci][1]/c]

    new_idxs = []
    seen_tris = set()
    for t in range(0, len(idxs), 3):
        a, c0, d = v_to_new[idxs[t]], v_to_new[idxs[t+1]], v_to_new[idxs[t+2]]
        if a == c0 or c0 == d or a == d:
            continue
        tri_key = tuple(sorted((a, c0, d)))
        if tri_key in seen_tris:
            continue
        seen_tris.add(tri_key)
        new_idxs.extend((a, c0, d))

    new_attrs = {
        "POSITION": ra.append_accessor(g, b, new_pos, "VEC3", with_minmax=True),
        "NORMAL": ra.append_accessor(g, b, new_nrm, "VEC3"),
        "TEXCOORD_0": _append_vec2(g, b, new_uv),
    }
    if has_skin:
        new_attrs["JOINTS_0"] = _append_joints_u16(g, b, new_jid)
        new_attrs["WEIGHTS_0"] = ra.append_accessor(g, b, new_jwt, "VEC4")
    pr["attributes"] = new_attrs
    pr["indices"] = _append_u16_or_u32_indices(g, b, new_idxs)
    return len(idxs) // 3, len(new_idxs) // 3


def _thin_leaf_cards(g, b, pr, keep_every_n=5, expand=1.55):
    """Thin disconnected leaf-card islands cleanly while expanding kept cards to keep canopy dense."""
    attrs = pr["attributes"]
    pos = ra.read_accessor(g, b, attrs["POSITION"])
    nrm = ra.read_accessor(g, b, attrs["NORMAL"]) if "NORMAL" in attrs else [[0.0, 1.0, 0.0]] * len(pos)
    uv = ra.read_accessor(g, b, attrs["TEXCOORD_0"]) if "TEXCOORD_0" in attrs else [[0.0, 0.0]] * len(pos)
    idxs = ra.read_accessor(g, b, pr["indices"])

    adj = collections.defaultdict(list)
    tris_of_v = collections.defaultdict(list)
    n_tris = len(idxs) // 3
    for ti in range(n_tris):
        a, c0, d = idxs[ti*3], idxs[ti*3+1], idxs[ti*3+2]
        adj[a].extend((c0, d)); adj[c0].extend((a, d)); adj[d].extend((a, c0))
        tris_of_v[a].append(ti); tris_of_v[c0].append(ti); tris_of_v[d].append(ti)

    comp_id = [-1] * len(pos)
    comps = []
    for vi in range(len(pos)):
        if comp_id[vi] != -1 or vi not in tris_of_v:
            continue
        cid = len(comps)
        q = collections.deque([vi])
        comp_id[vi] = cid
        verts_c = []
        while q:
            u = q.popleft()
            verts_c.append(u)
            for nb in adj[u]:
                if comp_id[nb] == -1:
                    comp_id[nb] = cid
                    q.append(nb)
        comps.append(verts_c)

    # Sort components deterministically by centroid so spatial distribution stays even
    comp_centroids = []
    for cid, vs in enumerate(comps):
        cx = sum(pos[v][0] for v in vs) / len(vs)
        cy = sum(pos[v][1] for v in vs) / len(vs)
        cz = sum(pos[v][2] for v in vs) / len(vs)
        comp_centroids.append((round(cy*2.0), round(cx*2.0), round(cz*2.0), cid, (cx, cy, cz)))
    comp_centroids.sort()

    keep_cids = {}
    for rank, (_ry, _rx, _rz, cid, ctr) in enumerate(comp_centroids):
        if rank % keep_every_n == 0:
            keep_cids[cid] = ctr

    remap = {}
    new_pos, new_nrm, new_uv = [], [], []
    new_idxs = []
    for ti in range(n_tris):
        a, c0, d = idxs[ti*3], idxs[ti*3+1], idxs[ti*3+2]
        cid = comp_id[a]
        if cid not in keep_cids:
            continue
        cx, cy, cz = keep_cids[cid]
        for v in (a, c0, d):
            nv = remap.get(v)
            if nv is None:
                nv = len(new_pos)
                remap[v] = nv
                px, py, pz = pos[v]
                new_pos.append([cx + (px - cx)*expand, cy + (py - cy)*expand, cz + (pz - cz)*expand])
                new_nrm.append(nrm[v])
                new_uv.append(uv[v])
            new_idxs.append(nv)

    pr["attributes"] = {
        "POSITION": ra.append_accessor(g, b, new_pos, "VEC3", with_minmax=True),
        "NORMAL": ra.append_accessor(g, b, new_nrm, "VEC3"),
        "TEXCOORD_0": _append_vec2(g, b, new_uv),
    }
    pr["indices"] = _append_u16_or_u32_indices(g, b, new_idxs)
    return n_tris, len(new_idxs) // 3, len(comps), len(keep_cids)


def gc_glb(path):
    """Strip all unreferenced meshes, materials, textures, images, accessors & bufferViews and pack bin cleanly."""
    g, b = ra.read_glb(path)
    used_meshes = set()
    used_skins = set()
    nodes = g.get("nodes", [])

    # Keep only nodes reachable from active scene or animations
    active_nodes = set()
    def walk_n(ni):
        if ni in active_nodes:
            return
        active_nodes.add(ni)
        n = nodes[ni]
        if "mesh" in n: used_meshes.add(n["mesh"])
        if "skin" in n: used_skins.add(n["skin"])
        for c in n.get("children", []):
            walk_n(c)
    for r in g.get("scenes", [{}])[g.get("scene", 0)].get("nodes", []):
        walk_n(r)

    # Compact meshes
    mesh_map = {}
    new_meshes = []
    used_mats = set()
    used_accs = set()
    for mi in sorted(used_meshes):
        mesh_map[mi] = len(new_meshes)
        m = g["meshes"][mi]
        new_meshes.append(m)
        for pr in m.get("primitives", []):
            if "material" in pr: used_mats.add(pr["material"])
            if "indices" in pr: used_accs.add(pr["indices"])
            for ai in pr.get("attributes", {}).values():
                used_accs.add(ai)
    g["meshes"] = new_meshes
    for ni, n in enumerate(nodes):
        if "mesh" in n:
            if ni in active_nodes and n["mesh"] in mesh_map:
                n["mesh"] = mesh_map[n["mesh"]]
            else:
                n.pop("mesh", None)
                n.pop("skin", None)

    # Compact skins & anim accessors (drop unused skins cleanly so stale inverseBindMatrices don't break glTF)
    skin_map = {}
    new_skins = []
    for sk_i in sorted(used_skins):
        skin_map[sk_i] = len(new_skins)
        sk = g["skins"][sk_i]
        if "inverseBindMatrices" in sk:
            used_accs.add(sk["inverseBindMatrices"])
        new_skins.append(sk)
    if new_skins:
        g["skins"] = new_skins
        for n in nodes:
            if "skin" in n and n["skin"] in skin_map:
                n["skin"] = skin_map[n["skin"]]
    else:
        g.pop("skins", None)

    for anim in g.get("animations", []):
        for samp in anim.get("samplers", []):
            used_accs.add(samp["input"])
            used_accs.add(samp["output"])

    # Compact materials -> textures -> images (recursive so extensions like KHR_materials_pbrSpecularGlossiness are kept & remapped!)
    mat_map = {}
    new_mats = []
    used_texs = set()

    def scan_tex(obj):
        if isinstance(obj, dict):
            for k, v in obj.items():
                if "Texture" in str(k) and isinstance(v, dict) and isinstance(v.get("index"), int):
                    used_texs.add(v["index"])
                elif isinstance(v, (dict, list)):
                    scan_tex(v)
        elif isinstance(obj, list):
            for it in obj:
                scan_tex(it)

    for mi in sorted(used_mats):
        mat_map[mi] = len(new_mats)
        mat = g["materials"][mi]
        new_mats.append(mat)
        scan_tex(mat)
    g["materials"] = new_mats
    for m in g["meshes"]:
        for pr in m.get("primitives", []):
            if "material" in pr:
                pr["material"] = mat_map[pr["material"]]

    tex_map = {}
    new_texs = []
    used_imgs = set()
    for ti in sorted(used_texs):
        if ti >= len(g.get("textures", [])): continue
        tex_map[ti] = len(new_texs)
        tx = g["textures"][ti]
        new_texs.append(tx)
        if "source" in tx: used_imgs.add(tx["source"])

    def remap_tex(obj):
        if isinstance(obj, dict):
            for k, v in obj.items():
                if "Texture" in str(k) and isinstance(v, dict) and isinstance(v.get("index"), int) and v["index"] in tex_map:
                    v["index"] = tex_map[v["index"]]
                elif isinstance(v, (dict, list)):
                    remap_tex(v)
        elif isinstance(obj, list):
            for it in obj:
                remap_tex(it)

    if new_texs:
        g["textures"] = new_texs
        for mat in g["materials"]:
            remap_tex(mat)
    else:
        g.pop("textures", None)

    img_map = {}
    new_imgs = []
    used_bvs = set()
    for ii in sorted(used_imgs):
        if ii >= len(g.get("images", [])): continue
        img_map[ii] = len(new_imgs)
        im = g["images"][ii]
        new_imgs.append(im)
        if "bufferView" in im: used_bvs.add(im["bufferView"])
    if new_imgs:
        g["images"] = new_imgs
        for tx in g.get("textures", []):
            if "source" in tx and tx["source"] in img_map:
                tx["source"] = img_map[tx["source"]]
    else:
        g.pop("images", None)

    # Compact accessors
    acc_map = {}
    new_accs = []
    for ai in sorted(used_accs):
        acc_map[ai] = len(new_accs)
        a = g["accessors"][ai]
        new_accs.append(a)
        if "bufferView" in a: used_bvs.add(a["bufferView"])
    g["accessors"] = new_accs
    for m in g["meshes"]:
        for pr in m.get("primitives", []):
            if "indices" in pr: pr["indices"] = acc_map[pr["indices"]]
            for ak in list(pr.get("attributes", {}).keys()):
                pr["attributes"][ak] = acc_map[pr["attributes"][ak]]
    for sk in g.get("skins", []):
        if "inverseBindMatrices" in sk: sk["inverseBindMatrices"] = acc_map[sk["inverseBindMatrices"]]
    for anim in g.get("animations", []):
        for samp in anim.get("samplers", []):
            samp["input"] = acc_map[samp["input"]]
            samp["output"] = acc_map[samp["output"]]

    # Rebuild tightly packed binary buffer from only used bufferViews
    old_bvs = g.get("bufferViews", [])
    new_bvs = []
    bv_map = {}
    new_bin = bytearray()
    for bvi in sorted(used_bvs):
        bv = old_bvs[bvi]
        off = bv.get("byteOffset", 0)
        ln = bv["byteLength"]
        while len(new_bin) % 4 != 0:
            new_bin.append(0)
        new_off = len(new_bin)
        new_bin.extend(b[off : off + ln])
        bv_map[bvi] = len(new_bvs)
        nb = dict(bv)
        nb["byteOffset"] = new_off
        new_bvs.append(nb)
    g["bufferViews"] = new_bvs
    for a in g["accessors"]:
        if "bufferView" in a: a["bufferView"] = bv_map[a["bufferView"]]
    for im in g.get("images", []):
        if "bufferView" in im: im["bufferView"] = bv_map[im["bufferView"]]

    ra.write_glb(path, g, new_bin)


def main():
    # 1. Optimize broadleaf_tree.glb (46k -> ~4.2k tris)
    bl_path = os.path.join(ASSETS_DIR, "broadleaf_tree.glb")
    g, b = ra.read_glb(bl_path)
    p0 = g["meshes"][0]["primitives"][0]
    p1 = g["meshes"][0]["primitives"][1]
    t0_old, t0_new = _decimate_spatial_cluster(g, b, p0, cell_frac=0.085, preserve_skin=False, uv_buckets=2.0)
    t1_old, t1_new, n_cards, k_cards = _thin_leaf_cards(g, b, p1, keep_every_n=9, expand=1.80)
    ra.write_glb(bl_path, g, b)
    gc_glb(bl_path)
    print(f"broadleaf_tree.glb: bark {t0_old}->{t0_new} tris, leaves {t1_old}->{t1_new} tris ({k_cards}/{n_cards} cards), {os.path.getsize(bl_path):,} bytes")

    # 2. Optimize bot_alien_grey.glb (55k -> ~4.5k tris)
    ag_path = os.path.join(ASSETS_DIR, "bot_alien_grey.glb")
    g, b = ra.read_glb(ag_path)
    old_t, new_t = _decimate_spatial_cluster(g, b, g["meshes"][0]["primitives"][0], cell_frac=0.022, preserve_skin=True, uv_buckets=3.0)
    ra.write_glb(ag_path, g, b)
    gc_glb(ag_path)
    print(f"bot_alien_grey.glb: {old_t}->{new_t} tris, {os.path.getsize(ag_path):,} bytes")

    # 3. Garbage-collect prop_tactical_vest.glb, prop_holster.glb, prop_m4_rifle.glb
    for fn in ["prop_tactical_vest.glb", "prop_holster.glb", "prop_m4_rifle.glb"]:
        fp = os.path.join(PROPS_DIR, fn)
        before = os.path.getsize(fp)
        gc_glb(fp)
        after = os.path.getsize(fp)
        print(f"{fn}: GC {before:,} -> {after:,} bytes")


if __name__ == "__main__":
    main()
