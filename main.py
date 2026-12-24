#!/usr/bin/env python3
"""Proud Cat, Obvious Crime Scene -- a wordless picture, drawn in code.

Pure standard library. The scene is painted procedurally at 2x and
box-downsampled to a 1024x1024 PNG (written with zlib + struct).
No external assets, no embedded images, and no text anywhere in the art:
a very pleased orange cat sits bolt upright beside the flowerpot it has
clearly just knocked over, wearing the face of total innocence.
"""
import math
import os
import random
import struct
import sys
import zlib

OUT_W = OUT_H = 1024
SS = 2                      # supersampling factor for smooth edges
W = OUT_W * SS
H = OUT_H * SS

# ---------------------------------------------------------------- palette
INK = (58, 38, 32)          # warm near-black for outlines
WALL = (250, 233, 199)
WALL_SHADE = (243, 219, 176)
FLOOR = (199, 124, 78)
FLOOR_DARK = (172, 101, 60)
FLOOR_LINE = (146, 82, 48)
RUG = (38, 128, 128)
RUG_RING = (246, 205, 120)
SUN = (255, 244, 190)
ORANGE = (245, 150, 52)
ORANGE_DARK = (217, 111, 30)
ORANGE_DEEP = (190, 88, 22)
CREAM = (255, 240, 214)
PINK = (244, 140, 150)
PINK_DEEP = (214, 96, 112)
TERRA = (196, 92, 58)
TERRA_DARK = (158, 66, 40)
TERRA_LIGHT = (222, 126, 84)
SOIL = (92, 58, 38)
SOIL_DARK = (64, 39, 25)
SOIL_LIGHT = (128, 88, 56)
LEAF = (72, 158, 82)
LEAF_DARK = (44, 116, 62)
LEAF_LIGHT = (118, 194, 104)
TEAL = (24, 108, 116)
GOLD = (250, 196, 64)
WHITE = (255, 252, 244)

buf = bytearray(W * H * 3)


def _set(x, y, color, alpha=1.0):
    if 0 <= x < W and 0 <= y < H:
        i = (y * W + x) * 3
        if alpha >= 1.0:
            buf[i], buf[i + 1], buf[i + 2] = color
        else:
            inv = 1.0 - alpha
            buf[i] = int(buf[i] * inv + color[0] * alpha)
            buf[i + 1] = int(buf[i + 1] * inv + color[1] * alpha)
            buf[i + 2] = int(buf[i + 2] * inv + color[2] * alpha)


def rect(x0, y0, x1, y1, color, alpha=1.0):
    x0, y0, x1, y1 = (int(v * SS) for v in (x0, y0, x1, y1))
    x0, x1 = max(0, x0), min(W, x1)
    if x1 <= x0:
        return
    row = bytes(color) * (x1 - x0)
    for y in range(max(0, y0), min(H, y1)):
        if alpha >= 1.0:
            i = (y * W + x0) * 3
            buf[i:i + len(row)] = row
        else:
            for x in range(x0, x1):
                _set(x, y, color, alpha)


def ellipse(cx, cy, rx, ry, color, rot=0.0, alpha=1.0):
    """Filled ellipse; rot in degrees. Coordinates in 1024-space."""
    cx, cy, rx, ry = cx * SS, cy * SS, rx * SS, ry * SS
    if rot == 0.0:  # fast scanline fill for axis-aligned ellipses
        for y in range(max(0, int(cy - ry)), min(H, int(cy + ry) + 1)):
            t = (y - cy) / ry
            if abs(t) > 1.0:
                continue
            dx = rx * math.sqrt(1.0 - t * t)
            x0, x1 = max(0, int(cx - dx)), min(W, int(cx + dx) + 1)
            if alpha >= 1.0:
                i = (y * W + x0) * 3
                buf[i:i + (x1 - x0) * 3] = bytes(color) * (x1 - x0)
            else:
                for x in range(x0, x1):
                    _set(x, y, color, alpha)
        return
    rad = math.radians(rot)
    cosr, sinr = math.cos(rad), math.sin(rad)
    reach = int(max(rx, ry)) + 2
    for y in range(int(cy) - reach, int(cy) + reach + 1):
        dy = y - cy
        for x in range(int(cx) - reach, int(cx) + reach + 1):
            dx = x - cx
            u = dx * cosr + dy * sinr
            v = -dx * sinr + dy * cosr
            if (u / rx) ** 2 + (v / ry) ** 2 <= 1.0:
                _set(x, y, color, alpha)


