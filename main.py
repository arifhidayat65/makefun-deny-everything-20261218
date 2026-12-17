#!/usr/bin/env python3
"""Deny Everything - an editorial cartoon drawn procedurally.

A golden retriever sits proudly in the middle of a sofa cushion that has
well and truly exploded, white fluff everywhere, wearing the unshakeable
calm of a dog who is certain nothing happened.  Pure standard library:
shapes are rasterised into a pixel buffer and encoded as a PNG by hand,
so the program runs anywhere Python 3 does, with no assets and no network.
Writes /output/entry.png (1024x1024).
"""
import math
import os
import struct
import sys
import zlib

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

W = H = 1024
SS = 2                      # supersample factor for smooth edges
CW, CH = W * SS, H * SS
buf = bytearray(CW * CH * 3)

INK = (43, 32, 28)          # warm near-black outline
WALL = (246, 226, 196)
WALL_SH = (238, 212, 175)
FLOOR = (196, 138, 92)
FLOOR_SH = (178, 120, 76)
RUG = (168, 74, 62)
RUG_SH = (146, 60, 50)
SOFA = (31, 122, 120)
SOFA_LT = (47, 150, 146)
SOFA_DK = (20, 92, 92)
SOFA_XDK = (13, 66, 68)
FLUFF = (255, 253, 248)
FLUFF_SH = (226, 222, 214)
FLUFF_LINE = (196, 190, 178)
GOLD = (232, 163, 61)
GOLD_LT = (246, 192, 102)
GOLD_DK = (196, 122, 38)
CREAM = (252, 231, 196)
NOSE = (52, 38, 34)
PINK = (238, 150, 140)


def _set(x, y, c):
    if 0 <= x < CW and 0 <= y < CH:
        i = (y * CW + x) * 3
        buf[i], buf[i + 1], buf[i + 2] = c


def _span(y, x0, x1, c):
    if y < 0 or y >= CH:
        return
    x0 = max(0, x0)
    x1 = min(CW - 1, x1)
    if x1 < x0:
        return
    i = (y * CW + x0) * 3
    row = bytes(c) * (x1 - x0 + 1)
    buf[i:i + len(row)] = row


def rect(x, y, w, h, c):
    for yy in range(int(y * SS), int((y + h) * SS)):
        _span(yy, int(x * SS), int((x + w) * SS) - 1, c)


def ellipse(cx, cy, rx, ry, c):
    cx, cy, rx, ry = cx * SS, cy * SS, rx * SS, ry * SS
    for yy in range(int(cy - ry), int(cy + ry) + 1):
        t = (yy - cy) / ry
        if abs(t) > 1:
            continue
        dx = rx * math.sqrt(1 - t * t)
        _span(yy, int(cx - dx), int(cx + dx), c)


def circle(cx, cy, r, c):
    ellipse(cx, cy, r, r, c)


def polygon(pts, c):
    p = [(x * SS, y * SS) for x, y in pts]
    ys = [q[1] for q in p]
    for yy in range(int(min(ys)), int(max(ys)) + 1):
        nodes = []
        for i in range(len(p)):
            x1, y1 = p[i]
            x2, y2 = p[(i + 1) % len(p)]
            if (y1 <= yy < y2) or (y2 <= yy < y1):
                nodes.append(x1 + (yy - y1) * (x2 - x1) / (y2 - y1))
        nodes.sort()
        for i in range(0, len(nodes) - 1, 2):
            _span(yy, int(nodes[i]), int(nodes[i + 1]), c)


def line(x1, y1, x2, y2, w, c):
    """Thick segment with round caps."""
    steps = max(2, int(math.hypot(x2 - x1, y2 - y1) * SS))
    for i in range(steps + 1):
        t = i / steps
        circle(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t, w / 2, c)


def polyline(pts, w, c):
    for a, b in zip(pts, pts[1:]):
        line(a[0], a[1], b[0], b[1], w, c)


def curve(p0, p1, p2, w, c, n=40):
    pts = []
    for i in range(n + 1):
        t = i / n
        x = (1 - t) ** 2 * p0[0] + 2 * (1 - t) * t * p1[0] + t * t * p2[0]
        y = (1 - t) ** 2 * p0[1] + 2 * (1 - t) * t * p1[1] + t * t * p2[1]
        pts.append((x, y))
    polyline(pts, w, c)
    return pts


def rrect(x, y, w, h, r, c):
    rect(x + r, y, w - 2 * r, h, c)
    rect(x, y + r, w, h - 2 * r, c)
    for cx, cy in ((x + r, y + r), (x + w - r, y + r),
                   (x + r, y + h - r), (x + w - r, y + h - r)):
        circle(cx, cy, r, c)


