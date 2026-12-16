#!/usr/bin/env python3
"""
V6 Universal Hero Rig Builder (Clean & Cloud-Ready):
  - Supports BOTH CC3/Reallusion rigs (Alina, Realistic Girl) & Renderpeople rigs (Manuel)
  - Extracts true glTF bind-pose vertices & inverseBindMatrices (immune to animated frame-0 pose)
  - Auto-aligns facing direction (+Z front, +Y up), centers Hips XZ=0, grounds feet Y=0
  - Straightens A-pose arms horizontally onto canonical Mixamo 52-bone T-pose (+X Left, -X Right)
  - Transfers all 40 verified V4/V5 Battle Royale animations from tools/v6_assets/anims_donor_52b.glb
  - Strips redundant morph targets / dummy eye-occlusion layers for fast mobile & Blender usage
"""
import math
import os
import re
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import retarget_anims as rt


# ---------- Compact Math Helpers ----------
def add_acc(g, b, data, typ, comp=5126, minmax=False):
    off = len(b)
    if typ == "SCALAR":
        fmt = "<I" if comp == 5125 else ("<H" if comp == 5123 else "<f")
        st = struct.Struct(fmt)
        b.extend(b"".join(st.pack(x) for x in data))
    elif typ == "VEC2":
        st = struct.Struct("<2f")
        b.extend(b"".join(st.pack(x[0], x[1]) for x in data))
    elif typ == "VEC3":
        st = struct.Struct("<3f")
        b.extend(b"".join(st.pack(x[0], x[1], x[2]) for x in data))
    elif typ == "VEC4":
        if comp == 5123:
            st = struct.Struct("<4H")
            b.extend(b"".join(st.pack(x[0], x[1], x[2], x[3]) for x in data))
        else:
            st = struct.Struct("<4f")
            b.extend(b"".join(st.pack(x[0], x[1], x[2], x[3]) for x in data))
    elif typ == "MAT4":
        st = struct.Struct("<16f")
        b.extend(b"".join(st.pack(*m) for m in data))
    while len(b) % 4:
        b.append(0)
    bv = len(g["bufferViews"])
    g["bufferViews"].append({"buffer": 0, "byteOffset": off, "byteLength": len(b) - off})
    acc = {"bufferView": bv, "componentType": comp, "count": len(data), "type": typ}
    if minmax and data:
        n = len(data[0]) if isinstance(data[0], (list, tuple)) else 1
        if n == 1:
            acc["min"] = [float(min(data))]
            acc["max"] = [float(max(data))]
        else:
            acc["min"] = [float(min(v[i] for v in data)) for i in range(n)]
            acc["max"] = [float(max(v[i] for v in data)) for i in range(n)]
    idx = len(g["accessors"])
    g["accessors"].append(acc)
    return idx


def m4c(flat):
    # glTF column-major 16 floats -> row-major 4x4
    return [
        [flat[0], flat[4], flat[8],  flat[12]],
        [flat[1], flat[5], flat[9],  flat[13]],
        [flat[2], flat[6], flat[10], flat[14]],
        [flat[3], flat[7], flat[11], flat[15]],
    ]


def inv_m4(M):
    a = [M[r][c] for r in range(4) for c in range(4)]
    inv = [0.0] * 16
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
    if abs(det) < 1e-18:
        return [[1,0,0,0],[0,1,0,0],[0,0,1,0],[0,0,0,1]]
    return [[inv[r*4+c]/det for c in range(4)] for r in range(4)]


def vnorm(v):
    l = math.sqrt(v[0]*v[0] + v[1]*v[1] + v[2]*v[2])
    return [v[0]/l, v[1]/l, v[2]/l] if l > 1e-8 else [0.0, 1.0, 0.0]


def vdot(a, b):
    return a[0]*b[0] + a[1]*b[1] + a[2]*b[2]


def vcross(a, b):
    return [a[1]*b[2]-a[2]*b[1], a[2]*b[0]-a[0]*b[2], a[0]*b[1]-a[1]*b[0]]


def q_norm(q):
    l = math.sqrt(sum(x*x for x in q))
    return [x/l for x in q] if l > 1e-8 else [0.0, 0.0, 0.0, 1.0]


def q_mul(a, b):
    return [
        a[3]*b[0] + a[0]*b[3] + a[1]*b[2] - a[2]*b[1],
        a[3]*b[1] - a[0]*b[2] + a[1]*b[3] + a[2]*b[0],
        a[3]*b[2] + a[0]*b[1] - a[1]*b[0] + a[2]*b[3],
        a[3]*b[3] - a[0]*b[0] - a[1]*b[1] - a[2]*b[2],
    ]


def q_to_mat3(q):
    x, y, z, w = q
    return [
        [1 - 2*(y*y + z*z), 2*(x*y - z*w),     2*(x*z + y*w)],
        [2*(x*y + z*w),     1 - 2*(x*x + z*z), 2*(y*z - x*w)],
        [2*(x*z - y*w),     2*(y*z + x*w),     1 - 2*(x*x + y*y)],
    ]


