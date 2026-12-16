#!/usr/bin/env python3
"""
Render complete side-by-side showcase video (Front 3/4 + Side/Grip View) and
keyframe verification grid PNG of the pure unclothed Zelina female character
across ALL postures, weapons, skydive, parachute, medkit, death, and emotes.
"""
import math
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ART = "/data/user/0/ai.antigem/files/home/.gemini/antigravity-cli/brain/f1e32080-3014-435a-8663-71e3852f0539"
SCR = os.path.join(ART, "scratch")
B3 = os.path.join(SCR, "base_v3")
ZEL_DIR = os.path.join(SCR, "zelina_only")
PROPS = os.path.join(ROOT, "godot_project", "assets", "props")

sys.path.insert(0, os.path.join(ROOT, "tools"))
sys.path.insert(0, os.path.join(SCR, "universal_test"))
sys.path.insert(0, os.path.join(SCR, "master_rig_v2"))
sys.path.insert(0, B3)

import build_universal_showcase as bus
import master_rig_core as mrc
import render_showcase_video as rsv

PW, PH = 340, 420
FPS = 18

CLIPS = [
    ("unarmed_idle",       "none",    1.0, 0.25, "UNARMED IDLE"),
    ("unarmed_walk",       "none",    1.1, 0.55, "UNARMED WALK"),
    ("unarmed_run",        "none",    1.0, 0.70, "UNARMED RUN"),
    ("unarmed_jump",       "none",    1.0, 0.55, "UNARMED JUMP"),
    ("skydive_freefall",   "none",    1.1, 0.65, "SKYDIVE FREEFALL"),
    ("parachute_hang",     "none",    1.1, 0.45, "PARACHUTE HANG"),
    ("landing_roll",       "none",    1.1, 0.65, "LANDING ROLL"),
    ("pistol_idle",        "deagle",  1.0, 0.45, "PISTOL IDLE (DEAGLE)"),
    ("pistol_aim_pro",     "deagle",  1.0, 0.55, "PISTOL AIM (DEAGLE)"),
    ("pistol_walk",        "deagle",  1.0, 0.65, "PISTOL WALK (DEAGLE)"),
    ("pistol_run",         "deagle",  1.0, 0.70, "PISTOL RUN (DEAGLE)"),
    ("lobby_rifle_pro",    "akm",     1.0, 0.30, "LOBBY AKM READY"),
    ("rifle_aim_pro",      "akm",     1.0, 0.55, "RIFLE AIM (AKM)"),
    ("rifle_fire",         "m4a1",    1.0, 0.55, "RIFLE FIRE (M4A1)"),
    ("rifle_walk",         "m4a1",    1.0, 0.65, "RIFLE WALK (M4A1)"),
    ("rifle_run_pro",      "akm",     1.0, 0.70, "RIFLE SPRINT (AKM)"),
    ("rifle_reload",       "m4a1",    1.2, 0.55, "RIFLE RELOAD"),
    ("crouch_unarmed_idle","none",    0.9, 0.45, "CROUCH UNARMED"),
    ("crouch_idle",        "m4a1",    1.0, 0.55, "CROUCH RIFLE IDLE"),
    ("crouch_walk",        "akm",     1.0, 0.65, "CROUCH WALK (AKM)"),
    ("crouch_shoot",       "m4a1",    1.0, 0.55, "CROUCH SHOOT"),
    ("prone_idle",         "m4a1",    1.0, 0.75, "PRONE IDLE (M4A1)"),
    ("prone_crawl",        "akm",     1.1, 0.85, "PRONE CRAWL (AKM)"),
    ("prone_shoot",        "m4a1",    1.0, 0.75, "PRONE SHOOT"),
    ("katana_ready_pro",   "katana",  1.0, 0.40, "KATANA READY"),
    ("katana_walk",        "katana",  1.1, 0.60, "KATANA WALK"),
    ("katana_slash_pro",   "katana",  1.1, 0.50, "KATANA SLASH 1"),
    ("katana_slash_2",     "katana",  1.1, 0.50, "KATANA SLASH 2"),
    ("pan_ready_pro",      "pan",     1.0, 0.40, "PAN READY"),
    ("medkit_heal",        "medkit",  1.1, 0.35, "MEDKIT HEAL"),
    ("grenade_ready",      "grenade", 1.0, 0.45, "GRENADE READY"),
    ("grenade_throw",      "grenade", 1.1, 0.55, "GRENADE THROW"),
    ("death_back",         "none",    1.1, 0.65, "DEATH FALL BACK"),
    ("emote_salute",       "none",    1.1, 0.25, "EMOTE: SALUTE"),
    ("emote_booyah",       "none",    1.1, 0.25, "EMOTE: BOOYAH!"),
    ("emote_power_flex",   "none",    1.1, 0.25, "EMOTE: POWER FLEX"),
    ("emote_groove",       "none",    1.2, 0.25, "EMOTE: GROOVE"),
]


