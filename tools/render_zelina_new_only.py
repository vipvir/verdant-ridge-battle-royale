#!/usr/bin/env python3
"""
Focused Verification Renderer for ONLY the newly fixed weapon/item grips,
NEW Medkit Crouch Heal, NEW Energy Drink drinking, and NEW Athletic Running animations.

Modes:
  --closeup : Fast ~5s macro 8-panel hand+weapon close-up PNG (`zelina_grips_closeup.png`)
  (default) : Clean side-by-side MP4 video (`zelina_new_animations.mp4`) + 12-panel audit PNG (`zelina_new_audit.png`)
"""
import math
import os
import struct
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ART = "/data/user/0/ai.antigem/files/home/.gemini/antigravity-cli/brain/f1e32080-3014-435a-8663-71e3852f0539"
SCR = os.path.join(ART, "scratch")
UTEST = os.path.join(SCR, "universal_test")
B3 = os.path.join(SCR, "base_v3")
ZEL_DIR = os.path.join(SCR, "zelina_only")
PROPS = os.path.join(ROOT, "godot_project", "assets", "props")

sys.path.insert(0, os.path.join(ROOT, "tools"))
sys.path.insert(0, UTEST)
sys.path.insert(0, os.path.join(SCR, "master_rig_v2"))
sys.path.insert(0, B3)

import build_universal_showcase as bus
import build_zelina_naked_master as bzm
import master_rig_core as mrc
import render_bot_screenshots as rbs
import render_showcase_video as rsv
import retarget_anims as rt

PW, PH = 340, 420
FPS = 18


def load_calibrated_weapon(wkey, filename):
    raw_subs = mrc._load_glb_tris_raw(os.path.join(PROPS, filename), max_tex_dim=384)
    out = []
    for wp, wn, wuv, widx, wtex in raw_subs:
        tp, tn = bzm.transform_weapon_pts(wp, wn, wkey)
        out.append((tp, tn, wuv, widx, wtex))
    return out


def build_weapon_map():
    return {
        "none":    None,
        "akm":     load_calibrated_weapon("akm",     "akm.glb"),
        "m4a1":    load_calibrated_weapon("m4a1",    "m4a1.glb"),
        "deagle":  load_calibrated_weapon("deagle",  "deagle.glb"),
        "katana":  load_calibrated_weapon("katana",  "katana.glb"),
        "pan":     load_calibrated_weapon("pan",     "pan.glb"),
        "medkit":  load_calibrated_weapon("medkit",  "medkit.glb"),
        "grenade": load_calibrated_weapon("grenade", "grenade.glb"),
        "drink":   load_calibrated_weapon("drink",   "drink.glb"),
    }


