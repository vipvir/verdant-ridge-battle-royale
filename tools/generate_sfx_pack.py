#!/usr/bin/env python3
"""
Generate 16 crisp 16-bit PCM WAV SFX + seamless Lobby BGM in `godot_project/assets/audio/`.
100% pure-Python procedural synthesis (22050 Hz, mono, zero external deps).
"""
import math
import os
import random
import struct
import wave

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT_DIR = os.path.join(ROOT, "godot_project", "assets", "audio")
SR = 22050


def write_wav(name, samples):
    os.makedirs(OUT_DIR, exist_ok=True)
    p = os.path.join(OUT_DIR, f"{name}.wav")
    mx = max((abs(s) for s in samples), default=1.0)
    scale = 31000.0 / max(1.0, mx)
    pcm = bytearray(len(samples) * 2)
    for i, s in enumerate(samples):
        v = max(-32767, min(32767, int(s * scale)))
        struct.pack_into("<h", pcm, i * 2, v)
    with wave.open(p, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(bytes(pcm))
    print(f"Wrote {name}.wav ({len(pcm)//1024} KB, {len(samples)/SR:.2f}s)")


def gen_gunshot(dur, pitch0, pitch1, snap_freq, noise_amt, body_dec, tail_dec):
    n = int(SR * dur)
    rng = random.Random(int(pitch0 * 100))
    lp = 0.0
    out = []
    phase = 0.0
    for i in range(n):
        t = i / SR
        # Fast pitch drop thump + filtered noise burst
        f = pitch1 + (pitch0 - pitch1) * math.exp(-t * 48.0)
        phase += 2.0 * math.pi * f / SR
        body = math.sin(phase) * math.exp(-t * body_dec)
        crack = math.sin(2.0 * math.pi * snap_freq * t) * math.exp(-t * 95.0) * 0.7
        nz = rng.uniform(-1.0, 1.0)
        alpha = max(0.06, min(0.85, 0.75 * math.exp(-t * (tail_dec * 0.35))))
        lp = lp + alpha * (nz - lp)
        noise_part = lp * noise_amt * math.exp(-t * tail_dec)
        env = min(1.0, t / 0.002)
        s = math.tanh((body * 1.15 + crack + noise_part) * 1.45) * env
        out.append(s)
    return out


def main():
    rng = random.Random(42)

    # 1-6. Weapon fire sounds per Free Fire category
    write_wav("fire_ar",       gen_gunshot(0.18, 340, 82, 1650, 1.35, 22.0, 17.0))
    write_wav("fire_smg",      gen_gunshot(0.11, 480, 125, 2200, 1.10, 32.0, 26.0))
    write_wav("fire_shotgun",  gen_gunshot(0.36, 220, 48, 1250, 1.75, 11.0, 9.5))
    write_wav("fire_sniper",   gen_gunshot(0.48, 290, 56, 2600, 1.65, 9.0, 7.2))
    write_wav("fire_pistol",   gen_gunshot(0.15, 420, 105, 1950, 1.15, 26.0, 20.0))
    write_wav("fire_launcher", gen_gunshot(0.38, 150, 38, 620,  1.25, 8.5, 8.0))

    # 7. Reload metallic click + slide rack
    n = int(SR * 0.42)
    rel = []
    for i in range(n):
        t = i / SR
        s = 0.0
        for tc, f0, bw in [(0.02, 1450, 75), (0.19, 980, 65), (0.28, 1850, 55)]:
            dt = t - tc
            if dt >= 0:
                s += (math.sin(2*math.pi*f0*dt) + 0.5*rng.uniform(-1,1)) * math.exp(-dt * bw) * 0.65
        rel.append(math.tanh(s))
    write_wav("reload", rel)

    # 8. Katana blade whoosh
    n = int(SR * 0.22)
    kat = []
    lp = 0.0
    for i in range(n):
        t = i / SR
        u = t / 0.22
        env = math.sin(math.pi * u) ** 1.3
        nz = rng.uniform(-1.0, 1.0)
        lp = lp + (0.12 + 0.35 * math.sin(math.pi * u)) * (nz - lp)
        ring = math.sin(2 * math.pi * (1600 - 900 * u) * t) * 0.16
        kat.append((lp * 0.9 + ring) * env)
    write_wav("katana_swing", kat)

    # 9. Free Fire hit marker snap
    n = int(SR * 0.065)
    write_wav("hit_marker", [
        (math.sin(2*math.pi*(1850 - 700*(i/n))*(i/SR)) + 0.35*rng.uniform(-1,1)) * math.exp(-(i/SR)*68.0)
        for i in range(n)
    ])

    # 10. Headshot metallic helmet ding!
    n = int(SR * 0.18)
    write_wav("headshot", [
        (0.7*math.sin(2*math.pi*2680*(i/SR)) + 0.4*math.sin(2*math.pi*4020*(i/SR)) + 0.3*rng.uniform(-1,1)*math.exp(-(i/SR)*80))
        * math.exp(-(i/SR)*22.0) * min(1.0, (i/SR)/0.002)
        for i in range(n)
    ])

    # 11. Explosion boom + crackle
    n = int(SR * 0.72)
    lp = 0.0
    exp = []
    ph = 0.0
    for i in range(n):
        t = i / SR
        f = 34.0 + 135.0 * math.exp(-t * 14.0)
        ph += 2.0 * math.pi * f / SR
        nz = rng.uniform(-1.0, 1.0)
        lp = lp + 0.16 * (nz - lp)
        exp.append(math.tanh((math.sin(ph)*1.2*math.exp(-t*4.5) + lp*1.4*math.exp(-t*5.2)) * 1.4))
    write_wav("explosion", exp)

    # 12. Medkit / Drink heal chime
    n = int(SR * 0.42)
    write_wav("heal", [
        (0.55*math.sin(2*math.pi*(520 + 440*(i/n))*(i/SR)) + 0.30*math.sin(2*math.pi*(780 + 660*(i/n))*(i/SR)))
        * math.sin(math.pi * (i/n))
        for i in range(n)
    ])

    # 13. Gloo wall sci-fi deploy pulse
    n = int(SR * 0.25)
    write_wav("gloo_wall", [
        (math.sin(2*math.pi*(220 + 520*math.exp(-(i/SR)*18.0))*(i/SR)) * 0.7 + 0.35*math.sin(2*math.pi*960*(i/SR)))
        * math.exp(-(i/SR)*14.0)
        for i in range(n)
    ])

    # 14. Footstep turf thud
    n = int(SR * 0.075)
    lp = 0.0
    ft = []
    for i in range(n):
        t = i / SR
        lp = lp + 0.22 * (rng.uniform(-1, 1) - lp)
        th = math.sin(2*math.pi*(115 - 55*(i/n))*t) * 0.7
        ft.append((th + lp * 0.65) * math.exp(-t * 48.0) * min(1.0, t / 0.004))
    write_wav("footstep", ft)

    # 15. UI click
    n = int(SR * 0.04)
    write_wav("ui_click", [
        math.sin(2*math.pi*(1320 - 420*(i/n))*(i/SR)) * math.exp(-(i/SR)*95.0)
        for i in range(n)
    ])

    # 16. Seamless 8-second Tactical Battle Royale Lobby Theme loop (120 BPM = 0.5s/beat -> 16 beats = 8.0s)
    dur = 8.0
    n = int(SR * dur)
    bgm = []
    chords = [(110.0, 164.81, 220.0), (98.0, 146.83, 196.0), (87.31, 130.81, 174.61), (98.0, 146.83, 196.0)]
    for i in range(n):
        t = i / SR
        bar = int(t / 2.0) % 4
        beat_t = t % 0.5
        sub_t = t % 0.25
        c = chords[bar]
        # Warm pulsing sub-bass + atmospheric minor pad + soft kick/hat groove
        bass = math.sin(2*math.pi*(c[0]*0.5)*t) * (0.30 + 0.22 * math.exp(-sub_t * 10.0))
        pad = 0.14 * (math.sin(2*math.pi*c[1]*t) + 0.7*math.sin(2*math.pi*c[2]*t))
        # Tactile electronic kick on each beat
        kick = math.sin(2*math.pi*(48.0 + 90.0*math.exp(-beat_t*28.0))*beat_t) * math.exp(-beat_t * 16.0) * 0.34
        # Soft hi-hat tick on off-beat
        hat = rng.uniform(-1, 1) * math.exp(-abs(beat_t - 0.25) * 65.0) * 0.06 if beat_t > 0.23 else 0.0
        # Subtle seamless loop crossfade window at very start/end (15ms)
        fade = 1.0
        if t < 0.02: fade = t / 0.02
        elif t > dur - 0.02: fade = (dur - t) / 0.02
        bgm.append((bass + pad + kick + hat) * fade * 0.65)
    write_wav("lobby_theme", bgm)


if __name__ == "__main__":
    main()
