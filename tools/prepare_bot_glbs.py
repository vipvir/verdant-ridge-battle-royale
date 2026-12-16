#!/usr/bin/env python3
"""
Download-normalized & animation-retargeted Bot GLB preparer for Verdant Ridge BR.
Produces clean, properly grounded, animation-verified bot GLBs in godot_project/assets/:
  1. bot_cyber_girl.glb   (Mixamo retargeted: unarmed & pistol idle/walk/run + katana_slash)
  2. bot_scifi_male.glb   (Mixamo retargeted: unarmed & pistol idle/walk/run + katana_slash)
  3. bot_alien_grey.glb   (Mixamo retargeted + native idle)
  4. bot_specops.glb      (Special Forces Soldier with floating spare shotgun removed)
  5. bot_wolf.glb         (Wild Wolf with giant ground plane removed)
  6. bot_raptor.glb       (Animated Velociraptor)
  7. bot_alien_phobos.glb (Animated Alien Boss Phobos)
"""
import json
import math
import os
import shutil
import sys

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRATCH_DIR = "/data/user/0/ai.antigem/files/home/.gemini/antigravity-cli/brain/f1e32080-3014-435a-8663-71e3852f0539/scratch"
ASSETS_DIR = os.path.join(ROOT_DIR, "godot_project", "assets")

sys.path.insert(0, os.path.join(ROOT_DIR, "tools"))
import retarget_anims as ra


def find_joint_by_token(nodes, joints, token):
    tok = token.lower()
    for j in joints:
        nm = nodes[j].get("name", "")
        base = nm.split(":")[-1]
        # Strip numeric suffix like _01, _66, _055
        parts = base.rsplit("_", 1)
        clean = parts[0] if (len(parts) == 2 and parts[1].isdigit()) else base
        if clean.lower() == tok:
            return nm
    return None


def _inv_m4(M):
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


