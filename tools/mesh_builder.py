"""3D mesh builders, glTF 2.0 (.glb) / OBJ+MTL exporters, and 3D preview rasterizer."""

import json
import math
import os
import random
import struct


def _v_sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def _v_cross(a, b):
    return (
        a[1] * b[2] - a[2] * b[1],
        a[2] * b[0] - a[0] * b[2],
        a[0] * b[1] - a[1] * b[0],
    )


def _v_norm(v):
    l = math.sqrt(v[0] * v[0] + v[1] * v[1] + v[2] * v[2])
    if l < 1e-12:
        return (0.0, 1.0, 0.0)
    return (v[0] / l, v[1] / l, v[2] / l)


def _rot_y(x: float, z: float, yaw: float) -> tuple[float, float]:
    c = math.cos(yaw)
    s = math.sin(yaw)
    return (x * c - z * s, x * s + z * c)


def tile_uv(tx: int, ty: int, u: float, v: float) -> tuple[float, float]:
    """Map local [0,1] UV into tile (tx, ty) of a 4x4 atlas (glTF top-left origin)."""
    pad = 0.008
    uu = pad + max(0.0, min(1.0, u)) * (1.0 - 2.0 * pad)
    vv = pad + max(0.0, min(1.0, v)) * (1.0 - 2.0 * pad)
    return ((tx + uu) * 0.25, (ty + vv) * 0.25)


def foliage_uv(qx: int, qy: int, u: float, v: float) -> tuple[float, float]:
    """Map local [0,1] UV into quadrant (qx, qy) of a 2x2 foliage atlas."""
    pad = 0.01
    uu = pad + max(0.0, min(1.0, u)) * (1.0 - 2.0 * pad)
    vv = pad + max(0.0, min(1.0, v)) * (1.0 - 2.0 * pad)
    return ((qx + uu) * 0.5, (qy + vv) * 0.5)


class Mesh:
    """Triangle mesh storing positions, normals, glTF UVs, and triangle indices."""

    def __init__(self, name: str, material: str = "atlas"):
        self.name = name
        self.material = material
        self.pos: list[float] = []
        self.norm: list[float] = []
        self.uv: list[float] = []
        self.idx: list[int] = []

    def vertex_count(self) -> int:
        return len(self.pos) // 3

    def add_vert(self, p: tuple[float, float, float], n: tuple[float, float, float], uv: tuple[float, float]) -> int:
        i = self.vertex_count()
        self.pos.extend(p)
        self.norm.extend(n)
        self.uv.extend(uv)
        return i

    def add_tri_flat(self, p0, p1, p2, uv0, uv1, uv2) -> None:
        n = _v_norm(_v_cross(_v_sub(p1, p0), _v_sub(p2, p0)))
        i0 = self.add_vert(p0, n, uv0)
        i1 = self.add_vert(p1, n, uv1)
        i2 = self.add_vert(p2, n, uv2)
        self.idx.extend((i0, i1, i2))

    def add_quad_flat(self, p0, p1, p2, p3, uv0, uv1, uv2, uv3) -> None:
        """Add CCW quad (p0->p1->p2->p3)."""
        self.add_tri_flat(p0, p1, p2, uv0, uv1, uv2)
        self.add_tri_flat(p0, p2, p3, uv0, uv2, uv3)


def add_box(
    m: Mesh,
    cx: float,
    base_y: float,
    cz: float,
    sx: float,
    sy: float,
    sz: float,
    yaw: float,
    tile: tuple[int, int],
    top_tile: tuple[int, int] | None = None,
) -> None:
    """Add an oriented 3D box whose bottom rests at base_y."""
    hx, hz = sx * 0.5, sz * 0.5
    y0, y1 = base_y, base_y + sy
    tt = top_tile if top_tile is not None else tile

    def pt(lx, y, lz):
        rx, rz = _rot_y(lx, lz, yaw)
        return (cx + rx, y, cz + rz)

    # 8 corners: bottom (b0..b3) and top (t0..t3)
    b0 = pt(-hx, y0, -hz)
    b1 = pt(hx, y0, -hz)
    b2 = pt(hx, y0, hz)
    b3 = pt(-hx, y0, hz)
    t0 = pt(-hx, y1, -hz)
    t1 = pt(hx, y1, -hz)
    t2 = pt(hx, y1, hz)
    t3 = pt(-hx, y1, hz)

    u00 = tile_uv(tile[0], tile[1], 0.0, 1.0)
    u10 = tile_uv(tile[0], tile[1], 1.0, 1.0)
    u11 = tile_uv(tile[0], tile[1], 1.0, 0.0)
    u01 = tile_uv(tile[0], tile[1], 0.0, 0.0)

    tu00 = tile_uv(tt[0], tt[1], 0.0, 1.0)
    tu10 = tile_uv(tt[0], tt[1], 1.0, 1.0)
    tu11 = tile_uv(tt[0], tt[1], 1.0, 0.0)
    tu01 = tile_uv(tt[0], tt[1], 0.0, 0.0)

    # Front (+Z), Right (+X), Back (-Z), Left (-X), Top (+Y)
    m.add_quad_flat(b3, b2, t2, t3, u00, u10, u11, u01)
    m.add_quad_flat(b2, b1, t1, t2, u00, u10, u11, u01)
    m.add_quad_flat(b1, b0, t0, t1, u00, u10, u11, u01)
    m.add_quad_flat(b0, b3, t3, t0, u00, u10, u11, u01)
    m.add_quad_flat(t3, t2, t1, t0, tu00, tu10, tu11, tu01)


