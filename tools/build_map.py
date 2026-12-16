"""Build full Battle Royale map deliverables for Unity, Unreal Engine, and Godot."""

import json
import math
import os
import random
import shutil
import struct
import sys

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_DIR = os.path.dirname(SCRIPT_DIR)
sys.path.insert(0, SCRIPT_DIR)

from png_util import (
    draw_line_rgb,
    draw_text_rgb,
    generate_buildings_atlas_rgb,
    generate_foliage_atlas_rgb,
    write_png,
    write_png_16bit_gray_le,
)
from mesh_builder import (
    Mesh,
    add_boulder,
    add_box,
    add_bridge,
    add_broadleaf_tree,
    add_bush,
    add_cylinder,
    add_dam,
    add_gable_house,
    add_hangar,
    add_lighthouse,
    add_palm_tree,
    add_pine_tree,
    add_steel_truss_bridge,
    add_watchtower,
    build_terrain_mesh,
    build_water_plane,
    render_3d_preview,
    write_glb,
    write_obj_mtl,
)

H_RES = 1025
T_RES = 2048
S_RES = 1024
WORLD_SIZE = 2048.0
HALF_WORLD = 1024.0


def load_hf(path: str) -> list[float]:
    with open(path, "rb") as f:
        data = f.read()
    return list(struct.unpack(f"<{H_RES * H_RES}f", data))


def sample_h(hf: list[float], x: float, z: float) -> float:
    u = max(0.0, min(1.0, (x + HALF_WORLD) / WORLD_SIZE)) * (H_RES - 1)
    v = max(0.0, min(1.0, (z + HALF_WORLD) / WORLD_SIZE)) * (H_RES - 1)
    x0 = min(int(u), H_RES - 1)
    z0 = min(int(v), H_RES - 1)
    x1 = min(x0 + 1, H_RES - 1)
    z1 = min(z0 + 1, H_RES - 1)
    fx, fz = u - x0, v - z0
    h00 = hf[z0 * H_RES + x0]
    h10 = hf[z0 * H_RES + x1]
    h01 = hf[z1 * H_RES + x0]
    h11 = hf[z1 * H_RES + x1]
    return (h00 * (1 - fx) + h10 * fx) * (1 - fz) + (h01 * (1 - fx) + h11 * fx) * fz


def sample_slope(hf: list[float], x: float, z: float) -> float:
    hx = sample_h(hf, x + 3.0, z) - sample_h(hf, x - 3.0, z)
    hz = sample_h(hf, x, z + 3.0) - sample_h(hf, x, z - 3.0)
    return math.hypot(hx, hz) / 6.0