def polygon(points, color, alpha=1.0):
    pts = [(x * SS, y * SS) for x, y in points]
    ys = [p[1] for p in pts]
    y0, y1 = int(min(ys)), int(max(ys))
    n = len(pts)
    for y in range(max(0, y0), min(H, y1 + 1)):
        nodes = []
        for i in range(n):
            x_a, y_a = pts[i]
            x_b, y_b = pts[(i + 1) % n]
            if y_a == y_b:
                continue
            if min(y_a, y_b) <= y < max(y_a, y_b):
                t = (y - y_a) / (y_b - y_a)
                nodes.append(x_a + t * (x_b - x_a))
        nodes.sort()
        for i in range(0, len(nodes) - 1, 2):
            x0 = max(0, int(nodes[i]))
            x1 = min(W, int(nodes[i + 1]) + 1)
            if alpha >= 1.0 and x1 > x0:
                j = (y * W + x0) * 3
                buf[j:j + (x1 - x0) * 3] = bytes(color) * (x1 - x0)
            else:
                for x in range(x0, x1):
                    _set(x, y, color, alpha)


def thick_line(p1, p2, width, color, alpha=1.0):
    x1, y1 = p1[0] * SS, p1[1] * SS
    x2, y2 = p2[0] * SS, p2[1] * SS
    r = width * SS / 2.0
    dx, dy = x2 - x1, y2 - y1
    length2 = dx * dx + dy * dy or 1.0
    reach = int(r) + 2
    for y in range(int(min(y1, y2)) - reach, int(max(y1, y2)) + reach + 1):
        for x in range(int(min(x1, x2)) - reach, int(max(x1, x2)) + reach + 1):
            t = max(0.0, min(1.0, ((x - x1) * dx + (y - y1) * dy) / length2))
            px, py = x1 + t * dx, y1 + t * dy
            if (x - px) ** 2 + (y - py) ** 2 <= r * r:
                _set(x, y, color, alpha)


def polyline(points, width, color, alpha=1.0):
    for a, b in zip(points, points[1:]):
        thick_line(a, b, width, color, alpha)


def arc(cx, cy, rx, ry, start_deg, end_deg, width, color, alpha=1.0):
    steps = max(8, int(abs(end_deg - start_deg) / 4))
    pts = []
    for i in range(steps + 1):
        a = math.radians(start_deg + (end_deg - start_deg) * i / steps)
        pts.append((cx + rx * math.cos(a), cy + ry * math.sin(a)))
    polyline(pts, width, color, alpha)


def outlined_ellipse(cx, cy, rx, ry, color, line=7, rot=0.0):
    ellipse(cx, cy, rx + line, ry + line, INK, rot)
    ellipse(cx, cy, rx, ry, color, rot)


def outlined_polygon(points, color, line=7):
    # stroke the silhouette, then fill inside it
    polyline(points + [points[0]], line * 2, INK)
    polygon(points, color)


# ------------------------------------------------------------------- room
def draw_room():
    rect(0, 0, 1024, 688, WALL)
    # gentle wall shading + a soft band of window light
    rect(0, 560, 1024, 688, WALL_SHADE)
    polygon([(90, 60), (430, 60), (700, 688), (300, 688)], SUN, alpha=0.35)
    polygon([(470, 60), (560, 60), (830, 688), (740, 688)], SUN, alpha=0.22)

    # window, upper left
    rect(74, 54, 356, 384, INK)
    rect(88, 68, 342, 370, (176, 222, 235))
    ellipse(150, 140, 52, 52, (255, 224, 110))          # sun
    ellipse(258, 128, 62, 26, WHITE)                     # clouds
    ellipse(292, 112, 42, 22, WHITE)
    ellipse(148, 300, 52, 26, WHITE, alpha=0.9)
    rect(205, 68, 224, 370, INK)                         # mullions
    rect(88, 208, 342, 226, INK)
    rect(60, 384, 372, 404, INK)                         # sill
    rect(66, 390, 366, 400, (240, 214, 170))

    # picture frame, upper right: a fish, because of course.
    # Kept clear of the cat's ear so the whole fish reads.
    rect(848, 78, 992, 238, INK)
    rect(862, 92, 978, 224, (214, 236, 228))
    ellipse(918, 158, 40, 24, TEAL)
    polygon([(950, 158), (976, 134), (976, 182)], TEAL)
    ellipse(898, 150, 6, 6, WHITE)
    arc(924, 158, 18, 18, -60, 60, 5, INK)

    # baseboard + floor
    rect(0, 664, 1024, 692, INK)
    rect(0, 670, 1024, 688, (244, 226, 190))
    rect(0, 692, 1024, 1024, FLOOR)
    for i, y in enumerate(range(724, 1024, 52)):
        rect(0, y, 1024, y + 5, FLOOR_LINE)
        offset = 140 if i % 2 else 420
        for x in range(offset, 1024, 360):
            rect(x, y - 48, x + 5, y, FLOOR_LINE)
    polygon([(300, 692), (700, 692), (920, 1024), (430, 1024)], SUN, alpha=0.16)

    # rug the crime happened on
    ellipse(520, 906, 452, 104, INK)
    ellipse(520, 900, 446, 100, RUG)
    ellipse(520, 900, 398, 80, RUG_RING)
    ellipse(520, 900, 372, 68, RUG)
    for x in range(210, 850, 80):
        ellipse(x, 900, 9, 6, RUG_RING)


