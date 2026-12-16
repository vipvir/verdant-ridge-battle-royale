#!/usr/bin/env python3
"""
Retarget BOTH pistol locomotion animations (anim_pistol_pack.glb) and
unarmed normal locomotion animations (anim_unarmed_stylized.glb) onto
free_fire_character_orig.glb, baking 12 in-place glTF animations into
godot_project/assets/free_fire_character.glb.
Also emits godot_project/assets/mixamo_bonemap.tres.
"""
import json
import math
import struct
import os

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRATCH_DIR = "/data/user/0/ai.antigem/files/home/.gemini/antigravity-cli/brain/f1e32080-3014-435a-8663-71e3852f0539/scratch"
SRC_PISTOL_GLB = os.path.join(SCRATCH_DIR, "anim_pistol_pack.glb")
SRC_UNARMED_GLB = os.path.join(SCRATCH_DIR, "anim_unarmed_stylized.glb")
ORIG_CHAR_GLB = os.path.join(SCRATCH_DIR, "free_fire_character_orig.glb")
OUT_CHAR_GLB = os.path.join(ROOT_DIR, "godot_project", "assets", "free_fire_character.glb")
BONEMAP_TRES = os.path.join(ROOT_DIR, "godot_project", "assets", "mixamo_bonemap.tres")

# ---------------------------------------------------------------------------
# Math helpers
# ---------------------------------------------------------------------------

def q_norm(q):
    x, y, z, w = q
    n = math.sqrt(x*x + y*y + z*z + w*w)
    if n < 1e-12:
        return [0.0, 0.0, 0.0, 1.0]
    return [x/n, y/n, z/n, w/n]

def q_dot(a, b):
    return a[0]*b[0] + a[1]*b[1] + a[2]*b[2] + a[3]*b[3]

def q_slerp(q0, q1, t):
    q0 = q_norm(q0)
    q1 = q_norm(q1)
    d = q_dot(q0, q1)
    if d < 0.0:
        q1 = [-v for v in q1]
        d = -d
    if d > 0.9995:
        return q_norm([q0[i] + t*(q1[i]-q0[i]) for i in range(4)])
    th0 = math.acos(max(-1.0, min(1.0, d)))
    th = th0 * t
    s0 = math.cos(th) - d * math.sin(th) / math.sin(th0)
    s1 = math.sin(th) / math.sin(th0)
    return q_norm([s0*q0[i] + s1*q1[i] for i in range(4)])

def q_to_m3(q):
    x, y, z, w = q_norm(q)
    return [
        [1.0 - 2.0*(y*y + z*z), 2.0*(x*y - z*w),       2.0*(x*z + y*w)],
        [2.0*(x*y + z*w),       1.0 - 2.0*(x*x + z*z), 2.0*(y*z - x*w)],
        [2.0*(x*z - y*w),       2.0*(y*z + x*w),       1.0 - 2.0*(x*x + y*y)],
    ]

def m3_to_q(m):
    tr = m[0][0] + m[1][1] + m[2][2]
    if tr > 0.0:
        s = math.sqrt(tr + 1.0) * 2.0
        w = 0.25 * s
        x = (m[2][1] - m[1][2]) / s
        y = (m[0][2] - m[2][0]) / s
        z = (m[1][0] - m[0][1]) / s
    elif m[0][0] > m[1][1] and m[0][0] > m[2][2]:
        s = math.sqrt(1.0 + m[0][0] - m[1][1] - m[2][2]) * 2.0
        w = (m[2][1] - m[1][2]) / s
        x = 0.25 * s
        y = (m[0][1] + m[1][0]) / s
        z = (m[0][2] + m[2][0]) / s
    elif m[1][1] > m[2][2]:
        s = math.sqrt(1.0 + m[1][1] - m[0][0] - m[2][2]) * 2.0
        w = (m[0][2] - m[2][0]) / s
        x = (m[0][1] + m[1][0]) / s
        y = 0.25 * s
        z = (m[1][2] + m[2][1]) / s
    else:
        s = math.sqrt(1.0 + m[2][2] - m[0][0] - m[1][1]) * 2.0
        w = (m[1][0] - m[0][1]) / s
        x = (m[0][2] + m[2][0]) / s
        y = (m[1][2] + m[2][1]) / s
        z = 0.25 * s
    return q_norm([x, y, z, w])

def mm3(a, b):
    return [[sum(a[i][k]*b[k][j] for k in range(3)) for j in range(3)] for i in range(3)]

def m3_t(a):
    return [[a[j][i] for j in range(3)] for i in range(3)]

def mm4(a, b):
    return [[sum(a[i][k]*b[k][j] for k in range(4)) for j in range(4)] for i in range(4)]

def trs_m4(t, r, s):
    R = q_to_m3(r)
    return [
        [R[0][0]*s[0], R[0][1]*s[1], R[0][2]*s[2], t[0]],
        [R[1][0]*s[0], R[1][1]*s[1], R[1][2]*s[2], t[1]],
        [R[2][0]*s[0], R[2][1]*s[1], R[2][2]*s[2], t[2]],
        [0.0, 0.0, 0.0, 1.0],
    ]

def node_m4(node):
    if 'matrix' in node:
        m = node['matrix']
        return [
            [m[0], m[4], m[8],  m[12]],
            [m[1], m[5], m[9],  m[13]],
            [m[2], m[6], m[10], m[14]],
            [m[3], m[7], m[11], m[15]],
        ]
    return trs_m4(
        node.get('translation', [0.0, 0.0, 0.0]),
        node.get('rotation', [0.0, 0.0, 0.0, 1.0]),
        node.get('scale', [1.0, 1.0, 1.0]),
    )

def norm_rot3(m4):
    cols = []
    for c in range(3):
        v = [m4[0][c], m4[1][c], m4[2][c]]
        l = math.sqrt(sum(x*x for x in v)) or 1.0
        cols.append([x/l for x in v])
    return [[cols[0][r], cols[1][r], cols[2][r]] for r in range(3)]