def build_pois_and_bridges(hf: list[float]) -> tuple[list[Mesh], list[dict], list[tuple[float, float, float]]]:
    """Construct all 10 POIs, 5 bridges, and return meshes, POI metadata, and keep-out zones."""
    meshes: list[Mesh] = []
    keepout: list[tuple[float, float, float]] = []

    # 1. Bridges (including 3 Serpent River crossings + Port Coral + Beacon Crag)
    bridges_mesh = Mesh("Bridges", material="atlas")
    bridge_defs = [
        ("North Gorge Bridge", (-305.0, -195.0), (-165.0, -265.0), 11.0, 2.8),
        ("Central Valley Bridge", (-65.0, 35.0), (45.0, -25.0), 12.0, 3.2),
        ("South Delta Bridge", (270.0, 255.0), (185.0, 285.0), 11.0, 2.6),
        ("Port Coral Bridge", (-405.0, 430.0), (-495.0, 535.0), 12.0, 4.0),
        ("Beacon Crag Bridge", (570.0, -430.0), (665.0, -505.0), 10.0, 3.0),
    ]
    bridge_meta = []
    for bname, (ax, az), (bx, bz), bw, brise in bridge_defs:
        ya = max(4.0, sample_h(hf, ax, az) + 0.08)
        yb = max(4.0, sample_h(hf, bx, bz) + 0.08)
        if bname == "Central Valley Bridge":
            add_steel_truss_bridge(bridges_mesh, ax, ya, az, bx, yb, bz, width=12.5, truss_h=7.5)
        else:
            add_bridge(bridges_mesh, ax, ya, az, bx, yb, bz, width=bw, arch_rise=brise)
        bridge_meta.append({
            "name": bname,
            "start": [ax, round(ya, 2), az],
            "end": [bx, round(yb, 2), bz],
        })
        keepout.append((0.5 * (ax + bx), 0.5 * (az + bz), math.hypot(bx - ax, bz - az) * 0.6))
    meshes.append(bridges_mesh)

    # 2. Summit Citadel (+160, -220)
    m_citadel = Mesh("POI_Summit_Citadel", material="atlas")
    cx, cz = 160.0, -220.0
    y = sample_h(hf, cx, cz)
    # Central terraced stone courtyard + observatory + 2 side barracks + watchtower
    add_box(m_citadel, cx, y - 0.5, cz, 44.0, 1.5, 44.0, 0.25, (3, 1))
    add_gable_house(m_citadel, cx, y + 1.0, cz - 10.0, 22.0, 15.0, 8.2, 3.6, 0.25, (3, 1), (2, 0))
    add_cylinder(m_citadel, cx + 14.0, y + 1.0, cz + 12.0, 6.2, 6.2, 9.5, 12, (3, 0))
    add_cylinder(m_citadel, cx + 14.0, y + 10.5, cz + 12.0, 5.8, 1.4, 3.5, 12, (2, 3))
    add_gable_house(m_citadel, cx - 20.0, y, cz + 16.0, 16.5, 12.0, 6.6, 2.8, 0.4, (0, 0), (1, 0))
    add_watchtower(m_citadel, cx - 28.0, sample_h(hf, cx - 28.0, cz - 24.0), cz - 24.0, 0.3)
    # Stone perimeter bastions
    for ox, oz, ang in [(0, 26, 0.25), (26, 0, 1.82), (-26, 2, 1.82)]:
        rx, rz = cx + ox, cz + oz
        add_box(m_citadel, rx, sample_h(hf, rx, rz), rz, 18.0, 2.8, 1.8, ang, (3, 1))
    meshes.append(m_citadel)
    keepout.append((cx, cz, 75.0))

    # 3. Skyline Airfield (+420, -440)
    m_air = Mesh("POI_Skyline_Airfield", material="atlas")
    ax, az = 420.0, -440.0
    ang = -0.61  # Aligned parallel to NE-SW runway
    c, s = math.cos(ang), math.sin(ang)

    def air_pt(lx, lz):
        return (ax + lx * c - lz * s, az + lx * s + lz * c)

    # 2 large arched hangars alongside the runway
    for lx, lz in [(-45.0, -42.0), (20.0, -42.0)]:
        px, pz = air_pt(lx, lz)
        add_hangar(m_air, px, sample_h(hf, px, pz), pz, 28.0, 34.0, 13.0, ang)
    # Control tower + radar dish + fuel depot
    tx, tz = air_pt(-82.0, -38.0)
    ty = sample_h(hf, tx, tz)
    add_box(m_air, tx, ty, tz, 11.0, 12.0, 11.0, ang, (3, 0))
    add_box(m_air, tx, ty + 12.0, tz, 13.0, 4.0, 13.0, ang, (0, 1), top_tile=(2, 0))
    for k in range(3):
        fx, fz = air_pt(72.0 + k * 14.0, -38.0)
        add_cylinder(m_air, fx, sample_h(hf, fx, fz), fz, 4.5, 4.5, 8.0, 10, (2, 3))
    # Shipping containers near tarmac
    for k, tile in enumerate([(1, 1), (2, 1)]):
        kx, kz = air_pt(65.0 + k * 12.0, 36.0)
        add_box(m_air, kx, sample_h(hf, kx, kz), kz, 4.0, 4.0, 10.0, ang + 0.2, tile)
    meshes.append(m_air)
    keepout.append((ax, az, 140.0))

    # 4. Hydro Dam (-350, -350): flat crest road at 18.0m with turbine buildings safely off the highway
    m_dam = Mesh("POI_Hydro_Dam", material="atlas")
    add_dam(m_dam, -415.0, -285.0, -285.0, -415.0, base_y=0.0, top_y=18.0)
    add_box(m_dam, -392.0, sample_h(hf, -392.0, -418.0), -418.0, 22.0, 10.0, 14.0, 0.78, (3, 0))
    add_watchtower(m_dam, -422.0, sample_h(hf, -422.0, -365.0), -365.0, 0.78)
    meshes.append(m_dam)
    keepout.append((-350.0, -350.0, 80.0))

    # 5. Training Yard / Timber Mill (-260, +120) — Flat pad reserved for FF Training Ground GLB
    mx, mz = -260.0, 120.0
    keepout.append((mx, mz, 95.0))

    # 6. Verdant Hollow Town (+40, +320) — Central plaza & watchtower; houses populated with PUBG Erangel GLBs
    m_town = Mesh("POI_Verdant_Hollow", material="atlas")
    vx, vz = 40.0, 320.0
    add_cylinder(m_town, vx, sample_h(hf, vx, vz) - 0.3, vz, 5.0, 4.5, 1.5, 12, (3, 1))
    add_watchtower(m_town, vx - 78.0, sample_h(hf, vx - 78.0, vz - 62.0), vz - 62.0, 0.5)
    meshes.append(m_town)
    keepout.append((vx, vz, 122.0))

    # 7. Port Coral SW Island (-580, +640)
    m_port = Mesh("POI_Port_Coral", material="atlas")
    px0, pz0 = -580.0, 640.0
    # 3 dock warehouses
    for lx, lz, yaw in [(-45, -28, 0.2), (18, -36, -0.1), (-15, 42, 0.05)]:
        px, pz = px0 + lx, pz0 + lz
        add_gable_house(m_port, px, sample_h(hf, px, pz), pz, 22.0, 14.0, 7.5, 2.5, yaw, (0, 1), (2, 0))
    # 10 colorful shipping containers (single and double stacked)
    for idx_c, (lx, lz, yaw, double) in enumerate([
        (-55, 16, 0.1, True), (-42, 16, 0.1, False), (-28, 16, 0.1, True),
        (38, 10, -0.2, True), (50, 12, -0.2, False), (44, 28, 1.35, False),
        (-5, -8, 0.0, True), (8, -8, 0.0, False),
    ]):
        px, pz = px0 + lx, pz0 + lz
        py = sample_h(hf, px, pz)
        tile = (1, 1) if idx_c % 2 == 0 else (2, 1)
        add_box(m_port, px, py, pz, 4.2, 4.0, 11.0, yaw, tile)
        if double:
            alt_tile = (2, 1) if tile == (1, 1) else (1, 1)
            add_box(m_port, px, py + 4.0, pz, 4.2, 4.0, 11.0, yaw, alt_tile)
    # Concrete cargo pier extending NE toward the channel
    add_box(m_port, px0 + 75.0, 2.2, pz0 - 65.0, 16.0, 4.5, 72.0, 0.65, (3, 0), top_tile=(1, 2))
    # Harbor gantry crane
    add_box(m_port, px0 + 68.0, 4.5, pz0 - 58.0, 2.5, 18.0, 2.5, 0.65, (2, 3))
    add_box(m_port, px0 + 68.0, 22.5, pz0 - 58.0, 3.0, 2.0, 24.0, 0.65, (2, 3))
    meshes.append(m_port)
    keepout.append((px0, pz0, 125.0))

    # 8. Ironworks Refinery (-160, +560)
    m_ref = Mesh("POI_Ironworks_Refinery", material="atlas")
    rx0, rz0 = -160.0, 560.0
    # 2 factory halls
    for lx, lz, w, d, h in [(-26, -16, 24, 16, 9.0), (24, 18, 22, 18, 8.5)]:
        px, pz = rx0 + lx, rz0 + lz
        add_gable_house(m_ref, px, sample_h(hf, px, pz), pz, w, d, h, 2.5, 0.15, (0, 1), (2, 3))
    # 4 large storage silos
    for lx, lz in [(26, -24), (44, -24), (26, -6), (44, -6)]:
        px, pz = rx0 + lx, rz0 + lz
        add_cylinder(m_ref, px, sample_h(hf, px, pz), pz, 6.2, 6.2, 13.5, 12, (2, 3))
    add_watchtower(m_ref, rx0 - 44.0, sample_h(hf, rx0 - 44.0, rz0 + 34.0), rz0 + 34.0, 0.2)
    meshes.append(m_ref)
    keepout.append((rx0, rz0, 90.0))

    # 9. Terrace Farms (+520, +40)
    m_farm = Mesh("POI_Terrace_Farms", material="atlas")
    fx0, fz0 = 520.0, 40.0
    for lx, lz, w, d, wh, yaw in [
        (-30, -26, 17, 13, 6.8, 0.2),
        (28, -20, 16, 12, 6.5, -0.3),
        (-18, 30, 19, 14, 7.2, 0.1),
        (32, 28, 16, 12, 6.4, 0.5),
    ]:
        px, pz = fx0 + lx, fz0 + lz
        add_gable_house(m_farm, px, sample_h(hf, px, pz), pz, w, d, wh, 3.4, yaw, (0, 2), (1, 0))
    # 2 farm silos / windmill towers
    for lx, lz in [(-4, -38), (46, -4)]:
        px, pz = fx0 + lx, fz0 + lz
        add_cylinder(m_farm, px, sample_h(hf, px, pz), pz, 3.4, 2.6, 12.0, 10, (3, 3))
    meshes.append(m_farm)
    keepout.append((fx0, fz0, 95.0))

    # 10. Cliffside Ruins (-640, -60)
    m_ruins = Mesh("POI_Cliffside_Ruins", material="atlas")
    cx0, cz0 = -640.0, -60.0
    # Ancient stone abbey walls, bell tower & ruined arches
    add_box(m_ruins, cx0, sample_h(hf, cx0, cz0) - 0.6, cz0, 38.0, 1.2, 38.0, -0.2, (3, 1))
    add_gable_house(m_ruins, cx0 - 10.0, sample_h(hf, cx0 - 10.0, cz0 - 8.0), cz0 - 8.0, 15.0, 11.0, 6.0, 3.5, -0.2, (3, 1), (1, 0))
    add_box(m_ruins, cx0 + 14.0, sample_h(hf, cx0 + 14.0, cz0 - 10.0), cz0 - 10.0, 6.5, 16.0, 6.5, -0.2, (3, 1), top_tile=(2, 0))
    add_box(m_ruins, cx0 + 10.0, sample_h(hf, cx0 + 10.0, cz0 + 14.0), cz0 + 14.0, 18.0, 4.5, 2.0, -0.2, (3, 1))
    add_box(m_ruins, cx0 - 14.0, sample_h(hf, cx0 - 14.0, cz0 + 16.0), cz0 + 16.0, 2.0, 5.0, 14.0, -0.2, (3, 1))
    meshes.append(m_ruins)
    keepout.append((cx0, cz0, 75.0))

    # 11. Beacon Crag NE Island (+740, -560)
    m_beacon = Mesh("POI_Beacon_Crag", material="atlas")
    bx0, bz0 = 740.0, -560.0
    add_lighthouse(m_beacon, bx0 + 18.0, sample_h(hf, bx0 + 18.0, bz0 - 14.0), bz0 - 14.0)
    add_gable_house(m_beacon, bx0 - 20.0, sample_h(hf, bx0 - 20.0, bz0 + 14.0), bz0 + 14.0, 17.5, 13.0, 6.8, 3.0, 0.5, (3, 3), (2, 0))
    add_box(m_beacon, bx0 - 4.0, sample_h(hf, bx0 - 4.0, bz0 + 28.0), bz0 + 28.0, 12.0, 0.5, 12.0, 0.0, (1, 2))
    meshes.append(m_beacon)
    keepout.append((bx0, bz0, 75.0))

    poi_meta = [
        {"id": 1, "name": "Summit Citadel", "type": "Fortress / High Ground", "loot_tier": "High", "position": [160.0, round(sample_h(hf, 160.0, -220.0), 2), -220.0]},
        {"id": 2, "name": "Skyline Airfield", "type": "Airfield / Hangars", "loot_tier": "High", "position": [420.0, round(sample_h(hf, 420.0, -440.0), 2), -440.0]},
        {"id": 3, "name": "Hydro Dam", "type": "Infrastructure / Gorge", "loot_tier": "Medium-High", "position": [-350.0, round(sample_h(hf, -350.0, -350.0), 2), -350.0]},
        {"id": 4, "name": "Training Yard", "type": "Free Fire Training Ground", "loot_tier": "High", "position": [-260.0, round(sample_h(hf, -260.0, 120.0), 2), 120.0]},
        {"id": 5, "name": "Verdant Hollow", "type": "Main Town", "loot_tier": "High", "position": [40.0, round(sample_h(hf, 40.0, 320.0), 2), 320.0]},
        {"id": 6, "name": "Port Coral", "type": "Harbor Island", "loot_tier": "High", "position": [-580.0, round(sample_h(hf, -580.0, 640.0), 2), 640.0]},
        {"id": 7, "name": "Ironworks Refinery", "type": "Industrial Plant", "loot_tier": "Medium-High", "position": [-160.0, round(sample_h(hf, -160.0, 560.0), 2), 560.0]},
        {"id": 8, "name": "Terrace Farms", "type": "Agricultural Slopes", "loot_tier": "Medium", "position": [520.0, round(sample_h(hf, 520.0, 40.0), 2), 40.0]},
        {"id": 9, "name": "Cliffside Ruins", "type": "Coastal Ruins", "loot_tier": "Medium", "position": [-640.0, round(sample_h(hf, -640.0, -60.0), 2), -60.0]},
        {"id": 10, "name": "Beacon Crag", "type": "Lighthouse Outpost", "loot_tier": "Medium-High", "position": [740.0, round(sample_h(hf, 740.0, -560.0), 2), -560.0]},
    ]
    return meshes, poi_meta, keepout