# ------------------------------------------------------- the crime scene
def leaf(cx, cy, length, angle, color):
    ellipse(cx, cy, length, length * 0.36, INK, rot=angle)
    ellipse(cx, cy, length - 4, length * 0.36 - 3, color, rot=angle)
    rad = math.radians(angle)
    thick_line((cx - length * 0.8 * math.cos(rad), cy - length * 0.8 * math.sin(rad)),
               (cx + length * 0.8 * math.cos(rad), cy + length * 0.8 * math.sin(rad)),
               4, LEAF_DARK)


def draw_crime_scene(rng):
    # soft shadows
    ellipse(268, 884, 240, 40, SOIL_DARK, alpha=0.28)
    ellipse(690, 934, 268, 44, SOIL_DARK, alpha=0.30)

    # soil spill: a fat dark fan pouring from the pot mouth toward the cat
    for cx, cy, rx, ry in [(330, 856, 170, 50), (430, 882, 170, 44),
                           (510, 904, 130, 34), (268, 826, 110, 40),
                           (400, 830, 120, 36), (580, 920, 84, 22),
                           (210, 892, 120, 34)]:
        ellipse(cx, cy, rx, ry, SOIL)
    for cx, cy, rx, ry in [(356, 846, 92, 26), (452, 876, 84, 22),
                           (300, 866, 66, 20)]:
        ellipse(cx, cy, rx, ry, SOIL_LIGHT, alpha=0.55)
    for _ in range(260):                                  # grit + pebbles
        x = rng.gauss(410, 150)
        y = rng.gauss(868, 30)
        if 120 < x < 660 and 800 < y < 940:
            r = rng.uniform(2, 6)
            ellipse(x, y, r, r * 0.7,
                    rng.choice([SOIL_DARK, SOIL_LIGHT, (160, 120, 84)]))
    for cx, cy, r in [(300, 820, 17), (418, 848, 14), (508, 884, 12),
                      (238, 868, 13), (584, 902, 9)]:
        outlined_ellipse(cx, cy, r, r * 0.72, SOIL_DARK, line=3)

    # the fallen plant, sprawled out of the pot mouth
    polyline([(322, 800), (268, 838), (196, 858), (128, 852)], 13, INK)
    polyline([(322, 800), (268, 838), (196, 858), (128, 852)], 8, LEAF_DARK)
    polyline([(322, 800), (300, 762), (248, 736)], 11, INK)
    polyline([(322, 800), (300, 762), (248, 736)], 7, LEAF_DARK)
    leaf(150, 824, 58, -24, LEAF)
    leaf(196, 884, 52, 18, LEAF_LIGHT)
    leaf(112, 884, 46, 42, LEAF_DARK)
    leaf(238, 726, 54, -38, LEAF)
    leaf(286, 700, 44, -66, LEAF_LIGHT)
    leaf(206, 772, 46, -8, LEAF_LIGHT)
    # leaves flung into the air / onto the floor
    leaf(452, 742, 38, -30, LEAF)
    leaf(548, 796, 32, 24, LEAF_LIGHT)
    leaf(640, 866, 30, 12, LEAF)
    leaf(398, 668, 30, -52, LEAF_LIGHT)
    leaf(486, 690, 26, -18, LEAF)
    leaf(356, 916, 44, 8, LEAF)          # sprawled across the soil, in front
    leaf(452, 936, 38, -14, LEAF_LIGHT)
    leaf(250, 928, 40, 26, LEAF_DARK)

    # overturned terracotta pot, lying on its side, mouth facing the cat.
    # The base (left) is narrower than the mouth (right) -- a pot, not a
    # megaphone -- so the taper reads at a glance.
    body = [(172, 750), (318, 738), (330, 856), (184, 850)]
    outlined_polygon(body, TERRA, line=7)
    polygon([(196, 762), (300, 752), (306, 788), (200, 792)], TERRA_LIGHT)
    # rim at the mouth
    outlined_ellipse(330, 798, 34, 66, TERRA_DARK, line=6, rot=8)
    ellipse(334, 798, 20, 50, SOIL_DARK, rot=8)
    ellipse(330, 786, 13, 30, SOIL, rot=8)
    # base ring + a crack + a chipped shard beside it
    thick_line((180, 758), (192, 842), 12, TERRA_DARK)
    polyline([(238, 766), (256, 798), (244, 830)], 5, INK)
    # soil and plant spilling OUT of the mouth, in front of the rim, so
    # pot -> spill -> mess reads as one connected event
    ellipse(366, 838, 52, 27, SOIL)
    ellipse(352, 826, 30, 16, SOIL_LIGHT, alpha=0.6)
    polyline([(336, 806), (388, 842), (438, 858)], 11, INK)
    polyline([(336, 806), (388, 842), (438, 858)], 7, LEAF_DARK)
    leaf(404, 822, 42, -22, LEAF)
    leaf(446, 866, 36, 16, LEAF_LIGHT)
    outlined_polygon([(404, 922), (452, 906), (462, 934), (420, 944)],
                     TERRA, line=5)
    outlined_polygon([(120, 922), (158, 910), (164, 936), (128, 942)],
                     TERRA_DARK, line=5)

    # muddy paw prints: the getaway trail that leads straight to the cat
    for cx, cy, rot in [(352, 968, -14), (436, 984, 10)]:
        ellipse(cx, cy, 17, 13, SOIL_DARK, rot=rot)
        for dx, dy in [(-18, -16), (-6, -22), (7, -22), (18, -15)]:
            ellipse(cx + dx, cy + dy, 6, 8, SOIL_DARK, rot=rot)