def q_from_mat3(M):
    tr = M[0][0] + M[1][1] + M[2][2]
    if tr > 0:
        s = math.sqrt(tr + 1.0) * 2
        return [ (M[2][1]-M[1][2])/s, (M[0][2]-M[2][0])/s, (M[1][0]-M[0][1])/s, 0.25*s ]
    elif M[0][0] > M[1][1] and M[0][0] > M[2][2]:
        s = math.sqrt(1.0 + M[0][0] - M[1][1] - M[2][2]) * 2
        return [ 0.25*s, (M[0][1]+M[1][0])/s, (M[0][2]+M[2][0])/s, (M[2][1]-M[1][2])/s ]
    elif M[1][1] > M[2][2]:
        s = math.sqrt(1.0 + M[1][1] - M[0][0] - M[2][2]) * 2
        return [ (M[0][1]+M[1][0])/s, 0.25*s, (M[1][2]+M[2][1])/s, (M[0][2]-M[2][0])/s ]
    else:
        s = math.sqrt(1.0 + M[2][2] - M[0][0] - M[1][1]) * 2
        return [ (M[0][2]+M[2][0])/s, (M[1][2]+M[2][1])/s, 0.25*s, (M[1][0]-M[0][1])/s ]


# ---------- Universal Bone Mapping (CC3 + Renderpeople + Mixamo) ----------
def map_joint_to_canon(raw):
    b = raw.split(":")[-1].replace("_scaleCompensation", "")
    # Strip only the single trailing Sketchfab numeric suffix (_05, _018), keeping _01/_02/_03 in spine_01_03
    b = re.sub(r"_\d+$", "", b)
    bl = b.lower()

    # 0. Canonical Mixamo (e.g. mixamorig:Hips_01 -> Hips)
    mx_set = {cn for cn, _ in CANON_ORDER}
    if b in mx_set:
        return b, "MX"
    if b == "HeadTop_End":
        return "Head", "MX"
    if b.endswith("Toe_End") and ("Left" in b or "Right" in b):
        return ("LeftToeBase" if "Left" in b else "RightToeBase"), "MX"
    if any(b.endswith(x) for x in ("Thumb4", "Index4", "Middle4", "Ring4", "Pinky4")):
        return b[:-1] + "3", "MX"

    # 1. CC3 / Reallusion
    if b in ("CC_Base_Hip", "CC_Base_Pelvis"): return "Hips", "CC"
    if b == "CC_Base_Waist": return "Spine", "CC"
    if b.startswith("CC_Base_Spine01"): return "Spine1", "CC"
    if b.startswith("CC_Base_Spine02") or "RibsTwist" in b or "Breast" in b: return "Spine2", "CC"
    if b.startswith("CC_Base_NeckTwist"): return "Neck", "CC"
    if b.startswith("CC_Base_Head") or ("cc_base_" in bl and any(x in b for x in ("FacialBone", "Jaw", "Eye", "Tongue", "Teeth"))):
        return "Head", "CC"
    for s_cc, s_mx in [("CC_Base_L_", "Left"), ("CC_Base_R_", "Right")]:
        if b.startswith(s_cc):
            rest = b[len(s_cc):]
            if rest.startswith("Clavicle"): return f"{s_mx}Shoulder", "CC"
            if rest.startswith("Upperarm"): return f"{s_mx}Arm", "CC"
            if rest.startswith("Forearm") or "ElbowShare" in rest: return f"{s_mx}ForeArm", "CC"
            if rest == "Hand": return f"{s_mx}Hand", "CC"
            for f_cc, f_mx in [("Thumb", "Thumb"), ("Index", "Index"), ("Mid", "Middle"), ("Ring", "Ring"), ("Pinky", "Pinky")]:
                for d in ("1", "2", "3"):
                    if rest == f"{f_cc}{d}":
                        return f"{s_mx}Hand{f_mx}{d}", "CC"
            if rest.startswith("Thigh"): return f"{s_mx}UpLeg", "CC"
            if rest.startswith("Calf") or "KneeShare" in rest: return f"{s_mx}Leg", "CC"
            if rest.startswith("Foot"): return f"{s_mx}Foot", "CC"
            if "Toe" in rest: return f"{s_mx}ToeBase", "CC"

    # 2. Renderpeople (rp_*_hip or bare hip_02)
    m_rp = re.search(r"(?:^|_)(hip|spine_01|spine_02|spine_03|neck|head(?:_end)?|jaw(?:_end)?|eye(?:_end)?_[lr]|eyelid(?:_end)?_[lr]|eyebrow_[lr]|mouth_[lr]|shoulder_[lr]|upperarm_(?:twist_)?[lr]|lowerarm_(?:twist_)?[lr]|hand_[lr]|thumb_0[123]_[lr]|thumb_end_[lr]|index_0[123]_[lr]|index_end_[lr]|middle_0[123]_[lr]|middle_end_[lr]|ring_0[123]_[lr]|ring_end_[lr]|pinky_0[123]_[lr]|pinky_end_[lr]|upperleg_(?:twist_)?[lr]|lowerleg_(?:twist_)?[lr]|foot_[lr]|foot_end_[lr]|ball_[lr])$", bl)
    if m_rp:
        tok = m_rp.group(1)
        if tok == "hip": return "Hips", "RP"
        if tok == "spine_01": return "Spine", "RP"
        if tok == "spine_02": return "Spine1", "RP"
        if tok == "spine_03": return "Spine2", "RP"
        if tok == "neck": return "Neck", "RP"
        if any(tok.startswith(x) for x in ("head", "jaw", "eye", "mouth")): return "Head", "RP"
        side = "Left" if tok.endswith("_l") else "Right"
        base = tok[:-2]
        if base == "shoulder": return f"{side}Shoulder", "RP"
        if base.startswith("upperarm"): return f"{side}Arm", "RP"
        if base.startswith("lowerarm"): return f"{side}ForeArm", "RP"
        if base == "hand": return f"{side}Hand", "RP"
        if base.startswith("upperleg"): return f"{side}UpLeg", "RP"
        if base.startswith("lowerleg"): return f"{side}Leg", "RP"
        if base == "foot": return f"{side}Foot", "RP"
        if base in ("ball", "foot_end"): return f"{side}ToeBase", "RP"
        for fn, fm in [("thumb", "Thumb"), ("index", "Index"), ("middle", "Middle"), ("ring", "Ring"), ("pinky", "Pinky")]:
            if base.startswith(fn + "_end"):
                return f"{side}Hand{fm}3", "RP"
            for d in ("01", "02", "03"):
                if base == f"{fn}_{d}":
                    return f"{side}Hand{fm}{int(d)}", "RP"

    return "Hips", "OTHER"