def basis(col_x, col_y, col_z):
    return [
        [col_x[0], col_y[0], col_z[0]],
        [col_x[1], col_y[1], col_z[1]],
        [col_x[2], col_y[2], col_z[2]],
    ]

def rot_y(ang):
    c, s = math.cos(ang), math.sin(ang)
    return [[c, 0.0, s], [0.0, 1.0, 0.0], [-s, 0.0, c]]

# ---------------------------------------------------------------------------
# GLB I/O
# ---------------------------------------------------------------------------

def read_glb(path):
    with open(path, 'rb') as f:
        magic, ver, length = struct.unpack('<III', f.read(12))
        assert magic == 0x46546C67, f"Not GLB: {path}"
        jlen, jtype = struct.unpack('<II', f.read(8))
        gltf = json.loads(f.read(jlen).decode('utf-8'))
        blen, btype = struct.unpack('<II', f.read(8))
        bin_data = bytearray(f.read(blen))
    return gltf, bin_data

def write_glb(path, gltf, bin_data):
    while len(bin_data) % 4 != 0:
        bin_data.append(0)
    gltf['buffers'][0]['byteLength'] = len(bin_data)
    jbytes = bytearray(json.dumps(gltf, separators=(',', ':')).encode('utf-8'))
    while len(jbytes) % 4 != 0:
        jbytes.extend(b' ')
    total = 12 + 8 + len(jbytes) + 8 + len(bin_data)
    with open(path, 'wb') as f:
        f.write(struct.pack('<III', 0x46546C67, 2, total))
        f.write(struct.pack('<II', len(jbytes), 0x4E4F534A))
        f.write(jbytes)
        f.write(struct.pack('<II', len(bin_data), 0x004E4942))
        f.write(bin_data)

def read_accessor(gltf, bin_data, idx):
    acc = gltf['accessors'][idx]
    bv = gltf['bufferViews'][acc['bufferView']]
    offset = bv.get('byteOffset', 0) + acc.get('byteOffset', 0)
    count = acc['count']
    ctype = acc['componentType']
    atype = acc['type']
    ncomp = {'SCALAR':1, 'VEC2':2, 'VEC3':3, 'VEC4':4, 'MAT4':16}[atype]
    fmt_char = {5126:'f', 5123:'H', 5125:'I', 5122:'h', 5120:'b', 5121:'B'}[ctype]
    stride = bv.get('byteStride', struct.calcsize('<' + fmt_char * ncomp))
    out = []
    for i in range(count):
        pos = offset + i * stride
        vals = struct.unpack_from('<' + fmt_char * ncomp, bin_data, pos)
        out.append(vals[0] if ncomp == 1 else list(vals))
    return out

def append_accessor(gltf, bin_data, data, atype, with_minmax=False):
    while len(bin_data) % 4 != 0:
        bin_data.append(0)
    offset = len(bin_data)
    if atype == 'SCALAR':
        for v in data:
            bin_data.extend(struct.pack('<f', float(v)))
        ncomp = 1
    elif atype == 'VEC3':
        for v in data:
            bin_data.extend(struct.pack('<3f', float(v[0]), float(v[1]), float(v[2])))
        ncomp = 3
    elif atype == 'VEC4':
        for v in data:
            bin_data.extend(struct.pack('<4f', float(v[0]), float(v[1]), float(v[2]), float(v[3])))
        ncomp = 4
    else:
        raise ValueError(atype)
    byte_len = len(bin_data) - offset
    bv_idx = len(gltf['bufferViews'])
    gltf['bufferViews'].append({
        'buffer': 0,
        'byteOffset': offset,
        'byteLength': byte_len,
    })
    acc = {
        'bufferView': bv_idx,
        'componentType': 5126,
        'count': len(data),
        'type': atype,
    }
    if with_minmax and len(data) > 0:
        if ncomp == 1:
            acc['min'] = [float(min(data))]
            acc['max'] = [float(max(data))]
        else:
            acc['min'] = [float(min(d[c] for d in data)) for c in range(ncomp)]
            acc['max'] = [float(max(d[c] for d in data)) for c in range(ncomp)]
    acc_idx = len(gltf['accessors'])
    gltf['accessors'].append(acc)
    return acc_idx

def parent_map(nodes):
    p = {}
    for i, n in enumerate(nodes):
        for c in n.get('children', []):
            p[c] = i
    return p

def sample_channel(times, vals, path, t):
    if t <= times[0]:
        return list(vals[0]) if isinstance(vals[0], (list, tuple)) else vals[0]
    if t >= times[-1]:
        return list(vals[-1]) if isinstance(vals[-1], (list, tuple)) else vals[-1]
    lo, hi = 0, len(times) - 1
    while lo + 1 < hi:
        mid = (lo + hi) // 2
        if times[mid] <= t:
            lo = mid
        else:
            hi = mid
    dt = times[hi] - times[lo]
    alpha = (t - times[lo]) / dt if dt > 1e-9 else 0.0
    if path == 'rotation':
        return q_slerp(vals[lo], vals[hi], alpha)
    v0, v1 = vals[lo], vals[hi]
    return [v0[i] + alpha*(v1[i] - v0[i]) for i in range(len(v0))]

def eval_globals(nodes, pmap, local_trs=None):
    G = [None] * len(nodes)
    def get(i):
        if G[i] is not None:
            return G[i]
        if local_trs is not None and i in local_trs:
            t, r, s = local_trs[i]
            M = trs_m4(t, r, s)
        else:
            M = node_m4(nodes[i])
        if i in pmap:
            M = mm4(get(pmap[i]), M)
        G[i] = M
        return M
    for i in range(len(nodes)):
        get(i)
    return G

# ---------------------------------------------------------------------------
# Generic Retarget Runner per source pack
# ---------------------------------------------------------------------------

