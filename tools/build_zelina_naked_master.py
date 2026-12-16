#!/usr/bin/env python3
"""
Builds ONE pure, unclothed base female character (`zelina_naked_riged_tpose.glb`)
with ZERO clothes, solid athletic spine, anatomical 5-finger palm grips,
NEW Medkit Crouch Heal + Energy Drink Drinking + Athletic Sprint cycles,
fixed Katana/Pistol/Rifle/Grenade holds, and all Mixamo locomotion/emotes.

Usage:
  python3 tools/build_zelina_naked_master.py [out_glb]
"""
import math
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ART = "/data/user/0/ai.antigem/files/home/.gemini/antigravity-cli/brain/f1e32080-3014-435a-8663-71e3852f0539"
B3 = os.path.join(ART, "scratch", "base_v3")
ZELINA_SRC = "/data/user/0/ai.antigem/files/home/.antigem/uploads/476f4430fe204c9a/zelina_naked_riged_tpose.glb"
DONOR_GLB = os.path.join(ROOT, "tools", "v6_assets", "anims_donor_52b.glb")

sys.path.insert(0, os.path.join(ROOT, "tools"))
sys.path.insert(0, os.path.join(ART, "scratch", "universal_test"))
sys.path.insert(0, os.path.join(ART, "scratch", "master_rig_v2"))
sys.path.insert(0, B3)

import retarget_anims as rt
import v6_build_heroes as vh
import build_mannequin_v3 as bm3
import build_v4_bases as bv4
import master_rig_core as mrc
import build_and_verify_base_v3 as bv3


# Exact canonical weapon/item transforms inside Zelina's RightHand bone space:
# Zelina RightHand frame: (0,0,0)=wrist, P_palm_inside = (-0.005, +0.072, +0.024) inside curled 4 fingers!
WEAPON_GRIP_SPECS = {
    "akm":     {"rot_deg": (0.0, 0.0, -3.0),     "pivot": (-0.004, -0.013, 0.008),  "offset": (-0.005, 0.072, 0.024), "scale": 1.04},
    "m4a1":    {"rot_deg": (0.0, 0.0, -3.0),     "pivot": (-0.019, -0.004, 0.002),  "offset": (-0.005, 0.072, 0.024), "scale": 1.04},
    "deagle":  {"rot_deg": (0.0, 0.0, 0.0),      "pivot": (0.0, 0.0, 0.0),          "offset": (0.000, 0.072, 0.024),  "scale": 1.00},
    "katana":  {"rot_deg": (0.0, 180.0, -68.0),  "pivot": (0.0, -0.052, 0.0),       "offset": (-0.004, 0.072, 0.024), "scale": 1.0},
    "pan":     {"rot_deg": (0.0, 55.6, 0.0),     "pivot": (-0.015, -0.015, -0.140), "offset": (-0.004, 0.072, 0.024), "scale": 0.86},
    "medkit":  {"rot_deg": (-90.0, 0.0, 0.0),    "pivot": (-0.055, 0.128, 0.0),     "offset": (-0.004, 0.072, 0.024), "scale": 0.78},
    "grenade": {"rot_deg": (0.0, 0.0, 0.0),      "pivot": (0.0, 0.0, 0.0),          "offset": (-0.004, 0.074, 0.040), "scale": 0.68},
    "drink":   {"rot_deg": (0.0, 0.0, 0.0),      "pivot": (-0.018, 0.0, 0.0),       "offset": (-0.004, 0.074, 0.042), "scale": 0.92},
}


def transform_weapon_pts(pts, nrms, wkey):
    """Apply exact calibrated RightHand palm transform to weapon vertices & normals."""
    spec = WEAPON_GRIP_SPECS.get(wkey)
    if not spec:
        return pts, nrms
    rx, ry, rz = [math.radians(a) for a in spec["rot_deg"]]
    cx, sx = math.cos(rx), math.sin(rx)
    cy, sy = math.cos(ry), math.sin(ry)
    cz, sz = math.cos(rz), math.sin(rz)
    px0, py0, pz0 = spec["pivot"]
    ox, oy, oz = spec["offset"]
    sc = spec["scale"]

    def rot_v(v):
        x, y, z = v
        # Order: Y (180 flip edge), then Z (-68 tilt / -90), then X (90 suitcase hang)
        x, z = x * cy + z * sy, -x * sy + z * cy
        x, y = x * cz - y * sz, x * sz + y * cz
        y, z = y * cx - z * sx, y * sx + z * cx
        return [x, y, z]

    out_p = []
    for x, y, z in pts:
        vx, vy, vz = (x - px0) * sc, (y - py0) * sc, (z - pz0) * sc
        rxv, ryv, rzv = rot_v([vx, vy, vz])
        out_p.append([rxv + ox, ryv + oy, rzv + oz])
    out_n = [rot_v(n) for n in nrms]
    return out_p, out_n


def _norm3(v):
    l = math.sqrt(max(1e-12, v[0]*v[0] + v[1]*v[1] + v[2]*v[2]))
    return [v[0]/l, v[1]/l, v[2]/l]


def _sub3(a, b):
    return [a[0]-b[0], a[1]-b[1], a[2]-b[2]]


def _add3(a, b):
    return [a[0]+b[0], a[1]+b[1], a[2]+b[2]]


def _clamp(v, lo, hi):
    return max(lo, min(hi, v))


def build_pure_naked_zelina_base(src_glb, dst_glb, target_height=1.68):
    """Build pure unclothed Zelina T-pose GLB reusing V4 skeleton logic without any shorts/top."""
    bv4.convert_to_canonical_tpose(src_glb, dst_glb, target_height=target_height, is_male=False)
    g, b = rt.read_glb(dst_glb)
    mats = g.get("materials", [])
    skin_mi = next((i for i, m in enumerate(mats) if "skin" in m.get("name", "").lower()), None)
    if skin_mi is not None:
        mats[skin_mi]["pbrMetallicRoughness"]["baseColorFactor"] = [0.85, 0.65, 0.53, 1.0]
        mats[skin_mi]["pbrMetallicRoughness"]["roughnessFactor"] = 0.56
        for pr in g["meshes"][0]["primitives"]:
            mi = pr.get("material", 0)
            mname = mats[mi].get("name", "").lower() if mi < len(mats) else ""
            if any(k in mname for k in ("top", "short", "band", "trim", "gold")):
                pr["material"] = skin_mi
    rt.write_glb(dst_glb, g, b)
    print(f"Built pure naked Zelina T-pose: {dst_glb} ({os.path.getsize(dst_glb)//1024} KB)")


def _decode_clip_channels(g, b, anim):
    ch_cache = {}
    t_max = 0.0
    for ch in anim["channels"]:
        ni = ch["target"]["node"]
        path = ch["target"]["path"]
        samp = anim["samplers"][ch["sampler"]]
        ts = rt.read_accessor(g, b, samp["input"])
        vs = rt.read_accessor(g, b, samp["output"])
        if ts:
            t_max = max(t_max, max(ts))
        ch_cache.setdefault(ni, {})[path] = (ts, vs)
    return ch_cache, max(0.2, t_max)


def _eval_frame_pose(nodes, ch_cache, t):
    pose = {}
    for i, n in enumerate(nodes):
        if "mesh" in n and i not in ch_cache:
            continue
        tr = list(n.get("translation", [0.0, 0.0, 0.0]))
        ro = list(n.get("rotation", [0.0, 0.0, 0.0, 1.0]))
        sc = list(n.get("scale", [1.0, 1.0, 1.0]))
        pm = ch_cache.get(i)
        if pm:
            if "translation" in pm:
                tr = rt.sample_channel(pm["translation"][0], pm["translation"][1], "translation", t)
            if "rotation" in pm:
                ro = rt.sample_channel(pm["rotation"][0], pm["rotation"][1], "rotation", t)
        pose[i] = [tr, ro, sc]
    return pose