def joint_anchor_score(raw, cn, pos_k):
    """Score a joint for computing canonical bone world bind position (3=primary, 2=Twist01/ShareBone, 1=fallback, 0=skip)."""
    if math.hypot(pos_k[0], pos_k[1], pos_k[2]) < 1e-4:
        return 0
    b = re.sub(r"_\d+$", "", raw.split(":")[-1].replace("_scaleCompensation", ""))
    bl = b.lower()
    if any(t in bl for t in ("breast", "ribs", "jaw", "eye", "facial", "mouth", "lid", "brow", "teeth", "tongue", "ear", "nose", "cheek", "chin", "lips", "end_", "_end")):
        return 0
    if any(t in bl for t in ("twist01", "sharebone")):
        return 2
    if "twist" in bl or "share" in bl:
        return 1
    if b == "CC_Base_Hip":
        return 1  # Prefer CC_Base_Pelvis (score 3) over CC_Base_Hip for Hips
    return 3


CANON_ORDER = [
    ("Hips", None),
    ("Spine", "Hips"), ("Spine1", "Spine"), ("Spine2", "Spine1"), ("Neck", "Spine2"), ("Head", "Neck"),
    ("LeftShoulder", "Spine2"), ("LeftArm", "LeftShoulder"), ("LeftForeArm", "LeftArm"), ("LeftHand", "LeftForeArm"),
    ("LeftHandThumb1", "LeftHand"), ("LeftHandThumb2", "LeftHandThumb1"), ("LeftHandThumb3", "LeftHandThumb2"),
    ("LeftHandIndex1", "LeftHand"), ("LeftHandIndex2", "LeftHandIndex1"), ("LeftHandIndex3", "LeftHandIndex2"),
    ("LeftHandMiddle1", "LeftHand"), ("LeftHandMiddle2", "LeftHandMiddle1"), ("LeftHandMiddle3", "LeftHandMiddle2"),
    ("LeftHandRing1", "LeftHand"), ("LeftHandRing2", "LeftHandRing1"), ("LeftHandRing3", "LeftHandRing2"),
    ("LeftHandPinky1", "LeftHand"), ("LeftHandPinky2", "LeftHandPinky1"), ("LeftHandPinky3", "LeftHandPinky2"),
    ("RightShoulder", "Spine2"), ("RightArm", "RightShoulder"), ("RightForeArm", "RightArm"), ("RightHand", "RightForeArm"),
    ("RightHandThumb1", "RightHand"), ("RightHandThumb2", "RightHandThumb1"), ("RightHandThumb3", "RightHandThumb2"),
    ("RightHandIndex1", "RightHand"), ("RightHandIndex2", "RightHandIndex1"), ("RightHandIndex3", "RightHandIndex2"),
    ("RightHandMiddle1", "RightHand"), ("RightHandMiddle2", "RightHandMiddle1"), ("RightHandMiddle3", "RightHandMiddle2"),
    ("RightHandRing1", "RightHand"), ("RightHandRing2", "RightHandRing1"), ("RightHandRing3", "RightHandRing2"),
    ("RightHandPinky1", "RightHand"), ("RightHandPinky2", "RightHandPinky1"), ("RightHandPinky3", "RightHandPinky2"),
    ("LeftUpLeg", "Hips"), ("LeftLeg", "LeftUpLeg"), ("LeftFoot", "LeftLeg"), ("LeftToeBase", "LeftFoot"),
    ("RightUpLeg", "Hips"), ("RightLeg", "RightUpLeg"), ("RightFoot", "RightLeg"), ("RightToeBase", "RightFoot"),
]