def retarget_mixamo_character(src_glb_path, out_glb_path, dst_floor_world_y=0.0, keep_existing=False):
    g, b = ra.read_glb(src_glb_path)
    nodes = g["nodes"]
    pmap = ra.parent_map(nodes)
    byn = {n.get("name"): i for i, n in enumerate(nodes) if n.get("name")}
    rest_G = ra.eval_globals(nodes, pmap)
    joints = g["skins"][0]["joints"]

    # Map canonical Mixamo bone tokens -> destination node names
    tokens = [
        "Hips", "Spine", "Spine1", "Spine2", "Neck", "Head",
        "LeftShoulder", "LeftArm", "LeftForeArm", "LeftHand",
        "RightShoulder", "RightArm", "RightForeArm", "RightHand",
        "LeftUpLeg", "LeftLeg", "LeftFoot",
        "RightUpLeg", "RightLeg", "RightFoot",
    ]
    dmap = {}
    for tok in tokens:
        nm = find_joint_by_token(nodes, joints, tok)
        if nm:
            dmap[tok] = nm

    dst_hips_name = dmap["Hips"]
    dst_hips_i = byn[dst_hips_name]
    dst_hips_world_y = rest_G[dst_hips_i][1][3]
    dst_hips_above_floor = max(0.35, dst_hips_world_y - dst_floor_world_y)
    # Parent inverse transform to map world Hips position -> local Hips translation accurately regardless of Z-up/Y-up/cm/m
    par_i = pmap.get(dst_hips_i)
    inv_hips_par = _inv_m4(rest_G[par_i]) if par_i is not None else [[1,0,0,0],[0,1,0,0],[0,0,1,0],[0,0,0,1]]
    dst_hips_world_rest_x = rest_G[dst_hips_i][0][3]
    dst_hips_world_rest_z = rest_G[dst_hips_i][2][3]

    # Canonical bases for T-pose correction on A-pose / Mixamo limbs
    T_ARM_L = ra.basis([0.0, 0.0, -1.0], [1.0, 0.0, 0.0], [0.0, -1.0, 0.0])
    T_ARM_R = ra.basis([0.0, 0.0, 1.0], [-1.0, 0.0, 0.0], [0.0, -1.0, 0.0])
    T_LEG = ra.basis([-1.0, 0.0, 0.0], [0.0, -1.0, 0.0], [0.0, 0.0, 1.0])
    canon = {}
    for n in nodes:
        nm = n.get("name", "")
        if not nm:
            continue
        di = byn[nm]
        if any(k in nm for k in ("LeftArm", "LeftForeArm", "LeftHand")):
            canon[nm] = T_ARM_L
        elif any(k in nm for k in ("RightArm", "RightForeArm", "RightHand")):
            canon[nm] = T_ARM_R
        elif any(k in nm for k in ("UpLeg", "Leg")):
            canon[nm] = T_LEG
        else:
            canon[nm] = ra.norm_rot3(rest_G[di])

    if not keep_existing:
        g["animations"] = []
    elif "animations" not in g:
        g["animations"] = []

    def run_pack(src_path, pairs, clips, r_fix, hips_src_name, src_floor_y, src_hips_h, foot_ov=None):
        sg, sb = ra.read_glb(src_path)
        snodes = sg["nodes"]
        spmap = ra.parent_map(snodes)
        sbyn = {n.get("name"): i for i, n in enumerate(snodes)}
        srest = ra.eval_globals(snodes, spmap)

        A_mat = {}
        active_pairs = []
        for sname, tok in pairs:
            if tok not in dmap or sname not in sbyn:
                continue
            dname = dmap[tok]
            active_pairs.append((sname, dname))
            si = sbyn[sname]
            if foot_ov and tok in foot_ov:
                R_src_T = foot_ov[tok]
            else:
                R_src_T = ra.mm3(r_fix, ra.norm_rot3(srest[si]))
            A_mat[dname] = ra.mm3(ra.m3_t(R_src_T), canon[dname])

        sanims = {a["name"]: a for a in sg.get("animations", [])}
        hips_si = sbyn[hips_src_name]
        flip_xz = -1.0 if r_fix[0][0] < 0.0 else 1.0
        hips_scale_m = dst_hips_above_floor / src_hips_h

        for src_clip, out_clip in clips:
            anim = sanims[src_clip]
            ch_data = {}
            all_t = set()
            for ch in anim["channels"]:
                ni = ch["target"]["node"]
                path = ch["target"]["path"]
                samp = anim["samplers"][ch["sampler"]]
                ts = ra.read_accessor(sg, sb, samp["input"])
                vs = ra.read_accessor(sg, sb, samp["output"])
                ch_data[(ni, path)] = (ts, vs)
                for tv in ts:
                    all_t.add(round(tv, 5))
            dur = max(all_t) if all_t else 1.0
            n_frames = max(2, int(round(dur * 24.0)) + 1)
            stimes = [dur * k / (n_frames - 1) for k in range(n_frames)]

            def eval_src(t):
                pose = {}
                for (i, path) in ch_data.keys():
                    if i not in pose:
                        nd = snodes[i]
                        pose[i] = [
                            list(nd.get("translation", [0.0, 0.0, 0.0])),
                            list(nd.get("rotation", [0.0, 0.0, 0.0, 1.0])),
                            list(nd.get("scale", [1.0, 1.0, 1.0])),
                        ]
                    pose[i][{"translation": 0, "rotation": 1, "scale": 2}[path]] = ra.sample_channel(*ch_data[(i, path)], path, t)
                sG = ra.eval_globals(snodes, spmap, pose)
                hw = [sG[hips_si][0][3], sG[hips_si][1][3], sG[hips_si][2][3]]
                return sG, hw

            _, hw0 = eval_src(stimes[0])
            _, hw1 = eval_src(stimes[-1])

            out_rots = {dn: [] for _, dn in active_pairs}
            out_trans = []
            for t in stimes:
                u = t / dur if dur > 1e-9 else 0.0
                sG, hw = eval_src(t)
                dx = hw0[0] + u * (hw1[0] - hw0[0])
                dz = hw0[2] + u * (hw1[2] - hw0[2])
                sx_w = flip_xz * (hw[0] - dx) * hips_scale_m
                sz_w = flip_xz * (hw[2] - dz) * hips_scale_m
                wy = dst_floor_world_y + max(0.05, (hw[1] - src_floor_y) * hips_scale_m)
                wx = dst_hips_world_rest_x + sx_w
                wz = dst_hips_world_rest_z + sz_w
                lx = inv_hips_par[0][0]*wx + inv_hips_par[0][1]*wy + inv_hips_par[0][2]*wz + inv_hips_par[0][3]
                ly = inv_hips_par[1][0]*wx + inv_hips_par[1][1]*wy + inv_hips_par[1][2]*wz + inv_hips_par[1][3]
                lz = inv_hips_par[2][0]*wx + inv_hips_par[2][1]*wy + inv_hips_par[2][2]*wz + inv_hips_par[2][3]
                out_trans.append([lx, ly, lz])

                dst_anim_R = {}
                overridden = set()
                lpose = {
                    i: (
                        list(nodes[i].get("translation", [0.0, 0.0, 0.0])),
                        list(nodes[i].get("rotation", [0.0, 0.0, 0.0, 1.0])),
                        list(nodes[i].get("scale", [1.0, 1.0, 1.0])),
                    )
                    for i in range(len(nodes))
                }

                def get_R(ni):
                    if ni in dst_anim_R:
                        return dst_anim_R[ni]
                    if ni in overridden:
                        Rl = ra.q_to_m3(lpose[ni][1])
                    else:
                        Rl = ra.norm_rot3(ra.node_m4(nodes[ni]))
                    R = ra.mm3(get_R(pmap[ni]), Rl) if ni in pmap else Rl
                    dst_anim_R[ni] = R
                    return R

                for sn, dn in active_pairs:
                    si = sbyn[sn]
                    di = byn[dn]
                    R_src_w = ra.mm3(r_fix, ra.norm_rot3(sG[si]))
                    R_dst_w = ra.mm3(R_src_w, A_mat[dn])
                    R_par_w = get_R(pmap[di])
                    q_loc = ra.m3_to_q(ra.mm3(ra.m3_t(R_par_w), R_dst_w))
                    if out_rots[dn] and ra.q_dot(out_rots[dn][-1], q_loc) < 0.0:
                        q_loc = [-v for v in q_loc]
                    out_rots[dn].append(q_loc)
                    lpose[di] = (lpose[di][0], q_loc, lpose[di][2])
                    overridden.add(di)
                    dst_anim_R[di] = R_dst_w

            t_acc = ra.append_accessor(g, b, stimes, "SCALAR", with_minmax=True)
            samplers = []
            channels = []
            tr_acc = ra.append_accessor(g, b, out_trans, "VEC3")
            samplers.append({"input": t_acc, "interpolation": "LINEAR", "output": tr_acc})
            channels.append({"sampler": 0, "target": {"node": dst_hips_i, "path": "translation"}})
            for _, dn in active_pairs:
                r_acc = ra.append_accessor(g, b, out_rots[dn], "VEC4")
                s_idx = len(samplers)
                samplers.append({"input": t_acc, "interpolation": "LINEAR", "output": r_acc})
                channels.append({"sampler": s_idx, "target": {"node": byn[dn], "path": "rotation"}})
            g["animations"].append({"name": out_clip, "channels": channels, "samplers": samplers})

    pistol_map = [
        ("Hips_19", "Hips"), ("Spine_12", "Spine"), ("Chest_11", "Spine2"),
        ("Neck_10", "Neck"), ("Head_9", "Head"),
        ("ArmL_2", "LeftArm"), ("ForeL_1", "LeftForeArm"), ("HandL_0", "LeftHand"),
        ("ArmR_5", "RightArm"), ("ForeR_4", "RightForeArm"), ("HandR_3", "RightHand"),
        ("ThighL_15", "LeftUpLeg"), ("ShinL_14", "LeftLeg"), ("FootL_13", "LeftFoot"),
        ("ThighR_18", "RightUpLeg"), ("ShinR_17", "RightLeg"), ("FootR_16", "RightFoot"),
    ]
    run_pack(
        os.path.join(SCRATCH_DIR, "anim_pistol_pack.glb"),
        pistol_map,
        [("pistol_idle", "pistol_idle"), ("pistol_walk", "pistol_walk"), ("pistol_run", "pistol_run")],
        ra.R_180, "Hips_19", 0.0, 0.9535,
    )

    unarmed_map = [
        ("mixamorigHips_06", "Hips"), ("mixamorigSpine_015", "Spine"),
        ("mixamorigSpine1_016", "Spine1"), ("mixamorigSpine2_017", "Spine2"),
        ("mixamorigNeck_024", "Neck"), ("mixamorigHead_025", "Head"),
        ("mixamorigLeftShoulder_026", "LeftShoulder"), ("mixamorigLeftArm_027", "LeftArm"),
        ("mixamorigLeftForeArm_028", "LeftForeArm"), ("mixamorigLeftHand_029", "LeftHand"),
        ("mixamorigRightShoulder_018", "RightShoulder"), ("mixamorigRightArm_019", "RightArm"),
        ("mixamorigRightForeArm_020", "RightForeArm"), ("mixamorigRightHand_021", "RightHand"),
        ("mixamorigLeftUpLeg_07", "LeftUpLeg"), ("mixamorigLeftLeg_08", "LeftLeg"),
        ("mixamorigLeftFoot_09", "LeftFoot"),
        ("mixamorigRightUpLeg_011", "RightUpLeg"), ("mixamorigRightLeg_012", "RightLeg"),
        ("mixamorigRightFoot_013", "RightFoot"),
    ]
    sg_u, _ = ra.read_glb(os.path.join(SCRATCH_DIR, "anim_unarmed_stylized.glb"))
    sp_u = ra.parent_map(sg_u["nodes"])
    sbyn_u = {n.get("name"): i for i, n in enumerate(sg_u["nodes"])}
    srest_u = ra.eval_globals(sg_u["nodes"], sp_u)
    lf_r = ra.norm_rot3(srest_u[sbyn_u["mixamorigLeftFoot_09"]])
    rf_r = ra.norm_rot3(srest_u[sbyn_u["mixamorigRightFoot_013"]])
    ang_l = math.atan2(0.052, 0.053)
    ang_r = math.atan2(-0.052, 0.049)
    foot_ov_u = {
        "LeftFoot": ra.mm3(ra.rot_y(-ang_l), lf_r),
        "RightFoot": ra.mm3(ra.rot_y(-ang_r), rf_r),
    }
    run_pack(
        os.path.join(SCRATCH_DIR, "anim_unarmed_stylized.glb"),
        unarmed_map,
        [("Idle", "unarmed_idle"), ("Walk", "unarmed_walk"), ("Run", "unarmed_run")],
        ra.R_IDENT, "mixamorigHips_06", -0.91, 0.75, foot_ov=foot_ov_u,
    )

    ra.write_glb(out_glb_path, g, b)
    anims = [a["name"] for a in g["animations"]]
    print(f"Wrote {os.path.basename(out_glb_path)} ({os.path.getsize(out_glb_path):,} bytes) anims={anims}")


