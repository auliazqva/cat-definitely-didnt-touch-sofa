#!/usr/bin/env python3
"""One image: an innocent cat beside a sofa it definitely never touched.

Stdlib-only procedural cartoon. Shapes are rasterised on a supersampled
canvas (2x) and box-downsampled, then written as a PNG via zlib.
Output: $MAKEFUN_OUTPUT_DIR/entry.png (default /output), 1024x768.
"""
import math
import os
import struct
import zlib

W, H, SS = 1024, 768, 2
CW, CH = W * SS, H * SS
buf = bytearray(CW * CH * 3)


def blend(px, py, col, alpha=1.0):
    if 0 <= px < CW and 0 <= py < CH:
        i = (py * CW + px) * 3
        if alpha >= 1.0:
            buf[i], buf[i + 1], buf[i + 2] = col
        else:
            buf[i] = int(buf[i] * (1 - alpha) + col[0] * alpha)
            buf[i + 1] = int(buf[i + 1] * (1 - alpha) + col[1] * alpha)
            buf[i + 2] = int(buf[i + 2] * (1 - alpha) + col[2] * alpha)


def rect(x, y, w, h, col, alpha=1.0):
    x0, y0 = int(x * SS), int(y * SS)
    x1, y1 = int((x + w) * SS), int((y + h) * SS)
    for py in range(max(0, y0), min(CH, y1)):
        for px in range(max(0, x0), min(CW, x1)):
            blend(px, py, col, alpha)


def ellipse(cx, cy, rx, ry, col, alpha=1.0):
    x0, x1 = int((cx - rx) * SS), int((cx + rx) * SS)
    y0, y1 = int((cy - ry) * SS), int((cy + ry) * SS)
    for py in range(max(0, y0), min(CH, y1 + 1)):
        dy = (py / SS - cy) / ry
        if abs(dy) > 1:
            continue
        span = rx * math.sqrt(1 - dy * dy)
        for px in range(max(0, int((cx - span) * SS)), min(CW, int((cx + span) * SS) + 1)):
            blend(px, py, col, alpha)


def rrect(x, y, w, h, r, col, alpha=1.0):
    rect(x + r, y, w - 2 * r, h, col, alpha)
    rect(x, y + r, w, h - 2 * r, col, alpha)
    for cx, cy in ((x + r, y + r), (x + w - r, y + r), (x + r, y + h - r), (x + w - r, y + h - r)):
        ellipse(cx, cy, r, r, col, alpha)


def poly(points, col, alpha=1.0):
    ys = [p[1] for p in points]
    y0, y1 = int(min(ys) * SS), int(max(ys) * SS)
    n = len(points)
    for py in range(max(0, y0), min(CH, y1 + 1)):
        y = py / SS
        nodes = []
        for i in range(n):
            x1, yy1 = points[i]
            x2, yy2 = points[(i + 1) % n]
            if (yy1 <= y < yy2) or (yy2 <= y < yy1):
                nodes.append(x1 + (y - yy1) / (yy2 - yy1) * (x2 - x1))
        nodes.sort()
        for i in range(0, len(nodes) - 1, 2):
            for px in range(max(0, int(nodes[i] * SS)), min(CW, int(nodes[i + 1] * SS) + 1)):
                blend(px, py, col, alpha)


def line(x1, y1, x2, y2, w, col, alpha=1.0):
    steps = max(2, int(math.hypot(x2 - x1, y2 - y1) * SS))
    for s in range(steps + 1):
        t = s / steps
        ellipse(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t, w / 2, w / 2, col, alpha)


def curve(p0, p1, p2, w, col, alpha=1.0):
    prev = p0
    for s in range(1, 41):
        t = s / 40
        x = (1 - t) ** 2 * p0[0] + 2 * (1 - t) * t * p1[0] + t * t * p2[0]
        y = (1 - t) ** 2 * p0[1] + 2 * (1 - t) * t * p1[1] + t * t * p2[1]
        line(prev[0], prev[1], x, y, w, col, alpha)
        prev = (x, y)


def outline_poly(points, w, col):
    for i in range(len(points)):
        a, b = points[i], points[(i + 1) % len(points)]
        line(a[0], a[1], b[0], b[1], w, col)