def build_environment_props(
    hf: list[float], splat_rgba: bytes, keepout: list[tuple[float, float, float]]
) -> tuple[Mesh, list[Mesh], list[tuple[float, float, float, float, float, int]]]:
    """Scatter 180 boulders and 2,600 trees/bushes on valid non-road/non-water terrain."""
    rng = random.Random(2026)
    m_rocks = Mesh("Environment_Boulders", material="atlas")
    m_pines = Mesh("Foliage_Pine_Trees", material="foliage")
    m_broad = Mesh("Foliage_Broadleaf_Trees", material="foliage")

    def is_road(x: float, z: float) -> bool:
        px = int(max(0, min(S_RES - 1, ((x + HALF_WORLD) / WORLD_SIZE) * (S_RES - 1))))
        py = int(max(0, min(S_RES - 1, ((z + HALF_WORLD) / WORLD_SIZE) * (S_RES - 1))))
        road_w = splat_rgba[(py * S_RES + px) * 4 + 3]
        return road_w > 12

    def in_keepout(x: float, z: float, extra: float = 0.0) -> bool:
        for kx, kz, kr in keepout:
            if math.hypot(x - kx, z - kz) < kr + extra:
                return True
        if math.hypot((x + 485.0) / 138.0, (z + 475.0) / 128.0) < 1.0:
            return True
        return False

    # Generate 4,000 instanced realistic trees, bushes & Sketchfab PBR rocks
    foliage_instances: list[tuple[float, float, float, float, float, int]] = []
    rock_inst_count = 0
    attempts = 0
    while rock_inst_count < 450 and attempts < 14000:
        attempts += 1
        x = rng.uniform(-890.0, 890.0)
        z = rng.uniform(-850.0, 850.0)
        h = sample_h(hf, x, z)
        if h < 1.8 or is_road(x, z) or in_keepout(x, z, 14.0):
            continue
        slope = sample_slope(hf, x, z)
        if slope > 0.22 or rng.random() < 0.45:
            sc = rng.uniform(0.65, 1.55)
            yaw = rng.uniform(0.0, 6.28318)
            ftype = 4 if (rock_inst_count % 2 == 0) else 5
            foliage_instances.append((x, h - 0.35, z, sc, yaw, ftype))
            if rock_inst_count < 160:
                rx = rng.uniform(2.8, 5.5)
                ry = rng.uniform(2.0, 4.0)
                rz = rng.uniform(2.8, 5.5)
                add_boulder(m_rocks, x, h - 1.1, z, rx, ry, rz, 1000 + rock_inst_count)
            rock_inst_count += 1

    pine_count = 0
    broad_count = 0
    palm_count = 0
    bush_count = 0
    attempts = 0
    while (pine_count + broad_count + palm_count + bush_count) < 3550 and attempts < 68000:
        attempts += 1
        x = rng.uniform(-900.0, 900.0)
        z = rng.uniform(-860.0, 860.0)
        h = sample_h(hf, x, z)
        if h < 2.8 or h > 84.0 or is_road(x, z) or in_keepout(x, z, 14.0):
            continue
        slope = sample_slope(hf, x, z)
        if slope > 0.55:
            continue
        yaw = rng.uniform(0.0, 6.28318)
        if h < 10.5 and palm_count < 400:
            sc = rng.uniform(0.95, 1.45)
            foliage_instances.append((x, h - 0.35, z, sc, yaw, 3))
            palm_count += 1
        elif h > 22.0 and pine_count < 1100:
            sc = rng.uniform(0.85, 1.45)
            foliage_instances.append((x, h - 0.35, z, sc, yaw, 0))
            if pine_count < 220:
                add_pine_tree(m_pines, x, h - 0.35, z, sc, 5000 + pine_count)
            pine_count += 1
        elif h >= 5.0 and broad_count < 1250:
            sc = rng.uniform(0.95, 1.55)
            foliage_instances.append((x, h - 0.35, z, sc, yaw, 1))
            if broad_count < 220:
                add_broadleaf_tree(m_broad, x, h - 0.35, z, sc, 8000 + broad_count)
            broad_count += 1
        elif h >= 3.5 and bush_count < 800:
            sc = rng.uniform(0.85, 1.45)
            foliage_instances.append((x, h - 0.25, z, sc, yaw, 2))
            bush_count += 1

    print(f"Placed {rock_inst_count} PBR rocks, {pine_count} pine, {broad_count} broadleaf, {palm_count} palms, {bush_count} bushes ({len(foliage_instances)} instanced!).")
    return m_rocks, [m_pines, m_broad], foliage_instances


