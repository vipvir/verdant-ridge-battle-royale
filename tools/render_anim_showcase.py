#!/usr/bin/env python3
"""
Render textured 3D skinned animation showcase PNG sheets from free_fire_character.glb
using compiled C rasterizer (skin_render.c) + write compact skeleton frame data for live 3D html_app viewer.
"""
import json
import math
import os
import struct
import subprocess
import sys
import zlib

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT_DIR, "tools"))
import png_util
import retarget_anims as rt

ART_DIR = "/data/user/0/ai.antigem/files/home/.gemini/antigravity-cli/brain/f1e32080-3014-435a-8663-71e3852f0539"
SCRATCH = os.path.join(ART_DIR, "scratch")
CHAR_GLB = os.path.join(ROOT_DIR, "godot_project", "assets", "free_fire_character.glb")
SKIN_C = os.path.join(ROOT_DIR, "tools", "skin_render.c")
SKIN_BIN = os.path.join(SCRATCH, "skin_render")


def decode_png_rgba(raw_bytes):
    assert raw_bytes[:8] == b"\x89PNG\r\n\x1a\n"
    pos = 8
    w = h = bpp = ctype = 0
    idat = bytearray()
    plte = None
    while pos < len(raw_bytes):
        clen, cname = struct.unpack(">I4s", raw_bytes[pos:pos+8])
        cdata = raw_bytes[pos+8:pos+8+clen]
        pos += 12 + clen
        if cname == b"IHDR":
            w, h, bd, ctype, comp, flt, inter = struct.unpack(">IIBBBBB", cdata)
            assert bd == 8 and inter == 0
            bpp = {0:1, 2:3, 3:1, 4:2, 6:4}[ctype]
        elif cname == b"PLTE":
            plte = cdata
        elif cname == b"IDAT":
            idat.extend(cdata)
        elif cname == b"IEND":
            break
    raw = zlib.decompress(bytes(idat))
    stride = w * bpp
    recon = bytearray(h * stride)
    for y in range(h):
        ft = raw[y * (stride + 1)]
        src_off = y * (stride + 1) + 1
        dst_off = y * stride
        prev_off = (y - 1) * stride
        for x in range(stride):
            v = raw[src_off + x]
            a = recon[dst_off + x - bpp] if x >= bpp else 0
            b = recon[prev_off + x] if y > 0 else 0
            c = recon[prev_off + x - bpp] if (x >= bpp and y > 0) else 0
            if ft == 0:
                val = v
            elif ft == 1:
                val = (v + a) & 0xFF
            elif ft == 2:
                val = (v + b) & 0xFF
            elif ft == 3:
                val = (v + ((a + b) >> 1)) & 0xFF
            elif ft == 4:
                p = a + b - c
                pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
                pr = a if (pa <= pb and pa <= pc) else (b if pb <= pc else c)
                val = (v + pr) & 0xFF
            else:
                val = v
            recon[dst_off + x] = val
    out = bytearray(w * h * 4)
    for i in range(w * h):
        if ctype == 6:
            out[i*4:i*4+4] = recon[i*4:i*4+4]
        elif ctype == 2:
            out[i*4:i*4+3] = recon[i*3:i*3+3]
            out[i*4+3] = 255
        elif ctype == 0:
            g = recon[i]
            out[i*4:i*4+4] = bytes([g, g, g, 255])
        elif ctype == 4:
            g, a = recon[i*2], recon[i*2+1]
            out[i*4:i*4+4] = bytes([g, g, g, a])
        elif ctype == 3:
            idx = recon[i]
            out[i*4:i*4+3] = plte[idx*3:idx*3+3]
            out[i*4+3] = 255
    return w, h, bytes(out)


def inv_m4(m):
    # Affine / rigid-or-uniform-scale 4x4 inverse via Gauss-Jordan
    a = [list(row) + [1.0 if i == j else 0.0 for j in range(4)] for i, row in enumerate(m)]
    for col in range(4):
        piv = max(range(col, 4), key=lambda r: abs(a[r][col]))
        a[col], a[piv] = a[piv], a[col]
        div = a[col][col]
        a[col] = [x / div for x in a[col]]
        for r in range(4):
            if r != col and abs(a[r][col]) > 1e-12:
                f = a[r][col]
                a[r] = [a[r][c] - f * a[col][c] for c in range(8)]
    return [row[4:] for row in a]


