#!/usr/bin/env python3
"""Sleepy owl barista pouring a crooked latte heart.

Pure-stdlib procedural illustration. Renders at 2048x2048 and box-downscales
to a 1024x1024 PNG written to /output/entry.png (or $OUTPUT_PATH).
"""
import math
import os
import struct
import zlib

SS = 2                 # supersample factor
W = H = 1024 * SS      # internal canvas
OUT = 1024

buf = bytearray(W * H * 3)


def C(hexs):
    return (int(hexs[0:2], 16), int(hexs[2:4], 16), int(hexs[4:6], 16))


def blend(i, col, a):
    if a >= 0.999:
        buf[i] = col[0]; buf[i + 1] = col[1]; buf[i + 2] = col[2]
    elif a > 0.001:
        ia = 1.0 - a
        buf[i] = int(buf[i] * ia + col[0] * a)
        buf[i + 1] = int(buf[i + 1] * ia + col[1] * a)
        buf[i + 2] = int(buf[i + 2] * ia + col[2] * a)


def scan(x0, y0, x1, y1, test, col, a=1.0):
    """Fill pixels (in 1024-space coords) whose centre passes test(x, y)."""
    ix0 = max(0, int(x0 * SS)); ix1 = min(W - 1, int(x1 * SS) + 1)
    iy0 = max(0, int(y0 * SS)); iy1 = min(H - 1, int(y1 * SS) + 1)
    inv = 1.0 / SS
    for iy in range(iy0, iy1 + 1):
        y = (iy + 0.5) * inv
        base = iy * W
        for ix in range(ix0, ix1 + 1):
            if test((ix + 0.5) * inv, y):
                blend((base + ix) * 3, col, a)


def rect(x0, y0, x1, y1, col, a=1.0):
    scan(x0, y0, x1, y1, lambda x, y: x0 <= x <= x1 and y0 <= y <= y1, col, a)


def rrect(x0, y0, x1, y1, r, col, a=1.0):
    def t(x, y):
        cx = min(max(x, x0 + r), x1 - r)
        cy = min(max(y, y0 + r), y1 - r)
        return (x - cx) ** 2 + (y - cy) ** 2 <= r * r
    scan(x0, y0, x1, y1, t, col, a)


def ellipse(cx, cy, rx, ry, col, a=1.0, rot=0.0):
    cs, sn = math.cos(rot), math.sin(rot)
    ext = math.hypot(rx, ry)
    def t(x, y):
        dx, dy = x - cx, y - cy
        u = (dx * cs + dy * sn) / rx
        v = (-dx * sn + dy * cs) / ry
        return u * u + v * v <= 1.0
    scan(cx - ext, cy - ext, cx + ext, cy + ext, t, col, a)


def circle(cx, cy, r, col, a=1.0):
    ellipse(cx, cy, r, r, col, a)


def ring(cx, cy, r, wdt, col, a=1.0, a0=0.0, a1=6.2832):
    def t(x, y):
        dx, dy = x - cx, y - cy
        d = math.hypot(dx, dy)
        if abs(d - r) > wdt / 2:
            return False
        ang = math.atan2(dy, dx)
        if ang < 0:
            ang += 6.283185307
        return a0 <= ang <= a1
    scan(cx - r - wdt, cy - r - wdt, cx + r + wdt, cy + r + wdt, t, col, a)


def poly(pts, col, a=1.0):
    xs = [p[0] for p in pts]; ys = [p[1] for p in pts]
    n = len(pts)
    def t(x, y):
        inside = False
        j = n - 1
        for i in range(n):
            xi, yi = pts[i]; xj, yj = pts[j]
            if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / (yj - yi) + xi:
                inside = not inside
            j = i
        return inside
    scan(min(xs), min(ys), max(xs), max(ys), t, col, a)


def capsule(p, q, wdt, col, a=1.0):
    px, py = p; qx, qy = q
    dx, dy = qx - px, qy - py
    L2 = dx * dx + dy * dy or 1.0
    hw = wdt / 2
    def t(x, y):
        s = ((x - px) * dx + (y - py) * dy) / L2
        s = 0.0 if s < 0 else (1.0 if s > 1 else s)
        ex, ey = px + s * dx - x, py + s * dy - y
        return ex * ex + ey * ey <= hw * hw
    scan(min(px, qx) - hw, min(py, qy) - hw, max(px, qx) + hw, max(py, qy) + hw, t, col, a)


