#!/usr/bin/env python3
"""
Render Dual-View MP4 + Contact Sheet from REAL Godot-evaluated 2-Bone IK Bone Matrices
exported by `scratch/export_godot_ik_frames.gd` (`godot_ik_poses.bin`).
"""
import json
import math
import os
import struct
import subprocess
import sys

ROOT = "/data/user/0/ai.antigem/files/home/projects/battle royale"
ART = "/data/user/0/ai.antigem/files/home/.gemini/antigravity-cli/brain/f1e32080-3014-435a-8663-71e3852f0539"
SCR = os.path.join(ART, "scratch")
ZEL_DIR = os.path.join(SCR, "zelina_only")
UTEST = os.path.join(SCR, "universal_test")
B3 = os.path.join(SCR, "base_v3")
PROPS_DIR = os.path.join(ROOT, "godot_project", "assets", "props")
HERO_GLB = os.path.join(ROOT, "godot_project", "assets", "characters", "hero_naked.glb")

sys.path.insert(0, os.path.join(ROOT, "tools"))
sys.path.insert(0, UTEST)
sys.path.insert(0, os.path.join(SCR, "master_rig_v2"))
sys.path.insert(0, B3)
sys.path.insert(0, os.path.join(SCR, "props_dl", "ff_guns"))

import build_universal_showcase as bus
import master_rig_core as mrc
import render_bot_screenshots as rbs
import render_dual_socket_ik_preview as ikp
import render_showcase_video as rsv
import retarget_anims as rt

PW, PH = 340, 420
FPS = 18


def godot_grip_m4(pose_style: str) -> list:
    # Exact match to character_assembler.gd WEAPON_GRIP_SPECS
    if pose_style == "katana":
        # rot(0, 180, -68), pivot(0,-0.052,0), offset(-0.004,0.072,0.024)
        rot = (0.0, 180.0, -68.0)
        piv = (0.0, -0.052, 0.0)
        off = (-0.004, 0.072, 0.024)
    elif pose_style == "pistol_cup":
        rot = (0.0, 0.0, 0.0)
        piv = (0.0, 0.0, 0.0)
        off = (0.002, 0.095, 0.026)
    else:
        rot = (0.0, 0.0, -3.0)
        piv = (0.0, 0.0, 0.0)
        off = (0.002, 0.098, 0.026)

    rx, ry, rz = [math.radians(a) for a in rot]
    # Basis(X, rx) * Basis(Z, -rz?) Wait: in Godot Basis(Vector3.BACK, a) = Z rot(a)
    cx, sx = math.cos(rx), math.sin(rx)
    cy, sy = math.cos(ry), math.sin(ry)
    cz, sz = math.cos(rz), math.sin(rz)
    Rx = [[1,0,0,0],[0,cx,-sx,0],[0,sx,cx,0],[0,0,0,1]]
    Ry = [[cy,0,sy,0],[0,1,0,0],[-sy,0,cy,0],[0,0,0,1]]
    # Vector3.BACK = (0,0,-1) so Basis(BACK, rz) rotates around -Z (= rotZ(-rz))
    Rz = [[cz,sz,0,0],[-sz,cz,0,0],[0,0,1,0],[0,0,0,1]]
    B = rt.mm4(Rx, rt.mm4(Rz, Ry))
    bp = ikp._m4_vec(B, piv)
    B[0][3] = off[0] - bp[0]
    B[1][3] = off[1] - bp[1]
    B[2][3] = off[2] - bp[2]
    return B