def read_ibm(g, b, idx):
    acc = g['accessors'][idx]
    bv = g['bufferViews'][acc['bufferView']]
    off = bv.get('byteOffset', 0) + acc.get('byteOffset', 0)
    mats = []
    for i in range(acc['count']):
        m = struct.unpack_from('<16f', b, off + i * 64)
        # glTF MAT4 is column-major -> convert to row-major 4x4
        mats.append([
            [m[0], m[4], m[8],  m[12]],
            [m[1], m[5], m[9],  m[13]],
            [m[2], m[6], m[10], m[14]],
            [m[3], m[7], m[11], m[15]],
        ])
    return mats


def eval_anim_G(g, b, pmap, anim, t):
    ch_data = {}
    for ch in anim['channels']:
        samp = anim['samplers'][ch['sampler']]
        ch_data[(ch['target']['node'], ch['target']['path'])] = (
            rt.read_accessor(g, b, samp['input']),
            rt.read_accessor(g, b, samp['output']),
        )
    pose = {}
    for (i, path), (times, vals) in ch_data.items():
        if i not in pose:
            nd = g['nodes'][i]
            pose[i] = [
                list(nd.get('translation', [0.0, 0.0, 0.0])),
                list(nd.get('rotation', [0.0, 0.0, 0.0, 1.0])),
                list(nd.get('scale', [1.0, 1.0, 1.0])),
            ]
        val = rt.sample_channel(times, vals, path, t)
        if path == 'translation':
            pose[i][0] = val
        elif path == 'rotation':
            pose[i][1] = val
        elif path == 'scale':
            pose[i][2] = val
    return rt.eval_globals(g['nodes'], pmap, pose), ch_data