def stabilize_spine_in_clip(g, b, clip_name, keep_ratio=0.35):
    anim = next((a for a in g.get("animations", []) if a["name"] == clip_name), None)
    if not anim:
        return
    nodes = g["nodes"]
    byn = {n.get("name", ""): i for i, n in enumerate(nodes)}
    spine_nodes = set()
    for st in ("Spine", "Spine1", "Spine2"):
        bn = bv3.find_node_by_tok(nodes, byn, [st])
        if bn and bn in byn:
            spine_nodes.add(byn[bn])
    for ch in anim["channels"]:
        if ch["target"]["path"] == "rotation" and ch["target"]["node"] in spine_nodes:
            ni = ch["target"]["node"]
            q_rest = list(nodes[ni].get("rotation", [0.0, 0.0, 0.0, 1.0]))
            samp = anim["samplers"][ch["sampler"]]
            vs = rt.read_accessor(g, b, samp["output"])
            out_vs = [rt.q_slerp(q_rest, q, keep_ratio) for q in vs]
            samp["output"] = rt.append_accessor(g, b, out_vs, "VEC4")


def _pose_solve_2bone_arms(nodes, pmap, rest_G, tmap, pose, G_mid, arm_spec, Lu_r, Lf_r, Lu_l, Lf_l):
    for side, Lu, Lf in [("Right", Lu_r, Lf_r), ("Left", Lu_l, Lf_l)]:
        key = f"{side}_target"
        if key not in arm_spec:
            continue
        H_tgt, pole_dir, hand_fwd, hand_up = arm_spec[key]
        arm_i, fa_i, hd_i = tmap[f"{side}Arm"], tmap[f"{side}ForeArm"], tmap[f"{side}Hand"]
        S = [G_mid[arm_i][r][3] for r in range(3)]
        E = mrc.solve_2bone_ik(S, H_tgt, pole_dir, L1=Lu, L2=Lf)

        R_arm_0 = rt.norm_rot3(rest_G[arm_i])
        v_arm_0 = [R_arm_0[r][1] for r in range(3)]
        q_arc1 = bm3.q_from_two_vecs(v_arm_0, _norm3(_sub3(E, S)))
        R_arm_w = rt.mm3(rt.q_to_m3(q_arc1), R_arm_0)
        R_sh_par = rt.norm_rot3(G_mid[pmap[arm_i]])
        pose[arm_i][1] = rt.m3_to_q(rt.mm3(rt.m3_t(R_sh_par), R_arm_w))

        v_fa_0 = [R_arm_w[r][1] for r in range(3)]
        q_arc2 = bm3.q_from_two_vecs(v_fa_0, _norm3(_sub3(H_tgt, E)))
        R_fa_w = rt.mm3(rt.q_to_m3(q_arc2), R_arm_w)
        pose[fa_i][1] = rt.m3_to_q(rt.mm3(rt.m3_t(R_arm_w), R_fa_w))

        if hand_fwd is not None and hand_up is not None:
            ax_y = _norm3(hand_fwd)
            ax_z = _norm3(bm3.cross3(_norm3(hand_up), ax_y))
            ax_x = _norm3(bm3.cross3(ax_y, ax_z))
            R_hd_w = rt.basis(ax_x, ax_y, ax_z)
            pose[hd_i][1] = rt.m3_to_q(rt.mm3(rt.m3_t(R_fa_w), R_hd_w))
        else:
            pose[hd_i][1] = list(nodes[hd_i].get("rotation", [0.0, 0.0, 0.0, 1.0]))


def _pose_solve_2bone_legs(pmap, rest_G, tmap, pose, G_mid):
    """Unused unless procedural sprint; kept modular."""
    pass


def overlay_solid_ik_onto_clip(g, b, base_clip_name, out_clip_name, spine_angles, arm_fn, n_frames=21, new_dur=None, ground_clamp=False):
    nodes = g["nodes"]
    pmap = rt.parent_map(nodes)
    byn = {n.get("name", ""): i for i, n in enumerate(nodes) if n.get("name")}
    anims = {a["name"]: a for a in g.get("animations", [])}
    if base_clip_name not in anims:
        print(f"SKIP overlay {out_clip_name}: missing base {base_clip_name}")
        return
    base_a = anims[base_clip_name]
    ch_cache, orig_dur = _decode_clip_channels(g, b, base_a)
    dur = new_dur if new_dur is not None else orig_dur
    rest_G = rt.eval_globals(nodes, pmap)

    def idx(tok):
        bn = bv3.find_node_by_tok(nodes, byn, [tok])
        return byn[bn]

    toks = [
        "Hips", "Spine", "Spine1", "Spine2", "Neck", "Head",
        "LeftShoulder", "LeftArm", "LeftForeArm", "LeftHand",
        "RightShoulder", "RightArm", "RightForeArm", "RightHand",
        "LeftUpLeg", "LeftLeg", "LeftFoot", "LeftToeBase",
        "RightUpLeg", "RightLeg", "RightFoot", "RightToeBase",
    ]
    tmap = {t: idx(t) for t in toks}

    def jpos(G, tok):
        m = G[tmap[tok]]
        return [m[0][3], m[1][3], m[2][3]]

    def dist(p, q):
        return math.sqrt(sum((p[i] - q[i])**2 for i in range(3)))

    Lu_r = dist(jpos(rest_G, "RightArm"), jpos(rest_G, "RightForeArm"))
    Lf_r = dist(jpos(rest_G, "RightForeArm"), jpos(rest_G, "RightHand"))
    Lu_l = dist(jpos(rest_G, "LeftArm"), jpos(rest_G, "LeftForeArm"))
    Lf_l = dist(jpos(rest_G, "LeftForeArm"), jpos(rest_G, "LeftHand"))

    sample_times = [dur * k / (n_frames - 1) for k in range(n_frames)]
    out_rots = {t: [] for t in toks}
    out_hips = []

    for fi, _t_out in enumerate(sample_times):
        u = fi / max(1, n_frames - 1)
        t_src = orig_dur * u
        pose = _eval_frame_pose(nodes, ch_cache, t_src)

        if spine_angles is not None:
            for st in ("Spine", "Spine1", "Spine2", "Neck", "Head"):
                si = tmap[st]
                q_s = list(nodes[si].get("rotation", [0.0, 0.0, 0.0, 1.0]))
                if st in spine_angles:
                    rx, ry, rz = spine_angles[st](u) if callable(spine_angles[st]) else spine_angles[st]
                    qx = bm3.axis_angle_q([1, 0, 0], rx)
                    qy = bm3.axis_angle_q([0, 1, 0], ry)
                    qz = bm3.axis_angle_q([0, 0, 1], rz)
                    q_s = rt.q_norm(bm3.q_mul(qy, bm3.q_mul(qx, bm3.q_mul(qz, q_s))))
                pose[si][1] = q_s
            if spine_angles.get("_upright_hips", False):
                hi = tmap["Hips"]
                Rh = rt.q_to_m3(pose[hi][1])
                yaw_h = math.atan2(Rh[0][2], Rh[2][2])
                pose[hi][1] = bm3.axis_angle_q([0, 1, 0], yaw_h)

        G_mid = rt.eval_globals(nodes, pmap, pose)
        if ground_clamp:
            min_leg_y = min(jpos(G_mid, lt)[1] for lt in ("LeftFoot", "RightFoot", "LeftToeBase", "RightToeBase", "LeftLeg", "RightLeg"))
            pose[tmap["Hips"]][0][1] += (0.04 - min_leg_y)
            G_mid = rt.eval_globals(nodes, pmap, pose)
        out_hips.append(list(pose[tmap["Hips"]][0]))

        chest_p = jpos(G_mid, "Spine2")
        hips_p = jpos(G_mid, "Hips")
        spec = arm_fn(u, chest_p, hips_p)
        _pose_solve_2bone_arms(nodes, pmap, rest_G, tmap, pose, G_mid, spec, Lu_r, Lf_r, Lu_l, Lf_l)

        for tok in toks:
            q_loc = list(pose[tmap[tok]][1])
            if out_rots[tok] and rt.q_dot(out_rots[tok][-1], q_loc) < 0.0:
                q_loc = [-x for x in q_loc]
            out_rots[tok].append(q_loc)

    t_acc = rt.append_accessor(g, b, sample_times, "SCALAR", with_minmax=True)
    samplers = [{"input": t_acc, "interpolation": "LINEAR", "output": rt.append_accessor(g, b, out_hips, "VEC3")}]
    channels = [{"sampler": 0, "target": {"node": tmap["Hips"], "path": "translation"}}]
    for tok in toks:
        si_new = len(samplers)
        samplers.append({"input": t_acc, "interpolation": "LINEAR", "output": rt.append_accessor(g, b, out_rots[tok], "VEC4")})
        channels.append({"sampler": si_new, "target": {"node": tmap[tok], "path": "rotation"}})

    g["animations"] = [a for a in g["animations"] if a["name"] != out_clip_name]
    g["animations"].append({"name": out_clip_name, "channels": channels, "samplers": samplers})
    print(f"  + {out_clip_name:22s} <- {base_clip_name:20s} ({n_frames}f, {dur:.2f}s)")


