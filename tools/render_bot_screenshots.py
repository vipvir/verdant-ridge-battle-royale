#!/usr/bin/env python3
"""
Render textured 3D skinned showcase screenshot of all 8 Battle Royale AI Bot species
plus an annotated tactical radar map of all 25 active bot spawns.
Uses tools/skin_render.c + libturbojpeg.so + pure Python PNG codec.
"""
import ctypes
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
ASSETS_DIR = os.path.join(ROOT_DIR, "godot_project", "assets")
SKIN_C = os.path.join(ROOT_DIR, "tools", "skin_render.c")
SKIN_BIN = os.path.join(SCRATCH, "skin_render")


def load_turbojpeg():
    for path in [
        "/data/user/0/ai.antigem/files/usr/lib/libturbojpeg.so.0",
        "/data/user/0/ai.antigem/files/usr/lib/libturbojpeg.so",
    ]:
        if os.path.exists(path):
            lib = ctypes.CDLL(path)
            lib.tjInitDecompress.restype = ctypes.c_void_p
            lib.tjDestroy.argtypes = [ctypes.c_void_p]
            lib.tjDecompressHeader3.argtypes = [
                ctypes.c_void_p, ctypes.c_char_p, ctypes.c_ulong,
                ctypes.POINTER(ctypes.c_int), ctypes.POINTER(ctypes.c_int),
                ctypes.POINTER(ctypes.c_int), ctypes.POINTER(ctypes.c_int),
            ]
            lib.tjDecompress2.argtypes = [
                ctypes.c_void_p, ctypes.c_char_p, ctypes.c_ulong,
                ctypes.c_char_p, ctypes.c_int, ctypes.c_int, ctypes.c_int,
                ctypes.c_int, ctypes.c_int,
            ]
            return lib
    return None


_TJ = load_turbojpeg()