def build_grid_png(out_path, title, cells, tile_w, tile_h, cols, rendered_tiles):
    rows = (len(cells) + cols - 1) // cols
    hdr_h = 46
    pad = 10
    W = cols * tile_w + (cols + 1) * pad
    H = hdr_h + rows * (tile_h + 28) + pad
    buf = bytearray([16, 20, 28] * (W * H))
    png_util.draw_text_rgb(buf, W, H, W // 2, 23, title, scale=2, fg=(255, 224, 96))
    for idx, (label, _clip, _u, _cam, _tgt) in enumerate(cells):
        r = idx // cols
        c = idx % cols
        ox = pad + c * (tile_w + pad)
        oy = hdr_h + r * (tile_h + 28)
        rgb = rendered_tiles[idx]
        row_bytes = tile_w * 3
        for py in range(tile_h):
            dst_off = ((oy + py) * W + ox) * 3
            src_off = py * row_bytes
            buf[dst_off:dst_off + row_bytes] = rgb[src_off:src_off + row_bytes]
        png_util.draw_text_rgb(buf, W, H, ox + tile_w // 2, oy + tile_h + 13, label, scale=2, fg=(220, 234, 248))
    png_util.write_png(out_path, W, H, 8, 2, bytes(buf))
    print(f"Saved {out_path} ({W}x{H})")


def main():
    subprocess.check_call(["gcc", "-O3", SKIN_C, "-lm", "-o", SKIN_BIN])
    g, b = rt.read_glb(CHAR_GLB)
    nodes = g['nodes']
    pmap = rt.parent_map(nodes)
    byn = {n.get('name'): i for i, n in enumerate(nodes)}

    # Decode textures
    textures = []
    for img_obj in g['images']:
        bv = g['bufferViews'][img_obj['bufferView']]
        off = bv.get('byteOffset', 0)
        raw_png = bytes(b[off:off+bv['byteLength']])
        textures.append(decode_png_rgba(raw_png))

    # Collect all 8 skinned meshes in one flat buffer
    all_pos, all_nrm, all_uv, all_jid, all_jwt = [], [], [], [], []
    all_idx, all_tex = [], []
    mesh_nodes = [i for i, n in enumerate(nodes) if 'mesh' in n]
    for ni in mesh_nodes:
        pr = g['meshes'][nodes[ni]['mesh']]['primitives'][0]
        attrs = pr['attributes']
        pos = rt.read_accessor(g, b, attrs['POSITION'])
        nrm = rt.read_accessor(g, b, attrs['NORMAL'])
        uv  = rt.read_accessor(g, b, attrs['TEXCOORD_0'])
        jid = rt.read_accessor(g, b, attrs['JOINTS_0'])
        jwt = rt.read_accessor(g, b, attrs['WEIGHTS_0'])
        idxs = rt.read_accessor(g, b, pr['indices'])
        tid = g['materials'][pr['material']]['pbrMetallicRoughness']['baseColorTexture']['index']
        vbase = len(all_pos)
        all_pos.extend(pos)
        all_nrm.extend(nrm)
        all_uv.extend(uv)
        all_jid.extend(jid)
        all_jwt.extend(jwt)
        for t in range(0, len(idxs), 3):
            all_idx.append((vbase + idxs[t], vbase + idxs[t+1], vbase + idxs[t+2]))
            all_tex.append(tid)

    skin = g['skins'][0]
    joints = skin['joints']
    ibms = read_ibm(g, b, skin['inverseBindMatrices'])
    # Object_6..Object_20 are children of Object_3 (identity) inside RootNode
    # Compute inv(G_mesh) using first mesh node
    rest_G = rt.eval_globals(nodes, pmap)
    inv_mesh_G = inv_m4(rest_G[mesh_nodes[0]])

    anim_byn = {a['name']: a for a in g['animations']}

    # Define 2 crisp showcase sheets (tile 280x280 each)
    TILE_W, TILE_H = 280, 280
    FOV = math.radians(42.0)

    sheet1_cells = [
        ("UNARMED IDLE",        "unarmed_idle", 0.0,  (0.55, 0.52, 1.35), (0.0, 0.42, 0.0)),
        ("UNARMED WALK (L)",    "unarmed_walk", 0.0,  (1.25, 0.55, 0.72), (0.0, 0.42, 0.0)),
        ("UNARMED WALK (R)",    "unarmed_walk", 0.50, (1.25, 0.55, 0.72), (0.0, 0.42, 0.0)),
        ("UNARMED RUN (1)",     "unarmed_run",  0.0,  (1.30, 0.52, 0.70), (0.0, 0.40, 0.0)),
        ("UNARMED RUN (2)",     "unarmed_run",  0.50, (1.30, 0.52, 0.70), (0.0, 0.40, 0.0)),
        ("UNARMED JUMP",        "unarmed_jump", 0.50, (1.35, 0.75, 0.85), (0.0, 0.62, 0.0)),
        ("PISTOL IDLE",         "pistol_idle",  0.0,  (0.75, 0.55, 1.25), (0.0, 0.42, 0.0)),
        ("PISTOL WALK",         "pistol_walk",  0.25, (1.25, 0.55, 0.75), (0.0, 0.42, 0.0)),
        ("PISTOL RUN",          "pistol_run",   0.25, (1.30, 0.52, 0.72), (0.0, 0.40, 0.0)),
        ("PISTOL STRAFE L",     "pistol_strafe_left", 0.50, (0.70, 0.52, 1.30), (0.0, 0.42, 0.0)),
        ("PISTOL STRAFE R",     "pistol_strafe_right", 0.50, (-0.70, 0.52, 1.30), (0.0, 0.42, 0.0)),
        ("PISTOL JUMP",         "pistol_jump",  0.50, (1.30, 0.65, 0.82), (0.0, 0.50, 0.0)),
    ]

    sheet2_cells = [
        ("CROUCH IDLE",         "crouch_idle",  0.0,  (0.95, 0.45, 0.95), (0.0, 0.28, 0.0)),
        ("CROUCH WALK (L)",     "crouch_walk",  0.25, (1.10, 0.42, 0.65), (0.0, 0.30, 0.0)),
        ("CROUCH WALK (R)",     "crouch_walk",  0.75, (1.10, 0.42, 0.65), (0.0, 0.30, 0.0)),
        ("PRONE IDLE",          "prone_idle",   0.0,  (1.05, 0.42, 0.82), (0.0, 0.14, 0.0)),
        ("PRONE CRAWL (1)",     "prone_crawl",  0.25, (1.05, 0.42, 0.82), (0.0, 0.14, 0.0)),
        ("PRONE CRAWL (2)",     "prone_crawl",  0.75, (1.05, 0.42, 0.82), (0.0, 0.14, 0.0)),
        ("KATANA WINDUP",       "katana_slash", 0.25, (0.85, 0.58, 1.25), (0.0, 0.42, 0.0)),
        ("KATANA SLASH",        "katana_slash", 0.58, (0.85, 0.58, 1.25), (0.0, 0.42, 0.0)),
    ]

    all_cells = sheet1_cells + sheet2_cells
    in_bin = os.path.join(SCRATCH, "skin_in.bin")
    out_bin = os.path.join(SCRATCH, "skin_out.bin")

    with open(in_bin, "wb") as f:
        f.write(struct.pack("<ii", TILE_W, TILE_H))
        f.write(struct.pack("<i", len(textures)))
        for tw, th, rgba in textures:
            f.write(struct.pack("<ii", tw, th))
            f.write(rgba)
        f.write(struct.pack("<i", len(all_pos)))
        for x, y, z in all_pos: f.write(struct.pack("<3f", x, y, z))
        for x, y, z in all_nrm: f.write(struct.pack("<3f", x, y, z))
        for u, v in all_uv:     f.write(struct.pack("<2f", u, v))
        for j in all_jid:       f.write(struct.pack("<4H", *j))
        for w in all_jwt:       f.write(struct.pack("<4f", *w))
        f.write(struct.pack("<i", len(all_idx)))
        for t in all_idx:       f.write(struct.pack("<3i", *t))
        f.write(bytes(all_tex))
        f.write(struct.pack("<ii", len(all_cells), len(joints)))

        for _label, clip_name, u, cam, tgt in all_cells:
            anim = anim_byn[clip_name]
            dur = max(max(rt.read_accessor(g, b, s['input'])) for s in anim['samplers'])
            G, _ = eval_anim_G(g, b, pmap, anim, u * dur)
            f.write(struct.pack("<3f3ff", cam[0], cam[1], cam[2], tgt[0], tgt[1], tgt[2], FOV))
            for ji, jnode in enumerate(joints):
                M = rt.mm4(G[jnode], ibms[ji])
                for row in M:
                    f.write(struct.pack("<4f", *row))

    subprocess.check_call([SKIN_BIN, in_bin, out_bin])
    tile_sz = TILE_W * TILE_H * 3
    with open(out_bin, "rb") as f:
        raw_out = f.read()

    tiles1 = [raw_out[i*tile_sz:(i+1)*tile_sz] for i in range(len(sheet1_cells))]
    tiles2 = [raw_out[(len(sheet1_cells)+i)*tile_sz:(len(sheet1_cells)+i+1)*tile_sz] for i in range(len(sheet2_cells))]

    p1 = os.path.join(ART_DIR, "anim_showcase_1_stand.png")
    p2 = os.path.join(ART_DIR, "anim_showcase_2_tactical.png")
    build_grid_png(p1, "FREE FIRE BUNNY - UNARMED & PISTOL LOCOMOTION", sheet1_cells, TILE_W, TILE_H, 4, tiles1)
    build_grid_png(p2, "FREE FIRE BUNNY - CROUCH, PRONE & KATANA SLASH", sheet2_cells, TILE_W, TILE_H, 4, tiles2)

    # Also export lightweight bone frame JSON for interactive html_app 3D player
    viewer_bones = [
        'mixamorig:Hips_01', 'mixamorig:Spine2_04', 'mixamorig:Head_06',
        'mixamorig:LeftArm_09', 'mixamorig:LeftForeArm_010', 'mixamorig:LeftHand_011',
        'mixamorig:RightArm_033', 'mixamorig:RightForeArm_034', 'mixamorig:RightHand_035',
        'mixamorig:LeftUpLeg_055', 'mixamorig:LeftLeg_056', 'mixamorig:LeftFoot_057', 'mixamorig:LeftToe_End_059',
        'mixamorig:RightUpLeg_060', 'mixamorig:RightLeg_061', 'mixamorig:RightFoot_062', 'mixamorig:RightToe_End_064',
    ]
    viewer_clips = [
        'unarmed_idle', 'unarmed_walk', 'unarmed_run', 'unarmed_jump',
        'pistol_idle', 'pistol_walk', 'pistol_run', 'pistol_jump',
        'crouch_idle', 'crouch_walk', 'prone_idle', 'prone_crawl', 'katana_slash'
    ]
    export = {"bones": [bn.replace("mixamorig:", "").split("_")[0] for bn in viewer_bones], "clips": {}}
    for cname in viewer_clips:
        anim = anim_byn[cname]
        dur = max(max(rt.read_accessor(g, b, s['input'])) for s in anim['samplers'])
        nf = 18 if dur < 1.5 else 24
        frames = []
        for fi in range(nf):
            t = dur * fi / (nf - 1) if nf > 1 else 0.0
            G, _ = eval_anim_G(g, b, pmap, anim, t)
            pts = []
            for bn in viewer_bones:
                M = G[byn[bn]]
                # scale up 2.45x into real meters (~2m tall) for crisp display
                pts.append([round(M[0][3]*2.45, 3), round(M[1][3]*2.45, 3), round(M[2][3]*2.45, 3)])
            frames.append(pts)
        export["clips"][cname] = {"dur": round(dur, 3), "frames": frames}

    json_path = os.path.join(SCRATCH, "anim_viewer_data.json")
    with open(json_path, "w") as f:
        json.dump(export, f, separators=(',', ':'))
    print(f"Exported live 3D viewer data: {json_path} ({os.path.getsize(json_path):,} bytes)")


if __name__ == "__main__":
    main()
