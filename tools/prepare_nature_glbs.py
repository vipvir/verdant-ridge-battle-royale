#!/usr/bin/env python3
"""
Merge & normalize Sketchfab nature GLBs (rocks, pine trees, broadleaf trees, bushes)
into single-root, origin-centered (min_y=0), metric-scale multi-surface GLBs
compatible with Godot 4 MultiMeshInstance3D._extract_first_mesh().
"""
import json
import math
import os
import struct
import sys

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT_DIR, "tools"))
import retarget_anims as rt

SCRATCH = "/data/user/0/ai.antigem/files/home/.gemini/antigravity-cli/brain/f1e32080-3014-435a-8663-71e3852f0539/scratch"
ASSETS = os.path.join(ROOT_DIR, "godot_project", "assets")


def mat3_inv_t(m4):
    # upper-left 3x3 normal matrix
    a = [[m4[r][c] for c in range(3)] for r in range(3)]
    det = (a[0][0]*(a[1][1]*a[2][2]-a[1][2]*a[2][1])
         - a[0][1]*(a[1][0]*a[2][2]-a[1][2]*a[2][0])
         + a[0][2]*(a[1][0]*a[2][1]-a[1][1]*a[2][0]))
    if abs(det) < 1e-12:
        return [[1,0,0],[0,1,0],[0,0,1]]
    inv_d = 1.0 / det
    cof = [
        [(a[1][1]*a[2][2]-a[1][2]*a[2][1])*inv_d, (a[1][2]*a[2][0]-a[1][0]*a[2][2])*inv_d, (a[1][0]*a[2][1]-a[1][1]*a[2][0])*inv_d],
        [(a[0][2]*a[2][1]-a[0][1]*a[2][2])*inv_d, (a[0][0]*a[2][2]-a[0][2]*a[2][0])*inv_d, (a[0][1]*a[2][0]-a[0][0]*a[2][1])*inv_d],
        [(a[0][1]*a[1][2]-a[0][2]*a[1][1])*inv_d, (a[0][2]*a[1][0]-a[0][0]*a[1][2])*inv_d, (a[0][0]*a[1][1]-a[0][1]*a[1][0])*inv_d],
    ]
    return cof  # already transposed cofactor / det? Wait: cof[row][col] is adjugate^T -> return transpose for normal!