def render_custom_cam_frames(fem, sc_f, miny_f, weapon_map, items, pw, ph, tag):
    """Render arbitrary (anim, wkey, u, yaw, cam_fn) frames via skin_render_hd."""
    skin_bin = os.path.join(UTEST, "skin_render_hd")
    in_bin = os.path.join(ZEL_DIR, f"{tag}_in.bin")
    out_bin = os.path.join(ZEL_DIR, f"{tag}_out.bin")
    rh_k = fem["tok_to_k"]["righthand"]
    hd_k = fem["tok_to_k"]["head"]

    raw_frames = []
    for it in items:
        wt = weapon_map.get(it["wkey"])
        textures, all_pos, all_nrm, all_uv, all_jid, all_jwt, all_idx, all_tex = rsv.build_static_mesh(fem, wt)
        Jm, hx, hz = rsv.eval_anim_jmeter(fem, it["anim"], it["u"])
        norm_M = [
            [sc_f, 0, 0, -hx * sc_f],
            [0, sc_f, 0, -miny_f * sc_f],
            [0, 0, sc_f, -hz * sc_f],
            [0, 0, 0, 1],
        ]
        X_fit = rt.mm4(rbs.rot_y_m4(it["yaw"]), norm_M)
        Jm_fit = [rt.mm4(X_fit, M) for M in Jm]
        def _world_j(k):
            rest_p = [fem["rest_G"][fem["joints"][k]][r][3] for r in range(3)]
            M = Jm_fit[k]
            return [M[r][0]*rest_p[0] + M[r][1]*rest_p[1] + M[r][2]*rest_p[2] + M[r][3] for r in range(3)]
        rh_pos = _world_j(rh_k)
        hd_pos = _world_j(hd_k)
        cam, tgt, fov = it["cam_fn"](rh_pos, hd_pos)

        with open(in_bin, "wb") as f:
            f.write(struct.pack("<ii", pw, ph))
            f.write(struct.pack("<i", len(textures)))
            for tw, th, rgba in textures:
                f.write(struct.pack("<ii", tw, th)); f.write(rgba)
            f.write(struct.pack("<i", len(all_pos)))
            for x, y, z in all_pos: f.write(struct.pack("<3f", x, y, z))
            for x, y, z in all_nrm: f.write(struct.pack("<3f", x, y, z))
            for u, v in all_uv:     f.write(struct.pack("<2f", u, v))
            for j in all_jid:       f.write(struct.pack("<4H", *j))
            for w in all_jwt:       f.write(struct.pack("<4f", *w))
            f.write(struct.pack("<i", len(all_idx)))
            for t in all_idx:       f.write(struct.pack("<3i", *t))
            f.write(bytes(all_tex))
            f.write(struct.pack("<ii", 1, len(fem["joints"])))
            f.write(struct.pack("<3f3ff", *cam, *tgt, fov))
            for M in Jm_fit:
                for r in range(4):
                    f.write(struct.pack("<4f", *M[r]))
        subprocess.run([skin_bin, in_bin, out_bin], check=True)
        with open(out_bin, "rb") as fr:
            raw_frames.append(fr.read(pw * ph * 3))
    return raw_frames


def run_closeup(fem, sc_f, miny_f, weapon_map):
    def hand_cam(dx, dy, dz, fov_deg=34.0, tgt_off=(0.0, 0.02, 0.04)):
        def _fn(rh, hd):
            t = (rh[0] + tgt_off[0], rh[1] + tgt_off[1], rh[2] + tgt_off[2])
            c = (t[0] + dx, t[1] + dy, t[2] + dz)
            return c, t, math.radians(fov_deg)
        return _fn

    def drink_cam(rh, hd):
        t = (0.5*(rh[0] + hd[0]), 0.5*(rh[1] + hd[1]) - 0.02, 0.5*(rh[2] + hd[2]) + 0.04)
        return (t[0] + 0.34, t[1] + 0.06, t[2] + 0.42), t, math.radians(36.0)

    specs = [
        ("PISTOL GRIP (CLOSE)",  "Right+Left fist + trigger", "pistol_aim_pro",  "deagle",  0.40, 0.72, hand_cam(0.28, 0.08, 0.34, 34, (0.04, 0.01, 0.06))),
        ("RIFLE GRIP (CLOSE)",   "AKM grip + LH cradle",      "rifle_aim_pro",   "akm",     0.40, 0.85, hand_cam(0.32, 0.10, 0.44, 36, (0.08, 0.02, 0.14))),
        ("KATANA READY (CLOSE)", "Fist around tsuka hilt",    "katana_ready_pro","katana",  0.30, 0.55, hand_cam(0.28, 0.12, 0.48, 38, (0.04, 0.10, 0.08))),
        ("KATANA SLASH (CLOSE)", "Natural wrist cleave",      "katana_slash_pro","katana",  0.42, 0.55, hand_cam(0.26, 0.10, 0.55, 40, (0.06, 0.06, 0.08))),
        ("PAN READY (CLOSE)",    "Handle grip + palm curl",   "pan_ready_pro",   "pan",     0.30, 0.55, hand_cam(0.28, 0.10, 0.46, 38, (0.04, 0.08, 0.08))),
        ("MEDKIT HEAL (CLOSE)",  "Handle fist + bandage",     "medkit_heal",     "medkit",  0.38, 0.45, hand_cam(0.24, 0.14, 0.50, 38, (0.05, 0.02, 0.08))),
        ("ENERGY DRINK (CLOSE)", "Sip can at lips + tilt",    "drink_heal",      "drink",   0.50, 0.45, drink_cam),
        ("GRENADE READY (CLOSE)","Spoon UP + pin pull",       "grenade_ready",   "grenade", 0.40, 0.45, hand_cam(0.26, 0.10, 0.38, 34, (0.04, 0.02, 0.04))),
    ]
    cw, ch = 320, 320
    items = [{"anim": a, "wkey": w, "u": u, "yaw": y, "cam_fn": cf} for (_, _, a, w, u, y, cf) in specs]
    imgs = render_custom_cam_frames(fem, sc_f, miny_f, weapon_map, items, cw, ch, "closeup")
    cards = [(t, s, img, (120, 235, 255)) for (t, s, _, _, _, _, _), img in zip(specs, imgs)]
    out_p = os.path.join(ART, "zelina_grips_closeup.png")
    bus.write_grid_png(out_p, "ZELINA HAND-GRIP MACRO AUDIT (8 ITEMS CLOSE-UP)", "ANATOMICAL 5-FINGER + THUMB WRAP & PALM CENTER CALIBRATION", cards, 4, cw, ch)
    print("Wrote close-up audit PNG:", out_p)