# Palette
INK = (43, 36, 48)
WALL_T, WALL_B = (250, 231, 199), (243, 205, 160)
FLOOR = (176, 116, 72)
FLOOR_D = (150, 94, 56)
RUG = (178, 62, 66)
RUG_D = (146, 44, 52)
SOFA = (32, 122, 128)
SOFA_L = (52, 150, 154)
SOFA_D = (22, 92, 100)
SOFA_XD = (16, 66, 76)
CREAM = (255, 248, 232)
STUFF = (255, 252, 244)
CAT = (244, 141, 52)
CAT_D = (205, 102, 32)
CAT_L = (255, 176, 92)
PINK = (245, 130, 145)
GREEN = (64, 168, 92)
GOLD = (250, 196, 64)


def fur_tuft(x, y, s=1.0, col=CAT):
    """A little clump of shed fur: parallel hair strokes, not a star."""
    for i, dx in enumerate((-8, -3, 2, 7)):
        curve((x + dx * s, y + 5 * s), (x + (dx + 3) * s, y - 2 * s),
              (x + (dx + 8) * s, y - (6 + (i % 2) * 3) * s), 2.8 * s, col, 0.95)


def claw_tears(x, y, scale=1.0, angle=0.5, flap=None):
    flap = flap or SOFA_XD
    """Three parallel slashes: dark torn gap, fabric flaps, stuffing inside."""
    for i, length in enumerate((78, 102, 86)):
        ox = i * 27 * scale
        oy = (10, 0, 16)[i] * scale
        pts = []
        for s in range(13):
            t = s / 12
            px = x + ox + math.sin(angle) * length * scale * t \
                + 11 * scale * math.sin(t * math.pi)
            py = y + oy + math.cos(angle) * length * scale * t
            pts.append((px, py, t))
        # one dark tapered gap per claw, stuffing bulging from its middle
        for off, col, wmax in ((0, (24, 20, 28), 10),):
            for a, b in zip(pts, pts[1:]):
                w = wmax * scale * (0.25 + 0.75 * math.sin(math.pi * (a[2] + b[2]) / 2))
                line(a[0] + off * scale, a[1], b[0] + off * scale, b[1], w, col)
        # stuffing bulging out of the middle of each slash
        mx, my = pts[6][0], pts[6][1]
        ellipse(mx, my, 7.5 * scale, 11 * scale, STUFF)
        ellipse(mx + 5 * scale, my - 13 * scale, 5 * scale, 7 * scale, STUFF)


def draw_room():
    for i in range(48):
        t = i / 47
        col = tuple(int(WALL_T[c] * (1 - t) + WALL_B[c] * t) for c in range(3))
        rect(0, i * 12, W, 12, col)
    rect(0, 560, W, 208, FLOOR)
    for i in range(6):
        rect(0, 560 + i * 36, W, 4, FLOOR_D)
    for x in range(60, W, 190):
        rect(x, 560, 4, 208, FLOOR_D, 0.55)
    rect(0, 548, W, 14, (255, 240, 214))
    # crooked picture frame on the wall (someone bumped it)
    frame = [(96, 66), (300, 44), (316, 196), (112, 218)]
    poly(frame, (120, 76, 44))
    inner = [(118, 84), (284, 64), (298, 182), (132, 202)]
    poly(inner, (168, 216, 228))
    ellipse(238, 104, 26, 26, GOLD)
    poly([(132, 196), (196, 128), (244, 176), (272, 140), (294, 180)], (96, 168, 104))
    # rug
    ellipse(512, 690, 470, 74, RUG_D)
    ellipse(512, 684, 452, 68, RUG)
    ellipse(512, 684, 380, 52, RUG_D, 0.55)
    ellipse(512, 684, 330, 42, RUG)


