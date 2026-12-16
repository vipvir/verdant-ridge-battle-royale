"""Fast pure-Python PNG encoder, 2D drawing helpers, and PBR texture atlas builder."""

import math
import random
import struct
import zlib


def _png_chunk(tag: bytes, data: bytes) -> bytes:
    crc = zlib.crc32(tag + data) & 0xFFFFFFFF
    return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", crc)


def write_png(path: str, width: int, height: int, bit_depth: int, color_type: int, raw_bytes: bytes) -> None:
    """Write a valid PNG file from packed scanline pixel bytes (big-endian for 16-bit)."""
    bpp = {
        (8, 0): 1,
        (16, 0): 2,
        (8, 2): 3,
        (8, 6): 4,
    }[(bit_depth, color_type)]
    stride = width * bpp
    expected = stride * height
    if len(raw_bytes) != expected:
        raise ValueError(f"Expected {expected} bytes, got {len(raw_bytes)}")

    mv = memoryview(raw_bytes)
    scanlines = bytearray((stride + 1) * height)
    out_stride = stride + 1
    for y in range(height):
        dst = y * out_stride
        scanlines[dst] = 0
        scanlines[dst + 1 : dst + out_stride] = mv[y * stride : (y + 1) * stride]

    ihdr = struct.pack(">IIBBBBB", width, height, bit_depth, color_type, 0, 0, 0)
    compressed = zlib.compress(bytes(scanlines), level=4)

    with open(path, "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n")
        f.write(_png_chunk(b"IHDR", ihdr))
        f.write(_png_chunk(b"IDAT", compressed))
        f.write(_png_chunk(b"IEND", b""))


def write_png_16bit_gray_le(path: str, width: int, height: int, le_u16_bytes: bytes) -> None:
    """Convert little-endian uint16 buffer to big-endian 16-bit grayscale PNG."""
    arr = memoryview(le_u16_bytes).cast("H")
    be = bytearray(len(arr) * 2)
    struct.pack_into(f">{len(arr)}H", be, 0, *arr)
    write_png(path, width, height, 16, 0, bytes(be))


# Compact 5x7 uppercase/digit bitmap font for minimap labels
_FONT_5X7 = {
    "A": ["01110", "10001", "10001", "11111", "10001", "10001", "10001"],
    "B": ["11110", "10001", "10001", "11110", "10001", "10001", "11110"],
    "C": ["01110", "10001", "10000", "10000", "10000", "10001", "01110"],
    "D": ["11110", "10001", "10001", "10001", "10001", "10001", "11110"],
    "E": ["11111", "10000", "10000", "11110", "10000", "10000", "11111"],
    "F": ["11111", "10000", "10000", "11110", "10000", "10000", "10000"],
    "G": ["01110", "10001", "10000", "10111", "10001", "10001", "01110"],
    "H": ["10001", "10001", "10001", "11111", "10001", "10001", "10001"],
    "I": ["01110", "00100", "00100", "00100", "00100", "00100", "01110"],
    "J": ["00111", "00010", "00010", "00010", "10010", "10010", "01100"],
    "K": ["10001", "10010", "10100", "11000", "10100", "10010", "10001"],
    "L": ["10000", "10000", "10000", "10000", "10000", "10000", "11111"],
    "M": ["10001", "11011", "10101", "10101", "10001", "10001", "10001"],
    "N": ["10001", "11001", "10101", "10011", "10001", "10001", "10001"],
    "O": ["01110", "10001", "10001", "10001", "10001", "10001", "01110"],
    "P": ["11110", "10001", "10001", "11110", "10000", "10000", "10000"],
    "Q": ["01110", "10001", "10001", "10001", "10101", "10010", "01101"],
    "R": ["11110", "10001", "10001", "11110", "10100", "10010", "10001"],
    "S": ["01111", "10000", "10000", "01110", "00001", "00001", "11110"],
    "T": ["11111", "00100", "00100", "00100", "00100", "00100", "00100"],
    "U": ["10001", "10001", "10001", "10001", "10001", "10001", "01110"],
    "V": ["10001", "10001", "10001", "10001", "10001", "01010", "00100"],
    "W": ["10001", "10001", "10001", "10101", "10101", "11011", "10001"],
    "X": ["10001", "10001", "01010", "00100", "01010", "10001", "10001"],
    "Y": ["10001", "10001", "01010", "00100", "00100", "00100", "00100"],
    "Z": ["11111", "00001", "00010", "00100", "01000", "10000", "11111"],
    "0": ["01110", "10011", "10101", "10101", "11001", "10001", "01110"],
    "1": ["00100", "01100", "00100", "00100", "00100", "00100", "01110"],
    "2": ["01110", "10001", "00001", "00110", "01000", "10000", "11111"],
    "3": ["11110", "00001", "00001", "01110", "00001", "00001", "11110"],
    "4": ["00010", "00110", "01010", "10010", "11111", "00010", "00010"],
    "5": ["11111", "10000", "10000", "11110", "00001", "00001", "11110"],
    "6": ["01110", "10000", "10000", "11110", "10001", "10001", "01110"],
    "7": ["11111", "00001", "00010", "00100", "01000", "01000", "01000"],
    "8": ["01110", "10001", "10001", "01110", "10001", "10001", "01110"],
    "9": ["01110", "10001", "10001", "01111", "00001", "00001", "01110"],
    " ": ["00000", "00000", "00000", "00000", "00000", "00000", "00000"],
    "-": ["00000", "00000", "00000", "11111", "00000", "00000", "00000"],
    "(": ["00010", "00100", "01000", "01000", "01000", "00100", "00010"],
    ")": ["01000", "00100", "00010", "00010", "00010", "00100", "01000"],
}