def add_gable_house(
    m: Mesh,
    cx: float,
    base_y: float,
    cz: float,
    w: float,
    d: float,
    wall_h: float,
    roof_h: float,
    yaw: float,
    wall_tile: tuple[int, int] = (0, 0),
    roof_tile: tuple[int, int] = (1, 0),
) -> None:
    """Add a BR house with deep foundation, walls, and overhanging pitched gable roof."""
    add_box(m, cx, base_y - 3.5, cz, w + 0.6, 3.5, d + 0.6, yaw, (3, 1))
    add_box(m, cx, base_y, cz, w, wall_h, d, yaw, wall_tile)

    def pt(lx, y, lz):
        rx, rz = _rot_y(lx, lz, yaw)
        return (cx + rx, y, cz + rz)

    hx = w * 0.5 + 0.45
    hz = d * 0.5 + 0.45
    ey = base_y + wall_h
    ry = ey + roof_h

    # Gable end triangles on wall plane
    wx = w * 0.5
    wz = d * 0.5
    wg0 = pt(-wx, ey, wz)
    wg1 = pt(wx, ey, wz)
    wg2 = pt(0.0, ry, wz)
    wb0 = pt(wx, ey, -wz)
    wb1 = pt(-wx, ey, -wz)
    wb2 = pt(0.0, ry, -wz)
    wu0 = tile_uv(wall_tile[0], wall_tile[1], 0.0, 0.8)
    wu1 = tile_uv(wall_tile[0], wall_tile[1], 1.0, 0.8)
    wu2 = tile_uv(wall_tile[0], wall_tile[1], 0.5, 0.2)
    m.add_tri_flat(wg0, wg1, wg2, wu0, wu1, wu2)
    m.add_tri_flat(wb0, wb1, wb2, wu0, wu1, wu2)

    # Two pitched roof slopes
    ru00 = tile_uv(roof_tile[0], roof_tile[1], 0.0, 1.0)
    ru10 = tile_uv(roof_tile[0], roof_tile[1], 1.0, 1.0)
    ru11 = tile_uv(roof_tile[0], roof_tile[1], 1.0, 0.0)
    ru01 = tile_uv(roof_tile[0], roof_tile[1], 0.0, 0.0)

    e_fl = pt(-hx, ey - 0.15, hz)
    e_bl = pt(-hx, ey - 0.15, -hz)
    e_fr = pt(hx, ey - 0.15, hz)
    e_br = pt(hx, ey - 0.15, -hz)
    r_f = pt(0.0, ry, hz)
    r_b = pt(0.0, ry, -hz)

    m.add_quad_flat(e_bl, e_fl, r_f, r_b, ru00, ru10, ru11, ru01)
    m.add_quad_flat(e_fr, e_br, r_b, r_f, ru00, ru10, ru11, ru01)


def add_hangar(m: Mesh, cx: float, base_y: float, cz: float, w: float, d: float, h: float, yaw: float) -> None:
    """Add an arched aircraft hangar with open front/back bays."""
    add_box(m, cx, base_y - 3.2, cz, w + 1.0, 3.2, d + 1.0, yaw, (3, 0))
    wall_t = 0.8
    side_h = h * 0.55
    # Left & Right side walls
    rx_l, rz_l = _rot_y(-w * 0.5 + wall_t * 0.5, 0.0, yaw)
    rx_r, rz_r = _rot_y(w * 0.5 - wall_t * 0.5, 0.0, yaw)
    add_box(m, cx + rx_l, base_y, cz + rz_l, wall_t, side_h, d, yaw, (0, 1))
    add_box(m, cx + rx_r, base_y, cz + rz_r, wall_t, side_h, d, yaw, (0, 1))

    # Segmented curved roof arch
    segs = 8
    hz = d * 0.5
    arch_r = w * 0.5
    arch_h = h - side_h
    for i in range(segs):
        a0 = math.pi * i / segs
        a1 = math.pi * (i + 1) / segs
        x0 = -math.cos(a0) * arch_r
        y0 = base_y + side_h + math.sin(a0) * arch_h
        x1 = -math.cos(a1) * arch_r
        y1 = base_y + side_h + math.sin(a1) * arch_h
        p0 = (cx + _rot_y(x0, hz, yaw)[0], y0, cz + _rot_y(x0, hz, yaw)[1])
        p1 = (cx + _rot_y(x1, hz, yaw)[0], y1, cz + _rot_y(x1, hz, yaw)[1])
        p2 = (cx + _rot_y(x1, -hz, yaw)[0], y1, cz + _rot_y(x1, -hz, yaw)[1])
        p3 = (cx + _rot_y(x0, -hz, yaw)[0], y0, cz + _rot_y(x0, -hz, yaw)[1])
        u0 = tile_uv(0, 1, i / segs, 0.0)
        u1 = tile_uv(0, 1, (i + 1) / segs, 0.0)
        u2 = tile_uv(0, 1, (i + 1) / segs, 1.0)
        u3 = tile_uv(0, 1, i / segs, 1.0)
        m.add_quad_flat(p0, p1, p2, p3, u0, u1, u2, u3)


def add_cylinder(
    m: Mesh,
    cx: float,
    base_y: float,
    cz: float,
    r_bot: float,
    r_top: float,
    h: float,
    segs: int,
    tile: tuple[int, int],
    cap_top: bool = True,
) -> None:
    """Add a vertical cylinder/frustum."""
    y0, y1 = base_y, base_y + h
    for i in range(segs):
        a0 = 2.0 * math.pi * i / segs
        a1 = 2.0 * math.pi * (i + 1) / segs
        c0, s0 = math.cos(a0), math.sin(a0)
        c1, s1 = math.cos(a1), math.sin(a1)
        p0 = (cx + c0 * r_bot, y0, cz + s0 * r_bot)
        p1 = (cx + c1 * r_bot, y0, cz + s1 * r_bot)
        p2 = (cx + c1 * r_top, y1, cz + s1 * r_top)
        p3 = (cx + c0 * r_top, y1, cz + s0 * r_top)
        u0 = tile_uv(tile[0], tile[1], i / segs, 1.0)
        u1 = tile_uv(tile[0], tile[1], (i + 1) / segs, 1.0)
        u2 = tile_uv(tile[0], tile[1], (i + 1) / segs, 0.0)
        u3 = tile_uv(tile[0], tile[1], i / segs, 0.0)
        m.add_quad_flat(p1, p0, p3, p2, u1, u0, u3, u2)
        if cap_top and r_top > 0.01:
            tc = (cx, y1, cz)
            uc = tile_uv(tile[0], tile[1], 0.5, 0.5)
            m.add_tri_flat((cx + c1 * r_top, y1, cz + s1 * r_top), (cx + c0 * r_top, y1, cz + s0 * r_top), tc, u1, u0, uc)


def add_cone(m: Mesh, cx: float, base_y: float, cz: float, r: float, h: float, segs: int, tile: tuple[int, int]) -> None:
    add_cylinder(m, cx, base_y, cz, r, 0.0, h, segs, tile, cap_top=False)


def add_watchtower(m: Mesh, cx: float, base_y: float, cz: float, yaw: float) -> None:
    """Add a 4-legged BR watchtower with elevated cabin & roof."""
    add_box(m, cx, base_y - 3.2, cz, 5.2, 3.2, 5.2, yaw, (3, 0))
    for sx in (-1.8, 1.8):
        for sz in (-1.8, 1.8):
            rx, rz = _rot_y(sx, sz, yaw)
            add_box(m, cx + rx, base_y, cz + rz, 0.55, 7.5, 0.55, yaw, (0, 2))
    add_box(m, cx, base_y + 7.5, cz, 5.0, 0.6, 5.0, yaw, (3, 0))
    # Waist-high tactical railings
    for side_z in (-2.2, 2.2):
        rx, rz = _rot_y(0.0, side_z, yaw)
        add_box(m, cx + rx, base_y + 8.1, cz + rz, 4.8, 1.1, 0.3, yaw, (0, 2))
    for side_x in (-2.2, 2.2):
        rx, rz = _rot_y(side_x, 0.0, yaw)
        add_box(m, cx + rx, base_y + 8.1, cz + rz, 0.3, 1.1, 4.4, yaw, (0, 2))
    # Corner posts + roof
    for sx in (-2.1, 2.1):
        for sz in (-2.1, 2.1):
            rx, rz = _rot_y(sx, sz, yaw)
            add_box(m, cx + rx, base_y + 8.1, cz + rz, 0.35, 3.0, 0.35, yaw, (0, 2))
    add_box(m, cx, base_y + 11.1, cz, 5.6, 0.5, 5.6, yaw, (2, 0))