def draw_sofa():
    ellipse(385, 662, 340, 34, (0, 0, 0), 0.18)
    # legs
    for x in (118, 618):
        rect(x, 600, 26, 52, (92, 58, 36))
    # backrest
    rrect(88, 208, 604, 300, 46, INK)
    rrect(96, 216, 588, 284, 40, SOFA)
    # back cushions
    for x in (128, 392):
        rrect(x, 238, 244, 210, 34, INK)
        rrect(x + 6, 244, 232, 198, 30, SOFA_L)
    # seat base
    rrect(88, 448, 604, 168, 36, INK)
    rrect(96, 456, 588, 152, 32, SOFA_D)
    # seat cushions
    for x in (128, 392):
        rrect(x, 446, 244, 96, 26, INK)
        rrect(x + 6, 452, 232, 84, 22, SOFA_L)
    # arms
    for x in (66, 648):
        rrect(x, 330, 96, 282, 42, INK)
        rrect(x + 7, 337, 82, 268, 36, SOFA)
        ellipse(x + 48, 356, 34, 22, SOFA_L)
    # --- the evidence ---
    # big claw tears on the left back cushion
    claw_tears(168, 268, 1.05, 0.42)
    # claw tears on the right arm
    claw_tears(662, 392, 0.62, 0.3)
    # cat-shaped dent pressed into the right seat cushion
    ellipse(512, 492, 96, 34, SOFA_XD, 0.85)
    ellipse(512, 488, 84, 28, SOFA_D, 0.9)
    ellipse(452, 478, 34, 24, SOFA_XD, 0.8)          # dent head
    poly([(430, 466), (436, 442), (452, 460)], SOFA_XD)   # dent ears
    poly([(456, 458), (474, 440), (478, 464)], SOFA_XD)
    curve((586, 500), (626, 486), (618, 452), 13, SOFA_XD)  # dent tail curl
    # fur everywhere on the sofa
    for x, y, s in ((300, 300, 1.1), (350, 410, 0.9), (470, 300, 1.0), (590, 360, 1.2),
                    (210, 492, 1.0), (330, 512, 0.9), (610, 500, 1.0), (120, 420, 0.9),
                    (700, 470, 0.9), (520, 262, 0.85)):
        fur_tuft(x, y, s)
    # stuffing blobs spilling onto the seat and floor
    for x, y, r in ((250, 452, 16), (300, 466, 12), (180, 540, 14), (420, 560, 12),
                    (640, 566, 15), (560, 600, 11)):
        ellipse(x, y, r, r * 0.7, STUFF)
    # toppled cushion leaning on the floor in front
    cush = [(252, 548), (430, 522), (462, 632), (282, 664)]
    poly(cush, INK)
    inner = [(266, 556), (422, 532), (450, 624), (292, 652)]
    poly(inner, (232, 164, 60))
    claw_tears(316, 548, 0.7, 0.55, flap=(176, 118, 36))
    fur_tuft(404, 612, 1.1)
    fur_tuft(300, 636, 0.9)
    # throw pillow knocked askew, hanging off the right back cushion
    pillow = [(486, 252), (612, 292), (578, 402), (452, 362)]
    poly(pillow, INK)
    poly([(498, 266), (598, 300), (570, 388), (468, 354)], RUG)
    claw_tears(512, 292, 0.55, 0.5, flap=RUG_D)
    fur_tuft(560, 366, 1.0)
    # rim light under the cat-shaped dent so it reads as a pressed hollow
    curve((428, 508), (512, 536), (596, 508), 6, SOFA_L, 0.9)
    # shed fur and stuffing scattered on the rug, leading to the suspect
    for x, y, s in ((520, 656, 1.2), (620, 676, 1.1), (700, 652, 1.0), (380, 686, 1.1)):
        fur_tuft(x, y, s)
    for x, y, r in ((580, 640, 10), (668, 700, 9), (452, 646, 8)):
        ellipse(x, y, r, r * 0.7, STUFF)