def build_tactical_minimap(shade_rgb: bytearray, poi_meta: list[dict], bridge_meta: list[dict]) -> bytearray:
    """Create 2048x2048 tactical minimap with A1-H8 grid, POI labels, and bridge markers."""
    mm = bytearray(shade_rgb)
    # Draw subtle 8x8 tactical grid (256px intervals -> 256m per square)
    grid_col = (210, 230, 240)
    for k in range(1, 8):
        pos = k * 256
        # Vertical & horizontal thin dashed lines
        for p in range(0, T_RES, 12):
            for d in range(6):
                if p + d < T_RES:
                    iv = ((p + d) * T_RES + pos) * 3
                    ih = (pos * T_RES + (p + d)) * 3
                    for i in (iv, ih):
                        mm[i] = int(mm[i] * 0.65 + grid_col[0] * 0.35)
                        mm[i + 1] = int(mm[i + 1] * 0.65 + grid_col[1] * 0.35)
                        mm[i + 2] = int(mm[i + 2] * 0.65 + grid_col[2] * 0.35)

    # Grid labels A..H and 1..8
    for k in range(8):
        draw_text_rgb(mm, T_RES, T_RES, k * 256 + 128, 28, chr(65 + k), scale=4, fg=(235, 245, 255))
        draw_text_rgb(mm, T_RES, T_RES, 28, k * 256 + 128, str(k + 1), scale=4, fg=(235, 245, 255))

    # Draw bridge bars
    for br in bridge_meta:
        ax, _, az = br["start"]
        bx, _, bz = br["end"]
        px0 = ((ax + HALF_WORLD) / WORLD_SIZE) * (T_RES - 1)
        py0 = ((az + HALF_WORLD) / WORLD_SIZE) * (T_RES - 1)
        px1 = ((bx + HALF_WORLD) / WORLD_SIZE) * (T_RES - 1)
        py1 = ((bz + HALF_WORLD) / WORLD_SIZE) * (T_RES - 1)
        draw_line_rgb(mm, T_RES, T_RES, px0, py0, px1, py1, 7, (240, 200, 90))

    # Draw POI labels & markers
    for poi in poi_meta:
        wx, _, wz = poi["position"]
        px = int(((wx + HALF_WORLD) / WORLD_SIZE) * (T_RES - 1))
        py = int(((wz + HALF_WORLD) / WORLD_SIZE) * (T_RES - 1))
        draw_text_rgb(mm, T_RES, T_RES, px, py - 14, poi["name"], scale=4, fg=(255, 244, 185))
        draw_text_rgb(mm, T_RES, T_RES, px, py + 20, f"({poi['loot_tier']})", scale=2, fg=(180, 240, 255))

    return mm