R_IDENT = [[1.0, 0.0, 0.0], [0.0, 1.0, 0.0], [0.0, 0.0, 1.0]]
R_180   = [[-1.0, 0.0, 0.0], [0.0, 1.0, 0.0], [0.0, 0.0, -1.0]]

def build_dst_canonical_bases(dst_nodes, dst_rest_G, dst_byn, foot_yaw_offset_l=0.0, foot_yaw_offset_r=0.0):
    T_ARM_L = basis([0.0, 0.0, -1.0], [1.0, 0.0, 0.0],  [0.0, -1.0, 0.0])
    T_ARM_R = basis([0.0, 0.0,  1.0], [-1.0, 0.0, 0.0], [0.0, -1.0, 0.0])
    T_LEG   = basis([-1.0, 0.0, 0.0], [0.0, -1.0, 0.0], [0.0, 0.0, 1.0])
    ang_foot = math.atan2(0.45, 0.89)
    cy, sy = math.cos(ang_foot), math.sin(ang_foot)
    T_FOOT_BASE = basis([-1.0, 0.0, 0.0], [0.0, -sy, cy], [0.0, cy, sy])

    canon = {}
    for n in dst_nodes:
        dname = n.get('name', '')
        if not dname:
            continue
        di = dst_byn[dname]
        if any(k in dname for k in ('LeftArm', 'LeftForeArm', 'LeftHand')):
            canon[dname] = T_ARM_L
        elif any(k in dname for k in ('RightArm', 'RightForeArm', 'RightHand')):
            canon[dname] = T_ARM_R
        elif any(k in dname for k in ('UpLeg', 'Leg')):
            canon[dname] = T_LEG
        elif 'LeftFoot' in dname:
            canon[dname] = mm3(rot_y(foot_yaw_offset_l), T_FOOT_BASE)
        elif 'RightFoot' in dname:
            canon[dname] = mm3(rot_y(foot_yaw_offset_r), T_FOOT_BASE)
        else:
            canon[dname] = norm_rot3(dst_rest_G[di])
    return canon


def retarget_pack(
    src_path,
    bone_map,
    clip_list,
    R_world_fix,
    hips_src_name,
    src_hips_floor_y,
    src_hips_idle_height,
    dst_g,
    dst_b,
    dst_pmap,
    dst_byn,
    dst_rest_G,
    dst_canon_R,
    fps=30.0,
    foot_override_src_R=None,
):
    src_g, src_b = read_glb(src_path)
    src_nodes = src_g['nodes']
    src_pmap = parent_map(src_nodes)
    src_byn = {n.get('name'): i for i, n in enumerate(src_nodes)}
    src_rest_G = eval_globals(src_nodes, src_pmap)

    dst_nodes = dst_g['nodes']
    dst_hips_i = dst_byn['mixamorig:Hips_01']
    dst_hips_world_y = dst_rest_G[dst_hips_i][1][3]
    # Note: _rootJoint is under 0.01 scale matrix, so local cm units = world_m * 100
    hips_scale_y = (dst_hips_world_y / src_hips_idle_height) * 100.0
    dst_hips_rest_t = dst_nodes[dst_hips_i].get('translation', [0.0, 49.7931, 0.0])

    A_mat = {}
    for sname, dname in bone_map:
        si = src_byn[sname]
        if foot_override_src_R and dname in foot_override_src_R:
            R_src_T = foot_override_src_R[dname]
        else:
            R_src_T = mm3(R_world_fix, norm_rot3(src_rest_G[si]))
        R_dst_T = dst_canon_R[dname]
        A_mat[dname] = mm3(m3_t(R_src_T), R_dst_T)

    src_anim_byn = {a['name']: a for a in src_g.get('animations', [])}
    hips_si = src_byn[hips_src_name]
    flip_xz = -1.0 if R_world_fix[0][0] < 0.0 else 1.0

    for src_clip_name, out_clip_name in clip_list:
        src_anim = src_anim_byn[src_clip_name]
        ch_data = {}
        all_times = set()
        for ch in src_anim['channels']:
            ni = ch['target']['node']
            path = ch['target']['path']
            samp = src_anim['samplers'][ch['sampler']]
            times = read_accessor(src_g, src_b, samp['input'])
            vals = read_accessor(src_g, src_b, samp['output'])
            ch_data[(ni, path)] = (times, vals)
            for tv in times:
                all_times.add(round(tv, 5))

        dur = max(all_times) if all_times else 1.0
        clip_fps = 18.0 if dur > 3.0 else fps
        n_frames = max(2, int(round(dur * clip_fps)) + 1)
        sample_times = [dur * k / (n_frames - 1) for k in range(n_frames)]

        # Evaluate src world hips pos at frame 0 and frame end for linear drift removal
        def eval_src_hips_world(t):
            pose = {}
            for (i, path) in ch_data.keys():
                if i not in pose:
                    n = src_nodes[i]
                    pose[i] = [
                        list(n.get('translation', [0.0, 0.0, 0.0])),
                        list(n.get('rotation', [0.0, 0.0, 0.0, 1.0])),
                        list(n.get('scale', [1.0, 1.0, 1.0])),
                    ]
                val = sample_channel(*ch_data[(i, path)], path, t)
                if path == 'translation':
                    pose[i][0] = val
                elif path == 'rotation':
                    pose[i][1] = val
                elif path == 'scale':
                    pose[i][2] = val
            G = eval_globals(src_nodes, src_pmap, pose)
            hw = [G[hips_si][0][3], G[hips_si][1][3], G[hips_si][2][3]]
            return G, hw

        _, hw_start = eval_src_hips_world(sample_times[0])
        _, hw_end   = eval_src_hips_world(sample_times[-1])

        out_rots = {dname: [] for _, dname in bone_map}
        out_hips_trans = []

        for t in sample_times:
            u = t / dur if dur > 1e-9 else 0.0
            src_G, hw = eval_src_hips_world(t)

            drift_x = hw_start[0] + u * (hw_end[0] - hw_start[0])
            drift_z = hw_start[2] + u * (hw_end[2] - hw_start[2])
            sway_x = flip_xz * (hw[0] - drift_x) * hips_scale_y
            sway_z = flip_xz * (hw[2] - drift_z) * hips_scale_y
            ty = max(5.0, (hw[1] - src_hips_floor_y) * hips_scale_y)
            out_hips_trans.append([
                dst_hips_rest_t[0] + sway_x,
                ty,
                dst_hips_rest_t[2] + sway_z,
            ])

            dst_anim_R = {}
            dst_overridden = set()
            dst_local_pose = {
                i: (
                    list(dst_nodes[i].get('translation', [0.0, 0.0, 0.0])),
                    list(dst_nodes[i].get('rotation', [0.0, 0.0, 0.0, 1.0])),
                    list(dst_nodes[i].get('scale', [1.0, 1.0, 1.0])),
                )
                for i in range(len(dst_nodes))
            }

            def get_dst_world_R(ni):
                if ni in dst_anim_R:
                    return dst_anim_R[ni]
                if ni in dst_overridden:
                    R_loc = q_to_m3(dst_local_pose[ni][1])
                else:
                    R_loc = norm_rot3(node_m4(dst_nodes[ni]))
                if ni in dst_pmap:
                    R = mm3(get_dst_world_R(dst_pmap[ni]), R_loc)
                else:
                    R = R_loc
                dst_anim_R[ni] = R
                return R

            for sname, dname in bone_map:
                si = src_byn[sname]
                di = dst_byn[dname]
                R_src_w = mm3(R_world_fix, norm_rot3(src_G[si]))
                R_dst_target_w = mm3(R_src_w, A_mat[dname])

                par_i = dst_pmap[di]
                R_par_w = get_dst_world_R(par_i)
                R_loc = mm3(m3_t(R_par_w), R_dst_target_w)
                q_loc = m3_to_q(R_loc)

                if out_rots[dname] and q_dot(out_rots[dname][-1], q_loc) < 0.0:
                    q_loc = [-v for v in q_loc]
                out_rots[dname].append(q_loc)

                dst_local_pose[di] = (dst_local_pose[di][0], q_loc, dst_local_pose[di][2])
                dst_overridden.add(di)
                dst_anim_R[di] = R_dst_target_w

        time_acc = append_accessor(dst_g, dst_b, sample_times, 'SCALAR', with_minmax=True)
        samplers = []
        channels = []

        t_acc = append_accessor(dst_g, dst_b, out_hips_trans, 'VEC3')
        samplers.append({'input': time_acc, 'interpolation': 'LINEAR', 'output': t_acc})
        channels.append({'sampler': 0, 'target': {'node': dst_hips_i, 'path': 'translation'}})

        for _, dname in bone_map:
            r_acc = append_accessor(dst_g, dst_b, out_rots[dname], 'VEC4')
            s_idx = len(samplers)
            samplers.append({'input': time_acc, 'interpolation': 'LINEAR', 'output': r_acc})
            channels.append({'sampler': s_idx, 'target': {'node': dst_byn[dname], 'path': 'rotation'}})

        dst_g['animations'].append({
            'name': out_clip_name,
            'channels': channels,
            'samplers': samplers,
        })
        print(f"Retargeted '{src_clip_name}' -> '{out_clip_name}' ({n_frames} frames, {dur:.3f}s)")