def build_athletic_sprint_clip(g, b, out_clip_name, spine_angles, arm_fn, dur=0.76, n_frames=25):
    """
    Build a brand-new, ultra-clean Battle Royale athletic sprint cycle from T-pose legs
    so running looks smooth, balanced, athletic, and natural (no awkward fast Mixamo jerk).
    """
    nodes = g["nodes"]
    pmap = rt.parent_map(nodes)
    byn = {n.get("name", ""): i for i, n in enumerate(nodes) if n.get("name")}
    rest_G = rt.eval_globals(nodes, pmap)

    def idx(tok):
        bn = bv3.find_node_by_tok(nodes, byn, [tok])
        return byn[bn]

    toks = [
        "Hips", "Spine", "Spine1", "Spine2", "Neck", "Head",
        "LeftShoulder", "LeftArm", "LeftForeArm", "LeftHand",
        "RightShoulder", "RightArm", "RightForeArm", "RightHand",
        "LeftUpLeg", "LeftLeg", "LeftFoot", "LeftToeBase",
        "RightUpLeg", "RightLeg", "RightFoot", "RightToeBase",
    ]
    tmap = {t: idx(t) for t in toks}
    def jpos(G, tok): return [G[tmap[tok]][r][3] for r in range(3)]
    def dist(p, q): return math.sqrt(sum((p[i] - q[i])**2 for i in range(3)))

    Lu_r = dist(jpos(rest_G, "RightArm"), jpos(rest_G, "RightForeArm"))
    Lf_r = dist(jpos(rest_G, "RightForeArm"), jpos(rest_G, "RightHand"))
    Lu_l = dist(jpos(rest_G, "LeftArm"), jpos(rest_G, "LeftForeArm"))
    Lf_l = dist(jpos(rest_G, "LeftForeArm"), jpos(rest_G, "LeftHand"))

    hips_rest_tr = list(nodes[tmap["Hips"]].get("translation", [0.0, 0.0, 0.0]))
    sample_times = [dur * k / (n_frames - 1) for k in range(n_frames)]
    out_rots = {t: [] for t in toks}
    out_hips = []

    def q_rest(tok):
        return list(nodes[tmap[tok]].get("rotation", [0.0, 0.0, 0.0, 1.0]))

    def mul_ax(q0, ax, ang):
        return rt.q_norm(bm3.q_mul(q0, bm3.axis_angle_q(ax, ang)))

    # Note: In Zelina's Left/Right leg rest poses:
    # UpLeg local X = +[1,0,0] -> let's inspect LeftUpLeg/RightUpLeg leg swing directions!
    # In V4 T-pose, legs point straight DOWN (-Y_world), knees bend backward (+X_local = backward? wait: verify via rest_G!)
    lul_m = rest_G[tmap["LeftUpLeg"]]
    R_lul_y = [lul_m[r][1] for r in range(3)]  # ~ [0, -1, 0]
    R_lul_x = [lul_m[r][0] for r in range(3)]  # +X direction in world
    # Verify: if +X_local points RIGHT or LEFT (+X_world or -X_world), rotating around +X_world swings -Y toward -Z or +Z!
    # Cross(+X_world, -Y_world) = (1,0,0) x (0,-1,0) = (0, 0, -1) -> Wait:
    # For Left/RightUpLeg in T-pose, local Y points DOWN (-Y_world), local Z points BACKWARD or FORWARD?
    # Let's compute cross(X_local_world, Y_local_world) * (+Z_world) so swing sign is 100% EXACT regardless of rig sign!
    sign_leg_fwd = 1.0 if (R_lul_x[0] * (-1.0) * R_lul_y[1]) > 0 else -1.0
    # Wait: compute exact world dot with [0,0,1] when rotating +0.1 rad around local X!
    def leg_rot_dir(tok):
        M0 = rest_G[tmap[tok]]
        Lx = [M0[r][0] for r in range(3)]
        Ly = [M0[r][1] for r in range(3)]
        # small rotation +theta around Lx maps Ly -> Ly + theta*(Lx x Ly)
        c = bm3.cross3(Lx, Ly)
        return 1.0 if c[2] > 0 else -1.0  # +1 if +ang swings limb +Z (forward!), -1 if -ang swings forward!

    s_lul = leg_rot_dir("LeftUpLeg")
    s_ll  = leg_rot_dir("LeftLeg")     # knee bend backward (-Z) is opposite of +Z!
    s_lf  = leg_rot_dir("LeftFoot")
    s_rul = leg_rot_dir("RightUpLeg")
    s_rl  = leg_rot_dir("RightLeg")
    s_rf  = leg_rot_dir("RightFoot")

    for fi, _t in enumerate(sample_times):
        u = fi / float(max(1, n_frames - 1))
        ph = u * 2.0 * math.pi
        pose = {i: [list(n.get("translation", [0.0, 0.0, 0.0])),
                    list(n.get("rotation", [0.0, 0.0, 0.0, 1.0])),
                    list(n.get("scale", [1.0, 1.0, 1.0]))]
                for i, n in enumerate(nodes) if "mesh" not in n}

        # Pelvis bounce (double frequency, lowest on foot contact) + subtle natural yaw & list
        pelvis_y = -0.055 + 0.036 * abs(math.sin(ph))
        pelvis_yaw = 0.09 * math.sin(ph)
        pelvis_roll = 0.045 * math.cos(ph)
        pose[tmap["Hips"]][0] = [hips_rest_tr[0], hips_rest_tr[1] + pelvis_y, hips_rest_tr[2]]
        qh = rt.q_norm(bm3.q_mul(bm3.axis_angle_q([0, 1, 0], pelvis_yaw),
                                 bm3.axis_angle_q([0, 0, 1], pelvis_roll)))
        pose[tmap["Hips"]][1] = qh

        # Left leg phase = ph, Right leg phase = ph + pi
        for side, sl_phase, su, sk, sf in [
            ("Left",  ph,           s_lul, s_ll, s_lf),
            ("Right", ph + math.pi, s_rul, s_rl, s_rf),
        ]:
            # Hip pitch: forward drive up to +0.86 rad (~49 deg), back push to -0.58 rad (-33 deg)
            s = math.sin(sl_phase)
            c = math.cos(sl_phase)
            hip_fwd = 0.14 + 0.72 * s
            # Knee bends strongly during forward swing recovery (when cos(sl_phase) < 0 or swinging forward)
            swing = max(0.0, -c)
            knee_bend = 0.22 + 1.15 * (swing ** 1.15) + 0.18 * max(0.0, s)
            # Foot plantarflexes on pushoff, dorsiflexes before strike
            ankle_tilt = -0.25 * c - 0.12
            pose[tmap[f"{side}UpLeg"]][1] = mul_ax(q_rest(f"{side}UpLeg"), [1, 0, 0], su * hip_fwd)
            pose[tmap[f"{side}Leg"]][1]   = mul_ax(q_rest(f"{side}Leg"),   [1, 0, 0], -sk * knee_bend)
            pose[tmap[f"{side}Foot"]][1]  = mul_ax(q_rest(f"{side}Foot"),  [1, 0, 0], sf * ankle_tilt)
            pose[tmap[f"{side}ToeBase"]][1] = q_rest(f"{side}ToeBase")

        # Forward athletic torso pitch + counter-yaw
        for st in ("Spine", "Spine1", "Spine2", "Neck", "Head"):
            si = tmap[st]
            q_s = list(nodes[si].get("rotation", [0.0, 0.0, 0.0, 1.0]))
            if st in spine_angles:
                rx, ry, rz = spine_angles[st](u) if callable(spine_angles[st]) else spine_angles[st]
                qx = bm3.axis_angle_q([1, 0, 0], rx)
                qy = bm3.axis_angle_q([0, 1, 0], ry)
                qz = bm3.axis_angle_q([0, 0, 1], rz)
                q_s = rt.q_norm(bm3.q_mul(qy, bm3.q_mul(qx, bm3.q_mul(qz, q_s))))
            pose[si][1] = q_s

        G_mid = rt.eval_globals(nodes, pmap, pose)
        # Ground clamp: keep lowest ToeBase cleanly >= 0.015m so shoes/feet never sink below ground!
        min_foot_y = min(jpos(G_mid, "LeftToeBase")[1], jpos(G_mid, "RightToeBase")[1],
                         jpos(G_mid, "LeftFoot")[1] - 0.04, jpos(G_mid, "RightFoot")[1] - 0.04)
        pose[tmap["Hips"]][0][1] += (0.018 - min_foot_y)
        G_mid = rt.eval_globals(nodes, pmap, pose)
        out_hips.append(list(pose[tmap["Hips"]][0]))

        chest_p = jpos(G_mid, "Spine2")
        hips_p = jpos(G_mid, "Hips")
        spec = arm_fn(u, chest_p, hips_p)
        _pose_solve_2bone_arms(nodes, pmap, rest_G, tmap, pose, G_mid, spec, Lu_r, Lf_r, Lu_l, Lf_l)

        for tok in toks:
            q_loc = list(pose[tmap[tok]][1])
            if out_rots[tok] and rt.q_dot(out_rots[tok][-1], q_loc) < 0.0:
                q_loc = [-x for x in q_loc]
            out_rots[tok].append(q_loc)

    t_acc = rt.append_accessor(g, b, sample_times, "SCALAR", with_minmax=True)
    samplers = [{"input": t_acc, "interpolation": "LINEAR", "output": rt.append_accessor(g, b, out_hips, "VEC3")}]
    channels = [{"sampler": 0, "target": {"node": tmap["Hips"], "path": "translation"}}]
    for tok in toks:
        si_new = len(samplers)
        samplers.append({"input": t_acc, "interpolation": "LINEAR", "output": rt.append_accessor(g, b, out_rots[tok], "VEC4")})
        channels.append({"sampler": si_new, "target": {"node": tmap[tok], "path": "rotation"}})

    g["animations"] = [a for a in g["animations"] if a["name"] != out_clip_name]
    g["animations"].append({"name": out_clip_name, "channels": channels, "samplers": samplers})
    print(f"  + {out_clip_name:22s} <- NEW ATHLETIC SPRINT ({n_frames}f, {dur:.2f}s)")


