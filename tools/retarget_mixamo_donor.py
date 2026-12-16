#!/usr/bin/env python3
"""
Retargets all Mixamo motion-capture animations from a unified Blender-exported
Mixamo raw GLB onto the canonical 52-bone `tools/v6_assets/anims_donor_52b.glb`
template, and optionally applies the upgraded donor animations directly to
universal hero GLBs (`male1.glb`, `male2.glb`, `fem1.glb`, `fem2.glb`).

Usage:
  python3 tools/retarget_mixamo_donor.py <raw_mixamo_glb> <template_donor_glb> <out_donor_glb> [hero1.glb ...]
"""
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import retarget_anims as rt
import v6_build_heroes as vh


def _canon_mixamo_name(name):
    if not name:
        return ""
    s = re.sub(r"\.\d+$", "", name)
    if s.startswith("mixamorig_"):
        s = "mixamorig:" + s[len("mixamorig_"):]
    return s


def _detect_world_fix(src_nodes, src_rest_G, src_canon_map):
    def pos(bname):
        ni = src_canon_map.get(bname)
        if ni is None:
            return None
        M = src_rest_G[ni]
        return [M[0][3], M[1][3], M[2][3]]

    la = pos("mixamorig:LeftArm")
    ra = pos("mixamorig:RightArm")
    lf = pos("mixamorig:LeftFoot")
    lt = pos("mixamorig:LeftToeBase")
    hips = pos("mixamorig:Hips")
    head = pos("mixamorig:Head")
    print(f"Source rest diag: Hips={hips}, Head={head}, LA={la}, RA={ra}, LF={lf}, LT={lt}")

    # Canonical hero rig faces +Z, +Y up, Left is +X, Right is -X
    if lf and lt:
        fwd_z = lt[2] - lf[2]
        if fwd_z < -0.01:
            print("Detected source facing -Z -> applying 180 deg Y rotation (R_180)")
            return rt.R_180, -1.0
    if la and ra and (la[0] - ra[0]) < -0.05:
        print("Detected LeftArm.x < RightArm.x -> applying R_180")
        return rt.R_180, -1.0
    print("Source already faces +Z, +Y up -> using Identity")
    return rt.R_IDENT, 1.0