def convert_to_v6_tpose(src_glb, dst_glb, target_height, skip_mat_substrings=("cornea", "tearline", "eye_occlusion", "shadow", "catcher", "backdrop", "pedestal"), trim_textures_to=1024):
    sg, sb = rt.read_glb(src_glb)
    snodes = sg["nodes"]
    pm = rt.parent_map(snodes)
    node_G = rt.eval_globals(snodes, pm)

    # Support multi-skin GLBs: compute canonical mapping and bind-pose joint positions across ALL skins.
    # True glTF bind-pose transform of each joint IS inv(IBM[k]) in its mesh space!
    skins_canon = []
    skins_valid = []
    src_pos_w = {}
    src_score = {}
    eye_positions = []
    for sk in sg.get("skins", []):
        sj_nodes = sk["joints"]
        sibms = rt.read_accessor(sg, sb, sk["inverseBindMatrices"])
        mapped = [map_joint_to_canon(snodes[j].get("name", "")) for j in sj_nodes]
        cur_canon = [cn for cn, _ in mapped]
        skins_canon.append(cur_canon)
        real_bones = {cn for cn, src in mapped if src != "OTHER"}
        is_char_skin = len(sj_nodes) >= 8 or any(b in real_bones for b in ("Head", "Spine2", "LeftArm", "LeftUpLeg"))
        skins_valid.append(is_char_skin)
        if not is_char_skin:
            continue
        for k, j in enumerate(sj_nodes):
            raw = snodes[j].get("name", "")
            cn = cur_canon[k]
            M = inv_m4(m4c(sibms[k]))
            pos_k = [M[0][3], M[1][3], M[2][3]]
            sc_k = joint_anchor_score(raw, cn, pos_k)
            if sc_k > src_score.get(cn, -1):
                src_pos_w[cn] = pos_k
                src_score[cn] = sc_k
            rl = raw.lower()
            if "eye" in rl and not any(t in rl for t in ("brow", "lid", "end", "occl")) and math.hypot(pos_k[0], pos_k[1], pos_k[2]) > 1e-4:
                eye_positions.append(pos_k)

    def _find_ancestor_canon(ni):
        cur = ni
        while cur is not None:
            cn, src = map_joint_to_canon(snodes[cur].get("name", ""))
            if src != "OTHER" and cn in src_pos_w:
                return cn
            cur = pm.get(cur)
        return "Head" if "Head" in src_pos_w else "Hips"

    def _xform_pt(M, p):
        return [
            M[0][0]*p[0] + M[0][1]*p[1] + M[0][2]*p[2] + M[0][3],
            M[1][0]*p[0] + M[1][1]*p[1] + M[1][2]*p[2] + M[1][3],
            M[2][0]*p[0] + M[2][1]*p[1] + M[2][2]*p[2] + M[2][3],
        ]

    def _xform_nrm(M, n):
        return vnorm([
            M[0][0]*n[0] + M[0][1]*n[1] + M[0][2]*n[2],
            M[1][0]*n[0] + M[1][1]*n[1] + M[1][2]*n[2],
            M[2][0]*n[0] + M[2][1]*n[1] + M[2][2]*n[2],
        ])

    # Read primitives strictly in bind-pose mesh space
    prim_data = []
    all_verts = []
    for ni, nd in enumerate(snodes):
        if "mesh" not in nd:
            continue
        nd_nm = (nd.get("name") or "").lower()
        m_nm = (sg["meshes"][nd["mesh"]].get("name") or "").lower()
        has_skin = "skin" in nd and 0 <= nd["skin"] < len(skins_canon)
        if has_skin and not skins_valid[nd["skin"]]:
            # Skip auxiliary non-character skins (e.g. Shadow_Catcher / Plane_001 stage planes)
            continue
        sk_idx = nd["skin"] if has_skin else None
        cur_canon = skins_canon[sk_idx] if sk_idx is not None else None
        for pr in sg["meshes"][nd["mesh"]]["primitives"]:
            attrs = pr.get("attributes", {})
            if "POSITION" not in attrs or "indices" not in pr:
                continue
            mi = pr.get("material", 0)
            mt_name = sg["materials"][mi].get("name", f"mat{mi}") if mi < len(sg.get("materials", [])) else f"mat{mi}"
            full_nm = (nd_nm + " " + m_nm + " " + mt_name).lower()
            if any(s in full_nm for s in skip_mat_substrings) or "plane_" in full_nm:
                continue
            pos = [list(v) for v in rt.read_accessor(sg, sb, attrs["POSITION"])]
            nrm = [list(v) for v in rt.read_accessor(sg, sb, attrs["NORMAL"])] if "NORMAL" in attrs else [[0.0, 1.0, 0.0]] * len(pos)
            uv  = [list(v) for v in rt.read_accessor(sg, sb, attrs["TEXCOORD_0"])] if "TEXCOORD_0" in attrs else [[0.0, 0.0]] * len(pos)
            idx = list(rt.read_accessor(sg, sb, pr["indices"]))
            if cur_canon is not None and "JOINTS_0" in attrs and "WEIGHTS_0" in attrs:
                jid = rt.read_accessor(sg, sb, attrs["JOINTS_0"])
                jwt = rt.read_accessor(sg, sb, attrs["WEIGHTS_0"])
                n_j = len(cur_canon)
                cjtok = [
                    [cur_canon[js[k]] if (ws[k] > 1e-6 and 0 <= js[k] < n_j) else "Hips" for k in range(4)]
                    for js, ws in zip(jid, jwt)
                ]
                cjwt = [list(ws) for ws in jwt]
            else:
                # Unskinned rigid attachment (e.g. hair/eyes/accessory parented to a bone node)
                M_g = node_G[ni]
                pos = [_xform_pt(M_g, p) for p in pos]
                nrm = [_xform_nrm(M_g, n) for n in nrm]
                attach_cn = _find_ancestor_canon(ni)
                cjtok = [[attach_cn, "Hips", "Hips", "Hips"] for _ in pos]
                cjwt = [[1.0, 0.0, 0.0, 0.0] for _ in pos]
            all_verts.extend(pos)
            prim_data.append({"mi": mi, "mt_name": mt_name, "pos": pos, "nrm": nrm, "uv": uv, "jtok": cjtok, "jwt": cjwt, "idx": idx})

    # Normalize Up-Axis to +Y first (fixes Z-up exports like RealGirl before Y-axis yaw alignment)
    up_top = src_pos_w.get("Head") or src_pos_w.get("Neck") or src_pos_w.get("Spine2")
    up_bot = src_pos_w.get("Hips") or src_pos_w.get("LeftFoot")
    if up_top and up_bot:
        uv_dir = [up_top[c] - up_bot[c] for c in range(3)]
        ax = max(range(3), key=lambda c: abs(uv_dir[c]))
        if not (ax == 1 and uv_dir[1] >= 0):
            if ax == 2 and uv_dir[2] > 0:
                rot_up = lambda v: [v[0], v[2], -v[1]]
            elif ax == 2:
                rot_up = lambda v: [v[0], -v[2], v[1]]
            elif ax == 1:
                rot_up = lambda v: [v[0], -v[1], -v[2]]
            elif ax == 0 and uv_dir[0] > 0:
                rot_up = lambda v: [-v[1], v[0], v[2]]
            else:
                rot_up = lambda v: [v[1], -v[0], v[2]]
            for pd in prim_data:
                pd["pos"] = [rot_up(p) for p in pd["pos"]]
                pd["nrm"] = [rot_up(n) for n in pd["nrm"]]
            src_pos_w = {cn: rot_up(p) for cn, p in src_pos_w.items()}
            eye_positions = [rot_up(e) for e in eye_positions]
            all_verts = [rot_up(p) for p in all_verts]

    # Detect facing direction in bind pose XZ (+Z forward vs -Z / +-X) using Eyes - Head (or Toe - Foot fallback)
    yaw_align = 0.0
    if "Head" in src_pos_w and eye_positions:
        hp = src_pos_w["Head"]
        ec = [sum(e[c] for e in eye_positions) / len(eye_positions) for c in range(3)]
        dx, dz = ec[0] - hp[0], ec[2] - hp[2]
        if math.hypot(dx, dz) > 1e-4:
            # Rotate around Y so (dx, dz) aligns to (0, +1)
            ang = math.atan2(dx, dz)
            # Snap to nearest 90 degrees if close so symmetry is clean
            snapped = round(ang / (math.pi * 0.5)) * (math.pi * 0.5)
            yaw_align = -snapped if abs(ang - snapped) < 0.25 else -ang
    elif "LeftFoot" in src_pos_w and "LeftToeBase" in src_pos_w:
        fp, tp = src_pos_w["LeftFoot"], src_pos_w["LeftToeBase"]
        dx, dz = tp[0] - fp[0], tp[2] - fp[2]
        if math.hypot(dx, dz) > 1e-4:
            ang = math.atan2(dx, dz)
            yaw_align = -round(ang / (math.pi * 0.5)) * (math.pi * 0.5)

    ca, sa = math.cos(yaw_align), math.sin(yaw_align)
    def rot_y(v):
        return [v[0]*ca + v[2]*sa, v[1], -v[0]*sa + v[2]*ca]

    if abs(yaw_align) > 1e-4:
        for pd in prim_data:
            pd["pos"] = [rot_y(p) for p in pd["pos"]]
            pd["nrm"] = [rot_y(n) for n in pd["nrm"]]
        src_pos_w = {cn: rot_y(p) for cn, p in src_pos_w.items()}
        all_verts = [rot_y(p) for p in all_verts]

    # Scale to target_height, center X/Z at Hips, ground feet Y=0
    miny = min(v[1] for v in all_verts)
    maxy = max(v[1] for v in all_verts)
    sc = target_height / max(0.05, maxy - miny)
    hx0 = src_pos_w["Hips"][0]
    hz0 = src_pos_w["Hips"][2]

    for pd in prim_data:
        for p in pd["pos"]:
            p[0] = (p[0] - hx0) * sc
            p[1] = (p[1] - miny) * sc
            p[2] = (p[2] - hz0) * sc
    jpos_m = {cn: [(p[0] - hx0) * sc, (p[1] - miny) * sc, (p[2] - hz0) * sc] for cn, p in src_pos_w.items()}

    resolved_bones = [(cn, par) for cn, par in CANON_ORDER if cn in jpos_m]
    bn_to_k = {cn: i for i, (cn, _) in enumerate(resolved_bones)}
    for pd in prim_data:
        pd["jids"] = [[bn_to_k.get(tk, 0) for tk in tks] for tks in pd["jtok"]]

    # Straighten A-pose arms horizontally onto Mixamo T-pose (+X Left, -X Right)
    init_G = {cn: [[1,0,0,jpos_m[cn][0]], [0,1,0,jpos_m[cn][1]], [0,0,1,jpos_m[cn][2]], [0,0,0,1]] for cn, _ in resolved_bones}
    init_loc_T = {cn: (list(jpos_m[cn]) if par is None else [jpos_m[cn][c]-jpos_m[par][c] for c in range(3)]) for cn, par in resolved_bones}
    tpose_loc_q = {cn: [0,0,0,1] for cn, _ in resolved_bones}
    tpose_G = {}

    def eval_tp():
        for cn, par in resolved_bones:
            M_loc = q_to_mat3(tpose_loc_q[cn])
            M4 = [[M_loc[0][0],M_loc[0][1],M_loc[0][2],init_loc_T[cn][0]],
                  [M_loc[1][0],M_loc[1][1],M_loc[1][2],init_loc_T[cn][1]],
                  [M_loc[2][0],M_loc[2][1],M_loc[2][2],init_loc_T[cn][2]], [0,0,0,1]]
            tpose_G[cn] = M4 if par is None else rt.mm4(tpose_G[par], M4)

    def q_between(u, v):
        u = vnorm(u); v = vnorm(v)
        d = max(-1.0, min(1.0, vdot(u, v)))
        if d > 0.99999: return [0,0,0,1]
        if d < -0.99999: return [0,0,1,0]
        c = vcross(u, v)
        s = math.sqrt((1.0 + d) * 2.0)
        return q_norm([c[0]/s, c[1]/s, c[2]/s, s*0.5])

    eval_tp()
    for chain, goal_dir in [
        ([("LeftArm", "LeftForeArm"), ("LeftForeArm", "LeftHand")], [1.0, 0.0, 0.0]),
        ([("RightArm", "RightForeArm"), ("RightForeArm", "RightHand")], [-1.0, 0.0, 0.0]),
    ]:
        for b_cur, b_nxt in chain:
            if b_cur not in tpose_G or b_nxt not in tpose_G:
                continue
            eval_tp()
            p0 = [tpose_G[b_cur][r][3] for r in range(3)]
            p1 = [tpose_G[b_nxt][r][3] for r in range(3)]
            dq_w = q_between([p1[c]-p0[c] for c in range(3)], goal_dir)
            par_cn = dict(resolved_bones)[b_cur]
            par_q = q_from_mat3([row[:3] for row in tpose_G[par_cn][:3]]) if par_cn else [0,0,0,1]
            dq_loc = q_mul([-par_q[0],-par_q[1],-par_q[2],par_q[3]], q_mul(dq_w, par_q))
            tpose_loc_q[b_cur] = q_norm(q_mul(dq_loc, tpose_loc_q[b_cur]))
    eval_tp()

    S_tp = [rt.mm4(tpose_G[cn], inv_m4(init_G[cn])) for cn, _ in resolved_bones]
    new_miny = 1e9
    for pd in prim_data:
        for vi in range(len(pd["pos"])):
            p = pd["pos"][vi]; n = pd["nrm"][vi]; js = pd["jids"][vi]; ws = pd["jwt"][vi]
            px = py = pz = dx = dy = dz = 0.0
            for k in range(4):
                w = ws[k]
                if w <= 1e-6: continue
                M = S_tp[js[k]]
                px += w*(M[0][0]*p[0]+M[0][1]*p[1]+M[0][2]*p[2]+M[0][3])
                py += w*(M[1][0]*p[0]+M[1][1]*p[1]+M[1][2]*p[2]+M[1][3])
                pz += w*(M[2][0]*p[0]+M[2][1]*p[1]+M[2][2]*p[2]+M[2][3])
                dx += w*(M[0][0]*n[0]+M[0][1]*n[1]+M[0][2]*n[2])
                dy += w*(M[1][0]*n[0]+M[1][1]*n[1]+M[1][2]*n[2])
                dz += w*(M[2][0]*n[0]+M[2][1]*n[1]+M[2][2]*n[2])
            nl = math.sqrt(dx*dx+dy*dy+dz*dz)
            pd["pos"][vi] = [px, py, pz]
            pd["nrm"][vi] = [dx/nl, dy/nl, dz/nl] if nl > 1e-8 else [0.0, 1.0, 0.0]
            if py < new_miny:
                new_miny = py

    final_jpos = {cn: [tpose_G[cn][0][3], tpose_G[cn][1][3] - new_miny, tpose_G[cn][2][3]] for cn, _ in resolved_bones}
    for pd in prim_data:
        for p in pd["pos"]:
            p[1] -= new_miny

    # Write clean canonical Mixamo T-pose GLB
    out_g = {
        "asset": {"version": "2.0", "generator": "V6UniversalHero"},
        "scene": 0, "scenes": [{"nodes": [0]}],
        "nodes": [{"name": "CharacterRoot", "children": [1, 2]}, {"name": "HeroMesh", "mesh": 0, "skin": 0}],
        "meshes": [{"name": "HeroMesh", "primitives": []}],
        "materials": [], "textures": [], "images": [],
        "samplers": [{"magFilter": 9729, "minFilter": 9987, "wrapS": 10497, "wrapT": 10497}],
        "skins": [{"joints": [], "skeleton": 2}],
        "animations": [], "buffers": [{"byteLength": 0}], "bufferViews": [], "accessors": [],
    }
    out_b = bytearray()

    def cols_m3(cx, cy, cz):
        return [[cx[0],cy[0],cz[0]], [cx[1],cy[1],cz[1]], [cx[2],cy[2],cz[2]]]
    def mixamo_world_R(cn):
        if cn in ("LeftShoulder","LeftArm","LeftForeArm","LeftHand") or cn.startswith("LeftHand"):
            if "Thumb" in cn: return cols_m3([0.40,0,-0.92], [0.82,-0.45,0.36], [-0.41,-0.89,-0.17])
            return cols_m3([0,0,-1], [1,0,0], [0,-1,0])
        if cn in ("RightShoulder","RightArm","RightForeArm","RightHand") or cn.startswith("RightHand"):
            if "Thumb" in cn: return cols_m3([0.40,0,0.92], [-0.82,-0.45,0.36], [0.41,-0.89,-0.17])
            return cols_m3([0,0,1], [-1,0,0], [0,-1,0])
        if cn in ("LeftUpLeg","LeftLeg","RightUpLeg","RightLeg"):
            return cols_m3([-1,0,0], [0,-1,0], [0,0,1])
        if cn in ("LeftFoot","RightFoot"):
            return cols_m3([-1,0,0], [0,-0.56,0.8285], [0,0.8285,0.56])
        if "Toe" in cn:
            return cols_m3([-1,0,0], [0,0,1], [0,1,0])
        return cols_m3([1,0,0], [0,1,0], [0,0,1])

    R_rest_w = {cn: mixamo_world_R(cn) for cn, _ in resolved_bones}
    m3T = lambda M: [[M[c][r] for c in range(3)] for r in range(3)]
    m3M = lambda A,B: [[sum(A[i][k]*B[k][j] for k in range(3)) for j in range(3)] for i in range(3)]
    m3V = lambda M,v: [M[0][0]*v[0]+M[0][1]*v[1]+M[0][2]*v[2], M[1][0]*v[0]+M[1][1]*v[1]+M[1][2]*v[2], M[2][0]*v[0]+M[2][1]*v[1]+M[2][2]*v[2]]

    child_lists = {i: [] for i in range(len(resolved_bones))}
    for i, (_, par) in enumerate(resolved_bones):
        if par is not None:
            child_lists[bn_to_k[par]].append(2 + i)

    ibms_out = []
    for i, (cn, par) in enumerate(resolved_bones):
        p = final_jpos[cn]; Rw = R_rest_w[cn]
        if par is None:
            loc_t, loc_q = list(p), q_from_mat3(Rw)
        else:
            pp = final_jpos[par]; RpT = m3T(R_rest_w[par])
            loc_t = m3V(RpT, [p[c]-pp[c] for c in range(3)])
            loc_q = q_from_mat3(m3M(RpT, Rw))
        nd = {"name": f"mixamorig:{cn}", "translation": loc_t, "rotation": loc_q}
        if child_lists[i]:
            nd["children"] = child_lists[i]
        out_g["nodes"].append(nd)
        out_g["skins"][0]["joints"].append(2 + i)
        Rt = m3T(Rw); it = m3V(Rt, [-p[0], -p[1], -p[2]])
        ibms_out.append([Rt[0][0],Rt[1][0],Rt[2][0],0.0, Rt[0][1],Rt[1][1],Rt[2][1],0.0, Rt[0][2],Rt[1][2],Rt[2][2],0.0, it[0],it[1],it[2],1.0])
    out_g["skins"][0]["inverseBindMatrices"] = add_acc(out_g, out_b, ibms_out, "MAT4", 5126, False)

    # Optionally shrink oversized embedded images (>1024px) via PIL when running on cloud/desktop to keep GLBs ~10MB
    try:
        import io
        from PIL import Image as PILImage
    except Exception:
        PILImage = None

    mat_remap, tex_remap, img_remap = {}, {}, {}
    def copy_img(ii, keep_alpha=True):
        key = (ii, keep_alpha)
        if key in img_remap: return img_remap[key]
        im = dict(sg["images"][ii])
        if "bufferView" in im:
            bv = sg["bufferViews"][im["bufferView"]]
            raw = bytes(sb[bv.get("byteOffset",0) : bv.get("byteOffset",0)+bv["byteLength"]])
            mime = im.get("mimeType", "image/png")
            if PILImage is not None and trim_textures_to and len(raw) > 200_000:
                try:
                    pil_im = PILImage.open(io.BytesIO(raw))
                    w0, h0 = pil_im.size
                    if max(w0, h0) > trim_textures_to:
                        sc_im = trim_textures_to / float(max(w0, h0))
                        pil_im = pil_im.resize((max(4, int(w0*sc_im)), max(4, int(h0*sc_im))), PILImage.Resampling.LANCZOS)
                    buf = io.BytesIO()
                    if keep_alpha and pil_im.mode in ("RGBA", "LA", "PA"):
                        pil_im.save(buf, format="PNG", optimize=True)
                        mime = "image/png"
                    else:
                        pil_im.convert("RGB").save(buf, format="JPEG", quality=88)
                        mime = "image/jpeg"
                    if len(buf.getvalue()) < len(raw):
                        raw = buf.getvalue()
                except Exception:
                    pass
            off = len(out_b); out_b.extend(raw)
            while len(out_b) % 4: out_b.append(0)
            bvi = len(out_g["bufferViews"])
            out_g["bufferViews"].append({"buffer": 0, "byteOffset": off, "byteLength": len(raw)})
            im = {"mimeType": mime, "bufferView": bvi}
        nid = len(out_g["images"]); out_g["images"].append(im); img_remap[key] = nid; return nid

    def copy_tex(ti, keep_alpha=True):
        key = (ti, keep_alpha)
        if key in tex_remap: return tex_remap[key]
        tx = dict(sg["textures"][ti])
        src_idx = tx.get("source")
        if src_idx is None:
            for ext_nm in ("EXT_texture_webp", "KHR_texture_basisu"):
                if ext_nm in tx.get("extensions", {}):
                    src_idx = tx["extensions"][ext_nm].get("source")
                    break
        tx.pop("extensions", None)
        if src_idx is not None:
            tx["source"] = copy_img(src_idx, keep_alpha=keep_alpha)
        tx["sampler"] = 0
        nid = len(out_g["textures"]); out_g["textures"].append(tx); tex_remap[key] = nid; return nid

    def copy_mat(mi):
        if mi in mat_remap: return mat_remap[mi]
        mt = dict(sg["materials"][mi])
        mn_l = mt.get("name", "").lower()
        pbr = dict(mt.get("pbrMetallicRoughness") or {})
        sg_ext = (mt.get("extensions") or {}).get("KHR_materials_pbrSpecularGlossiness")
        if sg_ext:
            if "diffuseTexture" in sg_ext and "baseColorTexture" not in pbr:
                pbr["baseColorTexture"] = dict(sg_ext["diffuseTexture"])
            if "diffuseFactor" in sg_ext and "baseColorFactor" not in pbr:
                pbr["baseColorFactor"] = list(sg_ext["diffuseFactor"])
            if "glossinessFactor" in sg_ext and "roughnessFactor" not in pbr:
                pbr["roughnessFactor"] = max(0.12, min(1.0, 1.0 - float(sg_ext["glossinessFactor"])))
            pbr.setdefault("metallicFactor", 0.0)
        is_brow = any(t in mn_l for t in ("eyebrow", "brow"))
        is_cutout = any(t in mn_l for t in ("hair", "eyelash", "lash", "scalp"))
        if "baseColorTexture" in pbr:
            t = dict(pbr["baseColorTexture"])
            t["index"] = copy_tex(t["index"], keep_alpha=is_brow or is_cutout or mt.get("alphaMode") in ("MASK", "BLEND"))
            pbr["baseColorTexture"] = t
        if "metallicRoughnessTexture" in pbr:
            t = dict(pbr["metallicRoughnessTexture"]); t["index"] = copy_tex(t["index"], keep_alpha=False); pbr["metallicRoughnessTexture"] = t
        for k in ("normalTexture", "occlusionTexture", "emissiveTexture"):
            if k in mt:
                t = dict(mt[k]); t["index"] = copy_tex(t["index"], keep_alpha=False); mt[k] = t
        if "baseColorFactor" in pbr and len(pbr["baseColorFactor"]) >= 4:
            bcf = list(pbr["baseColorFactor"])
            if not is_brow:
                bcf[3] = 1.0
            pbr["baseColorFactor"] = bcf
        if is_brow:
            mt["alphaMode"] = "BLEND"
            mt["doubleSided"] = True
        elif is_cutout:
            mt["alphaMode"] = "MASK"
            mt["alphaCutoff"] = mt.get("alphaCutoff", 0.42)
            mt["doubleSided"] = True
        mt["pbrMetallicRoughness"] = pbr
        mt.pop("extensions", None)
        nid = len(out_g["materials"]); out_g["materials"].append(mt); mat_remap[mi] = nid; return nid

    for pd in prim_data:
        out_g["meshes"][0]["primitives"].append({
            "attributes": {
                "POSITION":   add_acc(out_g, out_b, pd["pos"], "VEC3", 5126, True),
                "NORMAL":     add_acc(out_g, out_b, pd["nrm"], "VEC3", 5126, False),
                "TEXCOORD_0": add_acc(out_g, out_b, pd["uv"],  "VEC2", 5126, False),
                "JOINTS_0":   add_acc(out_g, out_b, pd["jids"], "VEC4", 5123, False),
                "WEIGHTS_0":  add_acc(out_g, out_b, pd["jwt"],  "VEC4", 5126, False),
            },
            "indices":  add_acc(out_g, out_b, pd["idx"], "SCALAR", 5125, False),
            "material": copy_mat(pd["mi"]),
        })
    if not out_g["textures"]: out_g.pop("textures", None)
    if not out_g["images"]: out_g.pop("images", None)
    rt.write_glb(dst_glb, out_g, out_b)
    print(f"Built V6 clean T-pose: {dst_glb} ({os.path.getsize(dst_glb)//1024} KB, joints={len(resolved_bones)}, h={target_height}m, yaw={math.degrees(yaw_align):.1f}deg)")