def apply_anatomical_finger_grips(g, b, clip_modes):
    """
    Exact anatomical 5-finger palm & thumb wrap computed directly from Zelina's bone axes:
      - Index..Pinky: rotate around local +X (+Y_finger -> +Z_palm) cleanly into palm!
      - Thumb1/2/3: swing INWARD across fingers (+Z_thumb on Right, -Z_thumb on Left)
                    AND flex DOWN onto grip (+X_thumb)!
    """
    nodes = g["nodes"]
    byn = {n.get("name"): i for i, n in enumerate(nodes) if n.get("name")}
    anims = {a["name"]: a for a in g.get("animations", [])}

    # Mode presets:
    # (index_ang, middle_ang, ring_pinky_ang, thumb_oppose_z, thumb_flex_x)
    PRESETS = {
        "relaxed": (0.28, 0.34, 0.38, 0.25, 0.25),
        "pistol":  (1.02, 1.24, 1.28, 0.65, 0.55),  # Index curls right inside trigger guard, M/R/P tight around grip
        "rifle":   (1.05, 1.22, 1.26, 0.65, 0.55),  # Trigger finger bent inside guard, tight grip
        "cradle":  (0.95, 1.02, 1.05, 0.45, 0.45),  # Left hand wrapping solidly around AKM/M4A1 handguard
        "fist":    (1.22, 1.26, 1.30, 0.72, 0.60),  # Tight Katana / Pan / Medkit handle fist
        "can":     (0.90, 0.95, 0.98, 0.48, 0.45),  # Energy Drink can wrap
        "grenade": (0.94, 0.98, 1.00, 0.52, 0.48),  # Round Frag grenade wrap
        "support": (1.12, 1.18, 1.20, 0.52, 0.48),  # Left hand hugging Right fist firmly (Pistol 2H)
    }

    for cname, (rmode, lmode) in clip_modes.items():
        if cname not in anims:
            continue
        anim = anims[cname]
        times = rt.read_accessor(g, b, anim["samplers"][0]["input"])
        if not times:
            continue
        t_acc = rt.append_accessor(g, b, [times[0], times[-1]], "SCALAR", with_minmax=True)

        for side, mode_key, th_z_sign in [("Right", rmode, +1.0), ("Left", lmode, -1.0)]:
            i_ang, m_ang, rp_ang, th_opp, th_flx = PRESETS[mode_key]
            for fn, base_a in [("Index", i_ang), ("Middle", m_ang), ("Ring", rp_ang), ("Pinky", rp_ang)]:
                for seg, k in [("1", 0.95), ("2", 1.25), ("3", 0.90)]:
                    nm = bv3.find_node_by_tok(nodes, byn, [f"{side}Hand{fn}{seg}"])
                    if not nm:
                        continue
                    ni = byn[nm]
                    q0 = list(nodes[ni].get("rotation", [0, 0, 0, 1]))
                    dq = bm3.axis_angle_q([1.0, 0.0, 0.0], base_a * k)
                    qf = rt.q_norm(bm3.q_mul(q0, dq))
                    s_idx = len(anim["samplers"])
                    anim["samplers"].append({"input": t_acc, "interpolation": "LINEAR", "output": rt.append_accessor(g, b, [qf, qf], "VEC4")})
                    anim["channels"].append({"sampler": s_idx, "target": {"node": ni, "path": "rotation"}})

            # Thumb: oppose cleanly ACROSS curled index/middle fingers (+Z_thumb on Right, -Z_thumb on Left)
            # with minimal +X_thumb poke so thumb wraps flush onto the weapon/can instead of sticking straight out!
            th1 = bv3.find_node_by_tok(nodes, byn, [f"{side}HandThumb1"])
            th2 = bv3.find_node_by_tok(nodes, byn, [f"{side}HandThumb2"])
            th3 = bv3.find_node_by_tok(nodes, byn, [f"{side}HandThumb3"])
            if th1:
                ni = byn[th1]; q0 = list(nodes[ni].get("rotation", [0, 0, 0, 1]))
                qz = bm3.axis_angle_q([0.0, 0.0, 1.0], th_z_sign * th_opp * 1.15)
                qx = bm3.axis_angle_q([1.0, 0.0, 0.0], th_flx * 0.22)
                qf = rt.q_norm(bm3.q_mul(q0, bm3.q_mul(qz, qx)))
                s_idx = len(anim["samplers"])
                anim["samplers"].append({"input": t_acc, "interpolation": "LINEAR", "output": rt.append_accessor(g, b, [qf, qf], "VEC4")})
                anim["channels"].append({"sampler": s_idx, "target": {"node": ni, "path": "rotation"}})
            for thn, mult in [(th2, 0.95), (th3, 0.85)]:
                if not thn:
                    continue
                ni = byn[thn]; q0 = list(nodes[ni].get("rotation", [0, 0, 0, 1]))
                qz = bm3.axis_angle_q([0.0, 0.0, 1.0], th_z_sign * th_flx * mult * 0.75)
                qx = bm3.axis_angle_q([1.0, 0.0, 0.0], th_flx * mult * 0.25)
                qf = rt.q_norm(bm3.q_mul(q0, bm3.q_mul(qz, qx)))
                s_idx = len(anim["samplers"])
                anim["samplers"].append({"input": t_acc, "interpolation": "LINEAR", "output": rt.append_accessor(g, b, [qf, qf], "VEC4")})
                anim["channels"].append({"sampler": s_idx, "target": {"node": ni, "path": "rotation"}})