def decode_jpeg_rgba(raw_bytes):
    hnd = _TJ.tjInitDecompress()
    w = ctypes.c_int()
    h = ctypes.c_int()
    subs = ctypes.c_int()
    cs = ctypes.c_int()
    rc = _TJ.tjDecompressHeader3(hnd, raw_bytes, len(raw_bytes), ctypes.byref(w), ctypes.byref(h), ctypes.byref(subs), ctypes.byref(cs))
    if rc != 0:
        _TJ.tjDestroy(hnd)
        raise RuntimeError("tjDecompressHeader3 failed")
    W, H = w.value, h.value
    # TJPF_RGBA = 7
    out_buf = ctypes.create_string_buffer(W * H * 4)
    rc = _TJ.tjDecompress2(hnd, raw_bytes, len(raw_bytes), out_buf, W, 0, H, 7, 0)
    _TJ.tjDestroy(hnd)
    if rc != 0:
        raise RuntimeError("tjDecompress2 failed")
    return W, H, bytearray(out_buf.raw)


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
            w, h, bd, ctype, _c, _f, inter = struct.unpack(">IIBBBBB", cdata)
            assert inter == 0
            chans = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}[ctype]
            stride = (w * chans * bd + 7) // 8
            bpp = max(1, (chans * bd + 7) // 8)
        elif cname == b"PLTE":
            plte = cdata
        elif cname == b"IDAT":
            idat.extend(cdata)
        elif cname == b"IEND":
            break
    raw = zlib.decompress(bytes(idat))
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
    if bd < 8:
        mask = (1 << bd) - 1
        ppb = 8 // bd
        for y in range(h):
            row_off = y * stride
            for x in range(w):
                byte_v = recon[row_off + (x // ppb)]
                shift = 8 - bd * ((x % ppb) + 1)
                val = (byte_v >> shift) & mask
                idx_out = (y * w + x) * 4
                if ctype == 3 and plte:
                    out[idx_out:idx_out+3] = plte[val*3:val*3+3]
                    out[idx_out+3] = 255
                else:
                    g = int(val * 255 / mask)
                    out[idx_out:idx_out+4] = bytes((g, g, g, 255))
        return w, h, out
    if ctype == 6:
        out[:] = recon
    elif ctype == 2:
        for i in range(w * h):
            out[i*4:i*4+3] = recon[i*3:i*3+3]
            out[i*4+3] = 255
    elif ctype == 3 and plte:
        for i in range(w * h):
            ci = recon[i]
            out[i*4:i*4+3] = plte[ci*3:ci*3+3]
            out[i*4+3] = 255
    elif ctype == 0:
        for i in range(w * h):
            g = recon[i]
            out[i*4:i*4+4] = bytes((g, g, g, 255))
    elif ctype == 4:
        for i in range(w * h):
            g = recon[i*2]
            out[i*4:i*4+4] = bytes((g, g, g, recon[i*2+1]))
    return w, h, out


def decode_image_bytes(raw_bytes):
    if raw_bytes[:8] == b"\x89PNG\r\n\x1a\n":
        return decode_png_rgba(raw_bytes)
    if raw_bytes[:2] == b"\xff\xd8" and _TJ is not None:
        return decode_jpeg_rgba(raw_bytes)
    return 2, 2, bytearray([200, 200, 200, 255] * 4)


def inv_m4(M):
    a = [M[r][c] for r in range(4) for c in range(4)]
    inv = [0.0]*16
    inv[0] = a[5]*a[10]*a[15] - a[5]*a[11]*a[14] - a[9]*a[6]*a[15] + a[9]*a[7]*a[14] + a[13]*a[6]*a[11] - a[13]*a[7]*a[10]
    inv[4] = -a[4]*a[10]*a[15] + a[4]*a[11]*a[14] + a[8]*a[6]*a[15] - a[8]*a[7]*a[14] - a[12]*a[6]*a[11] + a[12]*a[7]*a[10]
    inv[8] = a[4]*a[9]*a[15] - a[4]*a[11]*a[13] - a[8]*a[5]*a[15] + a[8]*a[7]*a[13] + a[12]*a[5]*a[11] - a[12]*a[7]*a[9]
    inv[12] = -a[4]*a[9]*a[14] + a[4]*a[10]*a[13] + a[8]*a[5]*a[14] - a[8]*a[6]*a[13] - a[12]*a[5]*a[10] + a[12]*a[6]*a[9]
    inv[1] = -a[1]*a[10]*a[15] + a[1]*a[11]*a[14] + a[9]*a[2]*a[15] - a[9]*a[3]*a[14] - a[13]*a[2]*a[11] + a[13]*a[3]*a[10]
    inv[5] = a[0]*a[10]*a[15] - a[0]*a[11]*a[14] - a[8]*a[2]*a[15] + a[8]*a[3]*a[14] + a[12]*a[2]*a[11] - a[12]*a[3]*a[10]
    inv[9] = -a[0]*a[9]*a[15] + a[0]*a[11]*a[13] + a[8]*a[1]*a[15] - a[8]*a[3]*a[13] - a[12]*a[1]*a[11] + a[12]*a[3]*a[9]
    inv[13] = a[0]*a[9]*a[14] - a[0]*a[10]*a[13] - a[8]*a[1]*a[14] + a[8]*a[2]*a[13] + a[12]*a[1]*a[10] - a[12]*a[2]*a[9]
    inv[2] = a[1]*a[6]*a[15] - a[1]*a[7]*a[14] - a[5]*a[2]*a[15] + a[5]*a[3]*a[14] + a[13]*a[2]*a[7] - a[13]*a[3]*a[6]
    inv[6] = -a[0]*a[6]*a[15] + a[0]*a[7]*a[14] + a[4]*a[2]*a[15] - a[4]*a[3]*a[14] - a[12]*a[2]*a[7] + a[12]*a[3]*a[6]
    inv[10] = a[0]*a[5]*a[15] - a[0]*a[7]*a[13] - a[4]*a[1]*a[15] + a[4]*a[3]*a[13] + a[12]*a[1]*a[7] - a[12]*a[3]*a[5]
    inv[14] = -a[0]*a[5]*a[14] + a[0]*a[6]*a[13] + a[4]*a[1]*a[14] - a[4]*a[2]*a[13] - a[12]*a[1]*a[6] + a[12]*a[2]*a[5]
    inv[3] = -a[1]*a[6]*a[11] + a[1]*a[7]*a[10] + a[5]*a[2]*a[11] - a[5]*a[3]*a[10] - a[9]*a[2]*a[7] + a[9]*a[3]*a[6]
    inv[7] = a[0]*a[6]*a[11] - a[0]*a[7]*a[10] - a[4]*a[2]*a[11] + a[4]*a[3]*a[10] + a[8]*a[2]*a[7] - a[8]*a[3]*a[6]
    inv[11] = -a[0]*a[5]*a[11] + a[0]*a[7]*a[9] + a[4]*a[1]*a[11] - a[4]*a[3]*a[9] - a[8]*a[1]*a[7] + a[8]*a[3]*a[5]
    inv[15] = a[0]*a[5]*a[10] - a[0]*a[6]*a[9] - a[4]*a[1]*a[10] + a[4]*a[2]*a[9] + a[8]*a[1]*a[6] - a[8]*a[2]*a[5]
    det = a[0]*inv[0] + a[1]*inv[4] + a[2]*inv[8] + a[3]*inv[12]
    if abs(det) < 1e-12:
        return [[1,0,0,0],[0,1,0,0],[0,0,1,0],[0,0,0,1]]
    return [[inv[r*4+c]/det for c in range(4)] for r in range(4)]


def read_ibm(g, b, acc_idx):
    raw = rt.read_accessor(g, b, acc_idx)
    return [[[m[c*4+r] for c in range(4)] for r in range(4)] for m in raw]


def rot_y_m4(ang):
    c, s = math.cos(ang), math.sin(ang)
    return [[c, 0.0, s, 0.0], [0.0, 1.0, 0.0, 0.0], [-s, 0.0, c, 0.0], [0.0, 0.0, 0.0, 1.0]]


def render_bot_tile(glb_path, clip_name, u_frac, view_yaw=0.45, tile_w=310, tile_h=310):
    g, b = rt.read_glb(glb_path)
    nodes = g["nodes"]
    pmap = rt.parent_map(nodes)
    rest_G = rt.eval_globals(nodes, pmap)

    # Decode embedded textures (keep solid colors for untextured materials)
    textures = []
    for img_obj in g.get("images", []):
        if "bufferView" in img_obj:
            bv = g["bufferViews"][img_obj["bufferView"]]
            off = bv.get("byteOffset", 0)
            raw_img = bytes(b[off:off+bv["byteLength"]])
            textures.append(decode_image_bytes(raw_img))
        else:
            textures.append((2, 2, bytearray([200, 200, 200, 255]*4)))

    # Map material index -> texture id (creating solid 2x2 tex when needed)
    mat_to_tex = {}
    for mi, mat in enumerate(g.get("materials", [])):
        pbr = mat.get("pbrMetallicRoughness", {})
        bct = pbr.get("baseColorTexture")
        if bct is not None:
            src_img = g["textures"][bct["index"]]["source"]
            mat_to_tex[mi] = src_img
        else:
            col = pbr.get("baseColorFactor", [0.8, 0.8, 0.8, 1.0])
            rgba = bytes([int(max(0, min(255, col[0]*255))), int(max(0, min(255, col[1]*255))), int(max(0, min(255, col[2]*255))), 255] * 4)
            tid = len(textures)
            textures.append((2, 2, bytearray(rgba)))
            mat_to_tex[mi] = tid
    if not textures:
        textures.append((2, 2, bytearray([200, 200, 200, 255]*4)))

    # Collect active mesh nodes referenced in scene graph
    active_nodes = set()
    def walk(ni):
        active_nodes.add(ni)
        for c in nodes[ni].get("children", []):
            walk(c)
    for sc_ni in g.get("scenes", [{}])[0].get("nodes", []):
        walk(sc_ni)

    all_pos, all_nrm, all_uv, all_jid, all_jwt = [], [], [], [], []
    all_idx, all_tex = [], []
    first_mesh_node = None
    for ni in sorted(active_nodes):
        n = nodes[ni]
        if "mesh" not in n:
            continue
        if first_mesh_node is None:
            first_mesh_node = ni
        mesh = g["meshes"][n["mesh"]]
        for pr in mesh.get("primitives", []):
            attrs = pr.get("attributes", {})
            if "POSITION" not in attrs or "indices" not in pr:
                continue
            pos = rt.read_accessor(g, b, attrs["POSITION"])
            nrm = rt.read_accessor(g, b, attrs["NORMAL"]) if "NORMAL" in attrs else [[0,1,0]]*len(pos)
            uv = rt.read_accessor(g, b, attrs["TEXCOORD_0"]) if "TEXCOORD_0" in attrs else [[0,0]]*len(pos)
            if "JOINTS_0" in attrs and "WEIGHTS_0" in attrs and "skin" in n:
                jid = rt.read_accessor(g, b, attrs["JOINTS_0"])
                jwt = rt.read_accessor(g, b, attrs["WEIGHTS_0"])
            else:
                jid = [[0, 0, 0, 0]] * len(pos)
                jwt = [[1.0, 0.0, 0.0, 0.0]] * len(pos)
            idxs = rt.read_accessor(g, b, pr["indices"])
            tid = mat_to_tex.get(pr.get("material", -1), 0)
            vbase = len(all_pos)
            all_pos.extend(pos)
            all_nrm.extend(nrm)
            all_uv.extend(uv)
            all_jid.extend(jid)
            all_jwt.extend(jwt)
            for t in range(0, len(idxs), 3):
                all_idx.append((vbase + idxs[t], vbase + idxs[t+1], vbase + idxs[t+2]))
                all_tex.append(tid)

    skin = g["skins"][0]
    joints = skin["joints"]
    ibms = read_ibm(g, b, skin["inverseBindMatrices"])

    # Evaluate animated joint matrices (ONLY override nodes targeted by animation channels so node['matrix'] stays intact!)
    pose = {}
    anim_byn = {a.get("name", ""): a for a in g.get("animations", [])}
    if clip_name in anim_byn:
        anim = anim_byn[clip_name]
        dur = max((max(rt.read_accessor(g, b, s["input"])) for s in anim["samplers"]), default=1.0)
        t = dur * u_frac
        for ch in anim["channels"]:
            ni = ch["target"]["node"]
            path = ch["target"]["path"]
            if ni not in pose:
                nd = nodes[ni]
                pose[ni] = [list(nd.get("translation", [0,0,0])), list(nd.get("rotation", [0,0,0,1])), list(nd.get("scale", [1,1,1]))]
            samp = anim["samplers"][ch["sampler"]]
            ts = rt.read_accessor(g, b, samp["input"])
            vs = rt.read_accessor(g, b, samp["output"])
            pose[ni][{"translation":0, "rotation":1, "scale":2}[path]] = rt.sample_channel(ts, vs, path, t)

    G = rt.eval_globals(nodes, pmap, pose)
    Jm = [rt.mm4(G[j], ibms[k]) for k, j in enumerate(joints)]

    # Compute exact posed bounding box so we auto-fit model nicely to ~1.7m height standing on y=0
    mins = [1e9, 1e9, 1e9]; maxs = [-1e9, -1e9, -1e9]
    for vi in range(0, len(all_pos), max(1, len(all_pos) // 800)):
        vx, vy, vz = all_pos[vi]
        js = all_jid[vi]; ws = all_jwt[vi]
        wx = wy = wz = 0.0
        for k in range(4):
            w = ws[k]
            if w <= 1e-6: continue
            J = Jm[js[k]]
            wx += w*(J[0][0]*vx+J[0][1]*vy+J[0][2]*vz+J[0][3])
            wy += w*(J[1][0]*vx+J[1][1]*vy+J[1][2]*vz+J[1][3])
            wz += w*(J[2][0]*vx+J[2][1]*vy+J[2][2]*vz+J[2][3])
        mins[0]=min(mins[0],wx); mins[1]=min(mins[1],wy); mins[2]=min(mins[2],wz)
        maxs[0]=max(maxs[0],wx); maxs[1]=max(maxs[1],wy); maxs[2]=max(maxs[2],wz)

    h_raw = max(0.05, maxs[1] - mins[1])
    span = max(h_raw, maxs[0]-mins[0], maxs[2]-mins[2])
    sc = 1.68 / span
    cx = 0.5 * (mins[0] + maxs[0])
    cy = mins[1]
    cz = 0.5 * (mins[2] + maxs[2])

    norm_M = [
        [sc, 0.0, 0.0, -cx * sc],
        [0.0, sc, 0.0, -cy * sc],
        [0.0, 0.0, sc, -cz * sc],
        [0.0, 0.0, 0.0, 1.0],
    ]
    R_view = rot_y_m4(view_yaw)
    X_fit = rt.mm4(R_view, norm_M)
    Jm_norm = [rt.mm4(X_fit, J) for J in Jm]

    mid_y = 0.5 * (maxs[1] - mins[1]) * sc
    cam = (1.35, mid_y + 0.35, 2.35)
    tgt = (0.0, mid_y, 0.0)

    in_bin = os.path.join(SCRATCH, "skin_in.bin")
    out_bin = os.path.join(SCRATCH, "skin_out.bin")
    with open(in_bin, "wb") as f:
        f.write(struct.pack("<ii", tile_w, tile_h))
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
        f.write(struct.pack("<ii", 1, len(joints)))
        f.write(struct.pack("<3f3ff", *cam, *tgt, math.radians(40.0)))
        for M in Jm_norm:
            for r in range(4):
                f.write(struct.pack("<4f", M[r][0], M[r][1], M[r][2], M[r][3]))

    subprocess.run([SKIN_BIN, in_bin, out_bin], check=True)
    with open(out_bin, "rb") as f:
        return f.read(tile_w * tile_h * 3)


def draw_box(buf, W, H, x0, y0, bw, bh, col):
    for py in range(max(0, y0), min(H, y0 + bh)):
        for px in range(max(0, x0), min(W, x0 + bw)):
            di = (py * W + px) * 3
            buf[di], buf[di+1], buf[di+2] = col


def make_bot_roster_sheet():
    subprocess.run(["gcc", "-O3", SKIN_C, "-lm", "-o", SKIN_BIN], check=True)

    TILE_W, TILE_H = 310, 310
    PAD = 16
    COLS, ROWS = 4, 2
    W = COLS * TILE_W + (COLS + 1) * PAD
    H = ROWS * (TILE_H + 34) + (ROWS + 1) * PAD + 52
    canvas = bytearray([18, 23, 31] * (W * H))

    png_util.draw_text_rgb(canvas, W, H, W // 2, 22, "VERDANT RIDGE BR - 8 BOT SPECIES (SKETCHFAB GLBS + LIVE ANIMS)", scale=2, fg=(255, 214, 70))
    png_util.draw_text_rgb(canvas, W, H, W // 2, 46, "25 ACTIVE BOTS: ARMED HUMANS + WILD BEASTS + ALIEN INVADERS", scale=1, fg=(165, 200, 235))

    bots = [
        ("SPECOPS [BOT]",    "SMGwalk",     0.25, "bot_specops.glb",        0.30, (255, 115, 105)),
        ("VANGUARD [BOT]",   "pistol_run",  0.25, "bot_scifi_male.glb",     0.30, (255, 115, 105)),
        ("CYBER GIRL [BOT]", "pistol_walk", 0.25, "bot_cyber_girl.glb",     0.30, (255, 115, 105)),
        ("BUNNY [BOT]",      "pistol_idle", 0.00, "free_fire_character.glb",0.25, (255, 115, 105)),
        ("ALPHA WOLF [BEAST]","01_Run",     0.20, "bot_wolf.glb",           0.65, (255, 190, 75)),
        ("RAPTOR [BEAST]",   "FastWalk",    0.25, "bot_raptor.glb",        -0.85, (255, 190, 75)),
        ("PHOBOS [ALIEN]",   "zbs_attack_justiceSwing", 0.35, "bot_alien_phobos.glb", 0.35, (105, 255, 145)),
        ("GREY ALIEN [ALIEN]","pistol_walk",0.25, "bot_alien_grey.glb",     0.30, (105, 255, 145)),
    ]

    for idx, (label, clip, u, glb_fn, yaw, col) in enumerate(bots):
        rgb = render_bot_tile(os.path.join(ASSETS_DIR, glb_fn), clip, u, view_yaw=yaw, tile_w=TILE_W, tile_h=TILE_H)
        c = idx % COLS
        r = idx // COLS
        x0 = PAD + c * (TILE_W + PAD)
        y0 = 56 + PAD + r * (TILE_H + 34 + PAD)
        draw_box(canvas, W, H, x0 - 2, y0 - 2, TILE_W + 4, TILE_H + 30, (70, 90, 118))
        draw_box(canvas, W, H, x0, y0 + TILE_H, TILE_W, 28, (24, 30, 42))
        for py in range(TILE_H):
            src_row = rgb[py * TILE_W * 3 : (py + 1) * TILE_W * 3]
            dst_off = ((y0 + py) * W + x0) * 3
            canvas[dst_off : dst_off + TILE_W * 3] = src_row
        png_util.draw_text_rgb(canvas, W, H, x0 + TILE_W // 2, y0 + TILE_H + 14, label, scale=2, fg=col)

    out_png = os.path.join(ART_DIR, "bot_roster_showcase.png")
    png_util.write_png(out_png, W, H, 8, 2, bytes(canvas))
    print(f"Wrote {out_png} ({os.path.getsize(out_png):,} bytes)")


def make_bot_map_radar():
    with open(os.path.join(ASSETS_DIR, "minimap_tactical_2048.png"), "rb") as f:
        w, h, rgba = decode_png_rgba(f.read())
    W, H = 1024, 1024
    buf = bytearray(W * H * 3)
    for y in range(H):
        sy = y * 2
        for x in range(W):
            sx = x * 2
            si = (sy * w + sx) * 4
            di = (y * W + x) * 3
            buf[di] = rgba[si]
            buf[di+1] = rgba[si+1]
            buf[di+2] = rgba[si+2]

    def draw_circle(cx, cy, rad, col):
        for dy in range(-rad, rad+1):
            for dx in range(-rad, rad+1):
                if dx*dx + dy*dy <= rad*rad:
                    px, py = cx + dx, cy + dy
                    if 0 <= px < W and 0 <= py < H:
                        di = (py * W + px) * 3
                        buf[di], buf[di+1], buf[di+2] = col

    spawns = [
        ("SPECOPS", 54, 244, "character"), ("CYBER", -12, 256, "character"),
        ("WOLF", 82, 308, "animal"), ("GREY ALIEN", -6, 332, "alien"),
        ("BUNNY", -60, 125, "character"), ("RAPTOR", 125, 195, "animal"),
        ("WOLF", 215, 290, "animal"), ("SCIFI", 360, 290, "character"),
        ("CYBER", 320, 355, "character"), ("SPECOPS", -315, 115, "character"),
        ("WOLF", -265, 65, "animal"), ("RAPTOR", -360, 165, "animal"),
        ("PHOBOS", -345, -285, "alien"), ("GREY ALIEN", -395, -355, "alien"),
        ("SCIFI", -240, -250, "character"), ("PHOBOS", 40, -145, "alien"),
        ("BUNNY", -30, -100, "character"), ("CYBER", 95, -105, "character"),
        ("SPECOPS", 395, -395, "character"), ("SCIFI", 465, -455, "character"),
        ("GREY ALIEN", 355, -460, "alien"), ("RAPTOR", -535, 575, "animal"),
        ("BUNNY", -590, 620, "character"), ("PHOBOS", 725, -535, "alien"),
        ("WOLF", 320, 45, "animal"),
    ]
    for label, wx, wz, cat in spawns:
        px = int((wx + 1024.0) / 2048.0 * W)
        py = int((wz + 1024.0) / 2048.0 * H)
        col = (255, 70, 60) if cat == "character" else ((255, 180, 50) if cat == "animal" else (85, 255, 120))
        draw_circle(px, py, 9, (12, 16, 22))
        draw_circle(px, py, 7, col)
        png_util.draw_text_rgb(buf, W, H, min(px + 38, W - 45), max(12, py - 10), label, scale=1, fg=col)

    plx = int((34.0 + 1024.0) / 2048.0 * W)
    ply = int((282.0 + 1024.0) / 2048.0 * H)
    draw_circle(plx, ply, 11, (12, 16, 22))
    draw_circle(plx, ply, 9, (255, 240, 50))
    png_util.draw_text_rgb(buf, W, H, plx + 48, ply - 10, "PLAYER DROP", scale=1, fg=(255, 240, 75))

    draw_box(buf, W, H, 14, 14, 580, 58, (14, 20, 28))
    png_util.draw_text_rgb(buf, W, H, 304, 28, "TACTICAL RADAR: 25 BOTS + 34 BUILDINGS + BRIDGES", scale=1, fg=(255, 220, 80))
    png_util.draw_text_rgb(buf, W, H, 304, 50, "RED=HUMAN BOTS  ORANGE=WOLF/RAPTOR  GREEN=ALIENS  YELLOW=YOU", scale=1, fg=(220, 235, 248))

    out_png = os.path.join(ART_DIR, "bot_map_radar_v4.png")
    png_util.write_png(out_png, W, H, 8, 2, bytes(buf))
    print(f"Wrote {out_png} ({os.path.getsize(out_png):,} bytes)")


if __name__ == "__main__":
    make_bot_roster_sheet()
    make_bot_map_radar()