def draw_text_rgb(
    buf: bytearray,
    width: int,
    height: int,
    cx: int,
    cy: int,
    text: str,
    scale: int = 3,
    fg: tuple[int, int, int] = (255, 255, 255),
    shadow: tuple[int, int, int] = (15, 20, 25),
) -> None:
    """Draw centered crisp text with drop shadow onto an RGB24 buffer."""
    text = text.upper()
    char_w = 6 * scale
    total_w = len(text) * char_w - scale
    total_h = 7 * scale
    x0 = cx - total_w // 2
    y0 = cy - total_h // 2

    def _put(px: int, py: int, col: tuple[int, int, int]) -> None:
        if 0 <= px < width and 0 <= py < height:
            i = (py * width + px) * 3
            buf[i] = col[0]
            buf[i + 1] = col[1]
            buf[i + 2] = col[2]

    for pass_idx, (ox, oy, col) in enumerate([(2, 2, shadow), (-1, -1, shadow), (1, -1, shadow), (0, 0, fg)]):
        for ci, ch in enumerate(text):
            glyph = _FONT_5X7.get(ch, _FONT_5X7[" "])
            gx = x0 + ci * char_w + ox
            for ry, row in enumerate(glyph):
                for rx, bit in enumerate(row):
                    if bit == "1":
                        for sy in range(scale):
                            for sx in range(scale):
                                _put(gx + rx * scale + sx, y0 + ry * scale + oy + sy, col)