# ONLY newly fixed grips + brand new Medkit Heal, Energy Drink & Athletic Sprints!
NEW_CLIPS = [
    ("unarmed_run",      "none",    1.4, 0.70, "NEW UNARMED SPRINT"),
    ("rifle_run_pro",    "akm",     1.4, 0.70, "NEW RIFLE SPRINT (AKM)"),
    ("pistol_run",       "deagle",  1.4, 0.70, "NEW PISTOL SPRINT (DEAGLE)"),
    ("pistol_aim_pro",   "deagle",  1.1, 0.65, "FIXED PISTOL AIM (DEAGLE)"),
    ("rifle_aim_pro",    "akm",     1.1, 0.70, "FIXED RIFLE AIM (AKM)"),
    ("rifle_fire",       "m4a1",    1.0, 0.70, "FIXED RIFLE FIRE (M4A1)"),
    ("katana_ready_pro", "katana",  1.1, 0.45, "FIXED KATANA READY"),
    ("katana_walk",      "katana",  1.2, 0.65, "FIXED KATANA WALK"),
    ("katana_slash_pro", "katana",  1.2, 0.55, "FIXED KATANA SLASH 1"),
    ("katana_slash_2",   "katana",  1.2, 0.55, "FIXED KATANA SLASH 2"),
    ("pan_ready_pro",    "pan",     1.1, 0.45, "FIXED PAN READY"),
    ("medkit_heal",      "medkit",  2.1, 0.40, "NEW MEDKIT CROUCH HEAL"),
    ("drink_heal",       "drink",   2.2, 0.40, "NEW ENERGY DRINK HEAL"),
    ("grenade_ready",    "grenade", 1.1, 0.45, "FIXED GRENADE READY"),
    ("grenade_throw",    "grenade", 1.2, 0.55, "FIXED GRENADE THROW"),
]