def build_donor_from_mixamo(raw_glb, template_donor_glb, out_donor_glb):
    src_g, src_b = rt.read_glb(raw_glb)
    src_nodes = src_g["nodes"]
    src_pmap = rt.parent_map(src_nodes)
    src_canon_map = {}
    for i, n in enumerate(src_nodes):
        cn = _canon_mixamo_name(n.get("name", ""))
        if cn.startswith("mixamorig:") and cn not in src_canon_map:
            src_canon_map[cn] = i

    src_rest_G = rt.eval_globals(src_nodes, src_pmap)
    R_world_fix, flip_xz = _detect_world_fix(src_nodes, src_rest_G, src_canon_map)

    dst_g, dst_b = rt.read_glb(template_donor_glb)
    dst_nodes = dst_g["nodes"]
    dst_pmap = rt.parent_map(dst_nodes)
    dst_byn = {n.get("name"): i for i, n in enumerate(dst_nodes) if "name" in n}
    dst_rest_G = rt.eval_globals(dst_nodes, dst_pmap)

    bone_names = [
        dst_nodes[ji]["name"]
        for ji in dst_g["skins"][0]["joints"]
        if dst_nodes[ji]["name"] in src_canon_map
    ]
    print(f"Matched {len(bone_names)}/{len(dst_g['skins'][0]['joints'])} canonical Mixamo joints")
    assert len(bone_names) >= 20, "Too few matched Mixamo joints!"

    A_mat = {}
    for bname in bone_names:
        si = src_canon_map[bname]
        di = dst_byn[bname]
        R_src_T = rt.mm3(R_world_fix, rt.norm_rot3(src_rest_G[si]))
        R_dst_T = rt.norm_rot3(dst_rest_G[di])
        A_mat[bname] = rt.mm3(rt.m3_t(R_src_T), R_dst_T)

    hips_name = "mixamorig:Hips"
    hips_si = src_canon_map[hips_name]
    hips_di = dst_byn[hips_name]
    src_hips_rest_y = max(0.2, src_rest_G[hips_si][1][3])
    dst_hips_rest_t = list(dst_nodes[hips_di].get("translation", [0.0, 0.9137, 0.0]))
    dst_hips_rest_y = max(0.2, dst_hips_rest_t[1])
    hips_scale = dst_hips_rest_y / src_hips_rest_y

    dst_g["animations"] = []
    # Deduplicate by name if Blender produced suffix variants
    seen_anims = set()
    zero_drift_prefixes = (
        "unarmed_", "pistol_", "rifle_", "lobby_", "crouch_", "prone_",
        "skydive_", "parachute_", "landing_", "katana_", "pan_", "medkit_",
        "grenade_", "emote_",
    )

    for src_anim in src_g.get("animations", []):
        cname = re.sub(r"\.\d+$", "", src_anim.get("name", "anim"))
        if cname in seen_anims:
            continue
        seen_anims.add(cname)

        ch_data = {}
        all_times = set()
        for ch in src_anim["channels"]:
            ni = ch["target"]["node"]
            path = ch["target"]["path"]
            samp = src_anim["samplers"][ch["sampler"]]
            times = rt.read_accessor(src_g, src_b, samp["input"])
            vals = rt.read_accessor(src_g, src_b, samp["output"])
            ch_data[(ni, path)] = (times, vals)
            for tv in times:
                all_times.add(round(tv, 5))

        t_min = min(all_times) if all_times else 0.0
        t_max = max(all_times) if all_times else 1.0
        dur = max(0.05, t_max - t_min)
        clip_fps = 22.0 if dur > 2.8 else 28.0
        n_frames = max(2, min(90, int(round(dur * clip_fps)) + 1))
        sample_times_src = [t_min + dur * k / (n_frames - 1) for k in range(n_frames)]
        sample_times_out = [dur * k / (n_frames - 1) for k in range(n_frames)]

        def eval_src_hips_world(t):
            pose = {}
            for (i, path) in ch_data.keys():
                if i not in pose:
                    n = src_nodes[i]
                    pose[i] = [
                        list(n.get("translation", [0.0, 0.0, 0.0])),
                        list(n.get("rotation", [0.0, 0.0, 0.0, 1.0])),
                        list(n.get("scale", [1.0, 1.0, 1.0])),
                    ]
                val = rt.sample_channel(*ch_data[(i, path)], path, t)
                if path == "translation":
                    pose[i][0] = val
                elif path == "rotation":
                    pose[i][1] = val
                elif path == "scale":
                    pose[i][2] = val
            G = rt.eval_globals(src_nodes, src_pmap, pose)
            hw = [G[hips_si][0][3], G[hips_si][1][3], G[hips_si][2][3]]
            return G, hw

        _, hw_start = eval_src_hips_world(sample_times_src[0])
        _, hw_end = eval_src_hips_world(sample_times_src[-1])
        kill_drift = cname.startswith(zero_drift_prefixes)

        out_rots = {b: [] for b in bone_names}
        out_hips_trans = []

        for idx_f, t_src in enumerate(sample_times_src):
            u = idx_f / max(1, n_frames - 1)
            src_G, hw = eval_src_hips_world(t_src)

            if kill_drift:
                drift_x = hw_start[0] + u * (hw_end[0] - hw_start[0])
                drift_z = hw_start[2] + u * (hw_end[2] - hw_start[2])
            else:
                drift_x = hw_start[0]
                drift_z = hw_start[2]

            sway_x = flip_xz * (hw[0] - drift_x) * hips_scale
            sway_z = flip_xz * (hw[2] - drift_z) * hips_scale
            ty = max(0.08, hw[1] * hips_scale)
            if cname in ("skydive_freefall", "parachute_hang"):
                sway_x = 0.0
                sway_z = 0.0
                ty = dst_hips_rest_y
            out_hips_trans.append([dst_hips_rest_t[0] + sway_x, ty, dst_hips_rest_t[2] + sway_z])

            dst_anim_R = {}
            dst_overridden = set()
            dst_local_pose = {
                i: (
                    list(dst_nodes[i].get("translation", [0.0, 0.0, 0.0])),
                    list(dst_nodes[i].get("rotation", [0.0, 0.0, 0.0, 1.0])),
                    list(dst_nodes[i].get("scale", [1.0, 1.0, 1.0])),
                )
                for i in range(len(dst_nodes))
            }

            def get_dst_world_R(ni):
                if ni in dst_anim_R:
                    return dst_anim_R[ni]
                R_loc = rt.q_to_m3(dst_local_pose[ni][1]) if ni in dst_overridden else rt.norm_rot3(rt.node_m4(dst_nodes[ni]))
                R = rt.mm3(get_dst_world_R(dst_pmap[ni]), R_loc) if ni in dst_pmap else R_loc
                dst_anim_R[ni] = R
                return R

            for bname in bone_names:
                si = src_canon_map[bname]
                di = dst_byn[bname]
                R_src_w = rt.mm3(R_world_fix, rt.norm_rot3(src_G[si]))
                R_dst_target_w = rt.mm3(R_src_w, A_mat[bname])
                par_i = dst_pmap[di]
                R_par_w = get_dst_world_R(par_i)
                R_loc = rt.mm3(rt.m3_t(R_par_w), R_dst_target_w)
                q_loc = rt.m3_to_q(R_loc)
                if out_rots[bname] and rt.q_dot(out_rots[bname][-1], q_loc) < 0.0:
                    q_loc = [-v for v in q_loc]
                out_rots[bname].append(q_loc)
                dst_local_pose[di] = (dst_local_pose[di][0], q_loc, dst_local_pose[di][2])
                dst_overridden.add(di)
                dst_anim_R[di] = R_dst_target_w

        time_acc = vh.add_acc(dst_g, dst_b, sample_times_out, "SCALAR", 5126, True)
        samplers = []
        channels = []

        t_acc = vh.add_acc(dst_g, dst_b, out_hips_trans, "VEC3", 5126, False)
        samplers.append({"input": time_acc, "interpolation": "LINEAR", "output": t_acc})
        channels.append({"sampler": 0, "target": {"node": hips_di, "path": "translation"}})

        for bname in bone_names:
            r_acc = vh.add_acc(dst_g, dst_b, out_rots[bname], "VEC4", 5126, False)
            si_new = len(samplers)
            samplers.append({"input": time_acc, "interpolation": "LINEAR", "output": r_acc})
            channels.append({"sampler": si_new, "target": {"node": dst_byn[bname], "path": "rotation"}})

        dst_g["animations"].append({"name": cname, "channels": channels, "samplers": samplers})
        print(f"  Baked Mixamo clip '{cname}': {n_frames}f, {dur:.2f}s, drift_kill={kill_drift}")

    rt.write_glb(out_donor_glb, dst_g, dst_b)
    print(f"Wrote upgraded Mixamo donor GLB: {out_donor_glb} ({len(dst_g['animations'])} clips, {os.path.getsize(out_donor_glb)//1024} KB)")


if __name__ == "__main__":
    raw_glb = sys.argv[1]
    tmpl_glb = sys.argv[2]
    out_glb = sys.argv[3]
    heroes = sys.argv[4:]
    build_donor_from_mixamo(raw_glb, tmpl_glb, out_glb)
    for hg in heroes:
        if os.path.exists(hg):
            tmp_h = hg + ".tmp.glb"
            vh.apply_donor_anims(hg, out_glb, tmp_h)
            os.replace(tmp_h, hg)
            print(f"Updated hero {hg} -> {os.path.getsize(hg)//1024} KB")