def main():
    dst_g, dst_b = read_glb(ORIG_CHAR_GLB)
    dst_nodes = dst_g['nodes']
    dst_pmap = parent_map(dst_nodes)
    dst_byn = {n.get('name'): i for i, n in enumerate(dst_nodes)}
    dst_rest_G = eval_globals(dst_nodes, dst_pmap)
    dst_g['animations'] = []

    dst_canon = build_dst_canonical_bases(dst_nodes, dst_rest_G, dst_byn)

    # 1. Pistol animations (from anim_pistol_pack.glb, -Z facing -> R_180, floor=0.0)
    pistol_bone_map = [
        ('Hips_19',   'mixamorig:Hips_01'),
        ('Spine_12',  'mixamorig:Spine_02'),
        ('Chest_11',  'mixamorig:Spine2_04'),
        ('Neck_10',   'mixamorig:Neck_05'),
        ('Head_9',    'mixamorig:Head_06'),
        ('ArmL_2',    'mixamorig:LeftArm_09'),
        ('ForeL_1',   'mixamorig:LeftForeArm_010'),
        ('HandL_0',   'mixamorig:LeftHand_011'),
        ('ArmR_5',    'mixamorig:RightArm_033'),
        ('ForeR_4',   'mixamorig:RightForeArm_034'),
        ('HandR_3',   'mixamorig:RightHand_035'),
        ('ThighL_15', 'mixamorig:LeftUpLeg_055'),
        ('ShinL_14',  'mixamorig:LeftLeg_056'),
        ('FootL_13',  'mixamorig:LeftFoot_057'),
        ('ThighR_18', 'mixamorig:RightUpLeg_060'),
        ('ShinR_17',  'mixamorig:RightLeg_061'),
        ('FootR_16',  'mixamorig:RightFoot_062'),
    ]
    pistol_clips = [
        ('pistol_idle',          'pistol_idle'),
        ('pistol_walk',          'pistol_walk'),
        ('pistol_walk_backward', 'pistol_walk_backward'),
        ('pistol_strafe',        'pistol_strafe_left'),
        ('pistol_strafe_2',      'pistol_strafe_right'),
        ('pistol_run',           'pistol_run'),
        ('pistol_run_backward',  'pistol_run_backward'),
        ('pistol_jump_2',        'pistol_jump'),
        ('pistol_kneeling_idle', 'crouch_idle'),
    ]
    retarget_pack(
        SRC_PISTOL_GLB, pistol_bone_map, pistol_clips, R_180,
        hips_src_name='Hips_19', src_hips_floor_y=0.0, src_hips_idle_height=0.9535,
        dst_g=dst_g, dst_b=dst_b, dst_pmap=dst_pmap, dst_byn=dst_byn,
        dst_rest_G=dst_rest_G, dst_canon_R=dst_canon, fps=30.0,
    )

    # 2. Unarmed normal animations (from anim_unarmed_stylized.glb, +Z facing -> R_IDENT)
    # Note: stylized Foot rest pose toes are splayed +45deg / -45deg; correct canonical src rest yaw so feet face straight forward
    unarmed_bone_map = [
        ('mixamorigHips_06',          'mixamorig:Hips_01'),
        ('mixamorigSpine_015',        'mixamorig:Spine_02'),
        ('mixamorigSpine1_016',       'mixamorig:Spine1_03'),
        ('mixamorigSpine2_017',       'mixamorig:Spine2_04'),
        ('mixamorigNeck_024',         'mixamorig:Neck_05'),
        ('mixamorigHead_025',         'mixamorig:Head_06'),
        ('mixamorigLeftShoulder_026', 'mixamorig:LeftShoulder_08'),
        ('mixamorigLeftArm_027',      'mixamorig:LeftArm_09'),
        ('mixamorigLeftForeArm_028',  'mixamorig:LeftForeArm_010'),
        ('mixamorigLeftHand_029',     'mixamorig:LeftHand_011'),
        ('mixamorigRightShoulder_018','mixamorig:RightShoulder_032'),
        ('mixamorigRightArm_019',     'mixamorig:RightArm_033'),
        ('mixamorigRightForeArm_020', 'mixamorig:RightForeArm_034'),
        ('mixamorigRightHand_021',    'mixamorig:RightHand_035'),
        ('mixamorigLeftUpLeg_07',     'mixamorig:LeftUpLeg_055'),
        ('mixamorigLeftLeg_08',       'mixamorig:LeftLeg_056'),
        ('mixamorigLeftFoot_09',      'mixamorig:LeftFoot_057'),
        ('mixamorigRightUpLeg_011',   'mixamorig:RightUpLeg_060'),
        ('mixamorigRightLeg_012',     'mixamorig:RightLeg_061'),
        ('mixamorigRightFoot_013',    'mixamorig:RightFoot_062'),
    ]
    unarmed_clips = [
        ('Idle', 'unarmed_idle'),
        ('Walk', 'unarmed_walk'),
        ('Run',  'unarmed_run'),
        ('Jump', 'unarmed_jump'),
    ]
    # Stylized rests feet splayed outward ~44 deg; compute foot canonical alignment from actual Foot->ToeBase direction in stylized rest
    sg_u, _ = read_glb(SRC_UNARMED_GLB)
    sp_u = parent_map(sg_u['nodes'])
    sbyn_u = {n.get('name'): i for i, n in enumerate(sg_u['nodes'])}
    srest_u = eval_globals(sg_u['nodes'], sp_u)
    lf_r = norm_rot3(srest_u[sbyn_u['mixamorigLeftFoot_09']])
    rf_r = norm_rot3(srest_u[sbyn_u['mixamorigRightFoot_013']])
    # Stylized LeftFoot rest yaw is +44deg (+X/+Z), RightFoot rest yaw is -46deg (-X/+Z); rotate back to straight +Z!
    ang_l = math.atan2(0.052, 0.053)
    ang_r = math.atan2(-0.052, 0.049)
    foot_override_u = {
        'mixamorig:LeftFoot_057':  mm3(rot_y(-ang_l), lf_r),
        'mixamorig:RightFoot_062': mm3(rot_y(-ang_r), rf_r),
    }

    retarget_pack(
        SRC_UNARMED_GLB, unarmed_bone_map, unarmed_clips, R_IDENT,
        hips_src_name='mixamorigHips_06', src_hips_floor_y=-0.91, src_hips_idle_height=0.75,
        dst_g=dst_g, dst_b=dst_b, dst_pmap=dst_pmap, dst_byn=dst_byn,
        dst_rest_G=dst_rest_G, dst_canon_R=dst_canon, fps=30.0,
        foot_override_src_R=foot_override_u,
    )

    bake_tactical_stance_clips(dst_g, dst_b, dst_pmap, dst_byn, dst_canon)
    write_glb(OUT_CHAR_GLB, dst_g, dst_b)
    print(f"Wrote {OUT_CHAR_GLB} ({os.path.getsize(OUT_CHAR_GLB):,} bytes) with {len(dst_g['animations'])} animations")

    # Emit BoneMap resource
    godot_profile_map = [
        ("Hips", "mixamorig_Hips_01"),
        ("Spine", "mixamorig_Spine_02"),
        ("Chest", "mixamorig_Spine1_03"),
        ("UpperChest", "mixamorig_Spine2_04"),
        ("Neck", "mixamorig_Neck_05"),
        ("Head", "mixamorig_Head_06"),
        ("LeftShoulder", "mixamorig_LeftShoulder_08"),
        ("LeftUpperArm", "mixamorig_LeftArm_09"),
        ("LeftLowerArm", "mixamorig_LeftForeArm_010"),
        ("LeftHand", "mixamorig_LeftHand_011"),
        ("RightShoulder", "mixamorig_RightShoulder_032"),
        ("RightUpperArm", "mixamorig_RightArm_033"),
        ("RightLowerArm", "mixamorig_RightForeArm_034"),
        ("RightHand", "mixamorig_RightHand_035"),
        ("LeftUpperLeg", "mixamorig_LeftUpLeg_055"),
        ("LeftLowerLeg", "mixamorig_LeftLeg_056"),
        ("LeftFoot", "mixamorig_LeftFoot_057"),
        ("LeftToes", "mixamorig_LeftToeBase_058"),
        ("RightUpperLeg", "mixamorig_RightUpLeg_060"),
        ("RightLowerLeg", "mixamorig_RightLeg_061"),
        ("RightFoot", "mixamorig_RightFoot_062"),
        ("RightToes", "mixamorig_RightToeBase_063"),
    ]
    lines = [
        '[gd_resource type="BoneMap" load_steps=2 format=3]',
        '',
        '[sub_resource type="SkeletonProfileHumanoid" id="SkeletonProfileHumanoid_1"]',
        '',
        '[resource]',
        'profile = SubResource("SkeletonProfileHumanoid_1")',
    ]
    for profile_bone, skel_bone in godot_profile_map:
        lines.append(f'bonemap/{profile_bone} = &"{skel_bone}"')
    with open(BONEMAP_TRES, 'w', encoding='utf-8') as f:
        f.write('\n'.join(lines) + '\n')
    print(f"Wrote {BONEMAP_TRES}")