def merge_and_normalize_glb(src_path, dst_path, target_height, mesh_node_filter=None, force_alpha_mask=False, double_sided=True):
    g, b = rt.read_glb(src_path)
    nodes = g['nodes']
    pmap = rt.parent_map(nodes)
    G = rt.eval_globals(nodes, pmap)

    # Extract embedded images raw bytes
    imgs_bytes = []
    for img in g.get('images', []):
        if 'bufferView' in img:
            bv = g['bufferViews'][img['bufferView']]
            off = bv.get('byteOffset', 0)
            imgs_bytes.append((img.get('mimeType', 'image/png'), bytes(b[off:off+bv['byteLength']])))

    # Collect geometry grouped by material index
    by_mat = {}  # mat_idx -> {'pos': [], 'nrm': [], 'uv': [], 'idx': []}
    all_pts = []

    for ni, nd in enumerate(nodes):
        if 'mesh' not in nd:
            continue
        if mesh_node_filter and not mesh_node_filter(ni, nd, g):
            continue
        M = G[ni]
        NM = mat3_inv_t(M)
        mesh = g['meshes'][nd['mesh']]
        for pr in mesh.get('primitives', []):
            attrs = pr['attributes']
            if 'POSITION' not in attrs:
                continue
            mat_idx = pr.get('material', 0)
            if mat_idx not in by_mat:
                by_mat[mat_idx] = {'pos': [], 'nrm': [], 'uv': [], 'idx': []}
            bucket = by_mat[mat_idx]

            pos = rt.read_accessor(g, b, attrs['POSITION'])
            nrm = rt.read_accessor(g, b, attrs['NORMAL']) if 'NORMAL' in attrs else [[0.0, 1.0, 0.0]] * len(pos)
            uv  = rt.read_accessor(g, b, attrs['TEXCOORD_0']) if 'TEXCOORD_0' in attrs else [[0.0, 0.0]] * len(pos)
            if 'indices' in pr:
                idxs = rt.read_accessor(g, b, pr['indices'])
            else:
                idxs = list(range(len(pos)))

            vbase = len(bucket['pos'])
            for k in range(len(pos)):
                px, py, pz = pos[k]
                wx = M[0][0]*px + M[0][1]*py + M[0][2]*pz + M[0][3]
                wy = M[1][0]*px + M[1][1]*py + M[1][2]*pz + M[1][3]
                wz = M[2][0]*px + M[2][1]*py + M[2][2]*pz + M[2][3]
                bucket['pos'].append([wx, wy, wz])
                all_pts.append((wx, wy, wz))

                nx, ny, nz = nrm[k]
                wnx = NM[0][0]*nx + NM[0][1]*ny + NM[0][2]*nz
                wny = NM[1][0]*nx + NM[1][1]*ny + NM[1][2]*nz
                wnz = NM[2][0]*nx + NM[2][1]*ny + NM[2][2]*nz
                nl = math.sqrt(wnx*wnx + wny*wny + wnz*wnz) or 1.0
                bucket['nrm'].append([wnx/nl, wny/nl, wnz/nl])
                bucket['uv'].append([float(uv[k][0]), float(uv[k][1])])
            for i in idxs:
                bucket['idx'].append(vbase + int(i))

    assert all_pts, f"No geometry matched in {src_path}"
    mn = [min(p[c] for p in all_pts) for c in range(3)]
    mx = [max(p[c] for p in all_pts) for c in range(3)]
    cur_h = max(1e-6, mx[1] - mn[1])
    sc = target_height / cur_h
    cx = 0.5 * (mn[0] + mx[0])
    cz = 0.5 * (mn[2] + mx[2])
    y0 = mn[1]

    # Bake centering & uniform scaling directly into vertices
    out_bin = bytearray()
    out_bvs = []
    out_accs = []

    def add_bytes(data, target=None):
        while len(out_bin) % 4 != 0:
            out_bin.append(0)
        off = len(out_bin)
        out_bin.extend(data)
        bv = {'buffer': 0, 'byteOffset': off, 'byteLength': len(data)}
        if target is not None:
            bv['target'] = target
        i = len(out_bvs)
        out_bvs.append(bv)
        return i

    out_imgs = []
    out_texs = []
    for i, (mime, raw_i) in enumerate(imgs_bytes):
        bv_i = add_bytes(raw_i)
        out_imgs.append({'bufferView': bv_i, 'mimeType': mime})
        out_texs.append({'sampler': 0, 'source': i})

    # Remap materials
    used_mats = sorted(by_mat.keys())
    mat_remap = {old_i: new_i for new_i, old_i in enumerate(used_mats)}
    out_mats = []
    for old_i in used_mats:
        m_copy = json.loads(json.dumps(g['materials'][old_i])) if old_i < len(g.get('materials', [])) else {'name': f'Mat_{old_i}'}
        if double_sided:
            m_copy['doubleSided'] = True
        if force_alpha_mask and m_copy.get('alphaMode') == 'BLEND':
            m_copy['alphaMode'] = 'MASK'
            m_copy['alphaCutoff'] = 0.42
        # Prevent shiny plastic terrain/rock/foliage reflections
        pbr = m_copy.setdefault('pbrMetallicRoughness', {})
        pbr['metallicFactor'] = 0.0
        pbr['roughnessFactor'] = max(0.82, float(pbr.get('roughnessFactor', 0.88)))
        out_mats.append(m_copy)

    out_prims = []
    for old_i in used_mats:
        bk = by_mat[old_i]
        pos_scaled = [[(p[0]-cx)*sc, (p[1]-y0)*sc, (p[2]-cz)*sc] for p in bk['pos']]
        pos_b = b''.join(struct.pack('<3f', *p) for p in pos_scaled)
        nrm_b = b''.join(struct.pack('<3f', *n) for n in bk['nrm'])
        uv_b  = b''.join(struct.pack('<2f', *u) for u in bk['uv'])
        idx_b = b''.join(struct.pack('<I', i) for i in bk['idx'])

        bv_p = add_bytes(pos_b, 34962)
        bv_n = add_bytes(nrm_b, 34962)
        bv_u = add_bytes(uv_b, 34962)
        bv_i = add_bytes(idx_b, 34963)

        pmin = [min(p[c] for p in pos_scaled) for c in range(3)]
        pmax = [max(p[c] for p in pos_scaled) for c in range(3)]

        ap = len(out_accs); out_accs.append({'bufferView': bv_p, 'componentType': 5126, 'count': len(pos_scaled), 'type': 'VEC3', 'min': pmin, 'max': pmax})
        an = len(out_accs); out_accs.append({'bufferView': bv_n, 'componentType': 5126, 'count': len(pos_scaled), 'type': 'VEC3'})
        au = len(out_accs); out_accs.append({'bufferView': bv_u, 'componentType': 5126, 'count': len(pos_scaled), 'type': 'VEC2'})
        ai = len(out_accs); out_accs.append({'bufferView': bv_i, 'componentType': 5125, 'count': len(bk['idx']), 'type': 'SCALAR'})

        out_prims.append({
            'attributes': {'POSITION': ap, 'NORMAL': an, 'TEXCOORD_0': au},
            'indices': ai,
            'material': mat_remap[old_i],
            'mode': 4,
        })

    out_doc = {
        'asset': {'version': '2.0', 'generator': 'VerdantRidgeNatureNormalizer'},
        'scene': 0,
        'scenes': [{'nodes': [0]}],
        'nodes': [{'name': os.path.splitext(os.path.basename(dst_path))[0], 'mesh': 0}],
        'meshes': [{'name': os.path.splitext(os.path.basename(dst_path))[0], 'primitives': out_prims}],
        'materials': out_mats,
        'textures': out_texs,
        'images': out_imgs,
        'samplers': [{'magFilter': 9729, 'minFilter': 9987, 'wrapS': 10497, 'wrapT': 10497}],
        'accessors': out_accs,
        'bufferViews': out_bvs,
        'buffers': [{'byteLength': len(out_bin)}],
    }
    rt.write_glb(dst_path, out_doc, out_bin)
    print(f"Normalized {os.path.basename(dst_path)}: verts={sum(len(by_mat[k]['pos']) for k in used_mats)}, surfs={len(out_prims)}, size={[round((mx[c]-mn[c])*sc,2) for c in range(3)]}, bytes={os.path.getsize(dst_path):,}")