def apply_donor_anims(clean_glb, donor_glb, out_glb):
    tg, tb = rt.read_glb(clean_glb)
    dg, db = rt.read_glb(donor_glb)

    t_name_to_node = {nd.get("name"): i for i, nd in enumerate(tg["nodes"]) if "name" in nd}
    d_nodes = dg["nodes"]
    t_hips_y = tg["nodes"][tg["skins"][0]["joints"][0]]["translation"][1]
    d_hips_t = dg["nodes"][dg["skins"][0]["joints"][0]]["translation"]
    d_hips_y = max(0.2, d_hips_t[1])
    t_hips_rest = tg["nodes"][tg["skins"][0]["joints"][0]]["translation"]
    sc_hips = t_hips_y / d_hips_y

    tg["animations"] = []
    for dan in dg.get("animations", []):
        samplers_new = []
        acc_map = {}
        chans_new = []
        for ch in dan["channels"]:
            d_ni = ch["target"]["node"]
            bname = d_nodes[d_ni].get("name")
            if bname not in t_name_to_node:
                continue
            t_ni = t_name_to_node[bname]
            path = ch["target"]["path"]
            sm = dan["samplers"][ch["sampler"]]
            in_ai = sm["input"]
            if ("in", in_ai) not in acc_map:
                ts = rt.read_accessor(dg, db, in_ai)
                acc_map[("in", in_ai)] = add_acc(tg, tb, ts, "SCALAR", 5126, True)
            out_ai = sm["output"]
            key = ("out", out_ai, path)
            if key not in acc_map:
                vals = rt.read_accessor(dg, db, out_ai)
                if path == "translation":
                    # Preserve vertical foot-grounding & scale root delta cleanly to target leg length
                    scaled = [
                        [
                            (v[0] - d_hips_t[0]) * sc_hips + t_hips_rest[0],
                            v[1] * sc_hips,
                            (v[2] - d_hips_t[2]) * sc_hips + t_hips_rest[2],
                        ]
                        for v in vals
                    ]
                    acc_map[key] = add_acc(tg, tb, scaled, "VEC3", 5126, False)
                else:
                    acc_map[key] = add_acc(tg, tb, vals, "VEC4", 5126, False)
            si_new = len(samplers_new)
            samplers_new.append({
                "input": acc_map[("in", in_ai)],
                "output": acc_map[key],
                "interpolation": sm.get("interpolation", "LINEAR"),
            })
            chans_new.append({"sampler": si_new, "target": {"node": t_ni, "path": path}})
        if chans_new:
            tg["animations"].append({"name": dan["name"], "samplers": samplers_new, "channels": chans_new})

    rt.write_glb(out_glb, tg, tb)
    print(f"Finalized V6 master: {out_glb} ({os.path.getsize(out_glb)//1024} KB, anims={len(tg['animations'])})")


if __name__ == "__main__":
    # Usage: python3 tools/v6_build_heroes.py <src.glb> <out_master.glb> <height_m>
    if len(sys.argv) >= 4:
        src, dst, h_str = sys.argv[1], sys.argv[2], float(sys.argv[3])
        tmp_clean = dst + ".clean.glb"
        donor = os.path.join(HERE, "v6_assets", "anims_donor_52b.glb")
        convert_to_v6_tpose(src, tmp_clean, h_str)
        apply_donor_anims(tmp_clean, donor, dst)
        if os.path.exists(tmp_clean):
            os.remove(tmp_clean)