def axis_rot(axis, ang):
    ax, ay, az = axis
    l = math.sqrt(ax*ax + ay*ay + az*az) or 1.0
    ax, ay, az = ax/l, ay/l, az/l
    c, s = math.cos(ang), math.sin(ang)
    oc = 1.0 - c
    return [
        [c + ax*ax*oc,      ax*ay*oc - az*s, ax*az*oc + ay*s],
        [ay*ax*oc + az*s,   c + ay*ay*oc,    ay*az*oc - ax*s],
        [az*ax*oc - ay*s,   az*ay*oc + ax*s, c + az*az*oc],
    ]


def bake_world_posed_clip(
    clip_name, dur, n_frames, pose_fn,
    dst_g, dst_b, dst_pmap, dst_byn, dst_canon_R
):
    """
    pose_fn(u) -> (hips_ty_cm, hips_sway_xz_cm, world_rot_overrides)
    where world_rot_overrides maps dname -> 3x3 world orientation matrix.
    Uses exact canonical T-pose / natural rest parent chain, guaranteeing zero axis bugs.
    """
    dst_nodes = dst_g['nodes']
    dst_hips_i = dst_byn['mixamorig:Hips_01']
    dst_hips_rest_t = dst_nodes[dst_hips_i].get('translation', [0.0, 49.7931, 0.0])

    # Order bones top-down
    chain = [
        'mixamorig:Hips_01',
        'mixamorig:Spine_02',
        'mixamorig:Spine1_03',
        'mixamorig:Spine2_04',
        'mixamorig:Neck_05',
        'mixamorig:Head_06',
        'mixamorig:LeftShoulder_08',
        'mixamorig:LeftArm_09',
        'mixamorig:LeftForeArm_010',
        'mixamorig:LeftHand_011',
        'mixamorig:RightShoulder_032',
        'mixamorig:RightArm_033',
        'mixamorig:RightForeArm_034',
        'mixamorig:RightHand_035',
        'mixamorig:LeftUpLeg_055',
        'mixamorig:LeftLeg_056',
        'mixamorig:LeftFoot_057',
        'mixamorig:RightUpLeg_060',
        'mixamorig:RightLeg_061',
        'mixamorig:RightFoot_062',
    ]
    sample_times = [dur * k / (n_frames - 1) for k in range(n_frames)]
    out_rots = {d: [] for d in chain}
    out_hips_trans = []

    for fi in range(n_frames):
        u = fi / (n_frames - 1) if n_frames > 1 else 0.0
        ty_cm, sway_xz, world_Rs = pose_fn(u)
        out_hips_trans.append([dst_hips_rest_t[0] + sway_xz[0], ty_cm, dst_hips_rest_t[2] + sway_xz[1]])

        dst_anim_R = {}
        dst_overridden = set()
        dst_local_pose = {
            i: (
                list(dst_nodes[i].get('translation', [0.0, 0.0, 0.0])),
                list(dst_nodes[i].get('rotation', [0.0, 0.0, 0.0, 1.0])),
                list(dst_nodes[i].get('scale', [1.0, 1.0, 1.0])),
            )
            for i in range(len(dst_nodes))
        }

        def get_wR(ni):
            if ni in dst_anim_R:
                return dst_anim_R[ni]
            R_loc = q_to_m3(dst_local_pose[ni][1]) if ni in dst_overridden else norm_rot3(node_m4(dst_nodes[ni]))
            R = mm3(get_wR(dst_pmap[ni]), R_loc) if ni in dst_pmap else R_loc
            dst_anim_R[ni] = R
            return R

        for dname in chain:
            di = dst_byn[dname]
            R_target = world_Rs.get(dname, dst_canon_R[dname])
            R_par = get_wR(dst_pmap[di])
            q_loc = m3_to_q(mm3(m3_t(R_par), R_target))
            if out_rots[dname] and q_dot(out_rots[dname][-1], q_loc) < 0.0:
                q_loc = [-v for v in q_loc]
            out_rots[dname].append(q_loc)
            dst_local_pose[di] = (dst_local_pose[di][0], q_loc, dst_local_pose[di][2])
            dst_overridden.add(di)
            dst_anim_R[di] = R_target

    time_acc = append_accessor(dst_g, dst_b, sample_times, 'SCALAR', with_minmax=True)
    samplers = [{'input': time_acc, 'interpolation': 'LINEAR', 'output': append_accessor(dst_g, dst_b, out_hips_trans, 'VEC3')}]
    channels = [{'sampler': 0, 'target': {'node': dst_hips_i, 'path': 'translation'}}]
    for dname in chain:
        s_idx = len(samplers)
        samplers.append({'input': time_acc, 'interpolation': 'LINEAR', 'output': append_accessor(dst_g, dst_b, out_rots[dname], 'VEC4')})
        channels.append({'sampler': s_idx, 'target': {'node': dst_byn[dname], 'path': 'rotation'}})
    dst_g['animations'].append({'name': clip_name, 'channels': channels, 'samplers': samplers})
    print(f"Baked '{clip_name}' ({n_frames} frames, {dur:.3f}s)")