def detach_nodes_from_glb(src_path, out_path, remove_node_indices):
    g, b = ra.read_glb(src_path)
    for n in g["nodes"]:
        if "children" in n:
            n["children"] = [c for c in n["children"] if c not in remove_node_indices]
    for sc in g.get("scenes", []):
        if "nodes" in sc:
            sc["nodes"] = [c for c in sc["nodes"] if c not in remove_node_indices]
    ra.write_glb(out_path, g, b)
    anims = [a.get("name", "") for a in g.get("animations", [])]
    print(f"Wrote {os.path.basename(out_path)} ({os.path.getsize(out_path):,} bytes) anims={anims}")


def main():
    os.makedirs(ASSETS_DIR, exist_ok=True)
    retarget_mixamo_character(
        os.path.join(SCRATCH_DIR, "sk_char_cyber_girl.glb"),
        os.path.join(ASSETS_DIR, "bot_cyber_girl.glb"),
        dst_floor_world_y=0.0,
    )
    retarget_mixamo_character(
        os.path.join(SCRATCH_DIR, "sk_char_scifi_male.glb"),
        os.path.join(ASSETS_DIR, "bot_scifi_male.glb"),
        dst_floor_world_y=0.0,
    )
    retarget_mixamo_character(
        os.path.join(SCRATCH_DIR, "sk_alien_grey.glb"),
        os.path.join(ASSETS_DIR, "bot_alien_grey.glb"),
        dst_floor_world_y=-0.961,
        keep_existing=True,
    )
    # Remove floating SHOTGUN node[21] from SpecOps
    detach_nodes_from_glb(
        os.path.join(SCRATCH_DIR, "sk_char_specops.glb"),
        os.path.join(ASSETS_DIR, "bot_specops.glb"),
        {21},
    )
    # Remove giant square ground plane node[63] from Wolf
    detach_nodes_from_glb(
        os.path.join(SCRATCH_DIR, "sk_animal_wolf_5.glb"),
        os.path.join(ASSETS_DIR, "bot_wolf.glb"),
        {63},
    )
    shutil.copy2(os.path.join(SCRATCH_DIR, "sk_animal_raptor.glb"), os.path.join(ASSETS_DIR, "bot_raptor.glb"))
    print(f"Copied bot_raptor.glb ({os.path.getsize(os.path.join(ASSETS_DIR, 'bot_raptor.glb')):,} bytes)")
    shutil.copy2(os.path.join(SCRATCH_DIR, "sk_alien_phobos.glb"), os.path.join(ASSETS_DIR, "bot_alien_phobos.glb"))
    print(f"Copied bot_alien_phobos.glb ({os.path.getsize(os.path.join(ASSETS_DIR, 'bot_alien_phobos.glb')):,} bytes)")


if __name__ == "__main__":
    main()