def export_standalone_prefabs(prefab_dir: str, atlas_png_bytes: bytes, foliage_png_bytes: bytes) -> list[str]:
    """Export clean origin-centered modular Battle Royale prefabs as .glb."""
    os.makedirs(prefab_dir, exist_ok=True)
    mats = [{
        "name": "atlas",
        "gltf": {
            "name": "ModularPropsMat",
            "pbrMetallicRoughness": {
                "baseColorTexture": {"index": 0},
                "metallicFactor": 0.08,
                "roughnessFactor": 0.78,
            },
        },
    }]
    fol_mats = [{
        "name": "foliage",
        "gltf": {
            "name": "FoliageAtlasMat",
            "pbrMetallicRoughness": {
                "baseColorTexture": {"index": 0},
                "metallicFactor": 0.0,
                "roughnessFactor": 0.88,
            },
            "doubleSided": True,
        },
    }]

    def save_single(fname: str, mesh: Mesh) -> str:
        p = os.path.join(prefab_dir, fname)
        if mesh.material == "foliage":
            write_glb(p, [mesh], fol_mats, [foliage_png_bytes])
        else:
            write_glb(p, [mesh], mats, [atlas_png_bytes])
        return fname

    created = []
    m = Mesh("House_2Story", "atlas")
    add_gable_house(m, 0, 0, 0, 12.0, 10.0, 7.5, 2.8, 0.0, (0, 0), (1, 0))
    created.append(save_single("house_2story.glb", m))

    m = Mesh("House_1Story", "atlas")
    add_gable_house(m, 0, 0, 0, 11.0, 9.0, 4.5, 2.4, 0.0, (3, 3), (2, 0))
    created.append(save_single("house_1story.glb", m))

    m = Mesh("Hangar", "atlas")
    add_hangar(m, 0, 0, 0, 26.0, 32.0, 12.5, 0.0)
    created.append(save_single("hangar.glb", m))

    m = Mesh("Warehouse", "atlas")
    add_gable_house(m, 0, 0, 0, 20.0, 14.0, 7.5, 2.5, 0.0, (0, 1), (2, 0))
    created.append(save_single("warehouse.glb", m))

    m = Mesh("Watchtower", "atlas")
    add_watchtower(m, 0, 0, 0, 0.0)
    created.append(save_single("watchtower.glb", m))

    m = Mesh("Lighthouse", "atlas")
    add_lighthouse(m, 0, 0, 0)
    created.append(save_single("lighthouse.glb", m))

    m = Mesh("Storage_Silo", "atlas")
    add_cylinder(m, 0, 0, 0, 6.0, 6.0, 13.5, 14, (2, 3))
    created.append(save_single("storage_silo.glb", m))

    m = Mesh("Shipping_Container", "atlas")
    add_box(m, 0, 0, 0, 4.2, 4.0, 11.0, 0.0, (1, 1))
    created.append(save_single("shipping_container.glb", m))

    m = Mesh("Stone_Bridge", "atlas")
    add_bridge(m, 0, 4.0, -45.0, 0, 4.0, 45.0, width=11.0, arch_rise=2.5)
    created.append(save_single("stone_bridge.glb", m))

    m = Mesh("Pine_Tree", "foliage")
    add_pine_tree(m, 0, 0, 0, 1.0, 77)
    created.append(save_single("pine_tree.glb", m))

    m = Mesh("Broadleaf_Tree", "foliage")
    add_broadleaf_tree(m, 0, 0, 0, 1.0, 88)
    created.append(save_single("broadleaf_tree.glb", m))

    m = Mesh("Tropical_Bush", "foliage")
    add_bush(m, 0, 0, 0, 1.0, 91)
    created.append(save_single("tropical_bush.glb", m))

    m = Mesh("Palm_Tree", "foliage")
    add_palm_tree(m, 0, 0, 0, 1.0, 95)
    created.append(save_single("palm_tree.glb", m))

    m = Mesh("Boulder_Cluster", "atlas")
    add_boulder(m, 0, 0, 0, 4.2, 3.0, 3.8, 99)
    add_boulder(m, 3.2, 0, 2.0, 2.4, 1.8, 2.2, 100)
    created.append(save_single("boulder_cluster.glb", m))

    return created