def draw_line_rgb(buf: bytearray, width: int, height: int, x0: float, y0: float, x1: float, y1: float, thickness: int, col: tuple[int, int, int]) -> None:
    """Draw an anti-stepped thick line on an RGB24 buffer."""
    steps = max(int(math.hypot(x1 - x0, y1 - y0)) + 1, 1)
    r = max(1, thickness // 2)
    for s in range(steps + 1):
        t = s / steps
        px = int(round(x0 + (x1 - x0) * t))
        py = int(round(y0 + (y1 - y0) * t))
        for dy in range(-r, r + 1):
            yy = py + dy
            if 0 <= yy < height:
                for dx in range(-r, r + 1):
                    xx = px + dx
                    if 0 <= xx < width and dx * dx + dy * dy <= r * r + 1:
                        i = (yy * width + xx) * 3
                        buf[i] = col[0]
                        buf[i + 1] = col[1]
                        buf[i + 2] = col[2]


def generate_buildings_atlas_rgb(size: int = 1024) -> bytearray:
    """Generate an original 4x4 tiled PBR texture atlas (256x256 per tile) for buildings & props."""
    buf = bytearray(size * size * 3)
    tile = size // 4  # 256x256 per tile -> 16 materials cleanly mapped
    rng = random.Random(42)

    # Precompute tiny noise lookup
    noise = [rng.randint(-12, 12) for _ in range(tile * tile)]

    def set_px(tx: int, ty: int, lx: int, ly: int, r: int, g: int, b: int) -> None:
        px = tx * tile + lx
        py = ty * tile + ly
        i = (py * size + px) * 3
        buf[i] = max(0, min(255, r))
        buf[i + 1] = max(0, min(255, g))
        buf[i + 2] = max(0, min(255, b))

    for ly in range(tile):
        for lx in range(tile):
            n = noise[ly * tile + lx]
            # (0,0) Ochre stucco wall + recessed dark windows & shutters
            win_x = (lx % 64)
            win_y = (ly % 64)
            if 18 <= win_x <= 46 and 16 <= win_y <= 48 and ly < 210:
                if win_x in (18, 46) or win_y in (16, 48):
                    set_px(0, 0, lx, ly, 96, 72, 52)
                else:
                    set_px(0, 0, lx, ly, 42, 66, 86 + (ly % 7))
            elif ly >= 220:
                set_px(0, 0, lx, ly, 128 + n, 122 + n, 114 + n)
            else:
                set_px(0, 0, lx, ly, 214 + n, 198 + n, 166 + n)

            # (1,0) Terracotta roof tiles
            wave = int(10 * math.sin(lx * 0.28))
            ridge = 1 if (ly % 32) < 4 else 0
            set_px(1, 0, lx, ly, 168 + wave + n - ridge * 28, 76 + n - ridge * 18, 52 + n - ridge * 12)

            # (2,0) Slate blue-gray metal/shingle roof
            rib = 14 if (lx % 16) < 4 else 0
            set_px(2, 0, lx, ly, 66 + rib + n // 2, 80 + rib + n // 2, 96 + rib + n // 2)

            # (3,0) Reinforced concrete panels (Dam, Watchtower, Citadel)
            seam = -22 if (lx % 64 < 2 or ly % 64 < 2) else 0
            set_px(3, 0, lx, ly, 148 + n + seam, 148 + n + seam, 144 + n + seam)

            # (0,1) Corrugated hangar / warehouse metal
            corr = int(16 * math.sin(lx * 0.35))
            stripe = -24 if 110 <= ly <= 136 else 0
            set_px(0, 1, lx, ly, 122 + corr + n // 2 + stripe, 134 + corr + n // 2 + stripe, 142 + corr + n // 2)

            # (1,1) Teal industrial shipping container
            crib = int(18 * math.sin(lx * 0.42))
            frame = -30 if (lx < 12 or lx > 244 or ly < 12 or ly > 244) else 0
            set_px(1, 1, lx, ly, 36 + crib + frame + n // 2, 126 + crib + frame + n // 2, 136 + crib + frame + n // 2)

            # (2,1) Rust-orange shipping container
            set_px(2, 1, lx, ly, 184 + crib + frame + n // 2, 82 + crib + frame + n // 2, 46 + crib + frame + n // 2)

            # (3,1) Stone masonry & bridge/ruins blocks
            row_id = ly // 24
            bx = (lx + (row_id % 2) * 24) % 48
            by = ly % 24
            mortar = -34 if (bx < 3 or by < 3) else ((row_id * 17 + (lx // 48) * 11) % 19 - 9)
            set_px(3, 1, lx, ly, 136 + n + mortar, 130 + n + mortar, 120 + n + mortar)

            # (0,2) Timber planks / lumber yard
            plank = ((ly // 24) * 19) % 21 - 10
            grain = int(8 * math.sin(lx * 0.14 + (ly // 24) * 2.1))
            gap = -35 if (ly % 24) < 2 else 0
            set_px(0, 2, lx, ly, 146 + plank + grain + gap + n // 2, 102 + plank + grain + gap + n // 2, 62 + plank + gap + n // 2)

            # (1,2) Bridge asphalt deck + sidewalk curbs
            if lx < 28 or lx > 228:
                set_px(1, 2, lx, ly, 165 + n, 162 + n, 155 + n)
            elif 125 <= lx <= 131 and (ly % 40) < 22:
                set_px(1, 2, lx, ly, 226, 195, 76)
            else:
                set_px(1, 2, lx, ly, 68 + n, 70 + n, 75 + n)

            # (2,2) Pine foliage & tree bark (top half canopy, bottom strip bark)
            if ly < 192:
                leaf = 10 * math.sin(lx * 0.22) * math.cos(ly * 0.22)
                set_px(2, 2, lx, ly, int(34 + leaf + n), int(84 + leaf + n), int(44 + leaf + n))
            else:
                bark = int(14 * math.sin(lx * 0.45))
                set_px(2, 2, lx, ly, 86 + bark + n, 60 + bark + n, 42 + bark + n)

            # (3,2) Broadleaf lush canopy & warm bark
            if ly < 192:
                leaf = 12 * math.sin(lx * 0.19 + 1.0) * math.cos(ly * 0.21)
                set_px(3, 2, lx, ly, int(52 + leaf + n), int(124 + leaf + n), int(48 + leaf + n))
            else:
                bark = int(12 * math.sin(lx * 0.38))
                set_px(3, 2, lx, ly, 102 + bark + n, 74 + bark + n, 48 + bark + n)

            # (0,3) Mossy granite cliff boulder
            moss = 18 if (ly < 90 and n > 2) else 0
            set_px(0, 3, lx, ly, 112 + n - moss // 2, 114 + n + moss, 106 + n - moss // 2)

            # (1,3) Lighthouse red-white warning stripes
            band = (ly // 42) % 2
            if band == 0:
                set_px(1, 3, lx, ly, 228 + n // 2, 224 + n // 2, 218 + n // 2)
            else:
                set_px(1, 3, lx, ly, 196 + n // 2, 48 + n // 2, 42 + n // 2)

            # (2,3) Industrial steel + yellow hazard trim (silos/refinery)
            if 200 <= ly <= 228 and ((lx + ly) // 16) % 2 == 0:
                set_px(2, 3, lx, ly, 224, 178, 38)
            else:
                set_px(2, 3, lx, ly, 168 + n // 2, 172 + n // 2, 178 + n // 2)

            # (3,3) Whitewashed cottage / adobe wall with blue trim
            if 22 <= (lx % 64) <= 42 and 24 <= (ly % 64) <= 44:
                set_px(3, 3, lx, ly, 48, 86, 122)
            else:
                set_px(3, 3, lx, ly, 230 + n // 2, 226 + n // 2, 216 + n // 2)

    return buf


def generate_foliage_atlas_rgb(size: int = 1024) -> bytearray:
    """Generate a high-detail 2x2 (512x512 per tile) PBR texture atlas for realistic trees & bark."""
    buf = bytearray(size * size * 3)
    half = size // 2  # 512x512 per tile
    rng = random.Random(1337)

    # Pre-fill base colors for the 4 quadrants:
    # (0,0) Pine needles, (1,0) Broadleaf canopy, (0,1) Palm fronds, (1,1) Bark
    sin_tbl = [math.sin(i * 0.08) for i in range(half)]
    cos_tbl = [math.cos(i * 0.08) for i in range(half)]

    for y in range(half):
        sy = sin_tbl[y]
        cy = cos_tbl[y]
        row0 = y * size * 3
        row1 = (y + half) * size * 3
        for x in range(half):
            sx = sin_tbl[x]
            cx = cos_tbl[x]
            n = rng.randint(-10, 10)
            # (0,0) Deep Pine Needles (mottled sprigs)
            sprig = int(16.0 * (sx * cy + math.sin((x + y) * 0.17) * 0.6))
            i00 = row0 + x * 3
            buf[i00] = max(0, min(255, 26 + sprig + n))
            buf[i00 + 1] = max(0, min(255, 64 + sprig + n))
            buf[i00 + 2] = max(0, min(255, 32 + sprig // 2 + n // 2))

            # (1,0) Lush Broadleaf Canopy base (deep shadow green)
            can = int(18.0 * (cx * sy + math.sin((x - y) * 0.13) * 0.7))
            i10 = row0 + (x + half) * 3
            buf[i10] = max(0, min(255, 36 + can + n))
            buf[i10 + 1] = max(0, min(255, 78 + can + n))
            buf[i10 + 2] = max(0, min(255, 28 + can // 2 + n // 2))

            # (0,1) Palm frond ribbed green
            rib = int(18.0 * math.sin(y * 0.25 + x * 0.05))
            i01 = row1 + x * 3
            buf[i01] = max(0, min(255, 48 + rib + n))
            buf[i01 + 1] = max(0, min(255, 102 + rib + n))
            buf[i01 + 2] = max(0, min(255, 34 + rib // 2))

            # (1,1) Fissured Tree Bark with moss flecks
            groove = int(20.0 * math.sin(x * 0.22 + math.sin(y * 0.04) * 2.2))
            fine = int(8.0 * math.sin(x * 0.55 + y * 0.08))
            moss = 14 if (groove < -10 and (x + y) % 19 < 5) else 0
            i11 = row1 + (x + half) * 3
            buf[i11] = max(0, min(255, 74 + groove + fine + n - moss))
            buf[i11 + 1] = max(0, min(255, 54 + groove + fine + n + moss))
            buf[i11 + 2] = max(0, min(255, 38 + (groove + fine) // 2 + n // 2))

    # Stamp thousands of crisp individual leaf & needle clusters onto (0,0) and (1,0)
    def stamp_leaf(qx: int, qy: int, cx: int, cy: int, rx: int, ry: int, col: tuple[int, int, int]) -> None:
        ox = qx * half
        oy = qy * half
        for dy in range(-ry, ry + 1):
            py = cy + dy
            if py < 0 or py >= half:
                continue
            for dx in range(-rx, rx + 1):
                px = cx + dx
                if px < 0 or px >= half:
                    continue
                if (dx * dx) / (rx * rx + 0.1) + (dy * dy) / (ry * ry + 0.1) <= 1.0:
                    idx = ((oy + py) * size + (ox + px)) * 3
                    buf[idx] = col[0]
                    buf[idx + 1] = col[1]
                    buf[idx + 2] = col[2]

    for _ in range(1800):
        # Broadleaf dappled leaf clusters
        lx = rng.randint(4, half - 5)
        ly = rng.randint(4, half - 5)
        shade = rng.random()
        if shade < 0.35:
            col = (28, 66, 24)
        elif shade < 0.78:
            col = (46, 98, 34)
        else:
            col = (74, 128, 42)
        stamp_leaf(1, 0, lx, ly, rng.randint(4, 9), rng.randint(3, 7), col)

    for _ in range(1600):
        # Pine needle tufts
        lx = rng.randint(3, half - 4)
        ly = rng.randint(3, half - 4)
        shade = rng.random()
        col = (20, 52, 24) if shade < 0.45 else ((32, 76, 36) if shade < 0.85 else (48, 96, 44))
        stamp_leaf(0, 0, lx, ly, rng.randint(2, 6), rng.randint(4, 9), col)

    return buf