def run_new_video(fem, sc_f, miny_f, weapon_map):
    valid = [(a, w, d, y0, lbl) for (a, w, d, y0, lbl) in NEW_CLIPS if a in fem["cached_anims"]]
    total_frames = sum(max(10, int(round(c[2] * FPS))) for c in valid)
    sched_left, sched_right, labels_txt = [], [], []
    cur = 0
    for ci, (aname, wkey, dur, y_base, title) in enumerate(valid):
        nf = max(10, int(round(dur * FPS)))
        for fi in range(nf):
            u = fi / float(max(1, nf - 1))
            yaw_l = y_base + 0.14 * math.sin(u * math.pi)
            yaw_r = y_base + 1.02 + 0.22 * math.sin(u * math.pi)
            sched_left.append({"anim": aname, "wkey": wkey, "u": u, "yaw": yaw_l, "title": title})
            sched_right.append({"anim": aname, "wkey": wkey, "u": u, "yaw": yaw_r, "title": title})
            labels_txt.append(f"{cur}|{total_frames}|{title}|CLIP {ci+1}/{len(valid)}  {aname.upper()}")
            cur += 1

    labels_path = os.path.join(ZEL_DIR, "zelina_new_labels.txt")
    with open(labels_path, "w") as fl:
        fl.write("\n".join(labels_txt) + "\n")

    left_bin = os.path.join(ZEL_DIR, "zelina_new_front.rgb")
    right_bin = os.path.join(ZEL_DIR, "zelina_new_side.rgb")
    print(f"Rendering {len(valid)} NEW/FIXED clips ({total_frames} frames, {total_frames/FPS:.1f}s)...")
    rsv.render_batch_for_char(fem, sc_f, miny_f, weapon_map, sched_left, left_bin, "zel_new_front")
    rsv.render_batch_for_char(fem, sc_f, miny_f, weapon_map, sched_right, right_bin, "zel_new_side")

    picks = [
        ("unarmed_run",      0.28, "NEW UNARMED RUN",     "0.76s athletic sprint", (120, 235, 255)),
        ("rifle_run_pro",    0.28, "NEW RIFLE SPRINT",    "AKM across chest",      (120, 235, 255)),
        ("pistol_run",       0.28, "NEW PISTOL SPRINT",   "Deagle tucked run",     (120, 235, 255)),
        ("pistol_aim_pro",   0.40, "FIXED PISTOL AIM",    "2H palm + trigger",     (255, 210, 100)),
        ("rifle_aim_pro",    0.40, "FIXED RIFLE AIM",     "AKM grip + LH cradle",  (255, 210, 100)),
        ("katana_ready_pro", 0.30, "FIXED KATANA READY",  "Fist hilt + upright",   (235, 160, 255)),
        ("katana_slash_pro", 0.42, "FIXED KATANA SLASH",  "Zero wrist twist",      (235, 160, 255)),
        ("pan_ready_pro",    0.30, "FIXED PAN READY",     "Clean handle fist",     (235, 160, 255)),
        ("medkit_heal",      0.38, "NEW MEDKIT HEAL",     "Crouch kit + bandage",  (110, 245, 185)),
        ("drink_heal",       0.50, "NEW ENERGY DRINK",    "Sip at lips + head tilt",(110, 245, 185)),
        ("grenade_ready",    0.40, "FIXED GRENADE READY", "Spoon UP + pin pull",   (255, 175, 120)),
        ("grenade_throw",    0.65, "FIXED GRENADE THROW", "Smooth release arc",    (255, 175, 120)),
    ]
    cards = []
    for aname, u_f, title, sub, col in picks:
        wkey = next((c[1] for c in NEW_CLIPS if c[0] == aname), "none")
        y0 = next((c[3] for c in NEW_CLIPS if c[0] == aname), 0.55)
        tmp = os.path.join(ZEL_DIR, "tmp_new_tile.rgb")
        rsv.render_batch_for_char(fem, sc_f, miny_f, weapon_map,
                                  [{"anim": aname, "wkey": wkey, "u": u_f, "yaw": y0}],
                                  tmp, "zel_new_tile")
        with open(tmp, "rb") as ft:
            img = ft.read(PW * PH * 3)
        cards.append((title, sub, img, col))
    audit_png = os.path.join(ART, "zelina_new_audit.png")
    bus.write_grid_png(audit_png, "ZELINA FIXED GRIPS + MEDKIT / DRINK / SPRINT (12 KEYFRAMES)",
                       "NEW ENERGY DRINK + MEDKIT CROUCH HEAL + ATHLETIC SPRINTS + FIXED GRIPS", cards, 4, PW, PH)
    print("Wrote new audit PNG:", audit_png)

    out_mp4 = os.path.join(ART, "zelina_new_animations.mp4")
    mp4_bin = os.path.join(B3, "mp4_vp9")
    subprocess.run([mp4_bin, str(PW), str(PH), str(FPS), left_bin, right_bin, labels_path, out_mp4,
                    "NEW & FIXED: FRONT 3/4 VIEW", "SIDE / GRIP & POSTURE VIEW"], check=True)
    print("DONE NEW MP4:", out_mp4, os.path.getsize(out_mp4))


def main():
    master_glb = os.path.join(ZEL_DIR, "zelina_naked_master.glb")
    weapon_map = build_weapon_map()
    fem = bus.extract_char_data(master_glb, scale_hint=1.0)
    rsv.cache_anims(fem)
    sc_f, miny_f = rsv.compute_standing_scale(fem)
    if "--closeup" in sys.argv:
        run_closeup(fem, sc_f, miny_f, weapon_map)
    else:
        run_new_video(fem, sc_f, miny_f, weapon_map)


if __name__ == "__main__":
    main()