def apply_solid_anims_and_grips(clean_glb, donor_glb, out_glb):
    vh.apply_donor_anims(clean_glb, donor_glb, out_glb)
    g, b = rt.read_glb(out_glb)

    # 1. Stabilize Mixamo locomotion & emotes
    for cname, kr in [
        ("unarmed_idle", 0.55), ("unarmed_walk", 0.65), ("unarmed_run", 0.35), ("unarmed_jump", 0.65),
        ("skydive_freefall", 0.75), ("parachute_hang", 0.75), ("landing_roll", 0.85),
        ("crouch_unarmed_idle", 0.65), ("death_back", 0.85),
        ("emote_salute", 0.60), ("emote_booyah", 0.70), ("emote_power_flex", 0.65), ("emote_groove", 0.75),
    ]:
        stabilize_spine_in_clip(g, b, cname, kr)

    # 2. Rifle two-hand helper:
    #    - RightHand: +Y = straight along barrel (ltgt - rtgt), +X = UP -> grip sits inside curled fist!
    #    - LeftHand: Left thumb is -X_bone -> aim LeftHand (-X_bone) forward along barrel (+Z_world),
    #      so +X_bone points backward (-fwd), +Z_bone (PALM!) faces UP & INWARD ([-0.45, +0.89, 0.0]),
    #      wrapping fingers around bottom & right side of handguard!
    def _rifle_left_hand_axes(barrel_fwd):
        bf = _norm3(barrel_fwd)
        lh_palm = _norm3([-0.42, 0.90, -0.10])
        # We want Left thumb (-X_bone) along barrel_fwd, so +X_bone = -bf.
        # Ensure +Z_bone (palm) orthogonal to +X_bone and +Y_bone = cross(+Z, +X):
        ax_y = _norm3(bm3.cross3(lh_palm, [-bf[0], -bf[1], -bf[2]]))
        # Since hand_up in _pose_solve_2bone_arms makes ax_z = cross(hand_up, hand_fwd) -> +Z_palm:
        # We want cross(ax_y, ax_z) = +X_bone = -bf! Wait: ax_x = cross(ax_y, ax_z).
        # Let ax_y = fingers dir (toward -X_world & slightly up), ax_z = palm dir (up & inward [-0.42, 0.90, 0]):
        # cross(ax_y, ax_z) = [-0.90, -0.42, 0] x [-0.42, 0.90, 0] = [0, 0, -1.0] = -Z = -bf (so -X thumb = +bf!).
        return ax_y, [-bf[0], -bf[1], -bf[2]]  # Wait: cross(hand_up, ax_y) -> let's test direct hand_fwd, hand_up!

    def _lh_palm_thumb(palm_w, thumb_w):
        """Exact LeftHand (hand_fwd, hand_up) from desired palm (+Z) and thumb (-X) directions."""
        az = _norm3(palm_w)
        ax = _norm3([-thumb_w[0], -thumb_w[1], -thumb_w[2]])
        ay = _norm3(bm3.cross3(az, ax))
        ax_orth = _norm3(bm3.cross3(ay, az))
        return ay, ax_orth

    def _lh_wrist_for_palm(palm_center_w, lh_fwd, lh_palm, palm_dist=0.068, palm_in=0.024):
        """Compute LeftHand wrist target so LeftHand PALM CENTER lands exactly at `palm_center_w`."""
        return [palm_center_w[i] - palm_dist * lh_fwd[i] - palm_in * lh_palm[i] for i in range(3)]

    def rifle_aim_fn(recoil=0.0, ready_diag=False):
        def _fn(u, chest, hips):
            bob = 0.008 * math.sin(u * 2.0 * math.pi)
            kick = recoil * max(0.0, math.sin(u * 6.0 * math.pi))
            if ready_diag:
                sw = 0.025 * math.sin(u * 2.0 * math.pi)
                rtgt = _add3(chest, [-0.15, -0.05 + bob, 0.22 + sw])
                p_guard = _add3(rtgt, [0.22, 0.08, 0.27])
            else:
                rtgt = _add3(chest, [-0.12, 0.04 + bob, 0.16 - kick])
                # Exact handguard position in RightHand + fwd*0.385 + UP*0.072 + Z_hand*0.016
                p_guard_approx = _add3(rtgt, [0.10, 0.072, 0.37])
                fwd_dir = _norm3(_sub3([p_guard_approx[0], rtgt[1], p_guard_approx[2]], rtgt))
                p_guard = [rtgt[0] + 0.385 * fwd_dir[0] + 0.016,
                           rtgt[1] + 0.385 * fwd_dir[1] + 0.072,
                           rtgt[2] + 0.385 * fwd_dir[2]]
            fwd = _norm3(_sub3([p_guard[0], rtgt[1], p_guard[2]], rtgt)) if not ready_diag else _norm3(_sub3(p_guard, rtgt))
            lh_palm = _norm3([-0.32, 0.94, 0.0])
            lh_fwd, lh_up = _lh_palm_thumb(lh_palm, fwd)
            ltgt = _lh_wrist_for_palm(p_guard, lh_fwd, lh_palm, palm_dist=0.072, palm_in=0.024)
            return {
                "Right_target": (rtgt, [-0.48, -0.78, -0.35], fwd, [0.0, 1.0, 0.0]),
                "Left_target":  (ltgt, [0.42, -0.82, -0.25],  lh_fwd, lh_up),
            }
        return _fn

    def rifle_reload_fn(u, chest, hips):
        rtgt = _add3(chest, [-0.13, 0.03, 0.18])
        ltgt_guard = _add3(chest, [-0.02, 0.05, 0.44])
        p = math.sin(math.pi * min(1.0, max(0.0, u)))
        ltgt = _add3(chest, [-0.02 + 0.02 * p, 0.05 - 0.15 * p, 0.44 - 0.16 * p])
        fwd = _norm3(_sub3(ltgt_guard, rtgt))
        lh_fwd = _norm3([-0.93, -0.35, 0.0])
        lh_up  = [-fwd[0], -fwd[1], -fwd[2]]
        return {
            "Right_target": (rtgt, [-0.48, -0.78, -0.35], fwd, [0.0, 1.0, 0.0]),
            "Left_target":  (ltgt, [0.42, -0.82, -0.25],  lh_fwd, lh_up),
        }

    def prone_rifle_fn(kick_amp=0.0):
        def _fn(u, chest, hips):
            bob = 0.010 * math.sin(u * 2.0 * math.pi)
            kick = kick_amp * max(0.0, math.sin(u * 4.0 * math.pi))
            y_floor = max(0.16, chest[1] + 0.01)
            rtgt = [chest[0] - 0.13, y_floor + bob, chest[2] + 0.23 - kick]
            ltgt = [chest[0] - 0.02, y_floor + bob, chest[2] + 0.50 - kick]
            fwd = _norm3(_sub3(ltgt, rtgt))
            return {
                "Right_target": (rtgt, [-0.75, 0.45, -0.15], fwd, [0.0, 1.0, 0.0]),
                "Left_target":  (ltgt, [0.75, 0.45, -0.15],  _norm3([-0.93, -0.35, 0.0]), [-fwd[0], -fwd[1], -fwd[2]]),
            }
        return _fn

    # Pistol (Deagle): two-handed tactical weaver stance (LH wraps squarely around RH knuckles!)
    def pistol_fn(sprint_tuck=False):
        def _fn(u, chest, hips):
            if sprint_tuck:
                bob = 0.020 * math.sin(u * 4.0 * math.pi)
                sw = 0.18 * math.sin(u * 2.0 * math.pi)
                # Right hand holds Deagle forward-right near chest; Left arm pumps naturally beside waist!
                rtgt = _add3(chest, [-0.18, -0.02 + bob, 0.25])
                ltgt = _add3(chest, [0.25, -0.22 - 0.03 * math.sin(u * 2.0 * math.pi), 0.06 - sw])
                return {
                    "Right_target": (rtgt, [-0.38, -0.85, -0.25], [0.04, 0.30, 0.95], [0.0, 0.95, -0.30]),
                    "Left_target":  (ltgt, [0.35, -0.85, -0.30], [0.0, -0.35, 0.93], [0.90, 0.30, -0.10]),
                }
            bob = 0.008 * math.sin(u * 4.0 * math.pi)
            rtgt = _add3(chest, [-0.08, 0.05 + bob, 0.38])
            fwd = [0.0, 0.0, 1.0]
            # RightHand palm center = rtgt + [0.024, 0.0, 0.072]; Left palm wraps snug onto outer-front of Right fingers!
            p_wrap = _add3(rtgt, [0.038, -0.010, 0.098])
            lh_palm = _norm3([-0.72, 0.08, -0.68])
            lh_fwd, lh_up = _lh_palm_thumb(lh_palm, [0.20, 0.72, 0.66])
            ltgt = _lh_wrist_for_palm(p_wrap, lh_fwd, lh_palm, palm_dist=0.068, palm_in=0.024)
            return {
                "Right_target": (rtgt, [-0.30, -0.82, 0.45], fwd, [0.0, 1.0, 0.0]),
                "Left_target":  (ltgt, [0.45, -0.78, 0.40], lh_fwd, lh_up),
            }
        return _fn

    # Katana & Pan: diagonal 35° angled guard so curved blade silhouette shines cleanly + zero twist!
    def katana_guard_fn(u, chest, hips):
        bob = 0.012 * math.sin(u * 2.0 * math.pi)
        # Tilt hand_up (+X blade UP) diagonally inward [+0.38, 0.90, 0.22] so curved katana face catches light!
        return {
            "Right_target": (_add3(chest, [-0.20, -0.06 + bob, 0.26]), [-0.52, -0.75, -0.30], [-0.42, 0.12, 0.90], [0.35, 0.92, 0.10]),
            "Left_target":  (_add3(chest, [0.16,  -0.06 - bob, 0.24]), [0.45, -0.80, -0.25], [-0.85, 0.20, 0.48], [0.10, 0.95, -0.28]),
        }

    def katana_walk_fn(u, chest, hips):
        sw = math.sin(u * 2.0 * math.pi)
        return {
            "Right_target": (_add3(chest, [-0.24, -0.14 + 0.02*sw, 0.20 + 0.04*math.cos(u*6.28)]), [-0.45, -0.82, -0.25], [-0.30, 0.05, 0.95], [0.28, 0.95, 0.08]),
            "Left_target":  (_add3(chest, [0.22,  -0.16 - 0.03*sw, 0.14 - 0.12*sw]), [0.35, -0.85, -0.20], None, None),
        }

    def katana_slash_fn(direction=1):
        def _fn(u, chest, hips):
            p = math.sin(math.pi * u)
            sx = -0.28 + direction * (0.60 * u)
            sy = 0.14 - 0.34 * u
            sz = 0.28 + 0.22 * p
            fwd = _norm3([direction * (0.45 - 0.90 * u), 0.08, 0.88])
            up  = _norm3([-direction * 0.62, 0.75, 0.22])
            return {
                "Right_target": (_add3(chest, [sx, sy, sz]), [-0.55, -0.72, -0.22], fwd, up),
                "Left_target":  (_add3(chest, [0.22, -0.12, 0.20]), [0.45, -0.82, -0.25], [-0.75, 0.25, 0.60], [0.10, 0.95, -0.20]),
            }
        return _fn

    def pan_ready_fn(u, chest, hips):
        bob = 0.012 * math.sin(u * 2.0 * math.pi)
        return {
            "Right_target": (_add3(chest, [-0.25, -0.08 + bob, 0.27]), [-0.50, -0.80, -0.30], [0.08, 0.10, 0.99], [-0.30, 0.95, -0.05]),
            "Left_target":  (_add3(chest, [0.18, -0.12, 0.20]), [0.40, -0.85, -0.25], None, None),
        }

    # NEW Medkit Crouch/Kneel Medical Heal Animation:
    # RightHand carries red Medkit cleanly by top handle (+X_hand = UP, box hangs downward inside +Z_hand!),
    # LeftHand wraps/applies bandage smoothly back & forth between Medkit and forearm/chest!
    def medkit_heal_new_fn(u, chest, hips):
        wrap = math.sin(u * 4.0 * math.pi)
        lift = 0.025 * math.sin(u * 2.0 * math.pi)
        rtgt = _add3(chest, [-0.15, -0.04 + lift, 0.30])
        ltgt = _add3(chest, [0.00 + 0.05 * wrap, -0.13 + 0.03 * abs(wrap), 0.34])
        lh_fwd, lh_up = _lh_palm_thumb([-0.82, -0.15, -0.55], [0.0, 0.90, 0.40])
        return {
            "Right_target": (rtgt, [-0.50, -0.78, -0.25], [-0.94, -0.28, 0.18], [0.18, 0.08, 0.98]),
            "Left_target":  (ltgt, [0.50, -0.78, -0.25], lh_fwd, lh_up),
        }

    # NEW Energy Drink Drinking Animation:
    # Smooth 3-stage lift-sip-lower loop while tilting head slightly back!
    def drink_heal_new_fn(u, chest, hips):
        if u < 0.28:
            p = 0.5 - 0.5 * math.cos(math.pi * u / 0.28)
        elif u <= 0.72:
            p = 1.0 + 0.04 * math.sin((u - 0.28) / 0.44 * math.pi)
        else:
            p = 0.5 - 0.5 * math.cos(math.pi * (1.0 - u) / 0.28)
        sip = _clamp(p, 0.0, 1.0)
        rtgt = _add3(chest, [-0.15 + 0.14 * sip, -0.04 + 0.27 * sip, 0.28 - 0.12 * sip])
        can_up = _norm3([-0.28 * sip, 1.0 - 0.42 * sip, -0.80 * sip])
        hand_f = _norm3([0.35 + 0.25 * sip, 0.20 * sip, 0.90 - 0.35 * sip])
        ltgt = _add3(chest, [0.23, -0.22, 0.12])
        return {
            "Right_target": (rtgt, [-0.55, -0.75, -0.25], hand_f, can_up),
            "Left_target":  (ltgt, [0.40, -0.85, -0.20], None, None),
        }

    # Grenade ready (Left fingertips cleanly pinching the top silver safety ring!) & clean overhand throw
    def grenade_ready_fn(u, chest, hips):
        bob = 0.010 * math.sin(u * 2.0 * math.pi)
        pin_pull = 0.035 * math.sin(u * 2.0 * math.pi)
        rtgt = _add3(chest, [-0.16, 0.08 + bob, 0.26])
        rh_fwd = _norm3([0.45, 0.15, 0.88])
        rh_up = _norm3([0.0, 0.98, -0.15])
        rh_palm = _norm3(bm3.cross3(rh_up, rh_fwd))
        # Exact grenade sphere center in world + top safety pin offset (+0.052 UP)
        p_gren = _add3(rtgt, _add3([0.074 * v for v in rh_fwd], [0.040 * v for v in rh_palm]))
        p_pin = _add3(p_gren, [0.02 + pin_pull, 0.050, 0.0])
        lh_palm = _norm3([-0.85, -0.15, -0.50])
        lh_fwd, lh_up = _lh_palm_thumb(lh_palm, [0.0, 0.85, 0.50])
        ltgt = _sub3(p_pin, [0.135 * v for v in lh_fwd])
        return {
            "Right_target": (rtgt, [-0.62, -0.65, -0.35], rh_fwd, rh_up),
            "Left_target":  (ltgt, [0.45, -0.78, 0.40], lh_fwd, lh_up),
        }

    def grenade_throw_fn(u, chest, hips):
        throw_u = _clamp((u - 0.20) / 0.50, 0.0, 1.0)
        rtgt = _add3(chest, [-0.28 + 0.20 * throw_u, 0.18 + 0.18 * math.sin(throw_u * math.pi), -0.02 + 0.48 * throw_u])
        fwd = _norm3([0.20, 0.45 * throw_u, 0.88])
        up  = [0.0, 0.98, -0.15]
        return {
            "Right_target": (rtgt, [-0.75, -0.35, 0.50] if throw_u > 0.35 else [-0.85, -0.20, -0.40], fwd, up),
            "Left_target":  (_add3(chest, [0.22, -0.04 - 0.16 * throw_u, 0.28 - 0.32 * throw_u]), [0.45, -0.80, 0.25], None, None),
        }

    # NEW Unarmed Athletic Sprint arm pump
    def unarmed_sprint_arms_fn(u, chest, hips):
        sw = math.sin(u * 2.0 * math.pi)
        # Opposite to leg phase (ph=0 -> Left leg forward -> Right arm forward, Left arm back!)
        rtgt = _add3(chest, [-0.23, -0.04 + 0.05 * sw, 0.12 + 0.20 * sw])
        ltgt = _add3(chest, [0.23,  -0.04 - 0.05 * sw, 0.12 - 0.20 * sw])
        return {
            "Right_target": (rtgt, [-0.30, -0.70, -0.65], _norm3([0.10, 0.35 + 0.15 * sw, 0.92]), [-0.85, 0.45, -0.20]),
            "Left_target":  (ltgt, [0.30,  -0.70, -0.65], _norm3([-0.10, 0.35 - 0.15 * sw, 0.92]), [0.85, 0.45, -0.20]),
        }

    # Solid upright torso presets
    spine_aim = {"_upright_hips": True, "Spine": (0.04, 0.0, 0.0), "Spine1": (0.04, -0.12, 0.0), "Spine2": (0.03, 0.0, 0.0), "Head": (-0.04, 0.10, 0.0)}
    spine_sprint = {"Spine": lambda u: (0.08, -0.04*math.sin(u*6.28), 0.0), "Spine1": lambda u: (0.08, -0.06*math.sin(u*6.28), 0.0), "Spine2": (0.05, 0.0, 0.0), "Head": (-0.14, 0.0, 0.0)}
    spine_sprint_rifle = {"_upright_hips": True, "Spine": (0.12, 0.0, 0.0), "Spine1": (0.08, -0.10, 0.0), "Spine2": (0.04, 0.0, 0.0), "Head": (-0.18, 0.08, 0.0)}
    spine_sprint_pistol = {"_upright_hips": True, "Spine": (0.11, 0.0, 0.0), "Spine1": (0.06, -0.04, 0.0), "Spine2": (0.03, 0.0, 0.0), "Head": (-0.15, 0.04, 0.0)}
    spine_crouch = {"Spine": (0.14, 0.0, 0.0), "Spine1": (0.10, -0.10, 0.0), "Spine2": (0.06, 0.0, 0.0), "Head": (-0.18, 0.08, 0.0)}
    spine_medkit = {"_upright_hips": True, "Spine": (0.16, 0.0, 0.0), "Spine1": (0.14, -0.08, 0.0), "Spine2": (0.08, 0.0, 0.0), "Head": (0.18, 0.06, 0.0)}
    spine_drink = {
        "_upright_hips": True,
        "Spine": (0.02, 0.0, 0.0),
        "Spine1": lambda u: (-0.06 * math.sin(math.pi * _clamp((u - 0.15)/0.70, 0.0, 1.0)), -0.05, 0.0),
        "Head": lambda u: (-0.28 * math.sin(math.pi * _clamp((u - 0.15)/0.70, 0.0, 1.0)), 0.04, 0.0),
    }
    spine_melee = {"_upright_hips": True, "Spine": (0.05, 0.0, 0.0), "Spine1": lambda u: (0.05, -0.16 + 0.04*math.sin(u*6.28), 0.0), "Spine2": (0.04, 0.0, 0.0)}

    # Overlay Rifle clips
    for cname, base, sp, fn in [
        ("lobby_rifle_ready", "unarmed_idle",       spine_aim, rifle_aim_fn(0.0, ready_diag=True)),
        ("lobby_rifle_pro",   "unarmed_idle",       spine_aim, rifle_aim_fn(0.0)),
        ("rifle_aim_pro",     "unarmed_idle",       spine_aim, rifle_aim_fn(0.0)),
        ("rifle_fire",        "unarmed_idle",       spine_aim, rifle_aim_fn(0.028)),
        ("rifle_walk",        "rifle_walk",         spine_aim, rifle_aim_fn(0.0)),
        ("rifle_strafe_left", "rifle_strafe_left",  spine_aim, rifle_aim_fn(0.0)),
        ("rifle_strafe_right","rifle_strafe_right", spine_aim, rifle_aim_fn(0.0)),
        ("rifle_run_backward","rifle_run_backward", spine_aim, rifle_aim_fn(0.0)),
        ("rifle_reload",      "unarmed_idle",       spine_aim, rifle_reload_fn),
        ("rifle_jump",        "rifle_jump",         spine_aim, rifle_aim_fn(0.0, ready_diag=True)),
        ("crouch_idle",       "crouch_shoot",       spine_crouch, rifle_aim_fn(0.0)),
        ("crouch_walk",       "crouch_walk",        spine_crouch, rifle_aim_fn(0.0)),
        ("crouch_shoot",      "crouch_shoot",       spine_crouch, rifle_aim_fn(0.025)),
        ("prone_idle",        "prone_idle",         None, prone_rifle_fn(0.0)),
        ("prone_crawl",       "prone_crawl",        None, prone_rifle_fn(0.0)),
        ("prone_shoot",       "prone_shoot",        None, prone_rifle_fn(0.022)),
    ]:
        overlay_solid_ik_onto_clip(g, b, base, cname, sp, fn)

    # Overlay Pistol aim/walk clips (level aim!)
    for cname, base in [
        ("pistol_idle",          "unarmed_idle"),
        ("pistol_aim_pro",       "unarmed_idle"),
        ("pistol_walk",          "pistol_walk"),
        ("pistol_walk_backward", "pistol_walk_backward"),
        ("pistol_strafe_left",   "pistol_strafe_left"),
        ("pistol_strafe_right",  "pistol_strafe_right"),
        ("pistol_run_backward",  "pistol_run_backward"),
        ("pistol_jump",          "pistol_jump"),
    ]:
        overlay_solid_ik_onto_clip(g, b, base, cname, spine_aim, pistol_fn(False))

    # Overlay Melee / Grenade / NEW Medkit / NEW Energy Drink!
    overlay_solid_ik_onto_clip(g, b, "unarmed_idle", "katana_ready_pro", spine_melee, katana_guard_fn)
    overlay_solid_ik_onto_clip(g, b, "unarmed_walk", "katana_walk", spine_melee, katana_walk_fn)
    overlay_solid_ik_onto_clip(g, b, "unarmed_idle", "katana_slash_pro", spine_melee, katana_slash_fn(1))
    overlay_solid_ik_onto_clip(g, b, "unarmed_idle", "katana_slash_2", spine_melee, katana_slash_fn(-1))
    overlay_solid_ik_onto_clip(g, b, "unarmed_jump", "katana_jump_slash", spine_melee, katana_slash_fn(1))
    overlay_solid_ik_onto_clip(g, b, "unarmed_idle", "pan_ready_pro", spine_melee, pan_ready_fn)
    # Ground-clamped Medkit tactical crouch heal (zero knee/foot floor clipping!)
    overlay_solid_ik_onto_clip(g, b, "crouch_shoot", "medkit_heal", spine_medkit, medkit_heal_new_fn, new_dur=2.10, ground_clamp=True)
    # NEW Energy Drink drinking clip!
    overlay_solid_ik_onto_clip(g, b, "unarmed_idle", "drink_heal", spine_drink, drink_heal_new_fn, new_dur=2.20)
    overlay_solid_ik_onto_clip(g, b, "unarmed_idle", "grenade_ready", {"_upright_hips": True, "Spine1": (0.04, -0.14, 0.0), "Head": (-0.04, 0.12, 0.0)}, grenade_ready_fn)
    overlay_solid_ik_onto_clip(g, b, "unarmed_idle", "grenade_throw", {"_upright_hips": True, "Spine1": lambda u: (0.06, -0.28 + 0.55*_clamp((u-0.2)/0.5, 0.0, 1.0), 0.0)}, grenade_throw_fn)

    # 3. Natural Mixamo-mocap-driven Battle Royale Sprints (real mocap legs/pelvis + clean 2-bone weapon carry)
    overlay_solid_ik_onto_clip(g, b, "rifle_run_pro", "rifle_run_pro", spine_sprint_rifle, rifle_aim_fn(0.0, ready_diag=True))
    overlay_solid_ik_onto_clip(g, b, "pistol_run",    "pistol_run",    spine_sprint_pistol, pistol_fn(sprint_tuck=True))

    # 4. Exact anatomical 5-finger palm & thumb wrap across ALL clips
    apply_anatomical_finger_grips(g, b, {
        "unarmed_idle": ("relaxed", "relaxed"), "unarmed_walk": ("relaxed", "relaxed"),
        "unarmed_run": ("fist", "fist"), "unarmed_jump": ("relaxed", "relaxed"),
        "skydive_freefall": ("relaxed", "relaxed"), "parachute_hang": ("fist", "fist"),
        "landing_roll": ("relaxed", "relaxed"), "death_back": ("relaxed", "relaxed"),
        "pistol_idle": ("pistol", "support"), "pistol_aim_pro": ("pistol", "support"),
        "pistol_walk": ("pistol", "support"), "pistol_walk_backward": ("pistol", "support"),
        "pistol_strafe_left": ("pistol", "support"), "pistol_strafe_right": ("pistol", "support"),
        "pistol_run": ("pistol", "fist"), "pistol_run_backward": ("pistol", "support"), "pistol_jump": ("pistol", "support"),
        "lobby_rifle_ready": ("rifle", "cradle"), "lobby_rifle_pro": ("rifle", "cradle"),
        "rifle_aim_pro": ("rifle", "cradle"), "rifle_fire": ("rifle", "cradle"),
        "rifle_walk": ("rifle", "cradle"), "rifle_run_pro": ("rifle", "cradle"),
        "rifle_strafe_left": ("rifle", "cradle"), "rifle_strafe_right": ("rifle", "cradle"),
        "rifle_run_backward": ("rifle", "cradle"), "rifle_reload": ("rifle", "relaxed"), "rifle_jump": ("rifle", "cradle"),
        "crouch_unarmed_idle": ("relaxed", "relaxed"), "crouch_idle": ("rifle", "cradle"),
        "crouch_walk": ("rifle", "cradle"), "crouch_shoot": ("rifle", "cradle"),
        "prone_idle": ("rifle", "cradle"), "prone_crawl": ("rifle", "cradle"), "prone_shoot": ("rifle", "cradle"),
        "katana_ready_pro": ("fist", "fist"), "katana_walk": ("fist", "relaxed"),
        "katana_slash_pro": ("fist", "relaxed"), "katana_slash_2": ("fist", "relaxed"),
        "katana_jump_slash": ("fist", "relaxed"), "pan_ready_pro": ("fist", "relaxed"),
        "medkit_heal": ("fist", "relaxed"), "drink_heal": ("can", "relaxed"),
        "grenade_ready": ("grenade", "relaxed"), "grenade_throw": ("grenade", "relaxed"),
        "emote_salute": ("relaxed", "relaxed"), "emote_booyah": ("fist", "fist"),
        "emote_power_flex": ("fist", "fist"), "emote_groove": ("relaxed", "relaxed"),
    })

    rt.write_glb(out_glb, g, b)
    print(f"Finalized Zelina Naked Master ({len(g['animations'])} clips): {out_glb} ({os.path.getsize(out_glb)//1024} KB)")


if __name__ == "__main__":
    os.makedirs(os.path.join(ART, "scratch", "zelina_only"), exist_ok=True)
    clean_p = os.path.join(ART, "scratch", "zelina_only", "zelina_naked_clean.glb")
    out_p = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ART, "scratch", "zelina_only", "zelina_naked_master.glb")
    if not os.path.exists(clean_p):
        build_pure_naked_zelina_base(ZELINA_SRC, clean_p, 1.68)
    apply_solid_anims_and_grips(clean_p, DONOR_GLB, out_p)
