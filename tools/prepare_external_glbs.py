"""Normalize external Sketchfab Free Fire & PUBG .glb prefabs to origin-centered meter scale."""

import json
import os
import struct


def _mat_mul(a, b):
    out = [0.0] * 16
    for c in range(4):
        for r in range(4):
            out[c * 4 + r] = sum(a[k * 4 + r] * b[c * 4 + k] for k in range(4))
    return out


def _node_mat(n):
    if "matrix" in n:
        return n["matrix"]
    t = n.get("translation", [0.0, 0.0, 0.0])
    r = n.get("rotation", [0.0, 0.0, 0.0, 1.0])
    s = n.get("scale", [1.0, 1.0, 1.0])
    x, y, z, w = r
    xx, yy, zz = x * x, y * y, z * z
    xy, xz, yz = x * y, x * z, y * z
    wx, wy, wz = w * x, w * y, w * z
    return [
        (1 - 2 * (yy + zz)) * s[0], 2 * (xy + wz) * s[0], 2 * (xz - wy) * s[0], 0.0,
        2 * (xy - wz) * s[1], (1 - 2 * (xx + zz)) * s[1], 2 * (yz + wx) * s[1], 0.0,
        2 * (xz + wy) * s[2], 2 * (yz - wx) * s[2], (1 - 2 * (xx + yy)) * s[2], 0.0,
        t[0], t[1], t[2], 1.0,
    ]


def _xform(m, p):
    return [
        m[0] * p[0] + m[4] * p[1] + m[8] * p[2] + m[12],
        m[1] * p[0] + m[5] * p[1] + m[9] * p[2] + m[13],
        m[2] * p[0] + m[6] * p[1] + m[10] * p[2] + m[14],
    ]


def compute_aabb(doc: dict) -> tuple[list[float], list[float]]:
    nodes = doc.get("nodes", [])
    scenes = doc.get("scenes", [{"nodes": [0]}])
    roots = scenes[doc.get("scene", 0)].get("nodes", [0])
    mins, maxs = [1e18] * 3, [-1e18] * 3

    def walk(idx, pm):
        n = nodes[idx]
        m = _mat_mul(pm, _node_mat(n))
        if "mesh" in n:
            mesh = doc["meshes"][n["mesh"]]
            for pr in mesh.get("primitives", []):
                acc = doc["accessors"][pr["attributes"]["POSITION"]]
                if "min" in acc and "max" in acc:
                    lo, hi = acc["min"], acc["max"]
                    for sx in (lo[0], hi[0]):
                        for sy in (lo[1], hi[1]):
                            for sz in (lo[2], hi[2]):
                                pt = _xform(m, [sx, sy, sz])
                                for k in range(3):
                                    mins[k] = min(mins[k], pt[k])
                                    maxs[k] = max(maxs[k], pt[k])
        for c in n.get("children", []):
            walk(c, m)

    ident = [1.0, 0.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 0.0, 1.0]
    for r in roots:
        walk(r, ident)
    return mins, maxs


def normalize_glb(
    src_path: str,
    dst_path: str,
    target_height: float | None = None,
    fixed_scale: float | None = None,
    ground_y_override: float | None = None,
) -> None:
    with open(src_path, "rb") as f:
        magic, ver, _ = struct.unpack("<III", f.read(12))
        assert magic == 0x46546C67 and ver == 2
        jlen, jtype = struct.unpack("<II", f.read(8))
        assert jtype == 0x4E4F534A
        doc = json.loads(f.read(jlen).decode("utf-8"))
        blen, btype = struct.unpack("<II", f.read(8))
        assert btype == 0x004E4942
        bin_data = f.read(blen)

    # Strip any cameras from SketchUp/FBX exports so Godot doesn't switch active camera
    if "cameras" in doc:
        del doc["cameras"]
    for n in doc.get("nodes", []):
        if "camera" in n:
            del n["camera"]

    mins, maxs = compute_aabb(doc)
    cur_h = max(1e-6, maxs[1] - mins[1])
    if fixed_scale is not None:
        s = fixed_scale
    elif target_height is not None:
        s = target_height / cur_h
    else:
        s = 1.0

    cx = 0.5 * (mins[0] + maxs[0])
    cz = 0.5 * (mins[2] + maxs[2])
    y0 = ground_y_override if ground_y_override is not None else mins[1]
    tx = -s * cx
    ty = -s * y0
    tz = -s * cz

    scenes = doc.get("scenes", [{"nodes": [0]}])
    sc_idx = doc.get("scene", 0)
    old_roots = list(scenes[sc_idx].get("nodes", [0]))
    wrapper_idx = len(doc["nodes"])
    doc["nodes"].append({
        "name": "NormalizedRoot",
        "translation": [tx, ty, tz],
        "scale": [s, s, s],
        "children": old_roots,
    })
    scenes[sc_idx]["nodes"] = [wrapper_idx]

    new_mins, new_maxs = compute_aabb(doc)
    print(f"{os.path.basename(dst_path)}: scale={s:.6f} -> min={[round(v,2) for v in new_mins]} max={[round(v,2) for v in new_maxs]} size={[round(new_maxs[k]-new_mins[k],2) for k in range(3)]}")

    jbytes = bytearray(json.dumps(doc, separators=(",", ":")).encode("utf-8"))
    while len(jbytes) % 4 != 0:
        jbytes.append(0x20)
    b_pad = bytearray(bin_data)
    while len(b_pad) % 4 != 0:
        b_pad.append(0)

    total = 12 + 8 + len(jbytes) + 8 + len(b_pad)
    os.makedirs(os.path.dirname(dst_path), exist_ok=True)
    with open(dst_path, "wb") as f:
        f.write(struct.pack("<III", 0x46546C67, 2, total))
        f.write(struct.pack("<II", len(jbytes), 0x4E4F534A))
        f.write(jbytes)
        f.write(struct.pack("<II", len(b_pad), 0x004E4942))
        f.write(b_pad)


def main() -> None:
    uploads = "/data/user/0/ai.antigem/files/home/.antigem/uploads"
    out_dir = "/data/user/0/ai.antigem/files/home/projects/battle royale/godot_project/assets/props"

    specs = [
        (f"{uploads}/c77f47a9f4ce4401/freefire_billboard.glb", f"{out_dir}/ff_billboard.glb", 7.8, None, None),
        (f"{uploads}/75f120de883a4fdb/pubg_mobile_erangle_house.glb", f"{out_dir}/pubg_house_a.glb", None, 1.08, 0.0),
        (f"{uploads}/07e800bcb3d74efd/pubg_mobile_house.glb", f"{out_dir}/pubg_house_b.glb", None, 1.08, 0.0),
        (f"{uploads}/2992e3dd2e3a47d8/pubg_mobile_erangle_house (1).glb", f"{out_dir}/pubg_house_c.glb", None, 1.08, 0.0),
        (f"{uploads}/bea95b4b71044462/three-story_pubg_house.glb", f"{out_dir}/pubg_house_3story.glb", 17.5, None, None),
        (f"{uploads}/f046d575772a4e1b/free_fire_old_training_ground_3d_model_fbx.glb", f"{out_dir}/ff_training_ground.glb", None, 1.0, 11.45),
    ]
    for src, dst, th, fs, gy in specs:
        normalize_glb(src, dst, target_height=th, fixed_scale=fs, ground_y_override=gy)


if __name__ == "__main__":
    main()
