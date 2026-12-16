#!/usr/bin/env python3
"""
Normalize high-detail Sketchfab PBR weapon GLBs into canonical RightHand bone space:
  +Y = barrel/muzzle forward
  +X = top/sights UP
  +Z = right-side thickness (det = +1, right-handed)
  (0,0,0) = exact pistol grip / trigger palm center matching WEAPON_GRIP_SPECS
Preserves all original PBR images, normal/metallicRoughness maps & multi-materials.
"""
import json
import os
import struct

ART = "/data/user/0/ai.antigem/files/home/.gemini/antigravity-cli/brain/f1e32080-3014-435a-8663-71e3852f0539"
SRC_DIR = os.path.join(ART, "scratch", "props_dl", "guns")
DST_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "godot_project", "assets", "props")


def normalize_weapon_glb(src_path, dst_path, rot_q, grip_raw, target_len, raw_len, z_thicken=1.18):
    with open(src_path, "rb") as f:
        magic, ver, _ = struct.unpack("<III", f.read(12))
        assert magic == 0x46546C67 and ver == 2
        jlen, jtype = struct.unpack("<II", f.read(8))
        assert jtype == 0x4E4F534A
        doc = json.loads(f.read(jlen).decode("utf-8"))
        blen, btype = struct.unpack("<II", f.read(8))
        assert btype == 0x004E4942
        bin_data = f.read(blen)

    # Remove cameras/animations so Godot treats this strictly as a clean static prop
    doc.pop("cameras", None)
    doc.pop("animations", None)
    for n in doc.get("nodes", []):
        n.pop("camera", None)

    sc_idx = doc.get("scene", 0)
    scenes = doc.get("scenes", [{"nodes": [0]}])
    old_roots = list(scenes[sc_idx].get("nodes", [0]))

    s = float(target_len) / float(raw_len)
    gx, gy, gz = grip_raw

    # Child node translates raw grip -> (0,0,0) and applies orientation quaternion (det +1);
    # Parent root applies uniform scale * slight Z-thickness boost so guns look chunky 3D on mobile!
    align_idx = len(doc["nodes"])
    doc["nodes"].append({
        "name": "GunAlign",
        "rotation": rot_q,
        "children": [align_idx + 1],
    })
    doc["nodes"].append({
        "name": "GunGripShift",
        "translation": [-gx, -gy, -gz],
        "children": old_roots,
    })
    root_idx = len(doc["nodes"])
    doc["nodes"].append({
        "name": "WeaponRoot",
        "scale": [s, s, s * z_thicken],
        "children": [align_idx],
    })
    scenes[sc_idx]["nodes"] = [root_idx]

    jbytes = bytearray(json.dumps(doc, separators=(",", ":")).encode("utf-8"))
    while len(jbytes) % 4 != 0:
        jbytes.append(0x20)
    b_pad = bytearray(bin_data)
    while len(b_pad) % 4 != 0:
        b_pad.append(0)

    total = 12 + 8 + len(jbytes) + 8 + len(b_pad)
    with open(dst_path, "wb") as f:
        f.write(struct.pack("<III", 0x46546C67, 2, total))
        f.write(struct.pack("<II", len(jbytes), 0x4E4F534A))
        f.write(jbytes)
        f.write(struct.pack("<II", len(b_pad), 0x004E4942))
        f.write(b_pad)
    print(f"Wrote {os.path.basename(dst_path)} ({total // 1024} KB), scale={s:.5f}, grip={grip_raw}")


def main():
    # Rotation quaternions (x, y, z, w) for glTF:
    # 1) Case A (+X_in -> +Y_out, +Y_in -> +X_out, -Z_in -> +Z_out):
    #    Matrix M = [[0, 1, 0], [1, 0, 0], [0, 0, -1]] -> trace = -1, axis = [1/sqrt(2), 1/sqrt(2), 0], angle = 180 deg!
    q_case_a = [0.70710678, 0.70710678, 0.0, 0.0]

    # 2) Case B (-Z_in -> +Y_out, +Y_in -> +X_out, -X_in -> +Z_out):
    #    Matrix M = [[0, 1, 0], [0, 0, -1], [-1, 0, 0]] -> trace = 0!
    #    w = 0.5, x = +0.5, y = +0.5, z = -0.5! (Check: M*e_x = -e_z, M*e_y = e_x, M*e_z = -e_y -> wait check below!)
    # Let's double check q = (0.5, 0.5, -0.5, 0.5) vs (0.5, 0.5, 0.5, -0.5):
    # Formula for col-vectors:
    #   c0 = (1-2y2-2z2, 2xy+2wz, 2xz-2wy) -> for (x=0.5, y=0.5, z=-0.5, w=0.5):
    #     c0 = (0, 2(0.25)+2(-0.25), 2(-0.25)-2(0.25)) = (0, 0, -1) -> -Z_out! (Wait: +X_in -> -Z_out!)
    #   c1 = (2xy-2wz, 1-2x2-2z2, 2yz+2wx) = (2(0.25)-2(-0.25), 0, 2(-0.25)+2(0.25)) = (1, 0, 0) -> +X_out! (+Y_in -> +X_out!)
    #   c2 = (2xz+2wy, 2yz-2wx, 1-2x2-2y2) = (2(-0.25)+2(0.25), 2(-0.25)-2(0.25), 0) = (0, -1, 0) -> -Y_out! (-Z_in -> +Y_out!)
    # EXACT MATCH! (+X_in -> -Z_out, +Y_in -> +X_out, -Z_in -> +Y_out)!
    q_case_b = [0.5, 0.5, -0.5, 0.5]

    specs = [
        ("deagle.glb", "deagle.glb",     q_case_a, (0.002, 0.008, 0.000),  0.32, 0.268, 1.18),
        ("akm.glb",    "akm.glb",        q_case_a, (-1.35, 0.160, 0.058),  0.88, 8.870, 1.16),
        ("scar.glb",   "scar.glb",       q_case_b, (1.10, -14.0,  57.5),   0.86, 340.42, 1.12),
        ("m24.glb",    "m24_sniper.glb", q_case_a, (-3.45, 0.100, 0.168),  1.10, 13.806, 1.10),
        ("m870.glb",   "remington.glb",  q_case_b, (0.00,  0.080, 2.55),   0.96, 9.943, 1.24),
    ]
    for src_n, dst_n, rq, grip, tlen, rlen, zt in specs:
        normalize_weapon_glb(os.path.join(SRC_DIR, src_n), os.path.join(DST_DIR, dst_n), rq, grip, tlen, rlen, zt)


if __name__ == "__main__":
    main()