def rrect_outline(x, y, w, h, r, lw, c=INK):
    polyline([(x + r, y), (x + w - r, y)], lw, c)
    polyline([(x + r, y + h), (x + w - r, y + h)], lw, c)
    polyline([(x, y + r), (x, y + h - r)], lw, c)
    polyline([(x + w, y + r), (x + w, y + h - r)], lw, c)
    for cx, cy, a0 in ((x + r, y + r, 180), (x + w - r, y + r, 270),
                       (x + w - r, y + h - r, 0), (x + r, y + h - r, 90)):
        pts = [(cx + r * math.cos(math.radians(a0 + 90 * i / 12)),
                cy + r * math.sin(math.radians(a0 + 90 * i / 12)))
               for i in range(13)]
        polyline(pts, lw, c)


def ellipse_outline(cx, cy, rx, ry, lw, c=INK, a0=0, a1=360):
    n = 72
    pts = [(cx + rx * math.cos(math.radians(a0 + (a1 - a0) * i / n)),
            cy + ry * math.sin(math.radians(a0 + (a1 - a0) * i / n)))
           for i in range(n + 1)]
    polyline(pts, lw, c)


def fluff_puff(cx, cy, r, outline=True):
    lobes = [(0, 0, 0.78), (-0.52, 0.18, 0.52), (0.52, 0.18, 0.52),
             (-0.30, -0.34, 0.50), (0.32, -0.32, 0.48), (0, 0.38, 0.55)]
    if outline:
        for dx, dy, k in lobes:
            circle(cx + dx * r, cy + dy * r + r * 0.08, r * k, FLUFF_LINE)
    for dx, dy, k in lobes:
        circle(cx + dx * r, cy + dy * r, r * k * 0.94, FLUFF)
    ellipse(cx - r * 0.24, cy + r * 0.36, r * 0.40, r * 0.22, FLUFF_SH)
    circle(cx - r * 0.28, cy - r * 0.34, r * 0.24, (255, 255, 255))


# --- tiny stroke font for the speech bubble -------------------------------
FONT = {
    'W': [[(0, 0), (2, 10), (5, 3), (8, 10), (10, 0)]],
    'H': [[(0, 0), (0, 10)], [(10, 0), (10, 10)], [(0, 5), (10, 5)]],
    'A': [[(0, 10), (5, 0), (10, 10)], [(2.2, 6.5), (7.8, 6.5)]],
    'T': [[(0, 0), (10, 0)], [(5, 0), (5, 10)]],
    'C': [[(9, 2), (6, 0), (3, 0), (0, 3), (0, 7), (3, 10), (6, 10), (9, 8)]],
    'U': [[(0, 0), (0, 7), (3, 10), (7, 10), (10, 7), (10, 0)]],
    'S': [[(9, 2), (6, 0), (2, 0), (0, 3), (2, 5), (8, 6), (10, 8),
           (7, 10), (2, 10), (0, 8)]],
    'I': [[(2, 0), (8, 0)], [(5, 0), (5, 10)], [(2, 10), (8, 10)]],
    'O': [[(3, 0), (7, 0), (10, 3), (10, 7), (7, 10), (3, 10), (0, 7),
           (0, 3), (3, 0)]],
    'N': [[(0, 10), (0, 0), (10, 10), (10, 0)]],
    '?': [[(2, 2), (4, 0), (7, 0), (9, 2), (8, 5), (5, 6), (5, 8)]],
    ' ': [],
}


def text(s, cx, cy, size, c=INK, lw=7):
    cw = size * 1.22
    x = cx - cw * len(s) / 2
    for ch in s:
        for stroke in FONT.get(ch, []):
            polyline([(x + px * size / 10, cy - size / 2 + py * size / 10)
                      for px, py in stroke], lw, c)
        if ch == '?':
            circle(x + size / 2, cy + size * 0.62, lw * 0.62, c)
        x += cw