def add_lighthouse(m: Mesh, cx: float, base_y: float, cz: float) -> None:
    """Add a coastal lighthouse with red-white striped tower & lantern."""
    add_cylinder(m, cx, base_y - 1.5, cz, 5.2, 4.8, 3.0, 12, (3, 1))
    add_cylinder(m, cx, base_y + 1.5, cz, 4.2, 2.6, 18.0, 12, (1, 3))
    add_cylinder(m, cx, base_y + 19.5, cz, 3.2, 3.2, 1.0, 12, (3, 0))
    add_cylinder(m, cx, base_y + 20.5, cz, 2.1, 2.1, 2.8, 12, (2, 3))
    add_cone(m, cx, base_y + 23.3, cz, 2.6, 2.2, 12, (2, 0))


def _add_sloped_deck_span(
    m: Mesh,
    p0x: float, y0: float, p0z: float,
    p1x: float, y1: float, p1z: float,
    width: float,
    deck_t: float,
    yaw: float,
) -> None:
    """Add a continuous sloped bridge deck segment with zero stair-step edges."""
    hw = width * 0.5
    rx_l, rz_l = _rot_y(-hw, 0.0, yaw)
    rx_r, rz_r = _rot_y(hw, 0.0, yaw)
    t_l0 = (p0x + rx_l, y0, p0z + rz_l)
    t_r0 = (p0x + rx_r, y0, p0z + rz_r)
    t_l1 = (p1x + rx_l, y1, p1z + rz_l)
    t_r1 = (p1x + rx_r, y1, p1z + rz_r)
    b_l0 = (p0x + rx_l, y0 - deck_t, p0z + rz_l)
    b_r0 = (p0x + rx_r, y0 - deck_t, p0z + rz_r)
    b_l1 = (p1x + rx_l, y1 - deck_t, p1z + rz_l)
    b_r1 = (p1x + rx_r, y1 - deck_t, p1z + rz_r)

    tu00 = tile_uv(1, 2, 0.0, 1.0)
    tu10 = tile_uv(1, 2, 1.0, 1.0)
    tu11 = tile_uv(1, 2, 1.0, 0.0)
    tu01 = tile_uv(1, 2, 0.0, 0.0)
    su00 = tile_uv(3, 0, 0.0, 1.0)
    su10 = tile_uv(3, 0, 1.0, 1.0)
    su11 = tile_uv(3, 0, 1.0, 0.0)
    su01 = tile_uv(3, 0, 0.0, 0.0)

    m.add_quad_flat(t_l0, t_l1, t_r1, t_r0, tu00, tu01, tu11, tu10)
    m.add_quad_flat(b_l0, b_l1, t_l1, t_l0, su00, su10, su11, su01)
    m.add_quad_flat(b_r1, b_r0, t_r0, t_r1, su00, su10, su11, su01)


def _add_sloped_barrier_pair(
    m: Mesh,
    p0x: float, y0: float, p0z: float,
    p1x: float, y1: float, p1z: float,
    width: float,
    barrier_h: float,
    yaw: float,
    tile: tuple[int, int] = (3, 1),
) -> None:
    """Add continuous sloped left/right parapet curbs with zero stair-step gaps."""
    bw = 0.65
    for side in (-width * 0.5 + bw * 0.5, width * 0.5 - bw * 0.5):
        rx_in, rz_in = _rot_y(side - bw * 0.5, 0.0, yaw)
        rx_out, rz_out = _rot_y(side + bw * 0.5, 0.0, yaw)
        bl0 = (p0x + rx_in, y0 - 0.15, p0z + rz_in)
        br0 = (p0x + rx_out, y0 - 0.15, p0z + rz_out)
        bl1 = (p1x + rx_in, y1 - 0.15, p1z + rz_in)
        br1 = (p1x + rx_out, y1 - 0.15, p1z + rz_out)
        tl0 = (p0x + rx_in, y0 + barrier_h, p0z + rz_in)
        tr0 = (p0x + rx_out, y0 + barrier_h, p0z + rz_out)
        tl1 = (p1x + rx_in, y1 + barrier_h, p1z + rz_in)
        tr1 = (p1x + rx_out, y1 + barrier_h, p1z + rz_out)
        u00 = tile_uv(tile[0], tile[1], 0.0, 1.0)
        u10 = tile_uv(tile[0], tile[1], 1.0, 1.0)
        u11 = tile_uv(tile[0], tile[1], 1.0, 0.0)
        u01 = tile_uv(tile[0], tile[1], 0.0, 0.0)
        m.add_quad_flat(tl0, tl1, tr1, tr0, u00, u01, u11, u10)  # top
        m.add_quad_flat(bl0, bl1, tl1, tl0, u00, u10, u11, u01)  # inner face
        m.add_quad_flat(br1, br0, tr0, tr1, u00, u10, u11, u01)  # outer face