def bake_tactical_stance_clips(dst_g, dst_b, dst_pmap, dst_byn, dst_canon):
    # World axes in character space: +X = LEFT, +Y = UP, +Z = FORWARD
    # Note right-hand rule around +X (LEFT):
    #   +ang rotates +Y (up) -> +Z (forward)!
    #   -ang rotates -Y (down) -> +Z (forward)! So leg forward = -ang around +X (LEFT)!
    #   +ang around +X (LEFT) swings calf (-Y) BACKWARD (-Z) -> knee bend!
    AX_L = [1.0, 0.0, 0.0]
    AX_U = [0.0, 1.0, 0.0]
    AX_F = [0.0, 0.0, 1.0]

    def R(dname, rots):
        M = dst_canon[dname]
        for ax, ang in rots:
            M = mm3(axis_rot(ax, ang), M)
        return M

    # 1. crouch_walk (sneaky combat walk: bent knees, lowered hips ~33cm, torso slightly forward)
    def pose_crouch_walk(u):
        ph = u * 2.0 * math.pi
        sw = math.sin(ph) * 0.42
        # Left & right thigh kept forward (negative around +X swings -Y toward +Z)
        th_l = -0.82 - sw
        th_r = -0.82 + sw
        kn_l = 1.48 - max(0.0, sw) * 0.45
        kn_r = 1.48 - max(0.0, -sw) * 0.45
        ft_l = -0.58 + sw * 0.25
        ft_r = -0.58 - sw * 0.25
        bob = abs(math.sin(ph)) * 2.2
        w = {
            'mixamorig:Hips_01':      R('mixamorig:Hips_01', [(AX_U, math.sin(ph)*0.08)]),
            'mixamorig:Spine_02':     R('mixamorig:Spine_02', [(AX_L, 0.34)]),
            'mixamorig:Spine1_03':    R('mixamorig:Spine1_03', [(AX_L, 0.44)]),
            'mixamorig:Spine2_04':    R('mixamorig:Spine2_04', [(AX_L, 0.50)]),
            'mixamorig:Neck_05':      R('mixamorig:Neck_05', [(AX_L, 0.14)]),
            'mixamorig:Head_06':      R('mixamorig:Head_06', [(AX_L, 0.0)]),
            # Arms held forward in tactical crouch guard (elbows bent forward via -ang around +X_left!)
            'mixamorig:LeftArm_09':      R('mixamorig:LeftArm_09', [(AX_F, -1.15), (AX_L, -0.35 + sw*0.4), (AX_U, -0.25)]),
            'mixamorig:LeftForeArm_010': R('mixamorig:LeftForeArm_010', [(AX_F, -1.05), (AX_L, -1.25 + sw*0.3), (AX_U, -0.45)]),
            'mixamorig:LeftHand_011':    R('mixamorig:LeftHand_011', [(AX_F, -0.95), (AX_L, -1.25), (AX_U, -0.45)]),
            'mixamorig:RightArm_033':    R('mixamorig:RightArm_033', [(AX_F, 1.15), (AX_L, -0.35 - sw*0.4), (AX_U, 0.25)]),
            'mixamorig:RightForeArm_034':R('mixamorig:RightForeArm_034', [(AX_F, 1.05), (AX_L, -1.25 - sw*0.3), (AX_U, 0.45)]),
            'mixamorig:RightHand_035':   R('mixamorig:RightHand_035', [(AX_F, 0.95), (AX_L, -1.25), (AX_U, 0.45)]),
            'mixamorig:LeftUpLeg_055':   R('mixamorig:LeftUpLeg_055', [(AX_L, th_l)]),
            'mixamorig:LeftLeg_056':     R('mixamorig:LeftLeg_056', [(AX_L, th_l + kn_l)]),
            'mixamorig:LeftFoot_057':    R('mixamorig:LeftFoot_057', [(AX_L, ft_l)]),
            'mixamorig:RightUpLeg_060':  R('mixamorig:RightUpLeg_060', [(AX_L, th_r)]),
            'mixamorig:RightLeg_061':    R('mixamorig:RightLeg_061', [(AX_L, th_r + kn_r)]),
            'mixamorig:RightFoot_062':   R('mixamorig:RightFoot_062', [(AX_L, ft_r)]),
        }
        return (34.5 + bob, [math.cos(ph)*0.8, 0.0], w)

    bake_world_posed_clip('crouch_walk', 0.95, 25, pose_crouch_walk, dst_g, dst_b, dst_pmap, dst_byn, dst_canon)

    # 2. prone_idle (lying belly down: +86deg around +X -> +Y head goes to +Z forward, -Y legs go to -Z back!)
    def make_prone_pose(u, crawl=False):
        ph = u * 2.0 * math.pi
        pull = math.sin(ph) * 0.40 if crawl else 0.0
        breath = math.sin(ph) * 0.03 if not crawl else math.sin(ph) * 0.06
        hip_roll = math.sin(ph) * 0.09 if crawl else 0.0
        kn_l = 0.25 + max(0.0, math.sin(ph)) * 0.55 if crawl else 0.16
        kn_r = 0.25 + max(0.0, -math.sin(ph)) * 0.55 if crawl else 0.16
        # Belly-down: torso pitch +1.46 rad (~84 deg around +X_left -> +Y becomes +Z fwd!)
        w = {
            'mixamorig:Hips_01':      R('mixamorig:Hips_01', [(AX_L, 1.48), (AX_F, hip_roll)]),
            'mixamorig:Spine_02':     R('mixamorig:Spine_02', [(AX_L, 1.28 + breath)]),
            'mixamorig:Spine1_03':    R('mixamorig:Spine1_03', [(AX_L, 1.18 + breath)]),
            'mixamorig:Spine2_04':    R('mixamorig:Spine2_04', [(AX_L, 1.05 + breath)]),
            'mixamorig:Neck_05':      R('mixamorig:Neck_05', [(AX_L, 0.45)]),
            'mixamorig:Head_06':      R('mixamorig:Head_06', [(AX_L, 0.08)]),
            # Elbows out & forearms resting ahead on ground (+Z)
            'mixamorig:LeftArm_09':      R('mixamorig:LeftArm_09', [(AX_U, -0.52 - pull), (AX_F, -0.35)]),
            'mixamorig:LeftForeArm_010': R('mixamorig:LeftForeArm_010', [(AX_U, -1.45 - pull*0.5), (AX_L, 0.28)]),
            'mixamorig:LeftHand_011':    R('mixamorig:LeftHand_011', [(AX_U, -1.45), (AX_L, 0.15)]),
            'mixamorig:RightArm_033':    R('mixamorig:RightArm_033', [(AX_U, 0.52 - pull), (AX_F, 0.35)]),
            'mixamorig:RightForeArm_034':R('mixamorig:RightForeArm_034', [(AX_U, 1.45 - pull*0.5), (AX_L, 0.28)]),
            'mixamorig:RightHand_035':   R('mixamorig:RightHand_035', [(AX_U, 1.45), (AX_L, 0.15)]),
            # Legs extended flat along ground (-Z)
            'mixamorig:LeftUpLeg_055':   R('mixamorig:LeftUpLeg_055', [(AX_L, 1.54), (AX_U, 0.12 - pull*0.25)]),
            'mixamorig:LeftLeg_056':     R('mixamorig:LeftLeg_056', [(AX_L, 1.54 + kn_l)]),
            'mixamorig:LeftFoot_057':    R('mixamorig:LeftFoot_057', [(AX_L, 2.25)]),
            'mixamorig:RightUpLeg_060':  R('mixamorig:RightUpLeg_060', [(AX_L, 1.54), (AX_U, -0.12 - pull*0.25)]),
            'mixamorig:RightLeg_061':    R('mixamorig:RightLeg_061', [(AX_L, 1.54 + kn_r)]),
            'mixamorig:RightFoot_062':   R('mixamorig:RightFoot_062', [(AX_L, 2.25)]),
        }
        return (4.5, [0.0, 0.0], w)

    bake_world_posed_clip('prone_idle', 2.0, 25, lambda u: make_prone_pose(u, False), dst_g, dst_b, dst_pmap, dst_byn, dst_canon)
    bake_world_posed_clip('prone_crawl', 1.1, 27, lambda u: make_prone_pose(u, True), dst_g, dst_b, dst_pmap, dst_byn, dst_canon)

    # 3. katana_slash (fast overhead-right diagonal cleave across body, 0.45s)
    def pose_katana_slash(u):
        # First lower right arm near side (AX_F, +1.15), then pitch forward-up around AX_L (-ang = UP/FWD!)
        if u < 0.28:
            k = u / 0.28
            arm_fwd = 0.65 + 1.85 * k   # raise high overhead (+2.5 rad)
            arm_yaw = -0.30 * k
            twist   = -0.45 * k
        elif u < 0.65:
            k = (u - 0.28) / 0.37
            arm_fwd = 2.50 - 2.35 * k   # cleave fast forward-down across to chest/waist (+0.15 rad)
            arm_yaw = -0.30 + 1.20 * k  # sweep left across body (+0.90 rad)
            twist   = -0.45 + 1.00 * k
        else:
            k = (u - 0.65) / 0.35
            arm_fwd = 0.15 * (1.0 - k) + 0.65 * k
            arm_yaw = 0.90 * (1.0 - k) + 0.20 * k
            twist   = 0.55 * (1.0 - k)
        w = {
            'mixamorig:Hips_01':         R('mixamorig:Hips_01', [(AX_U, twist*0.3)]),
            'mixamorig:Spine_02':        R('mixamorig:Spine_02', [(AX_U, twist*0.5), (AX_L, 0.18)]),
            'mixamorig:Spine2_04':       R('mixamorig:Spine2_04', [(AX_U, twist), (AX_L, 0.22)]),
            'mixamorig:LeftArm_09':      R('mixamorig:LeftArm_09', [(AX_F, -1.12), (AX_L, -0.35)]),
            'mixamorig:LeftForeArm_010': R('mixamorig:LeftForeArm_010', [(AX_F, -1.05), (AX_L, -1.10)]),
            'mixamorig:LeftHand_011':    R('mixamorig:LeftHand_011', [(AX_F, -0.95), (AX_L, -1.10)]),
            'mixamorig:RightArm_033':    R('mixamorig:RightArm_033', [(AX_F, 1.15), (AX_L, -arm_fwd), (AX_U, arm_yaw)]),
            'mixamorig:RightForeArm_034':R('mixamorig:RightForeArm_034', [(AX_F, 1.05), (AX_L, -arm_fwd - 0.40), (AX_U, arm_yaw + 0.25)]),
            'mixamorig:RightHand_035':   R('mixamorig:RightHand_035', [(AX_F, 1.05), (AX_L, -arm_fwd - 0.40), (AX_U, arm_yaw + 0.25)]),
            'mixamorig:LeftUpLeg_055':   R('mixamorig:LeftUpLeg_055', [(AX_L, -0.26)]),
            'mixamorig:LeftLeg_056':     R('mixamorig:LeftLeg_056', [(AX_L, 0.28)]),
            'mixamorig:RightUpLeg_060':  R('mixamorig:RightUpLeg_060', [(AX_L, 0.20)]),
            'mixamorig:RightLeg_061':    R('mixamorig:RightLeg_061', [(AX_L, 0.28)]),
        }
        return (47.5, [0.0, 0.0], w)

    bake_world_posed_clip('katana_slash', 0.45, 16, pose_katana_slash, dst_g, dst_b, dst_pmap, dst_byn, dst_canon)


if __name__ == '__main__':
    main()