# ------------------------------------------------------------------- cat
def draw_cat():
    cx = 692

    # (the one and only tail wraps around the front paws, below)

    # haunches + upright pear body, chest thrown out
    outlined_ellipse(548, 826, 96, 112, ORANGE, line=7, rot=14)
    outlined_ellipse(838, 826, 96, 112, ORANGE, line=7, rot=-14)
    outlined_ellipse(cx, 692, 196, 238, ORANGE, line=8)
    for sx, sy, rot in [(528, 640, 24), (522, 716, 16), (858, 640, -24),
                        (864, 716, -16)]:
        ellipse(sx, sy, 34, 13, ORANGE_DEEP, rot=rot)
    ellipse(cx, 726, 118, 182, CREAM)                    # proud chest
    ellipse(cx, 640, 84, 96, CREAM)

    # front legs planted squarely, paws side by side (one faintly muddy)
    for leg_x in (614, 770):
        outlined_ellipse(leg_x, 838, 44, 104, ORANGE, line=7)
        outlined_ellipse(leg_x, 934, 56, 30, ORANGE, line=7)
        for toe in (-20, 0, 20):
            thick_line((leg_x + toe, 918), (leg_x + toe, 944), 5, INK)
    ellipse(596, 940, 20, 11, SOIL, alpha=0.75)           # evidence
    ellipse(628, 950, 13, 8, SOIL_DARK, alpha=0.7)

    # tail wrapped smugly around the front paws, tip resting by the mess.
    # Many close points so it curves like a tail, not a straight plank
    # with a sharp corner at the haunch.
    wrap = [(888, 896), (866, 932), (800, 962), (704, 980),
            (608, 974), (540, 956), (510, 940)]
    polyline(wrap, 56, INK)
    polyline(wrap, 42, ORANGE)
    for p, rot in [((822, 950), 58), ((724, 972), 84), ((628, 970), 96)]:
        ellipse(p[0], p[1], 12, 24, ORANGE_DEEP, rot=rot)
    # pale tip as a same-width final segment, so it shares the tail's
    # outline and ends in a round cap instead of a pasted-on oval
    thick_line((546, 959), (510, 940), 42, CREAM)

    # ears, tall and unbothered
    outlined_polygon([(548, 300), (530, 138), (660, 222)], ORANGE, line=8)
    outlined_polygon([(836, 300), (854, 138), (724, 222)], ORANGE, line=8)
    polygon([(562, 272), (554, 176), (628, 228)], PINK)
    polygon([(822, 272), (830, 176), (756, 228)], PINK)
    thick_line((538, 150), (522, 116), 7, INK)            # ear tufts
    thick_line((846, 150), (862, 116), 7, INK)

    # head
    outlined_ellipse(cx, 382, 188, 172, ORANGE, line=8)
    for sx, rot in [(cx - 62, -12), (cx, 0), (cx + 62, 12)]:   # forehead M
        ellipse(sx, 252, 15, 40, ORANGE_DEEP, rot=rot)
    for sx, sy, rot in [(524, 404, 18), (532, 452, 8),
                        (860, 404, -18), (852, 452, -8)]:      # cheek bars
        ellipse(sx, sy, 30, 11, ORANGE_DEEP, rot=rot)

    # muzzle
    ellipse(cx - 52, 470, 62, 44, CREAM)
    ellipse(cx + 52, 470, 62, 44, CREAM)
    ellipse(cx, 516, 44, 26, CREAM)
    # nose
    outlined_polygon([(cx - 26, 446), (cx + 26, 446), (cx, 476)],
                     PINK_DEEP, line=4)
    thick_line((cx, 476), (cx, 492), 6, INK)
    # the smirk: one side flat and innocent, the other curling well up,
    # with one tiny fang showing -- pleased with itself, not sleepy
    arc(cx - 36, 486, 38, 24, 22, 102, 7, INK)
    arc(cx + 44, 474, 48, 32, 8, 166, 9, INK)            # raised smirk side
    outlined_polygon([(cx + 46, 500), (cx + 66, 494), (cx + 54, 522)],
                     WHITE, line=3)                       # guilty little fang

    # bright half-lidded eyes, pupils slid sideways toward the mess.
    # Lids sit high (smug, awake) and fully cover the eyeball's top
    # outline, so no stray double line floats above each eye.
    for eye_x, slant in [(cx - 84, 1), (cx + 84, -1)]:
        outlined_ellipse(eye_x, 386, 46, 38, WHITE, line=6)
        ellipse(eye_x - 16, 396, 18, 27, INK)            # pupil, looking left
        ellipse(eye_x - 22, 385, 6, 8, WHITE)            # glint
        polygon([(eye_x - 54, 338), (eye_x + 54, 338),
                 (eye_x + 54, 370 - 5 * slant), (eye_x - 54, 370 + 5 * slant)],
                ORANGE)
        thick_line((eye_x - 52, 370 + 5 * slant),
                   (eye_x + 52, 370 - 5 * slant), 10, INK)
        # raised, delighted brow, dark enough to read on the orange fur
        arc(eye_x, 324, 42, 24, 208, 332, 9, ORANGE_DEEP)

    # whiskers, fanned with confidence
    for side in (-1, 1):
        for dy, tilt in [(-16, -14), (2, 2), (20, 18)]:
            thick_line((cx + side * 92, 462 + dy),
                       (cx + side * 238, 462 + dy + tilt * 2), 5, INK)

    # blush + collar with a very pleased bell
    ellipse(cx - 138, 462, 30, 16, PINK, alpha=0.55)
    ellipse(cx + 138, 462, 30, 16, PINK, alpha=0.55)
    arc(cx, 528, 128, 62, 24, 156, 30, INK)
    arc(cx, 528, 128, 62, 24, 156, 20, TEAL)
    outlined_ellipse(cx, 600, 27, 27, GOLD, line=6)
    thick_line((cx - 20, 606), (cx + 20, 606), 5, INK)
    ellipse(cx, 618, 6, 6, INK)
    ellipse(cx - 9, 588, 7, 7, WHITE)


# ------------------------------------------------------------------- PNG
def write_png(path):
    raw = bytearray()
    for y in range(OUT_H):
        raw.append(0)                                     # filter: none
        for x in range(OUT_W):
            r = g = b = 0
            for dy in range(SS):
                base = ((y * SS + dy) * W + x * SS) * 3
                for dx in range(SS):
                    i = base + dx * 3
                    r += buf[i]
                    g += buf[i + 1]
                    b += buf[i + 2]
            n = SS * SS
            raw += bytes((r // n, g // n, b // n))

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data
                + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", OUT_W, OUT_H, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
           + chunk(b"IEND", b""))
    folder = os.path.dirname(os.path.abspath(path))
    os.makedirs(folder, exist_ok=True)
    with open(path, "wb") as fh:
        fh.write(png)
    return len(png)


def main(argv):
    out = argv[1] if len(argv) > 1 else "/output/entry.png"
    rng = random.Random(20261224)
    draw_room()
    draw_crime_scene(rng)
    draw_cat()
    size = write_png(out)
    print(f"wrote {out} ({OUT_W}x{OUT_H}, {size} bytes)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