def add_bridge(m: Mesh, ax: float, ay: float, az: float, bx: float, by: float, bz: float, width: float = 11.0, arch_rise: float = 2.2) -> None:
    """Add a smooth sloped stone/concrete road bridge with approach ramps, sloped barriers, and piers."""
    dx = bx - ax
    dz = bz - az
    length = math.hypot(dx, dz)
    if length < 1.0:
        return
    yaw = math.atan2(-dx, dz)
    ux, uz = dx / length, dz / length

    # Extended seamless ground-anchored approach aprons
    _add_sloped_deck_span(m, ax - ux * 10.0, ay - 1.6, az - uz * 10.0, ax, ay, az, width, 1.4, yaw)
    _add_sloped_deck_span(m, bx, by, bz, bx + ux * 10.0, by - 1.6, bz + uz * 10.0, width, 1.4, yaw)

    spans = max(6, int(length // 16.0))
    deck_t = 1.4
    for i in range(spans):
        t0 = i / spans
        t1 = (i + 1) / spans
        y0 = ay + (by - ay) * t0 + math.sin(t0 * math.pi) * arch_rise
        y1 = ay + (by - ay) * t1 + math.sin(t1 * math.pi) * arch_rise
        p0x, p0z = ax + dx * t0, az + dz * t0
        p1x, p1z = ax + dx * t1, az + dz * t1

        _add_sloped_deck_span(m, p0x, y0, p0z, p1x, y1, p1z, width, deck_t, yaw)
        _add_sloped_barrier_pair(m, p0x, y0, p0z, p1x, y1, p1z, width, 1.05, yaw, (3, 1))

        if 0 < i < spans and i % 2 == 0:
            pier_base = -9.0
            pier_h = max(2.0, y0 - deck_t - pier_base)
            add_box(m, p0x, pier_base, p0z, width * 0.85, pier_h, 3.2, yaw, (3, 1))


def add_steel_truss_bridge(
    m: Mesh,
    ax: float,
    ay: float,
    az: float,
    bx: float,
    by: float,
    bz: float,
    width: float = 12.5,
    truss_h: float = 7.5,
) -> None:
    """Add a PUBG Erangel-style steel truss river bridge with smooth ramps & overhead trusses."""
    dx = bx - ax
    dz = bz - az
    length = math.hypot(dx, dz)
    if length < 1.0:
        return
    yaw = math.atan2(-dx, dz)
    ux, uz = dx / length, dz / length

    _add_sloped_deck_span(m, ax - ux * 10.0, ay - 1.6, az - uz * 10.0, ax, ay, az, width, 1.5, yaw)
    _add_sloped_deck_span(m, bx, by, bz, bx + ux * 10.0, by - 1.6, bz + uz * 10.0, width, 1.5, yaw)

    spans = max(8, int(length // 14.0))
    deck_t = 1.5
    for i in range(spans):
        t0 = i / spans
        t1 = (i + 1) / spans
        tm = 0.5 * (t0 + t1)
        y0 = ay + (by - ay) * t0 + math.sin(t0 * math.pi) * 2.0
        y1 = ay + (by - ay) * t1 + math.sin(t1 * math.pi) * 2.0
        ym = 0.5 * (y0 + y1)
        p0x, p0z = ax + dx * t0, az + dz * t0
        p1x, p1z = ax + dx * t1, az + dz * t1
        px, pz = ax + dx * tm, az + dz * tm
        seg_len = length / spans + 0.2

        _add_sloped_deck_span(m, p0x, y0, p0z, p1x, y1, p1z, width, deck_t, yaw)
        _add_sloped_barrier_pair(m, p0x, y0, p0z, p1x, y1, p1z, width, 1.05, yaw, (3, 0))

        for side in (-width * 0.5 + 0.45, width * 0.5 - 0.45):
            rx, rz = _rot_y(side, 0.0, yaw)
            add_box(m, px + rx, ym, pz + rz, 0.7, truss_h, 0.7, yaw, (2, 1))
            add_box(m, px + rx, ym + truss_h - 0.6, pz + rz, 0.7, 0.65, seg_len, yaw, (2, 1))

        add_box(m, px, ym + truss_h - 0.55, pz, width, 0.55, 0.65, yaw, (2, 1))

        if 0 < i < spans and i % 2 == 0:
            pier_base = -9.0
            pier_h = max(2.0, y0 - deck_t - pier_base)
            add_box(m, p0x, pier_base, p0z, width * 0.85, pier_h, 3.4, yaw, (3, 0))


def add_dam(m: Mesh, ax: float, az: float, bx: float, bz: float, base_y: float, top_y: float) -> None:
    """Add a massive concrete hydroelectric dam with a clear drivable road crest at top_y."""
    dx = bx - ax
    dz = bz - az
    length = math.hypot(dx, dz)
    yaw = math.atan2(-dx, dz)
    cx, cz = 0.5 * (ax + bx), 0.5 * (az + bz)
    h = top_y - base_y
    # Keep top_y cleanly flush (zero wall blocking road crest; low side curbs along outer edges only)
    add_box(m, cx, base_y, cz, 28.0, h * 0.55, length, yaw, (3, 0))
    add_box(m, cx, base_y + h * 0.55, cz, 20.0, h * 0.45, length, yaw, (3, 0), top_tile=(1, 2))
    for k in range(-3, 4):
        rx, rz = _rot_y(13.5, k * (length / 8.0), yaw)
        add_box(m, cx + rx, base_y, cz + rz, 6.0, h * 0.88, 4.0, yaw, (3, 0))


def add_boulder(m: Mesh, cx: float, base_y: float, cz: float, rx: float, ry: float, rz: float, seed: int) -> None:
    """Add a faceted rock boulder using a perturbed octahedron."""
    rng = random.Random(seed)
    verts = [
        (0.0, 1.0, 0.0),
        (1.0, 0.0, 0.0),
        (0.0, 0.0, 1.0),
        (-1.0, 0.0, 0.0),
        (0.0, 0.0, -1.0),
        (0.0, -0.7, 0.0),
    ]
    pts = []
    for vx, vy, vz in verts:
        jit = 0.75 + rng.random() * 0.45
        pts.append((cx + vx * rx * jit, base_y + (vy * 0.55 + 0.45) * ry * jit, cz + vz * rz * jit))
    faces = [
        (0, 2, 1), (0, 3, 2), (0, 4, 3), (0, 1, 4),
        (5, 1, 2), (5, 2, 3), (5, 3, 4), (5, 4, 1),
    ]
    u0 = tile_uv(0, 3, 0.1, 0.9)
    u1 = tile_uv(0, 3, 0.9, 0.9)
    u2 = tile_uv(0, 3, 0.5, 0.1)
    for a, b, c in faces:
        m.add_tri_flat(pts[a], pts[b], pts[c], u0, u1, u2)


def _add_tapered_limb(
    m: Mesh,
    p0: tuple[float, float, float],
    p1: tuple[float, float, float],
    r0: float,
    r1: float,
    segs: int,
    qx: int,
    qy: int,
) -> None:
    """Add a 3D tapered trunk/branch segment connecting p0 to p1."""
    axis = _v_norm(_v_sub(p1, p0))
    ref = (1.0, 0.0, 0.0) if abs(axis[1]) > 0.9 else (0.0, 1.0, 0.0)
    u_vec = _v_norm(_v_cross(ref, axis))
    v_vec = _v_cross(axis, u_vec)
    for i in range(segs):
        a0 = 2.0 * math.pi * i / segs
        a1 = 2.0 * math.pi * (i + 1) / segs
        d0 = (u_vec[0] * math.cos(a0) + v_vec[0] * math.sin(a0),
              u_vec[1] * math.cos(a0) + v_vec[1] * math.sin(a0),
              u_vec[2] * math.cos(a0) + v_vec[2] * math.sin(a0))
        d1 = (u_vec[0] * math.cos(a1) + v_vec[0] * math.sin(a1),
              u_vec[1] * math.cos(a1) + v_vec[1] * math.sin(a1),
              u_vec[2] * math.cos(a1) + v_vec[2] * math.sin(a1))
        q0 = (p0[0] + d0[0] * r0, p0[1] + d0[1] * r0, p0[2] + d0[2] * r0)
        q1 = (p0[0] + d1[0] * r0, p0[1] + d1[1] * r0, p0[2] + d1[2] * r0)
        q2 = (p1[0] + d1[0] * r1, p1[1] + d1[1] * r1, p1[2] + d1[2] * r1)
        q3 = (p1[0] + d0[0] * r1, p1[1] + d0[1] * r1, p1[2] + d0[2] * r1)
        m.add_quad_flat(
            q1, q0, q3, q2,
            foliage_uv(qx, qy, (i + 1) / segs, 1.0),
            foliage_uv(qx, qy, i / segs, 1.0),
            foliage_uv(qx, qy, i / segs, 0.0),
            foliage_uv(qx, qy, (i + 1) / segs, 0.0),
        )


def _add_organic_leaf_sphere(
    m: Mesh,
    cx: float,
    cy: float,
    cz: float,
    rx: float,
    ry: float,
    rz: float,
    qx: int,
    qy: int,
    seed: int,
    rings: int = 4,
    sectors: int = 8,
) -> None:
    """Add a smooth-shaded organic ruffled foliage cluster sphere."""
    rng = random.Random(seed)
    base_idx = m.vertex_count()
    for r in range(rings + 1):
        phi = math.pi * (r / rings) - math.pi * 0.5
        cp, sp = math.cos(phi), math.sin(phi)
        v_uv = r / rings
        for s in range(sectors + 1):
            theta = 2.0 * math.pi * (s / sectors)
            jit = 1.0 if (r == 0 or r == rings) else (0.86 + rng.random() * 0.28)
            nx = cp * math.cos(theta)
            ny = sp
            nz = cp * math.sin(theta)
            px = cx + nx * rx * jit
            py = cy + ny * ry * jit
            pz = cz + nz * rz * jit
            m.add_vert((px, py, pz), _v_norm((nx, ny, nz)), foliage_uv(qx, qy, s / sectors, v_uv))

    stride = sectors + 1
    for r in range(rings):
        for s in range(sectors):
            a = base_idx + r * stride + s
            b = a + 1
            c = a + stride
            d = c + 1
            m.idx.extend((a, b, c, b, d, c))


def add_pine_tree(m: Mesh, cx: float, base_y: float, cz: float, scale: float, seed: int) -> None:
    """Add a realistic notched 6-tier evergreen pine tree with flared roots."""
    rng = random.Random(seed)
    s = scale * (0.85 + rng.random() * 0.35)
    _add_tapered_limb(m, (cx, base_y - 1.8, cz), (cx, base_y + 4.4 * s, cz), 0.52 * s, 0.16 * s, 7, 1, 1)
    # Root buttresses
    for k in range(3):
        a = k * 2.094 + rng.random() * 0.4
        _add_tapered_limb(
            m,
            (cx + math.cos(a) * 0.9 * s, base_y - 0.6, cz + math.sin(a) * 0.9 * s),
            (cx, base_y + 0.9 * s, cz),
            0.22 * s,
            0.14 * s,
            5,
            1,
            1,
        )

    # 6 staggered notched pine bough skirts (14 points alternating outer branch tips & inner notches)
    tiers = [
        (2.1 * s, 3.8 * s, 2.8 * s),
        (3.5 * s, 3.3 * s, 2.7 * s),
        (4.9 * s, 2.8 * s, 2.6 * s),
        (6.3 * s, 2.2 * s, 2.4 * s),
        (7.6 * s, 1.6 * s, 2.2 * s),
        (8.8 * s, 1.0 * s, 2.0 * s),
    ]
    pts_n = 14
    for idx_t, (ty_off, tr, th) in enumerate(tiers):
        cy = base_y + ty_off
        rot_off = idx_t * 0.45
        for i in range(pts_n):
            a0 = 2.0 * math.pi * i / pts_n + rot_off
            a1 = 2.0 * math.pi * (i + 1) / pts_n + rot_off
            r0 = tr * (1.0 if i % 2 == 0 else 0.58)
            r1 = tr * (1.0 if (i + 1) % 2 == 0 else 0.58)
            y0_tip = cy - (0.35 * s if i % 2 == 0 else 0.0)
            y1_tip = cy - (0.35 * s if (i + 1) % 2 == 0 else 0.0)
            p0 = (cx + math.cos(a1) * r1, y1_tip, cz + math.sin(a1) * r1)
            p1 = (cx + math.cos(a0) * r0, y0_tip, cz + math.sin(a0) * r0)
            p2 = (cx, cy + th, cz)
            m.add_tri_flat(p0, p1, p2, foliage_uv(0, 0, 0.1, 0.9), foliage_uv(0, 0, 0.9, 0.9), foliage_uv(0, 0, 0.5, 0.1))


def add_broadleaf_tree(m: Mesh, cx: float, base_y: float, cz: float, scale: float, seed: int) -> None:
    """Add a realistic branching broadleaf/Erangel tree with organic multi-sphere canopy."""
    rng = random.Random(seed)
    s = scale * (0.88 + rng.random() * 0.35)
    split_y = base_y + 3.4 * s
    _add_tapered_limb(m, (cx, base_y - 1.8, cz), (cx, split_y, cz), 0.56 * s, 0.34 * s, 7, 1, 1)

    # 3 angled main limbs + leaf clusters
    limbs = [
        (0.0, 2.8 * s, 0.0, 2.7 * s, 2.3 * s),
        (1.6 * s, 2.1 * s, 1.1 * s, 2.4 * s, 2.0 * s),
        (-1.7 * s, 2.2 * s, 0.9 * s, 2.3 * s, 1.9 * s),
        (0.3 * s, 2.0 * s, -1.7 * s, 2.4 * s, 2.0 * s),
    ]
    for k, (lx, ly, lz, cr, ch) in enumerate(limbs):
        tip = (cx + lx, split_y + ly, cz + lz)
        if k > 0:
            _add_tapered_limb(m, (cx, split_y - 0.3 * s, cz), tip, 0.28 * s, 0.14 * s, 5, 1, 1)
        _add_organic_leaf_sphere(m, tip[0], tip[1] + 0.5 * s, tip[2], cr, ch, cr, 1, 0, seed + k * 19, rings=6, sectors=12)
        # Secondary & tertiary dense leaf clusters for realistic Erangel silhouette
        _add_organic_leaf_sphere(
            m,
            tip[0] + lx * 0.45,
            tip[1] - 0.1 * s,
            tip[2] + lz * 0.45,
            cr * 0.74,
            ch * 0.74,
            cr * 0.74,
            1,
            0,
            seed + k * 37 + 5,
            rings=5,
            sectors=10,
        )
        _add_organic_leaf_sphere(
            m,
            tip[0] - lx * 0.35,
            tip[1] + 0.85 * s,
            tip[2] - lz * 0.35,
            cr * 0.62,
            ch * 0.62,
            cr * 0.62,
            1,
            0,
            seed + k * 53 + 11,
            rings=5,
            sectors=10,
        )


def add_palm_tree(m: Mesh, cx: float, base_y: float, cz: float, scale: float, seed: int) -> None:
    """Add a curved tropical coastal palm tree with 8 arching fronds."""
    rng = random.Random(seed)
    s = scale * (0.9 + rng.random() * 0.35)
    lean_ang = rng.uniform(0.0, 6.28)
    lean_dx = math.cos(lean_ang) * 1.4 * s
    lean_dz = math.sin(lean_ang) * 1.4 * s
    segs = 5
    prev = (cx, base_y - 1.6, cz)
    for i in range(1, segs + 1):
        t = i / segs
        nx = cx + lean_dx * (t * t)
        nz = cz + lean_dz * (t * t)
        ny = base_y + t * 8.2 * s
        cur = (nx, ny, nz)
        _add_tapered_limb(m, prev, cur, (0.40 - 0.18 * t) * s, (0.36 - 0.18 * t) * s, 6, 1, 1)
        prev = cur

    top = prev
    for f in range(8):
        fa = 2.0 * math.pi * f / 8 + rng.uniform(-0.12, 0.12)
        ca, sa = math.cos(fa), math.sin(fa)
        pa, psa = -sa, ca
        f_len = 4.2 * s
        f_w = 0.85 * s
        # 3 arching segments per frond
        p_a = top
        for k in range(1, 4):
            kt = k / 3.0
            dist = f_len * kt
            drop = (kt * kt) * 1.8 * s - math.sin(kt * math.pi * 0.7) * 0.8 * s
            p_b = (top[0] + ca * dist, top[1] - drop, top[2] + sa * dist)
            w_a = f_w * (0.45 if k == 1 else 1.0)
            w_b = f_w * (1.0 if k < 3 else 0.15)
            v0 = (p_a[0] - pa * w_a, p_a[1], p_a[2] - psa * w_a)
            v1 = (p_a[0] + pa * w_a, p_a[1], p_a[2] + psa * w_a)
            v2 = (p_b[0] + pa * w_b, p_b[1] - 0.15 * s, p_b[2] + psa * w_b)
            v3 = (p_b[0] - pa * w_b, p_b[1] - 0.15 * s, p_b[2] - psa * w_b)
            m.add_quad_flat(v0, v1, v2, v3, foliage_uv(0, 1, 0.0, 0.0), foliage_uv(0, 1, 1.0, 0.0), foliage_uv(0, 1, 1.0, 1.0), foliage_uv(0, 1, 0.0, 1.0))
            m.add_quad_flat(v3, v2, v1, v0, foliage_uv(0, 1, 0.0, 1.0), foliage_uv(0, 1, 1.0, 1.0), foliage_uv(0, 1, 1.0, 0.0), foliage_uv(0, 1, 0.0, 0.0))
            p_a = p_b


def add_bush(m: Mesh, cx: float, base_y: float, cz: float, scale: float, seed: int) -> None:
    """Add a lush organic shrub cluster deeply anchored in terrain."""
    rng = random.Random(seed)
    s = scale * (0.85 + rng.random() * 0.35)
    lobes = [
        (0.0, 0.72 * s, 0.0, 1.60 * s, 1.20 * s),
        (0.95 * s, 0.52 * s, 0.55 * s, 1.25 * s, 0.98 * s),
        (-0.85 * s, 0.48 * s, -0.5 * s, 1.20 * s, 0.95 * s),
        (0.2 * s, 0.42 * s, -0.9 * s, 1.15 * s, 0.90 * s),
        (-0.35 * s, 0.45 * s, 0.85 * s, 1.10 * s, 0.88 * s),
    ]
    for idx, (ox, oy, oz, cr, ch) in enumerate(lobes):
        _add_organic_leaf_sphere(m, cx + ox, base_y - 0.35 + oy, cz + oz, cr, ch, cr, 1, 0, seed + idx * 13, rings=5, sectors=10)


def build_terrain_mesh(hf: list[float], h_res: int, grid_res: int = 256, world_size: float = 2048.0) -> Mesh:
    """Build smooth terrain triangle mesh sampled from heightmap hf."""
    m = Mesh("Terrain", material="terrain")
    half = world_size * 0.5

    def sample(gx: int, gz: int) -> float:
        u = (gx / grid_res) * (h_res - 1)
        v = (gz / grid_res) * (h_res - 1)
        x0 = min(int(u), h_res - 1)
        z0 = min(int(v), h_res - 1)
        x1 = min(x0 + 1, h_res - 1)
        z1 = min(z0 + 1, h_res - 1)
        fx, fz = u - x0, v - z0
        h00 = hf[z0 * h_res + x0]
        h10 = hf[z0 * h_res + x1]
        h01 = hf[z1 * h_res + x0]
        h11 = hf[z1 * h_res + x1]
        return (h00 * (1 - fx) + h10 * fx) * (1 - fz) + (h01 * (1 - fx) + h11 * fx) * fz

    step = world_size / grid_res
    heights = [[sample(gx, gz) for gx in range(grid_res + 1)] for gz in range(grid_res + 1)]

    for gz in range(grid_res + 1):
        z = -half + gz * step
        v = gz / grid_res
        for gx in range(grid_res + 1):
            x = -half + gx * step
            u = gx / grid_res
            h = heights[gz][gx]
            hl = heights[gz][max(0, gx - 1)]
            hr = heights[gz][min(grid_res, gx + 1)]
            hu = heights[max(0, gz - 1)][gx]
            hd = heights[min(grid_res, gz + 1)][gx]
            dx_s = step * (2 if 0 < gx < grid_res else 1)
            dz_s = step * (2 if 0 < gz < grid_res else 1)
            n = _v_norm((-(hr - hl) / dx_s, 1.0, -(hd - hu) / dz_s))
            m.add_vert((x, h, z), n, (u, v))

    stride = grid_res + 1
    for gz in range(grid_res):
        row0 = gz * stride
        row1 = (gz + 1) * stride
        for gx in range(grid_res):
            a = row0 + gx
            b = row0 + gx + 1
            c = row1 + gx
            d = row1 + gx + 1
            m.idx.extend((a, c, b, b, c, d))
    return m


def build_water_plane(name: str, cx: float, cz: float, sx: float, sz: float, y: float, mat: str) -> Mesh:
    m = Mesh(name, material=mat)
    hx, hz = sx * 0.5, sz * 0.5
    n = (0.0, 1.0, 0.0)
    i0 = m.add_vert((cx - hx, y, cz + hz), n, (0.0, 1.0))
    i1 = m.add_vert((cx + hx, y, cz + hz), n, (1.0, 1.0))
    i2 = m.add_vert((cx + hx, y, cz - hz), n, (1.0, 0.0))
    i3 = m.add_vert((cx - hx, y, cz - hz), n, (0.0, 0.0))
    m.idx.extend((i0, i1, i2, i0, i2, i3))
    return m


def write_glb(
    path: str,
    meshes: list[Mesh],
    materials_spec: list[dict],
    images_bytes: list[bytes],
) -> None:
    """Write a self-contained binary glTF 2.0 (.glb) file."""
    bin_buf = bytearray()
    buffer_views = []
    accessors = []
    gltf_meshes = []
    nodes = []

    def append_bytes(data: bytes, target: int | None = None) -> int:
        while len(bin_buf) % 4 != 0:
            bin_buf.append(0)
        offset = len(bin_buf)
        bin_buf.extend(data)
        bv = {"buffer": 0, "byteOffset": offset, "byteLength": len(data)}
        if target is not None:
            bv["target"] = target
        idx = len(buffer_views)
        buffer_views.append(bv)
        return idx

    # Embed PNG images first
    gltf_images = []
    gltf_textures = []
    for i, img_b in enumerate(images_bytes):
        bv_idx = append_bytes(img_b)
        gltf_images.append({"bufferView": bv_idx, "mimeType": "image/png"})
        gltf_textures.append({"sampler": 0, "source": i})

    mat_name_to_idx = {m["name"]: i for i, m in enumerate(materials_spec)}

    for m in meshes:
        if not m.idx:
            continue
        v_count = m.vertex_count()
        pos_b = struct.pack(f"<{len(m.pos)}f", *m.pos)
        norm_b = struct.pack(f"<{len(m.norm)}f", *m.norm)
        uv_b = struct.pack(f"<{len(m.uv)}f", *m.uv)
        idx_b = struct.pack(f"<{len(m.idx)}I", *m.idx)

        bv_pos = append_bytes(pos_b, 34962)
        bv_norm = append_bytes(norm_b, 34962)
        bv_uv = append_bytes(uv_b, 34962)
        bv_idx = append_bytes(idx_b, 34963)

        xs, ys, zs = m.pos[0::3], m.pos[1::3], m.pos[2::3]
        acc_pos = len(accessors)
        accessors.append({
            "bufferView": bv_pos,
            "componentType": 5126,
            "count": v_count,
            "type": "VEC3",
            "min": [min(xs), min(ys), min(zs)],
            "max": [max(xs), max(ys), max(zs)],
        })
        acc_norm = len(accessors)
        accessors.append({
            "bufferView": bv_norm,
            "componentType": 5126,
            "count": v_count,
            "type": "VEC3",
        })
        acc_uv = len(accessors)
        accessors.append({
            "bufferView": bv_uv,
            "componentType": 5126,
            "count": v_count,
            "type": "VEC2",
        })
        acc_idx = len(accessors)
        accessors.append({
            "bufferView": bv_idx,
            "componentType": 5125,
            "count": len(m.idx),
            "type": "SCALAR",
        })

        mesh_idx = len(gltf_meshes)
        gltf_meshes.append({
            "name": m.name,
            "primitives": [{
                "attributes": {
                    "POSITION": acc_pos,
                    "NORMAL": acc_norm,
                    "TEXCOORD_0": acc_uv,
                },
                "indices": acc_idx,
                "material": mat_name_to_idx[m.material],
            }],
        })
        nodes.append({"name": m.name, "mesh": mesh_idx})

    while len(bin_buf) % 4 != 0:
        bin_buf.append(0)

    gltf_mats = [spec["gltf"] for spec in materials_spec]
    doc = {
        "asset": {"version": "2.0", "generator": "VerdantRidge BR Map Builder"},
        "scene": 0,
        "scenes": [{"name": "VerdantRidgeMap", "nodes": list(range(len(nodes)))}],
        "nodes": nodes,
        "meshes": gltf_meshes,
        "materials": gltf_mats,
        "textures": gltf_textures,
        "images": gltf_images,
        "samplers": [{"magFilter": 9729, "minFilter": 9987, "wrapS": 33071, "wrapT": 33071}],
        "accessors": accessors,
        "bufferViews": buffer_views,
        "buffers": [{"byteLength": len(bin_buf)}],
    }

    json_bytes = bytearray(json.dumps(doc, separators=(",", ":")).encode("utf-8"))
    while len(json_bytes) % 4 != 0:
        json_bytes.append(0x20)

    total_len = 12 + 8 + len(json_bytes) + 8 + len(bin_buf)
    with open(path, "wb") as f:
        f.write(struct.pack("<III", 0x46546C67, 2, total_len))
        f.write(struct.pack("<II", len(json_bytes), 0x4E4F534A))
        f.write(json_bytes)
        f.write(struct.pack("<II", len(bin_buf), 0x004E4942))
        f.write(bin_buf)


def write_obj_mtl(obj_path: str, mtl_path: str, meshes: list[Mesh], terrain_tex_rel: str, atlas_tex_rel: str) -> None:
    """Export grouped Wavefront OBJ and MTL with flipped V coordinates for OBJ standard."""
    mtl_name = os.path.basename(mtl_path)
    with open(mtl_path, "w", encoding="utf-8") as fm:
        fm.write("# Verdant Ridge Battle Royale Materials\n")
        fm.write("newmtl terrain\nKd 1.0 1.0 1.0\nKs 0.05 0.05 0.05\nd 1.0\n")
        fm.write(f"map_Kd {terrain_tex_rel}\n\n")
        fm.write("newmtl atlas\nKd 1.0 1.0 1.0\nKs 0.1 0.1 0.1\nd 1.0\n")
        fm.write(f"map_Kd {atlas_tex_rel}\n\n")
        fm.write("newmtl ocean\nKd 0.08 0.56 0.65\nKs 0.4 0.4 0.4\nd 0.78\n\n")
        fm.write("newmtl reservoir\nKd 0.12 0.62 0.72\nKs 0.4 0.4 0.4\nd 0.84\n\n")
        fm.write("newmtl foliage\nKd 1.0 1.0 1.0\nKs 0.05 0.05 0.05\nd 1.0\n")
        fm.write("map_Kd ../textures/foliage_atlas_1024.png\n\n")

    with open(obj_path, "w", encoding="utf-8") as fo:
        fo.write(f"mtllib {mtl_name}\n")
        v_off = 1
        for m in meshes:
            if not m.idx:
                continue
            fo.write(f"o {m.name}\n")
            fo.write(f"usemtl {m.material}\n")
            vc = m.vertex_count()
            lines = []
            for i in range(vc):
                px, py, pz = m.pos[i * 3 : i * 3 + 3]
                nx, ny, nz = m.norm[i * 3 : i * 3 + 3]
                u, v = m.uv[i * 2 : i * 2 + 2]
                lines.append(f"v {px:.3f} {py:.3f} {pz:.3f}\nvt {u:.5f} {1.0 - v:.5f}\nvn {nx:.4f} {ny:.4f} {nz:.4f}\n")
            fo.writelines(lines)
            tlines = []
            for i in range(0, len(m.idx), 3):
                a = m.idx[i] + v_off
                b = m.idx[i + 1] + v_off
                c = m.idx[i + 2] + v_off
                tlines.append(f"f {a}/{a}/{a} {b}/{b}/{b} {c}/{c}/{c}\n")
            fo.writelines(tlines)
            v_off += vc


def render_3d_preview(
    width: int,
    height: int,
    meshes: list[Mesh],
    terrain_rgb: bytes,
    terrain_res: int,
    atlas_rgb: bytes,
    atlas_res: int,
) -> bytearray:
    """Software z-buffered perspective 3D renderer for visual inspection of the generated map."""
    img = bytearray(width * height * 3)
    # Sky gradient background
    for y in range(height):
        t = y / max(1, height - 1)
        sr = int(125 + 85 * t)
        sg = int(178 + 52 * t)
        sb = int(228 + 20 * t)
        row_off = y * width * 3
        for x in range(width):
            i = row_off + x * 3
            img[i] = sr
            img[i + 1] = sg
            img[i + 2] = sb

    zbuf = [1e9] * (width * height)

    # Camera positioned SE looking NW across Emerald Bay, Serpent River, Bridges, Summit & Dam
    cam = (760.0, 310.0, 810.0)
    target = (-50.0, 15.0, -55.0)
    fwd = _v_norm(_v_sub(target, cam))
    right = _v_norm(_v_cross(fwd, (0.0, 1.0, 0.0)))
    up = _v_cross(right, fwd)
    fov = 1.42
    sun = _v_norm((-0.55, 0.68, -0.48))

    def project(p):
        dx = p[0] - cam[0]
        dy = p[1] - cam[1]
        dz = p[2] - cam[2]
        vz = dx * fwd[0] + dy * fwd[1] + dz * fwd[2]
        if vz < 5.0:
            return None
        vx = dx * right[0] + dy * right[1] + dz * right[2]
        vy = dx * up[0] + dy * up[1] + dz * up[2]
        sx = (vx / vz) * fov * (height * 0.5) + width * 0.5
        sy = -(vy / vz) * fov * (height * 0.5) + height * 0.5
        return (sx, sy, vz)

    for m in meshes:
        if not m.idx:
            continue
        is_water = m.material in ("ocean", "reservoir")
        is_terrain = m.material == "terrain"

        # Project all vertices of mesh
        vc = m.vertex_count()
        proj = [project((m.pos[i * 3], m.pos[i * 3 + 1], m.pos[i * 3 + 2])) for i in range(vc)]

        for t in range(0, len(m.idx), 3):
            ia, ib, ic = m.idx[t], m.idx[t + 1], m.idx[t + 2]
            pa, pb, pc = proj[ia], proj[ib], proj[ic]
            if pa is None or pb is None or pc is None:
                continue
            ax, ay, az = pa
            bx, by, bz = pb
            cx, cy, cz = pc

            area = (bx - ax) * (cy - ay) - (by - ay) * (cx - ax)
            if area >= 0.0:
                continue  # Backface cull (screen Y is down so CCW is negative area)

            min_x = max(0, int(math.floor(min(ax, bx, cx))))
            max_x = min(width - 1, int(math.ceil(max(ax, bx, cx))))
            min_y = max(0, int(math.floor(min(ay, by, cy))))
            max_y = min(height - 1, int(math.ceil(max(ay, by, cy))))
            if max_x < min_x or max_y < min_y:
                continue

            # Compute triangle color
            if is_water:
                base_r, base_g, base_b = (26.0, 152.0, 174.0) if m.material == "ocean" else (34.0, 168.0, 186.0)
                lit = 0.85
            else:
                nx = (m.norm[ia * 3] + m.norm[ib * 3] + m.norm[ic * 3]) / 3.0
                ny = (m.norm[ia * 3 + 1] + m.norm[ib * 3 + 1] + m.norm[ic * 3 + 1]) / 3.0
                nz = (m.norm[ia * 3 + 2] + m.norm[ib * 3 + 2] + m.norm[ic * 3 + 2]) / 3.0
                ndotl = max(0.0, nx * sun[0] + ny * sun[1] + nz * sun[2])
                lit = 0.45 + 0.65 * ndotl
                u = max(0.0, min(0.999, (m.uv[ia * 2] + m.uv[ib * 2] + m.uv[ic * 2]) / 3.0))
                v = max(0.0, min(0.999, (m.uv[ia * 2 + 1] + m.uv[ib * 2 + 1] + m.uv[ic * 2 + 1]) / 3.0))
                if is_terrain:
                    tx = int(u * (terrain_res - 1))
                    ty = int(v * (terrain_res - 1))
                    ti = (ty * terrain_res + tx) * 3
                    base_r, base_g, base_b = terrain_rgb[ti], terrain_rgb[ti + 1], terrain_rgb[ti + 2]
                elif m.material == "foliage":
                    base_r, base_g, base_b = (42.0, 96.0, 38.0)
                else:
                    tx = int(u * (atlas_res - 1))
                    ty = int(v * (atlas_res - 1))
                    ti = (ty * atlas_res + tx) * 3
                    base_r, base_g, base_b = atlas_rgb[ti], atlas_rgb[ti + 1], atlas_rgb[ti + 2]

            inv_area = 1.0 / area
            for py in range(min_y, max_y + 1):
                py_c = py + 0.5
                row_off = py * width
                for px in range(min_x, max_x + 1):
                    px_c = px + 0.5
                    w0 = ((bx - ax) * (py_c - ay) - (by - ay) * (px_c - ax)) * inv_area
                    w1 = ((cx - bx) * (py_c - by) - (cy - by) * (px_c - bx)) * inv_area
                    w2 = 1.0 - w0 - w1
                    if w0 >= -1e-4 and w1 >= -1e-4 and w2 >= -1e-4:
                        depth = w1 * az + w2 * bz + w0 * cz
                        idx = row_off + px
                        if depth < zbuf[idx]:
                            if is_water:
                                fog = max(0.0, min(0.65, (depth - 900.0) / 2200.0))
                                r = base_r * lit
                                g = base_g * lit
                                b = base_b * lit
                                pi = idx * 3
                                # Semi-transparent water blend over seafloor
                                alpha = 0.78
                                r = img[pi] * (1.0 - alpha) + r * alpha
                                g = img[pi + 1] * (1.0 - alpha) + g * alpha
                                b = img[pi + 2] * (1.0 - alpha) + b * alpha
                                r = r * (1.0 - fog) + 195.0 * fog
                                g = g * (1.0 - fog) + 220.0 * fog
                                b = b * (1.0 - fog) + 238.0 * fog
                                zbuf[idx] = depth
                                img[pi] = int(max(0, min(255, r)))
                                img[pi + 1] = int(max(0, min(255, g)))
                                img[pi + 2] = int(max(0, min(255, b)))
                            else:
                                fog = max(0.0, min(0.65, (depth - 900.0) / 2200.0))
                                r = base_r * lit * (1.0 - fog) + 195.0 * fog
                                g = base_g * lit * (1.0 - fog) + 220.0 * fog
                                b = base_b * lit * (1.0 - fog) + 238.0 * fog
                                zbuf[idx] = depth
                                pi = idx * 3
                                img[pi] = int(max(0, min(255, r)))
                                img[pi + 1] = int(max(0, min(255, g)))
                                img[pi + 2] = int(max(0, min(255, b)))

    return img