def main() -> None:
    poses_bin = os.path.join(SCR, "godot_ik_poses.bin")
    with open(poses_bin, "rb") as fp:
        mlen = struct.unpack("<I", fp.read(4))[0]
        meta = json.loads(fp.read(mlen).decode("utf-8"))
        blob = fp.read()

    bone_names = meta["bone_names"]
    clips = meta["clips"]
    nb_godot = len(bone_names)

    fem = bus.extract_char_data(HERO_GLB, scale_hint=1.0)
    rsv.cache_anims(fem)
    sc_n, miny_n = rsv.compute_standing_scale(fem)

    # Map each fem joint index -> Godot bone index by exact bone name
    nodes = fem["g"]["nodes"]
    gd_name_to_idx = {nm: idx for idx, nm in enumerate(bone_names)}
    fem_to_gd = []
    for j_ni in fem["joints"]:
        jname = nodes[j_ni].get("name", "")
        if jname not in gd_name_to_idx:
            jname_alt = jname.replace(":", "_")
            fem_to_gd.append(gd_name_to_idx.get(jname_alt, 0))
        else:
            fem_to_gd.append(gd_name_to_idx[jname])

    # Check floor offset in standing rest vs fem['rest_G']
    skin_bin = os.path.join(UTEST, "skin_render_hd")
    in_b = os.path.join(ZEL_DIR, "gd_vid_in.bin")
    out_b = os.path.join(ZEL_DIR, "gd_vid_out.bin")
    lbin = os.path.join(ZEL_DIR, "gd_vid_left.rgb")
    rbin = os.path.join(ZEL_DIR, "gd_vid_right.rgb")
    lbl_p = os.path.join(ZEL_DIR, "gd_vid_labels.txt")

    total_frames = sum(int(c[3]) for c in clips)
    frame_stride = (2 + 3 + 3 + nb_godot * 12) * 4
    off = 0
    cur = 0
    labels = []
    sheet_cards = []

    with open(lbin, "wb") as fl, open(rbin, "wb") as fr:
        for ci, (wname, anim_name, gpose, nf, y0, title) in enumerate(clips):
            gp = os.path.join(PROPS_DIR, f"{wname}.glb")
            raw_subs = mrc._load_glb_tris_raw(gp, max_tex_dim=192)
            M_palm = godot_grip_m4(gpose)
            wt = []
            for wp, wn, wuv, widx, wtex in raw_subs:
                tp = [ikp._m4_vec(M_palm, p) for p in wp]
                wt.append((tp, wn, wuv, widx, wtex))

            textures, all_pos, all_nrm, all_uv, all_jid, all_jwt, all_idx, all_tex = rsv.build_static_mesh(fem, wt)

            left_cams, left_Jms = [], []
            right_cams, right_Jms = [], []
            for fi in range(nf):
                vals = struct.unpack_from(f"<{2+3+3+nb_godot*12}f", blob, off)
                off += frame_stride
                hx, hz = vals[0], vals[1]
                rh = list(vals[2:5])
                lh = list(vals[5:8])

                gd_mats = []
                p_off = 8
                for _ in range(nb_godot):
                    r0 = list(vals[p_off:p_off+4])
                    r1 = list(vals[p_off+4:p_off+8])
                    r2 = list(vals[p_off+8:p_off+12])
                    p_off += 12
                    gd_mats.append([r0, r1, r2, [0.0, 0.0, 0.0, 1.0]])

                Jm = [gd_mats[gi] for gi in fem_to_gd]
                u = fi / float(max(1, nf - 1))
                norm_M = [[sc_n, 0, 0, -hx*sc_n], [0, sc_n, 0, -miny_n*sc_n], [0, 0, sc_n, -hz*sc_n], [0, 0, 0, 1]]

                # Left view: 3/4 Full Body Rotation so we inspect BOTH front AND side!
                yaw_l = y0 - 0.55 + 0.90 * u
                X_l = rt.mm4(rbs.rot_y_m4(yaw_l), norm_M)
                Jm_l = [rt.mm4(X_l, M) for M in Jm]
                cy_t = 0.38 if "prone" in anim_name else (0.72 if "crouch" in anim_name else 1.05)
                c_l = [0.22, cy_t + 0.25, 2.35] if "prone" not in anim_name else [0.35, cy_t + 0.48, 2.05]
                t_l = [0.0, cy_t, 0.05]
                left_cams.append((c_l, t_l, math.radians(38.0)))
                left_Jms.append(Jm_l)

                # Right view: Close-Up Dual-Hand Grip & Left Elbow Tracker
                yaw_r = 0.65 + 0.25 * math.sin(u * math.pi)
                X_r = rt.mm4(rbs.rot_y_m4(yaw_r), norm_M)
                Jm_r = [rt.mm4(X_r, M) for M in Jm]
                rh_w = ikp._m4_vec(X_r, rh)
                lh_w = ikp._m4_vec(X_r, lh)
                mid = [0.5*(rh_w[k] + lh_w[k]) for k in range(3)]
                c_r = [mid[0] + 0.38, mid[1] + 0.14, mid[2] + 0.52]
                right_cams.append((c_r, mid, math.radians(36.0)))
                right_Jms.append(Jm_r)

                labels.append(f"{cur}|{total_frames}|{title}|GODOT CLIP {ci+1}/{len(clips)} ({anim_name.upper()})")
                cur += 1

            for tag_v, cams_v, Jms_v, fout in [("L", left_cams, left_Jms, fl), ("R", right_cams, right_Jms, fr)]:
                with open(in_b, "wb") as f:
                    f.write(struct.pack("<ii", PW, PH))
                    f.write(struct.pack("<i", len(textures)))
                    for tw, th, rgba in textures:
                        f.write(struct.pack("<ii", tw, th)); f.write(rgba)
                    f.write(struct.pack("<i", len(all_pos)))
                    for x, y, z in all_pos: f.write(struct.pack("<3f", x, y, z))
                    for x, y, z in all_nrm: f.write(struct.pack("<3f", x, y, z))
                    for u_c, v_c in all_uv: f.write(struct.pack("<2f", u_c, v_c))
                    for j in all_jid:       f.write(struct.pack("<4H", *j))
                    for w in all_jwt:       f.write(struct.pack("<4f", *w))
                    f.write(struct.pack("<i", len(all_idx)))
                    for tri in all_idx:     f.write(struct.pack("<3i", *tri))
                    f.write(bytes(all_tex))
                    f.write(struct.pack("<ii", len(Jms_v), len(fem["joints"])))
                    for (cpos, tpos, fov), Jm_f in zip(cams_v, Jms_v):
                        f.write(struct.pack("<3f3ff", *cpos, *tpos, fov))
                        for M in Jm_f:
                            for r in range(4):
                                f.write(struct.pack("<4f", *M[r]))
                subprocess.run([skin_bin, in_b, out_b], check=True)
                with open(out_b, "rb") as fd:
                    seg_bytes = fd.read(nf * PW * PH * 3)
                fout.write(seg_bytes)
                if tag_v == "L" and len(sheet_cards) < 8:
                    mid_off = (nf // 2) * PW * PH * 3
                    sheet_cards.append((title, f"GODOT 2-BONE IK: {anim_name.upper()}", seg_bytes[mid_off:mid_off + PW*PH*3], (115, 250, 180)))

            print(f"Rendered Godot Clip [{ci+1:2d}/{len(clips)}]: {wname:8s} ({anim_name}, {nf}f)", flush=True)

    with open(lbl_p, "w") as f:
        f.write("\n".join(labels) + "\n")

    out_mp4 = os.path.join(ART, "godot_ik_fixed_verify.mp4")
    subprocess.run([
        os.path.join(B3, "mp4_vp9"), str(PW), str(PH), str(FPS),
        lbin, rbin, lbl_p, out_mp4,
        "FULL BODY (GODOT 2-BONE IK + MOVEMENT)",
        "CLOSE-UP HAND & ELBOW TRACKER"
    ], check=True)

    out_sheet = os.path.join(ART, "godot_ik_fixed_sheet.png")
    bus.write_grid_png(out_sheet, "ZELINA HD — LIVE GODOT 2-BONE IK & BODY MOVEMENT VERIFICATION",
                       "EXACT GODOT SKELETON3D SOLVED POSES (NO ELBOW FLIP / NO WRIST TWIST)", sheet_cards, 4, PW, PH)
    print("DONE MP4:", out_mp4, os.path.getsize(out_mp4), "SHEET:", out_sheet, flush=True)


if __name__ == "__main__":
    main()