def main():
    # 1. Realistic Sketchfab PBR Rock Boulder (for MultiMesh boulders + cliff outcrops)
    merge_and_normalize_glb(
        os.path.join(SCRATCH, "sk_rock_boulder.glb"),
        os.path.join(ASSETS, "rock_boulder.glb"),
        target_height=2.8,
        force_alpha_mask=False,
    )

    # 2. Stylized Rock Pack -> pick single big rock mesh[0] so it's a crisp standalone boulder
    merge_and_normalize_glb(
        os.path.join(SCRATCH, "sk_rock_pack.glb"),
        os.path.join(ASSETS, "rock_stylized.glb"),
        target_height=2.4,
        mesh_node_filter=lambda ni, nd, g: nd.get('mesh') == 0,
        force_alpha_mask=False,
    )

    # 3. Realistic Sketchfab Fir/Spruce Pine Tree (42 nodes -> 1 single 2-surface Mesh, MASK needles!)
    merge_and_normalize_glb(
        os.path.join(SCRATCH, "sk_pine_tree.glb"),
        os.path.join(ASSETS, "pine_tree.glb"),
        target_height=11.5,
        force_alpha_mask=True,
    )

    # 4. Realistic Sketchfab Broadleaf Linden Tree (Linden LOD0 -> 2-surface Mesh, MASK leaves)
    broad_src = os.path.join(SCRATCH, "sk_broadleaf_tree.glb")
    if os.path.exists(broad_src) and os.path.getsize(broad_src) > 500000:
        merge_and_normalize_glb(
            broad_src,
            os.path.join(ASSETS, "broadleaf_tree.glb"),
            target_height=11.5,
            force_alpha_mask=True,
        )


if __name__ == "__main__":
    main()