def stroke(pts, wdt, col, a=1.0):
    for i in range(len(pts) - 1):
        capsule(pts[i], pts[i + 1], wdt, col, a)


def bezier(p0, p1, p2, p3, wdt, col, a=1.0, taper=1.0):
    pts = []
    steps = 42
    for i in range(steps + 1):
        s = i / steps; u = 1 - s
        pts.append((u**3 * p0[0] + 3 * u * u * s * p1[0] + 3 * u * s * s * p2[0] + s**3 * p3[0],
                    u**3 * p0[1] + 3 * u * u * s * p1[1] + 3 * u * s * s * p2[1] + s**3 * p3[1]))
    for i in range(steps):
        w = wdt * (1.0 - (1.0 - taper) * i / steps)
        capsule(pts[i], pts[i + 1], w, col, a)


def heart(cx, cy, s, col, a=1.0, crooked=0.0, flat=1.0):
    """Heart from two lobes + tapering body. crooked>0: left lobe huge,
    right lobe small and droopy, tip bent sideways -- the comedy payoff."""
    big = s * (0.52 + 0.16 * crooked)
    small = s * (0.52 - 0.20 * crooked)
    lx, ly = cx - s * 0.46, cy - s * 0.30 * flat
    rx_, ry_ = cx + s * (0.46 + 0.10 * crooked), cy - s * (0.30 - 0.16 * crooked) * flat
    tip = (cx + s * 0.55 * crooked, cy + s * 0.95 * flat)
    notch = (cx + s * 0.18 * crooked, cy - s * 0.34 * flat)
    ellipse(lx, ly, big, big * flat, col, a)
    ellipse(rx_, ry_, small, small * flat, col, a)
    poly([(lx - big * 0.92, ly + big * 0.25 * flat), notch,
          (rx_ + small * 0.95, ry_ + small * 0.3 * flat),
          (cx + s * (0.62 + 0.30 * crooked), cy + s * 0.42 * flat), tip,
          (cx - s * 0.55, cy + s * 0.40 * flat)], col, a)


# ---------------------------------------------------------------- palette
WALL_T, WALL_B = C("f7dfc2"), C("f3c9a4")
CREAM = C("fff3dd"); PAPER = C("fffaf0")
WOOD, WOOD_D, WOOD_L = C("9a6238"), C("7a4a28"), C("b57f4c")
OWL, OWL_D, OWL_L = C("a06a3f"), C("7c4f2a"), C("c08b57")
BELLY = C("f6e3c2"); FACE = C("f9ecd2")
TEAL, TEAL_D, SAGE = C("3e8f83"), C("2c6e64"), C("7fb069")
ORANGE, BLUSH = C("f08c2e"), C("f4a58a")
INK = C("3b2a20"); WHITE = C("ffffff")
STEEL, STEEL_D = C("cfd6da"), C("93a1a8")
COFFEE, COFFEE_D = C("8a5527"), C("6e3f1c")
SUN = C("ffd66e"); SKY = C("ffe9b8")
PURPLE = C("7a6fb0")