def draw():
    # room
    rect(0, 0, W, H, WALL)
    for i in range(9):                       # faint wallpaper stripes
        rect(40 + i * 118, 0, 34, 800, WALL_SH)
    rect(0, 796, W, H - 796, FLOOR)
    for i in range(6):
        line(0, 828 + i * 38, W, 818 + i * 38, 4, FLOOR_SH)
    line(0, 796, W, 796, 8, INK)
    ellipse(512, 918, 430, 78, RUG)          # rug
    ellipse_outline(512, 918, 430, 78, 7)
    ellipse(512, 918, 352, 56, RUG_SH)
    # picture frame, knocked crooked by the blast
    polygon([(96, 92), (268, 66), (292, 214), (120, 240)], (255, 250, 238))
    polyline([(96, 92), (268, 66), (292, 214), (120, 240), (96, 92)], 10, INK)
    circle(196, 138, 30, GOLD_LT)            # the portrait subject, unbothered
    ellipse(196, 196, 44, 26, GOLD)
    circle(186, 132, 4, INK)
    circle(206, 132, 4, INK)

    # sofa back and arms
    rrect(96, 372, 832, 330, 56, SOFA)
    rrect_outline(96, 372, 832, 330, 56, 9)
    rrect(120, 396, 784, 120, 40, SOFA_LT)
    for bx in (250, 512, 774):               # backrest buttons
        circle(bx, 456, 11, SOFA_XDK)
        circle(bx - 3, 452, 4, SOFA_LT)
    rrect(64, 540, 150, 300, 52, SOFA)       # arms
    rrect(810, 540, 150, 300, 52, SOFA)
    rrect_outline(64, 540, 150, 300, 52, 9)
    rrect_outline(810, 540, 150, 300, 52, 9)
    ellipse(139, 566, 62, 34, SOFA_LT)
    ellipse(885, 566, 62, 34, SOFA_LT)
    # intact side cushions
    rrect(214, 648, 190, 150, 30, SOFA_LT)
    rrect_outline(214, 648, 190, 150, 30, 8)
    rrect(620, 648, 190, 150, 30, SOFA_LT)
    rrect_outline(620, 648, 190, 150, 30, 8)
    circle(309, 722, 10, SOFA_XDK)
    circle(715, 722, 10, SOFA_XDK)
    # seat base + legs
    rrect(120, 786, 784, 74, 26, SOFA_DK)
    rrect_outline(120, 786, 784, 74, 26, 8)
    rect(168, 856, 30, 54, INK)
    rect(826, 856, 30, 54, INK)

    # the exploded centre cushion: dark crater, torn flaps, burst seam
    ellipse(512, 712, 150, 92, SOFA_XDK)
    flaps = [
        [(392, 668), (318, 596), (352, 700), (300, 742), (398, 742)],
        [(632, 668), (706, 596), (672, 700), (724, 742), (626, 742)],
        [(452, 632), (512, 552), (572, 632), (540, 668), (484, 668)],
        [(430, 776), (512, 838), (594, 776), (556, 744), (468, 744)],
    ]
    for f in flaps:
        polygon(f, SOFA)
        polyline(f + [f[0]], 7, INK)
    seam = [(404, 700), (448, 672), (486, 706), (524, 670), (562, 706),
            (604, 676), (628, 712)]
    polyline(seam, 6, (255, 240, 200))       # ripped stitching

    # torn cushion halves, flung either side of the throne
    for sign in (-1, 1):
        cx = 512 + sign * 238
        half = [(cx - sign * 20, 612), (cx + sign * 86, 588),
                (cx + sign * 104, 676), (cx + sign * 60, 742),
                (cx - sign * 44, 726), (cx - sign * 6, 676),
                (cx - sign * 52, 646)]
        polygon(half, SOFA_LT)
        polyline(half + [half[0]], 8, INK)
        zig = [(cx - sign * 44, 726), (cx - sign * 6, 676),
               (cx - sign * 52, 646), (cx - sign * 20, 612)]
        polyline(zig, 6, (255, 240, 200))
        fluff_puff(cx - sign * 30, 668, 34)
    # great drift of fluff the dog is enthroned on
    mound = [(330, 716, 74), (420, 676, 88), (512, 664, 96), (604, 676, 88),
             (694, 716, 74), (372, 762, 70), (470, 756, 82), (560, 756, 82),
             (652, 762, 70), (512, 716, 92)]
    for cx, cy, r in mound:
        fluff_puff(cx, cy, r)
    # fluff spilling over the sofa edge onto the rug
    for cx, cy, r in [(286, 830, 46), (392, 862, 54), (512, 878, 60),
                      (632, 862, 54), (738, 830, 46), (452, 918, 40),
                      (584, 922, 42), (330, 900, 34), (694, 900, 34)]:
        fluff_puff(cx, cy, r)

    # ---- the dog, sitting proudly in the middle of it all ----
    # tail, curled round with a cream tip, wagging at nobody
    curve((648, 700), (764, 700), (788, 606), 52, GOLD_DK)
    curve((648, 700), (764, 700), (788, 606), 36, GOLD)
    circle(788, 600, 30, CREAM)
    ellipse_outline(788, 600, 30, 30, 6)
    # haunches and body
    ellipse(398, 690, 86, 74, GOLD)
    ellipse(626, 690, 86, 74, GOLD)
    ellipse_outline(398, 690, 86, 74, 8, a0=95, a1=265)
    ellipse_outline(626, 690, 86, 74, 8, a0=-85, a1=85)
    polygon([(420, 470), (604, 470), (648, 716), (376, 716)], GOLD)
    ellipse(512, 596, 128, 142, GOLD)
    ellipse(512, 612, 82, 118, CREAM)        # chest bib
    curve((448, 500), (512, 560), (576, 500), 6, GOLD_DK)   # chest fluff line
    # front legs, planted squarely, paws crossed in innocence
    for lx in (452, 548):
        rrect(lx, 596, 56, 158, 26, GOLD)
        rrect_outline(lx, 596, 56, 158, 26, 7)
        ellipse(lx + 28, 756, 42, 24, GOLD_LT)
        ellipse_outline(lx + 28, 756, 42, 24, 7)
        line(lx + 14, 742, lx + 14, 762, 5, INK)   # toes
        line(lx + 42, 742, lx + 42, 762, 5, INK)
    # ears first, behind the head
    ellipse(392, 356, 52, 118, GOLD_DK)
    ellipse(632, 356, 52, 118, GOLD_DK)
    ellipse_outline(392, 356, 52, 118, 8)
    ellipse_outline(632, 356, 52, 118, 8)
    ellipse(398, 372, 28, 84, GOLD)
    ellipse(626, 372, 28, 84, GOLD)
    # head
    ellipse(512, 352, 138, 126, GOLD)
    ellipse_outline(512, 352, 138, 126, 9)
    ellipse(512, 286, 104, 62, GOLD_LT)      # forehead sheen
    # muzzle
    ellipse(512, 424, 84, 58, CREAM)
    ellipse_outline(512, 424, 84, 58, 7)
    ellipse(512, 398, 34, 24, NOSE)
    ellipse(500, 390, 12, 7, (120, 96, 88))
    line(512, 420, 512, 442, 6, INK)
    curve((512, 442), (486, 462), (458, 450), 7, INK)   # smug smile, left
    curve((512, 442), (540, 464), (570, 448), 7, INK)   # smug smile, right
    circle(570, 448, 7, INK)                 # smile dimple
    # eyes: half-lidded, glancing sideways at the viewer. Who, me?
    for ex in (448, 576):
        ellipse(ex, 336, 30, 26, (255, 255, 255))
        ellipse_outline(ex, 336, 30, 26, 6)
        circle(ex + 13, 340, 13, INK)        # pupils slid to the side
        circle(ex + 17, 334, 4, (255, 255, 255))
        polygon([(ex - 32, 322), (ex + 32, 322), (ex + 32, 336),
                 (ex - 32, 336)], GOLD)      # heavy lids
        line(ex - 32, 334, ex + 32, 334, 7, INK)
    curve((414, 292), (448, 276), (482, 290), 9, GOLD_DK)  # raised brows
    curve((542, 290), (576, 276), (610, 292), 9, GOLD_DK)
    ellipse(418, 402, 26, 15, PINK)          # blush of the falsely accused
    ellipse(606, 402, 26, 15, PINK)
    # a tuft of evidence worn as a hat, and one on the nose
    fluff_puff(512, 222, 44)
    fluff_puff(468, 240, 30)
    fluff_puff(556, 240, 30)
    fluff_puff(548, 386, 17)

    # airborne fluff + motion swooshes
    for cx, cy, r in [(196, 470, 34), (262, 356, 26), (838, 430, 38),
                      (764, 300, 24), (150, 640, 28), (884, 640, 30),
                      (322, 240, 22), (700, 196, 20), (96, 420, 20),
                      (936, 520, 22)]:
        fluff_puff(cx, cy, r)
    for p0, p1, p2 in [((240, 520), (300, 470), (372, 462)),
                       ((784, 520), (724, 470), (652, 462)),
                       ((286, 300), (340, 262), (404, 258)),
                       ((738, 262), (700, 232), (648, 230))]:
        curve(p0, p1, p2, 6, FLUFF_LINE)
    # one torn fabric scrap still fluttering down
    polygon([(812, 196), (872, 168), (884, 226), (830, 244)], SOFA_LT)
    polyline([(812, 196), (872, 168), (884, 226), (830, 244), (812, 196)],
             6, INK)

    # speech bubble: the entire defence
    polygon([(664, 300), (724, 196), (772, 268)], FLUFF)
    ellipse(786, 148, 212, 96, FLUFF)
    ellipse_outline(786, 148, 212, 96, 8)
    polyline([(664, 300), (724, 196)], 8, INK)
    polyline([(724, 196), (772, 268)], 8, INK)
    ellipse(786, 148, 198, 84, FLUFF)       # clean bubble interior
    text("WHAT", 786, 106, 40)
    text("CUSHION?", 786, 166, 40)


def encode_png():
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

    ihdr = struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
            + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
            + chunk(b"IEND", b""))


def main():
    draw()
    png = encode_png()
    out = "/output/entry.png"
    try:
        os.makedirs("/output", exist_ok=True)
        with open(out, "wb") as f:
            f.write(png)
    except OSError:
        out = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                           "entry.png")
        with open(out, "wb") as f:
            f.write(png)
    print(f"wrote {out} ({len(png)} bytes, {W}x{H})")


if __name__ == "__main__":
    main()