def main() -> None:
    if len(sys.argv) < 2:
        print("Usage: build_map.py <raw_dir>")
        sys.exit(1)
    raw_dir = sys.argv[1]

    for sub in ("heightmaps", "textures", "models", "models/prefabs", "config", "previews"):
        os.makedirs(os.path.join(PROJECT_DIR, sub), exist_ok=True)

    hf = load_hf(os.path.join(raw_dir, "heightmap_1025.f32"))
    with open(os.path.join(raw_dir, "heightmap_1025.r16"), "rb") as f:
        r16_bytes = f.read()
    with open(os.path.join(raw_dir, "splat_1024.rgba"), "rb") as f:
        splat_bytes = f.read()
    with open(os.path.join(raw_dir, "albedo_2048.rgb"), "rb") as f:
        albedo_bytes = f.read()
    with open(os.path.join(raw_dir, "normal_2048.rgb"), "rb") as f:
        normal_bytes = f.read()
    with open(os.path.join(raw_dir, "shade_2048.rgb"), "rb") as f:
        shade_bytes = bytearray(f.read())

    print("1. Writing Heightmaps & Splatmap...")
    shutil.copyfile(
        os.path.join(raw_dir, "heightmap_1025.r16"),
        os.path.join(PROJECT_DIR, "heightmaps", "terrain_heightmap_1025_16bit.r16"),
    )
    write_png_16bit_gray_le(
        os.path.join(PROJECT_DIR, "heightmaps", "terrain_heightmap_1025_16bit.png"),
        H_RES,
        H_RES,
        r16_bytes,
    )
    # 8-bit 1024x1024 heightmap preview/fallback
    u16_vals = memoryview(r16_bytes).cast("H")
    h8 = bytearray(S_RES * S_RES)
    for y in range(S_RES):
        row = y * H_RES
        dst = y * S_RES
        for x in range(S_RES):
            h8[dst + x] = u16_vals[row + x] >> 8
    write_png(os.path.join(PROJECT_DIR, "heightmaps", "terrain_heightmap_1024_8bit.png"), S_RES, S_RES, 8, 0, bytes(h8))
    write_png(os.path.join(PROJECT_DIR, "textures", "terrain_splatmap_rgba_1024.png"), S_RES, S_RES, 8, 6, splat_bytes)

    print("2. Writing Terrain Albedo, Normal, Building & Foliage Atlas PNGs...")
    albedo_png_path = os.path.join(PROJECT_DIR, "textures", "terrain_albedo_2048.png")
    normal_png_path = os.path.join(PROJECT_DIR, "textures", "terrain_normal_2048.png")
    atlas_png_path = os.path.join(PROJECT_DIR, "textures", "buildings_atlas_1024.png")
    foliage_png_path = os.path.join(PROJECT_DIR, "textures", "foliage_atlas_1024.png")

    write_png(albedo_png_path, T_RES, T_RES, 8, 2, albedo_bytes)
    write_png(normal_png_path, T_RES, T_RES, 8, 2, normal_bytes)
    atlas_rgb = generate_buildings_atlas_rgb(1024)
    write_png(atlas_png_path, 1024, 1024, 8, 2, bytes(atlas_rgb))
    foliage_rgb = generate_foliage_atlas_rgb(1024)
    write_png(foliage_png_path, 1024, 1024, 8, 2, bytes(foliage_rgb))

    print("3. Building 3D Terrain, Water, POIs, Bridges & Foliage...")
    terrain_mesh = build_terrain_mesh(hf, H_RES, grid_res=320, world_size=WORLD_SIZE)
    ocean_mesh = build_water_plane("Ocean_Water", 0.0, 0.0, WORLD_SIZE, WORLD_SIZE, 0.0, "ocean")
    reservoir_mesh = build_water_plane("Reservoir_Water", -485.0, -475.0, 290.0, 270.0, 14.0, "reservoir")

    poi_meshes, poi_meta, keepout = build_pois_and_bridges(hf)
    rocks_mesh, preview_trees, foliage_instances = build_environment_props(hf, splat_bytes, keepout)
    # Godot loads high-detail Sketchfab PBR rocks via MultiMeshInstance3D, so omit blocky m_rocks from Godot GLB
    godot_meshes = [terrain_mesh, ocean_mesh, reservoir_mesh] + poi_meshes
    all_meshes = godot_meshes + [rocks_mesh] + preview_trees

    print("4. Writing Tactical Minimap & Top-down Shaded Preview...")
    write_png(os.path.join(PROJECT_DIR, "previews", "preview_topdown_shaded.png"), T_RES, T_RES, 8, 2, bytes(shade_bytes))
    bridge_meta = [
        {"name": "North Gorge Bridge", "start": [-305.0, 0, -195.0], "end": [-165.0, 0, -265.0]},
        {"name": "Central Valley Bridge", "start": [-65.0, 0, 35.0], "end": [45.0, 0, -25.0]},
        {"name": "South Delta Bridge", "start": [270.0, 0, 255.0], "end": [185.0, 0, 285.0]},
        {"name": "Port Coral Bridge", "start": [-405.0, 0, 430.0], "end": [-495.0, 0, 535.0]},
        {"name": "Beacon Crag Bridge", "start": [570.0, 0, -430.0], "end": [665.0, 0, -505.0]},
    ]
    minimap_rgb = build_tactical_minimap(shade_bytes, poi_meta, bridge_meta)
    write_png(os.path.join(PROJECT_DIR, "textures", "minimap_tactical_2048.png"), T_RES, T_RES, 8, 2, bytes(minimap_rgb))

    print("5. Exporting Full Map .GLB (embedded PBR textures) & .OBJ/.MTL...")
    with open(albedo_png_path, "rb") as f:
        albedo_png_bytes = f.read()
    with open(normal_png_path, "rb") as f:
        normal_png_bytes = f.read()
    with open(atlas_png_path, "rb") as f:
        atlas_png_bytes = f.read()
    with open(foliage_png_path, "rb") as f:
        foliage_png_bytes = f.read()

    materials_spec = [
        {
            "name": "terrain",
            "gltf": {
                "name": "TerrainMat",
                "pbrMetallicRoughness": {
                    "baseColorTexture": {"index": 0},
                    "metallicFactor": 0.0,
                    "roughnessFactor": 0.98,
                },
                "normalTexture": {"index": 1, "scale": 1.0},
            },
        },
        {
            "name": "atlas",
            "gltf": {
                "name": "StructuresAtlasMat",
                "pbrMetallicRoughness": {
                    "baseColorTexture": {"index": 2},
                    "metallicFactor": 0.08,
                    "roughnessFactor": 0.78,
                },
            },
        },
        {
            "name": "ocean",
            "gltf": {
                "name": "OceanWaterMat",
                "pbrMetallicRoughness": {
                    "baseColorFactor": [0.04, 0.34, 0.45, 0.86],
                    "metallicFactor": 0.05,
                    "roughnessFactor": 0.14,
                },
                "alphaMode": "BLEND",
                "doubleSided": True,
            },
        },
        {
            "name": "reservoir",
            "gltf": {
                "name": "ReservoirWaterMat",
                "pbrMetallicRoughness": {
                    "baseColorFactor": [0.06, 0.42, 0.52, 0.88],
                    "metallicFactor": 0.05,
                    "roughnessFactor": 0.16,
                },
                "alphaMode": "BLEND",
                "doubleSided": True,
            },
        },
        {
            "name": "foliage",
            "gltf": {
                "name": "FoliageAtlasMat",
                "pbrMetallicRoughness": {
                    "baseColorTexture": {"index": 3},
                    "metallicFactor": 0.0,
                    "roughnessFactor": 0.88,
                },
                "doubleSided": True,
            },
        },
    ]

    glb_path = os.path.join(PROJECT_DIR, "models", "verdant_ridge_full_map.glb")
    write_glb(glb_path, all_meshes, materials_spec, [albedo_png_bytes, normal_png_bytes, atlas_png_bytes, foliage_png_bytes])

    godot_assets = os.path.join(PROJECT_DIR, "godot_project", "assets")
    os.makedirs(godot_assets, exist_ok=True)
    # Godot uses MultiMeshInstance3D for 3000 trees so its GLB excludes baked preview trees
    write_glb(os.path.join(godot_assets, "verdant_ridge_full_map.glb"), godot_meshes, materials_spec, [albedo_png_bytes, normal_png_bytes, atlas_png_bytes, foliage_png_bytes])

    shutil.copyfile(
        os.path.join(raw_dir, "terrain_collision_257.f32"),
        os.path.join(godot_assets, "terrain_collision_257.f32"),
    )
    shutil.copyfile(
        os.path.join(PROJECT_DIR, "textures", "minimap_tactical_2048.png"),
        os.path.join(godot_assets, "minimap_tactical_2048.png"),
    )
    fol_path = os.path.join(godot_assets, "foliage_instances.bin")
    with open(fol_path, "wb") as ff:
        ff.write(struct.pack("<I", len(foliage_instances)))
        for x, y, z, sc, yaw, ft in foliage_instances:
            ff.write(struct.pack("<5fi", x, y, z, sc, yaw, ft))

    obj_path = os.path.join(PROJECT_DIR, "models", "verdant_ridge_full_map.obj")
    mtl_path = os.path.join(PROJECT_DIR, "models", "verdant_ridge_full_map.mtl")
    write_obj_mtl(obj_path, mtl_path, all_meshes, "../textures/terrain_albedo_2048.png", "../textures/buildings_atlas_1024.png")

    print("6. Exporting Standalone Modular Prefabs (.glb)...")
    prefabs = export_standalone_prefabs(os.path.join(PROJECT_DIR, "models", "prefabs"), atlas_png_bytes, foliage_png_bytes)
    for tree_glb in ("pine_tree.glb", "broadleaf_tree.glb", "tropical_bush.glb", "palm_tree.glb"):
        shutil.copyfile(
            os.path.join(PROJECT_DIR, "models", "prefabs", tree_glb),
            os.path.join(godot_assets, tree_glb),
        )

    print("7. Rendering 3D Isometric/Perspective Preview...")
    iso_rgb = render_3d_preview(1280, 800, all_meshes, albedo_bytes, T_RES, atlas_rgb, 1024)
    write_png(os.path.join(PROJECT_DIR, "previews", "preview_isometric_3d.png"), 1280, 800, 8, 2, bytes(iso_rgb))

    print("8. Writing Config Metadata...")
    meta = {
        "map_name": "Verdant Ridge Archipelago",
        "world_size_meters": [2048.0, 2048.0],
        "bounds_xz": [-1024.0, 1024.0],
        "height_range_meters": [-18.0, 120.0],
        "height_total_span_meters": 138.0,
        "sea_level_meters": 0.0,
        "reservoir_water_level_meters": 14.0,
        "heightmap_resolution": [H_RES, H_RES],
        "splatmap_channels": {"R": "Grass/Meadow", "G": "Rock/Cliff", "B": "Sand/Shore", "A": "Asphalt Road"},
        "pois": poi_meta,
        "bridges": bridge_meta,
        "prefabs": prefabs,
    }
    with open(os.path.join(PROJECT_DIR, "config", "map_metadata.json"), "w", encoding="utf-8") as f:
        json.dump(meta, f, indent=2)

    print("Build completed successfully!")


if __name__ == "__main__":
    main()