def main():
    master_glb = os.path.join(ZEL_DIR, "zelina_naked_master.glb")
    weapon_map = {
        "none":    None,
        "m4a1":    mrc.load_canonical_weapon_for_hand(os.path.join(PROPS, "m4a1.glb"), offset=(0.0, 0.04, 0.0)),
        "akm":     mrc.load_canonical_weapon_for_hand(os.path.join(PROPS, "akm.glb"), offset=(0.0, 0.04, 0.0)),
        "deagle":  mrc.load_canonical_weapon_for_hand(os.path.join(PROPS, "deagle.glb"), offset=(0.0, 0.04, 0.0)),
        "katana":  mrc.load_canonical_weapon_for_hand(os.path.join(PROPS, "katana.glb"), offset=(0.0, 0.04, 0.0)),
        "pan":     mrc.load_canonical_weapon_for_hand(os.path.join(PROPS, "pan.glb"), offset=(0.0, 0.04, 0.0)),
        "medkit":  mrc.load_canonical_weapon_for_hand(os.path.join(PROPS, "medkit.glb"), offset=(0.0, 0.04, 0.0)),
        "grenade": mrc.load_canonical_weapon_for_hand(os.path.join(PROPS, "grenade.glb"), offset=(0.0, 0.04, 0.0)),
    }

    fem = bus.extract_char_data(master_glb, scale_hint=1.0)
    rsv.cache_anims(fem)
    sc_f, miny_f = rsv.compute_standing_scale(fem)
    print(f"Zelina scaled sc={sc_f:.3f} miny={miny_f:.3f}, cached anims={len(fem['cached_anims'])}")

    valid = [(a, w, d, y0, lbl) for (a, w, d, y0, lbl) in CLIPS if a in fem["cached_anims"]]
    total_frames = sum(max(8, int(round(c[2] * FPS))) for c in valid)
    sched_left, sched_right, labels_txt = [], [], []
    cur = 0
    for ci, (aname, wkey, dur, y_base, title) in enumerate(valid):
        nf = max(8, int(round(dur * FPS)))
        for fi in range(nf):
            u = fi / float(max(1, nf - 1))
            yaw_l = y_base + 0.15 * math.sin(u * math.pi)
            yaw_r = y_base + 1.05 + 0.25 * math.sin(u * math.pi)
            sched_left.append({"anim": aname, "wkey": wkey, "u": u, "yaw": yaw_l, "title": title})
            sched_right.append({"anim": aname, "wkey": wkey, "u": u, "yaw": yaw_r, "title": title})
            labels_txt.append(f"{cur}|{total_frames}|{title}|CLIP {ci+1}/{len(valid)}  {aname.upper()}")
            cur += 1

    labels_path = os.path.join(ZEL_DIR, "zelina_labels.txt")
    with open(labels_path, "w") as fl:
        fl.write("\n".join(labels_txt) + "\n")

    left_bin = os.path.join(ZEL_DIR, "zelina_front.rgb")
    right_bin = os.path.join(ZEL_DIR, "zelina_side.rgb")
    print(f"Rendering {len(valid)} clips ({total_frames} frames, {total_frames/FPS:.1f}s)...")
    rsv.render_batch_for_char(fem, sc_f, miny_f, weapon_map, sched_left, left_bin, "zel_front")
    rsv.render_batch_for_char(fem, sc_f, miny_f, weapon_map, sched_right, right_bin, "zel_side")

    picks = [
        ("unarmed_idle",     0.25),
        ("unarmed_run",      0.35),
        ("skydive_freefall", 0.40),
        ("parachute_hang",   0.40),
        ("pistol_aim_pro",   0.40),
        ("rifle_aim_pro",    0.40),
        ("rifle_fire",       0.40),
        ("rifle_run_pro",    0.35),
        ("crouch_shoot",     0.40),
        ("prone_crawl",      0.40),
        ("katana_ready_pro", 0.35),
        ("katana_slash_pro", 0.45),
        ("medkit_heal",      0.40),
        ("grenade_ready",    0.40),
        ("emote_salute",     0.40),
        ("emote_booyah",     0.40),
    ]
    frame_sz = PW * PH * 3
    cards = []
    with open(left_bin, "rb") as fl:
        for anim_want, u_want in picks:
            bi = next((i for i, it in enumerate(sched_left) if it["anim"] == anim_want and it["u"] >= u_want), None)
            if bi is None:
                continue
            fl.seek(bi * frame_sz)
            cards.append((anim_want.upper(), "ZELINA NAKED BASE", fl.read(frame_sz), (255, 190, 225)))

    audit_png = os.path.join(ART, "zelina_naked_audit.png")
    bus.write_grid_png(audit_png, "ZELINA NAKED BASE - 16 KEYFRAME AUDIT", "ZERO CLOTHES | SOLID TORSO | LOCKED WEAPON GRIPS | MIXAMO LEGS", cards, 4, PW, PH)
    print("Wrote audit PNG:", audit_png)

    out_mp4 = os.path.join(ART, "zelina_naked_all_animations.mp4")
    mp4_bin = os.path.join(B3, "mp4_vp9")
    subprocess.run([mp4_bin, str(PW), str(PH), str(FPS), left_bin, right_bin, labels_path, out_mp4, "FRONT / 3-QUARTER VIEW", "SIDE / GRIP VIEW"], check=True)
    print("DONE MP4:", out_mp4, os.path.getsize(out_mp4))


if __name__ == "__main__":
    main()