def draw_cat():
    cx = 838
    ellipse(cx, 688, 128, 24, (0, 0, 0), 0.18)
    # tail curled neatly around the front
    curve((cx + 92, 640), (cx + 140, 700), (cx - 30, 706), 34, INK)
    curve((cx + 92, 640), (cx + 140, 700), (cx - 30, 706), 26, CAT)
    for t in (0.25, 0.5, 0.75):
        x = cx + 92 + (cx - 30 - (cx + 92)) * t
        line(x, 684, x + 6, 706, 7, CAT_D)
    # body (sitting pear)
    ellipse(cx, 566, 104, 122, INK)
    ellipse(cx, 566, 96, 114, CAT)
    ellipse(cx, 600, 56, 76, CREAM)  # chest/belly
    # haunches
    ellipse(cx - 82, 640, 42, 52, INK)
    ellipse(cx - 80, 640, 35, 45, CAT)
    ellipse(cx + 82, 640, 42, 52, INK)
    ellipse(cx + 80, 640, 35, 45, CAT)
    # front legs straight down, paws together - very well behaved
    for dx in (-30, 30):
        rrect(cx + dx - 19, 560, 38, 118, 18, INK)
        rrect(cx + dx - 14, 565, 28, 108, 14, CAT)
        ellipse(cx + dx, 682, 27, 17, INK)
        ellipse(cx + dx, 680, 22, 13, CREAM)
        for toe in (-8, 0, 8):
            line(cx + dx + toe, 672, cx + dx + toe, 684, 2.6, CAT_D)
    # body stripes
    for dx, dy in ((-84, 520), (84, 520), (-90, 566), (90, 566)):
        line(cx + dx, dy, cx + dx * 0.72, dy + 8, 8, CAT_D)
    # ears
    for sgn in (-1, 1):
        ear = [(cx + sgn * 38, 330), (cx + sgn * 92, 238), (cx + sgn * 104, 344)]
        poly(ear, INK)
        inner = [(cx + sgn * 52, 326), (cx + sgn * 86, 266), (cx + sgn * 92, 336)]
        poly(inner, PINK)
    # head - big, round, blameless
    ellipse(cx, 392, 112, 100, INK)
    ellipse(cx, 392, 104, 92, CAT)
    # forehead stripes
    for dx in (-34, 0, 34):
        line(cx + dx, 306, cx + dx, 336, 9, CAT_D)
    # cheeks / muzzle
    ellipse(cx - 34, 442, 42, 32, CREAM)
    ellipse(cx + 34, 442, 42, 32, CREAM)
    # huge innocent eyes looking straight at the viewer
    for dx in (-44, 44):
        ellipse(cx + dx, 392, 27, 34, INK)
        ellipse(cx + dx, 392, 23, 30, (255, 255, 255))
        ellipse(cx + dx, 396, 17, 23, GREEN)
        ellipse(cx + dx, 396, 9, 15, INK)
        ellipse(cx + dx - 6, 384, 6, 8, (255, 255, 255))
        ellipse(cx + dx + 7, 406, 3.5, 4.5, (255, 255, 255))
        # raised innocent brows
        curve((cx + dx - 24, 348), (cx + dx, 336), (cx + dx + 24, 348), 6, CAT_D)
    # tiny nose and small sweet smile
    poly([(cx - 11, 436), (cx + 11, 436), (cx, 450)], PINK)
    curve((cx, 450), (cx - 4, 462), (cx - 20, 460), 4.5, INK)
    curve((cx, 450), (cx + 4, 462), (cx + 20, 460), 4.5, INK)
    # blush
    ellipse(cx - 72, 436, 17, 10, PINK, 0.55)
    ellipse(cx + 72, 436, 17, 10, PINK, 0.55)
    # whiskers
    for sgn in (-1, 1):
        for dy, tilt in ((-8, -14), (2, 0), (12, 14)):
            line(cx + sgn * 52, 440 + dy, cx + sgn * 128, 440 + dy + tilt, 3, (255, 255, 255), 0.9)
    # a puff of sofa stuffing stuck on its head - the smoking gun
    for dx, dy, r in ((-58, 300, 15), (-42, 288, 12), (-72, 288, 10)):
        ellipse(cx + dx, dy, r, r * 0.75, STUFF)
    # golden halo, tilted just slightly
    for s in range(61):
        t = s / 60 * 2 * math.pi
        x = cx + 52 * math.cos(t)
        y = 252 + 15 * math.sin(t) + 8 * math.cos(t)
        ellipse(x, y, 6, 6, GOLD)


def main():
    draw_room()
    draw_sofa()
    draw_cat()
    # box downsample SSxSS -> final pixels
    raw = bytearray()
    for y in range(H):
        raw.append(0)
        for x in range(W):
            r = g = b = 0
            for dy in range(SS):
                base = ((y * SS + dy) * CW + x * SS) * 3
                for dx in range(SS):
                    i = base + dx * 3
                    r += buf[i]
                    g += buf[i + 1]
                    b += buf[i + 2]
            n = SS * SS
            raw += bytes((r // n, g // n, b // n))

    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    png = b"\x89PNG\r\n\x1a\n"
    png += chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
    png += chunk(b"IDAT", zlib.compress(bytes(raw), 9))
    png += chunk(b"IEND", b"")
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    with open(os.path.join(out_dir, "entry.png"), "wb") as f:
        f.write(png)


if __name__ == "__main__":
    main()