def draw():
    # ---- wall: vertical gradient
    for iy in range(H):
        f = iy / H
        col = bytes((int(WALL_T[k] * (1 - f) + WALL_B[k] * f) for k in range(3)))
        row = col * W
        buf[iy * W * 3:(iy + 1) * W * 3] = row
    # soft morning glow, upper left
    ellipse(210, 210, 430, 380, C("ffe6b0"), 0.35)
    ellipse(210, 210, 280, 240, C("fff0c4"), 0.35)

    # ---- arched window, left
    def arch(x0, y0, x1, y1):
        r = (x1 - x0) / 2
        return lambda x, y: (x0 <= x <= x1 and y0 + r <= y <= y1) or \
            ((x - (x0 + r)) ** 2 + (y - (y0 + r)) ** 2 <= r * r and y <= y0 + r)
    scan(52, 92, 318, 560, arch(52, 92, 318, 560), WOOD_D)
    scan(68, 108, 302, 544, arch(68, 108, 302, 544), SKY)
    circle(140, 215, 46, SUN)                       # little sun
    ring(140, 215, 62, 7, SUN, 0.55)
    _a = arch(68, 108, 302, 544)
    scan(68, 380, 302, 544, lambda x, y: _a(x, y) and ((x-120)/150)**2 + ((y-470)/90)**2 <= 1, C("b7d69a"))
    scan(68, 420, 302, 544, lambda x, y: _a(x, y) and ((x-270)/130)**2 + ((y-500)/80)**2 <= 1, C("9cc47e"))
    ellipse(235, 180, 52, 20, WHITE, 0.85)          # cloud
    ellipse(262, 168, 34, 17, WHITE, 0.85)
    rect(178, 120, 192, 544, WOOD_D)                # mullions
    rect(68, 330, 302, 344, WOOD_D)
    rect(40, 548, 330, 572, WOOD)                   # sill
    # plant on sill
    poly([(84, 548), (132, 548), (124, 510), (92, 510)], C("c96f4a"))
    for dx, dy, rot in ((-16, -34, -0.6), (0, -46, 0.0), (16, -34, 0.6)):
        ellipse(108 + dx, 512 + dy, 11, 26, SAGE, 1.0, rot)

    # ---- menu board, top right
    rrect(768, 84, 972, 268, 14, WOOD_D)
    rrect(782, 98, 958, 254, 10, C("44584f"))
    heart(824, 132, 17, C("ffd9a0"))
    for i, wdt in enumerate((96, 74, 88, 58)):
        rrect(782 + 26, 162 + i * 24, 782 + 26 + wdt + 40, 172 + i * 24, 5, C("e8f0e4"), 0.85)

    # ---- hanging lamps
    for lx, ly in ((470, 150), (660, 108)):
        rect(lx - 3, 0, lx + 3, ly, INK, 0.75)
        poly([(lx - 52, ly + 44), (lx + 52, ly + 44), (lx + 24, ly), (lx - 24, ly)], TEAL_D)
        circle(lx, ly + 52, 17, SUN)
        ellipse(lx, ly + 78, 86, 40, SUN, 0.20)

    # ---- bunting across the top
    bezier((330, 40), (520, 110), (700, 110), (880, 30), 4, WOOD_D, 0.8)
    for i, (bx, by, bc) in enumerate(((430, 74, BLUSH), (520, 90, SUN), (610, 90, SAGE), (700, 76, TEAL))):
        poly([(bx - 24, by), (bx + 24, by), (bx, by + 44)], bc)

    # ---- counter
    rect(0, 796, 1024, 1024, WOOD)
    rect(0, 796, 1024, 826, WOOD_L)
    rect(0, 826, 1024, 838, WOOD_D)
    for i in range(6):
        rect(30 + i * 172, 880, 150 + i * 172, 892, WOOD_D, 0.55)
        rect(90 + i * 172, 952, 210 + i * 172, 964, WOOD_D, 0.45)
    ellipse(512, 812, 560, 26, C("000000"), 0.10)

    # ================================================================= owl
    cx, cy = 398, 520
    # ear tufts
    poly([(cx - 178, cy - 196), (cx - 226, cy - 318), (cx - 96, cy - 238)], OWL_D)
    poly([(cx + 178, cy - 196), (cx + 232, cy - 310), (cx + 96, cy - 238)], OWL_D)
    poly([(cx - 172, cy - 210), (cx - 206, cy - 292), (cx - 112, cy - 232)], OWL)
    poly([(cx + 172, cy - 210), (cx + 210, cy - 286), (cx + 112, cy - 232)], OWL)
    # body
    ellipse(cx, cy + 30, 232, 272, OWL)
    ellipse(cx, cy + 30, 232, 272, OWL_D, 0.0)  # (keeps painter order clear)
    ellipse(cx - 60, cy - 90, 170, 190, OWL_L, 0.45)   # warm highlight
    # messy head feathers
    for (x0, y0, x1, y1) in ((-34, -252, -56, -290), (2, -262, -1, -302),
                             (40, -252, 62, -288), (-196, -118, -238, -140),
                             (198, -104, 240, -120), (-208, -28, -248, -30)):
        capsule((cx + x0, cy + y0), (cx + x1, cy + y1), 19, OWL_D)
        capsule((cx + x0, cy + y0), (cx + x1, cy + y1), 11, OWL)
    # face disc
    ellipse(cx, cy - 96, 176, 152, FACE)
    ellipse(cx - 84, cy - 104, 92, 96, FACE)
    ellipse(cx + 84, cy - 104, 92, 96, FACE)
    # belly
    ellipse(cx, cy + 148, 152, 148, BELLY)
    for i in range(3):  # belly scallops peeking above apron
        ring(cx - 62 + i * 62, cy + 62, 26, 6, C("e3c491"), 0.9, 0.15, 2.99)

    # ---- apron (sage/teal) over belly
    poly([(cx - 138, cy + 44), (cx + 138, cy + 44), (cx + 168, cy + 268),
          (cx + 120, cy + 296), (cx - 120, cy + 296), (cx - 168, cy + 268)], TEAL)
    ellipse(cx, cy + 44, 138, 34, TEAL)
    capsule((cx - 100, cy + 46), (cx - 132, cy + 2), 24, TEAL_D)   # straps
    capsule((cx + 100, cy + 46), (cx + 132, cy + 2), 24, TEAL_D)
    capsule((cx - 150, cy + 66), (cx + 150, cy + 66), 10, TEAL_D, 0.8)
    rrect(cx - 66, cy + 178, cx + 66, cy + 268, 16, TEAL_D)        # pocket
    rrect(cx - 66, cy + 178, cx + 66, cy + 200, 10, SAGE)
    heart(cx, cy + 122, 30, C("ffd9a0"))                           # badge heart
    circle(cx - 96, cy + 44, 9, C("ffd9a0"))
    circle(cx + 96, cy + 44, 9, C("ffd9a0"))

    # ---- left wing resting on counter
    ellipse(cx - 206, cy + 116, 44, 142, OWL_D, 1.0, 0.28)
    ellipse(cx - 212, cy + 124, 31, 122, OWL, 1.0, 0.28)
    for i in range(3):
        bezier((cx - 246 + i * 20, cy + 40), (cx - 258 + i * 20, cy + 140),
               (cx - 244 + i * 20, cy + 210), (cx - 226 + i * 18, cy + 254), 6, OWL_D, 0.65)

    # ---- face: blush, beak
    ellipse(cx - 138, cy - 28, 34, 20, BLUSH, 0.75)
    ellipse(cx + 138, cy - 28, 34, 20, BLUSH, 0.75)
    poly([(cx - 26, cy - 58), (cx + 26, cy - 58), (cx, cy - 14)], ORANGE)
    poly([(cx - 26, cy - 58), (cx + 26, cy - 58), (cx, cy - 38)], C("ffb056"))

    # ---- eyes. Viewer-left eye: half closed. Viewer-right: more open.
    def eye(ex, ey, lid):
        ellipse(ex, ey, 62, 68, WHITE)
        ellipse(ex, ey, 62, 68, INK, 0.0)
        circle(ex + 6, ey + 16, 34, INK)                 # iris low = sleepy
        circle(ex + 18, ey + 2, 11, WHITE)
        circle(ex - 6, ey + 30, 6, WHITE, 0.9)
        # eyelid sweeping down from the top
        def lidtest(x, y):
            u = (x - ex) / 66.0
            if abs(u) > 1:
                return False
            edge = ey - 68 + lid * 118 * (1 - 0.35 * u * u) + 14 * u
            return y <= edge and ((x - ex) / 64) ** 2 + ((y - ey) / 70) ** 2 <= 1.02
        scan(ex - 70, ey - 76, ex + 70, ey + 76, lidtest, OWL_L)
        # lash line along lid edge
        pts = []
        for i in range(25):
            u = -1 + 2 * i / 24
            pts.append((ex + 62 * u, ey - 68 + lid * 118 * (1 - 0.35 * u * u) + 14 * u))
        stroke(pts, 9, OWL_D)
        for u in (-0.8, -0.35, 0.15, 0.65):              # lashes
            lx = ex + 62 * u
            ly = ey - 68 + lid * 118 * (1 - 0.35 * u * u) + 14 * u
            capsule((lx, ly), (lx + 10 * u, ly + 17), 6, OWL_D)
        # sleepy under-eye curve
        ring(ex, ey + 6, 58, 6, C("d9b98a"), 0.9, 0.5, 2.64)
    eye(cx - 86, cy - 118, 0.62)     # half-closed hero eye
    eye(cx + 86, cy - 118, 0.30)     # more open, still drowsy
    # raised sleepy brows
    bezier((cx - 150, cy - 216), (cx - 100, cy - 238), (cx - 48, cy - 232), (cx - 26, cy - 210), 10, OWL_D)
    bezier((cx + 30, cy - 222), (cx + 80, cy - 244), (cx + 132, cy - 236), (cx + 152, cy - 212), 10, OWL_D)

    # ---- Zzz drifting up-right of the head
    def zed(zx, zy, s, col, a):
        stroke([(zx - s, zy - s), (zx + s, zy - s), (zx - s, zy + s), (zx + s, zy + s)], s * 0.42, col, a)
    zed(cx + 226, cy - 196, 15, PURPLE, 0.95)
    zed(cx + 268, cy - 248, 21, PURPLE, 0.8)
    zed(cx + 316, cy - 308, 27, PURPLE, 0.62)

    # ---- feet on the counter edge
    for fx in (cx - 92, cx + 92):
        ellipse(fx, 800, 44, 17, ORANGE)
        for t in (-26, 0, 26):
            capsule((fx + t, 806), (fx + t * 1.25, 824), 13, ORANGE)

    # ============================================================ pitcher
    # right wing reaching out to hold it (behind pitcher)
    bezier((cx + 196, cy + 66), (cx + 300, cy + 30), (640, 520), (700, 500), 74, OWL_D)
    bezier((cx + 196, cy + 66), (cx + 300, cy + 30), (640, 520), (700, 500), 54, OWL)
    # tilted stainless pitcher, spout low-left
    px, py = 742, 512
    poly([(px - 96, py - 66), (px + 74, py - 104), (px + 96, py + 62),
          (px + 40, py + 104), (px - 66, py + 88), (px - 108, py - 6)], STEEL)
    poly([(px - 96, py - 66), (px - 30, py - 80), (px - 18, py + 96),
          (px - 66, py + 88), (px - 108, py - 6)], C("e8eef1"))
    poly([(px + 34, py - 96), (px + 74, py - 104), (px + 96, py + 62),
          (px + 40, py + 104), (px + 22, py + 40)], STEEL_D, 0.75)
    ellipse(px - 8, py - 84, 88, 26, STEEL_D, 1.0, -0.22)      # rim
    ellipse(px - 8, py - 84, 74, 19, PAPER, 1.0, -0.22)        # milk surface
    poly([(px - 96, py - 66), (px - 138, py - 30), (px - 104, py + 2)], STEEL)  # spout
    ring(px + 108, py - 6, 44, 17, STEEL_D, 1.0, 4.2, 8.2)     # handle
    # wing tip gripping handle
    ellipse(px + 116, py + 22, 30, 44, OWL, 1.0, 0.5)
    for i in range(3):
        capsule((px + 100 + i * 16, py + 52), (px + 96 + i * 16, py + 80), 7, OWL_D, 0.8)

    # ================================================================ mug
    mx, my = 736, 742                      # top centre of the big mug
    ellipse(mx, 972, 226, 30, C("000000"), 0.16)               # shadow
    ellipse(mx, 966, 196, 26, C("e9d8bd"))                     # saucer
    ellipse(mx, 958, 150, 19, C("dcc39e"))
    # handle (behind body, right side)
    ring(mx + 196, my + 108, 72, 34, TEAL_D, 1.0, 4.55, 7.85)
    ring(mx + 196, my + 108, 72, 22, TEAL, 1.0, 4.55, 7.85)
    # body: tapered, rounded bottom
    def mugbody(x, y):
        if y < my or y > my + 216:
            return False
        f = (y - my) / 216
        half = 196 - 34 * f
        if y > my + 176:
            g = (y - my - 176) / 40
            half *= math.sqrt(max(0.0, 1 - 0.55 * g * g))
        return abs(x - mx) <= half
    scan(mx - 200, my, mx + 200, my + 220, mugbody, TEAL)
    scan(mx - 200, my, mx - 96, my + 220,
         lambda x, y: mugbody(x, y) and x < mx - 96, C("57a99b"))
    scan(mx + 120, my, mx + 200, my + 220,
         lambda x, y: mugbody(x, y) and x > mx + 120, TEAL_D, 0.8)
    heart(mx, my + 128, 40, CREAM, 0.95)                       # mug emblem
    # rim + latte surface (wide ellipse, seen from slightly above)
    ellipse(mx, my, 198, 74, CREAM)
    ellipse(mx, my, 184, 64, COFFEE_D)
    ellipse(mx, my - 2, 176, 59, COFFEE)
    ellipse(mx - 56, my - 14, 96, 30, C("a06a35"), 0.8)
    # THE crooked heart: huge left lobe, tiny droopy right lobe, bent tip
    heart(mx - 6, my - 4, 108, CREAM, 1.0, crooked=1.0, flat=0.52)
    ellipse(mx + 20, my - 47, 23, 15, COFFEE)                  # carve the notch
    bezier((mx + 52, my + 34), (mx + 84, my + 44), (mx + 104, my + 30), (mx + 108, my + 12), 13, CREAM, 0.95, taper=0.4)
    circle(mx + 118, my + 22, 10, CREAM, 0.95)                 # splatter dots
    circle(mx - 138, my + 16, 8, CREAM, 0.9)
    circle(mx + 96, my - 30, 6, CREAM, 0.85)

    # ---- milk stream: pitcher spout -> heart, drawn over everything
    bezier((px - 130, py - 24), (634, 562), (662, 642), (mx - 26, my - 16), 19, WHITE, 0.97, taper=0.6)
    ellipse(mx - 26, my - 12, 30, 11, WHITE, 0.95)             # splash pool
    circle(mx - 62, my - 26, 7, WHITE, 0.95)
    circle(mx + 8, my - 30, 5, WHITE, 0.9)

    # ---- steam curls either side of the stream
    for sx, ph in ((mx - 140, 0.0), (mx + 148, 1.6)):
        pts = [(sx + 20 * math.sin(ph + i * 0.34), my - 70 - i * 11) for i in range(15)]
        stroke(pts, 12, C("f9ecdc"), 1.0)

    # ---- counter props: croissant + coffee beans
    ellipse(150, 884, 86, 20, C("e9d8bd"))
    for i, (ox, r) in enumerate(((-56, 30), (-28, 40), (4, 46), (36, 40), (62, 30))):
        circle(150 + ox, 862 - (r - 30) // 2, r, C("d99a4e") if i % 2 else C("c9853c"))
    for ox in (-40, -12, 20, 50):
        capsule((150 + ox, 838), (150 + ox + 8, 882), 6, C("a96a2c"), 0.8)
    for bx, by, rot in ((452, 908, 0.5), (500, 936, -0.4), (416, 948, 1.1),
                        (548, 902, 0.2), (972, 918, 0.7), (922, 952, -0.6)):
        ellipse(bx, by, 21, 14, COFFEE_D, 1.0, rot)
        capsule((bx - 14 * math.cos(rot), by - 14 * math.sin(rot)),
                (bx + 14 * math.cos(rot), by + 14 * math.sin(rot)), 5, C("4c2c12"))
    # scattered crumbs / sparkle near heart
    for sx, sy in ((560, 640), (922, 620), (884, 556)):
        capsule((sx - 14, sy), (sx + 14, sy), 6, SUN, 0.9)
        capsule((sx, sy - 14), (sx, sy + 14), 6, SUN, 0.9)


def write_png(path):
    raw = bytearray()
    # box downscale SS x SS -> 1
    for oy in range(OUT):
        raw.append(0)
        for ox in range(OUT):
            r = g = b = 0
            for dy in range(SS):
                base = ((oy * SS + dy) * W + ox * SS) * 3
                for dx in range(SS):
                    i = base + dx * 3
                    r += buf[i]; g += buf[i + 1]; b += buf[i + 2]
            n = SS * SS
            raw += bytes((r // n, g // n, b // n))
    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", OUT, OUT, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
           + chunk(b"IEND", b""))
    parent = os.path.dirname(os.path.abspath(path))
    os.makedirs(parent, exist_ok=True)
    with open(path, "wb") as f:
        f.write(png)
    os.chmod(path, 0o644)


if __name__ == "__main__":
    draw()
    write_png(os.environ.get("OUTPUT_PATH", "/output/entry.png"))
