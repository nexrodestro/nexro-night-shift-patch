#!/usr/bin/env python3
"""Night Shift Operator mission patch. Pure stdlib, deterministic.

Draws a retro-futuristic sleeve patch at 2x supersample and box-downsamples
to a 1024x1024 PNG: navy field, cream/orange rings, arc lettering,
crescent moon, robot operator head with amber visor, orbit ring, stars.
"""
import math
import os
import struct
import sys
import zlib

SS = 2
W = 1024 * SS
CX = CY = W // 2

NAVY = (11, 18, 48)
NAVY2 = (16, 28, 74)
CREAM = (246, 234, 205)
ORANGE = (238, 108, 38)
RED = (205, 52, 44)
GOLD = (250, 184, 64)
TEAL = (46, 196, 182)
TEAL_D = (18, 92, 104)
INK = (7, 10, 30)

buf = [bytearray(bytes(NAVY) * W) for _ in range(W)]


def span(y, x0, x1, col):
    if y < 0 or y >= W:
        return
    x0 = max(0, int(x0))
    x1 = min(W - 1, int(x1))
    if x1 < x0:
        return
    row = buf[y]
    px = bytes(col)
    row[x0 * 3:(x1 + 1) * 3] = px * (x1 - x0 + 1)


def disc(cx, cy, r, col):
    r = float(r)
    for y in range(int(cy - r), int(cy + r) + 1):
        dy = y - cy
        if abs(dy) > r:
            continue
        dx = math.sqrt(r * r - dy * dy)
        span(y, cx - dx, cx + dx, col)


def ring(cx, cy, r_out, r_in, col):
    for y in range(int(cy - r_out), int(cy + r_out) + 1):
        dy = y - cy
        if abs(dy) > r_out:
            continue
        dxo = math.sqrt(r_out * r_out - dy * dy)
        if abs(dy) < r_in:
            dxi = math.sqrt(r_in * r_in - dy * dy)
            span(y, cx - dxo, cx - dxi, col)
            span(y, cx + dxi, cx + dxo, col)
        else:
            span(y, cx - dxo, cx + dxo, col)


def poly(pts, col):
    ys = [p[1] for p in pts]
    for y in range(int(min(ys)), int(max(ys)) + 1):
        xs = []
        n = len(pts)
        for i in range(n):
            x1, y1 = pts[i]
            x2, y2 = pts[(i + 1) % n]
            if (y1 <= y < y2) or (y2 <= y < y1):
                xs.append(x1 + (y - y1) * (x2 - x1) / (y2 - y1))
        xs.sort()
        for i in range(0, len(xs) - 1, 2):
            span(y, xs[i], xs[i + 1], col)


def line(x1, y1, x2, y2, w, col):
    dx, dy = x2 - x1, y2 - y1
    ln = math.hypot(dx, dy) or 1.0
    nx, ny = -dy / ln * w / 2, dx / ln * w / 2
    poly([(x1 + nx, y1 + ny), (x2 + nx, y2 + ny),
          (x2 - nx, y2 - ny), (x1 - nx, y1 - ny)], col)
    disc(x1, y1, w / 2, col)
    disc(x2, y2, w / 2, col)


def rect(x0, y0, x1, y1, col):
    for y in range(int(y0), int(y1) + 1):
        span(y, x0, x1, col)


def rrect(x0, y0, x1, y1, r, col):
    rect(x0 + r, y0, x1 - r, y1, col)
    rect(x0, y0 + r, x1, y1 - r, col)
    for cx, cy in ((x0 + r, y0 + r), (x1 - r, y0 + r),
                   (x0 + r, y1 - r), (x1 - r, y1 - r)):
        disc(cx, cy, r, col)


def star4(cx, cy, r, col, waist=0.22):
    pts = []
    for i in range(8):
        a = -math.pi / 2 + i * math.pi / 4
        rr = r if i % 2 == 0 else r * waist
        pts.append((cx + rr * math.cos(a), cy + rr * math.sin(a)))
    poly(pts, col)


def star5(cx, cy, r, col):
    pts = []
    for i in range(10):
        a = -math.pi / 2 + i * math.pi / 5
        rr = r if i % 2 == 0 else r * 0.45
        pts.append((cx + rr * math.cos(a), cy + rr * math.sin(a)))
    poly(pts, col)


# Stroke font: each glyph is a list of polylines in a unit box (y down).
def _arc(cx, cy, rx, ry, a0, a1, n=14):
    return [(cx + rx * math.cos(a0 + (a1 - a0) * i / n),
             cy + ry * math.sin(a0 + (a1 - a0) * i / n)) for i in range(n + 1)]


FONT = {
    "N": [[(0, 1), (0, 0), (1, 1), (1, 0)]],
    "I": [[(0.5, 0), (0.5, 1)], [(0.12, 0), (0.88, 0)], [(0.12, 1), (0.88, 1)]],
    "G": [_arc(0.5, 0.5, 0.48, 0.5, -0.8, -5.93, 22) + [(0.56, 0.58)]],
    "H": [[(0, 0), (0, 1)], [(1, 0), (1, 1)], [(0, 0.5), (1, 0.5)]],
    "T": [[(0, 0), (1, 0)], [(0.5, 0), (0.5, 1)]],
    "S": [[(0.92, 0.18), (0.62, 0.0), (0.3, 0.04), (0.1, 0.24), (0.16, 0.44),
           (0.5, 0.55), (0.86, 0.64), (0.92, 0.84), (0.66, 1.0), (0.3, 0.98),
           (0.06, 0.82)]],
    "F": [[(0.95, 0), (0, 0), (0, 1)], [(0, 0.48), (0.78, 0.48)]],
    "O": [_arc(0.5, 0.5, 0.48, 0.5, 0, 2 * math.pi, 24)],
    "P": [[(0, 1), (0, 0), (0.72, 0)] + _arc(0.72, 0.26, 0.28, 0.26, -math.pi / 2, math.pi / 2) + [(0, 0.52)]],
    "E": [[(0.95, 0), (0, 0), (0, 1), (0.95, 1)], [(0, 0.5), (0.8, 0.5)]],
    "R": [[(0, 1), (0, 0), (0.7, 0)] + _arc(0.7, 0.25, 0.3, 0.25, -math.pi / 2, math.pi / 2) + [(0, 0.5)],
          [(0.45, 0.5), (1, 1)]],
    "A": [[(0, 1), (0.5, 0), (1, 1)], [(0.24, 0.62), (0.76, 0.62)]],
    "2": [_arc(0.5, 0.3, 0.42, 0.3, math.pi, 0.15) + [(0.08, 0.98), (0.95, 0.98)]],
    "0": [_arc(0.5, 0.5, 0.42, 0.5, 0, 2 * math.pi, 24)],
    "6": [_arc(0.52, 0.68, 0.42, 0.32, 0, 2 * math.pi, 20),
          [(0.88, 0.12), (0.42, 0.42), (0.14, 0.72)]],
    " ": [],
}


def draw_glyph(ch, cx, cy, gw, gh, right, down, w, col):
    for stroke in FONT[ch]:
        pts = [(cx + (x - 0.5) * gw * right[0] + (y - 0.5) * gh * down[0],
                cy + (x - 0.5) * gw * right[1] + (y - 0.5) * gh * down[1])
               for x, y in stroke]
        for a, b in zip(pts, pts[1:]):
            line(a[0], a[1], b[0], b[1], w, col)


def arc_text(text, radius, gh, col, top=True, spread=None):
    gw = gh * 0.72
    step = (gw * 1.28) / radius
    total = step * (len(text) - 1)
    if spread:
        total = spread
        step = total / max(1, len(text) - 1)
    for i, ch in enumerate(text):
        if top:
            a = -math.pi / 2 - total / 2 + i * step
            right = (-math.sin(a), math.cos(a))
            down = (-math.cos(a), -math.sin(a))
        else:
            a = math.pi / 2 + total / 2 - i * step
            right = (math.sin(a), -math.cos(a))
            down = (math.cos(a), math.sin(a))
        cx = CX + radius * math.cos(a)
        cy = CY + radius * math.sin(a)
        draw_glyph(ch, cx, cy, gw, gh, right, down, gh * 0.17, col)


def straight_text(text, cx, cy, gh, col):
    gw = gh * 0.72
    step = gw * 1.3
    x = cx - step * (len(text) - 1) / 2
    for ch in text:
        draw_glyph(ch, x, cy, gw, gh, (1, 0), (0, 1), gh * 0.17, col)
        x += step


def orbit_arc(a0, a1, col, w=26):
    # Rotated ellipse around the operator, drawn as stamped discs.
    rx, ry, tilt = 700, 240, -0.32
    steps = 220
    for i in range(steps + 1):
        a = a0 + (a1 - a0) * i / steps
        ex, ey = rx * math.cos(a), ry * math.sin(a)
        x = CX + ex * math.cos(tilt) - ey * math.sin(tilt)
        y = CY + 60 + ex * math.sin(tilt) + ey * math.cos(tilt)
        disc(x, y, w / 2, col)


def draw():
    # Patch rings.
    disc(CX, CY, 1006, CREAM)
    disc(CX, CY, 962, ORANGE)
    disc(CX, CY, 930, CREAM)
    disc(CX, CY, 902, NAVY2)
    # Stitch dashes on the orange ring.
    for i in range(72):
        a = i * 2 * math.pi / 72
        x, y = CX + 946 * math.cos(a), CY + 946 * math.sin(a)
        disc(x, y, 9, NAVY)
    # Halftone dots low in the field.
    for gy in range(9):
        for gx in range(15):
            x = CX - 700 + gx * 100 + (50 if gy % 2 else 0)
            y = CY + 300 + gy * 72
            if math.hypot(x - CX, y - CY) < 850:
                disc(x, y, 7, TEAL_D)
    # Crescent moon, upper left.
    disc(CX - 380, CY - 270, 285, GOLD)
    disc(CX - 255, CY - 345, 248, NAVY2)
    # Stars.
    star4(CX + 520, CY - 520, 74, CREAM)
    star4(CX + 660, CY - 300, 46, TEAL)
    star4(CX - 640, CY - 120, 52, CREAM)
    star4(CX + 610, CY + 130, 40, GOLD)
    star4(CX - 590, CY + 300, 36, TEAL)
    star4(CX + 190, CY - 655, 44, GOLD)
    star4(CX - 150, CY - 640, 30, CREAM)
    for x, y, r, c in ((CX + 420, CY - 640, 13, CREAM), (CX - 90, CY - 700, 11, TEAL),
                       (CX + 730, CY - 60, 12, CREAM), (CX - 720, CY + 90, 11, GOLD),
                       (CX + 330, CY - 430, 10, CREAM), (CX - 700, CY - 430, 12, TEAL)):
        disc(x, y, r, c)
    # Sunset stripes behind shoulders.
    for j, (dy, col) in enumerate(((470, RED), (545, ORANGE), (620, GOLD))):
        half = math.sqrt(max(0, 880 ** 2 - dy ** 2)) - 30
        rect(CX - half, CY + dy, CX + half, CY + dy + 44, col)
    # Orbit ring behind the operator.
    orbit_arc(0, 2 * math.pi, TEAL)
    # Shoulders / suit.
    poly([(CX - 385, CY + 760), (CX - 330, CY + 430), (CX - 150, CY + 350),
          (CX + 150, CY + 350), (CX + 330, CY + 430), (CX + 385, CY + 760)], RED)
    poly([(CX - 385, CY + 760), (CX - 330, CY + 430), (CX - 150, CY + 350),
          (CX - 60, CY + 760)], ORANGE)
    # Collar chevron + chest badge.
    poly([(CX - 170, CY + 360), (CX + 170, CY + 360), (CX, CY + 560)], CREAM)
    poly([(CX - 120, CY + 375), (CX + 120, CY + 375), (CX, CY + 505)], NAVY)
    star5(CX, CY + 430, 58, GOLD)
    # Neck.
    rect(CX - 95, CY + 270, CX + 95, CY + 390, TEAL_D)
    for i in range(3):
        rect(CX - 95, CY + 300 + i * 34, CX + 95, CY + 314 + i * 34, TEAL)
    # Ear caps.
    rrect(CX - 400, CY - 60, CX - 300, CY + 190, 44, ORANGE)
    rrect(CX + 300, CY - 60, CX + 400, CY + 190, 44, ORANGE)
    disc(CX - 350, CY + 65, 34, NAVY)
    disc(CX + 350, CY + 65, 34, NAVY)
    # Head: cream shell, teal-dark face.
    rrect(CX - 330, CY - 360, CX + 330, CY + 300, 150, CREAM)
    rrect(CX - 282, CY - 312, CX + 282, CY + 252, 118, TEAL_D)
    # Antenna + beacon.
    line(CX, CY - 350, CX, CY - 520, 34, CREAM)
    disc(CX, CY - 565, 62, RED)
    disc(CX - 20, CY - 585, 20, CREAM)
    # Amber visor with two eyes.
    rrect(CX - 225, CY - 215, CX + 225, CY - 55, 78, GOLD)
    line(CX - 150, CY - 185, CX - 60, CY - 185, 20, (252, 220, 140))
    disc(CX - 105, CY - 135, 40, INK)
    disc(CX + 105, CY - 135, 40, INK)
    disc(CX - 118, CY - 150, 13, CREAM)
    disc(CX + 92, CY - 150, 13, CREAM)
    # Cheek lights + mouth grille.
    disc(CX - 190, CY + 55, 26, ORANGE)
    disc(CX + 190, CY + 55, 26, ORANGE)
    for i in range(5):
        x = CX - 96 + i * 48
        line(x, CY + 30, x, CY + 130, 22, CREAM)
    line(CX - 130, CY + 170, CX + 130, CY + 170, 20, TEAL)
    # Orbit front arc + satellite planet.
    orbit_arc(0.15 * math.pi, 0.95 * math.pi, TEAL)
    disc(CX + 648, CY + 285, 58, ORANGE)
    disc(CX + 628, CY + 262, 18, CREAM)
    # Lettering.
    arc_text("NIGHT SHIFT", 790, 150, CREAM, top=True)
    arc_text("OPERATOR", 805, 142, CREAM, top=False)
    star5(CX - 800, CY + 10, 52, GOLD)
    star5(CX + 800, CY + 10, 52, GOLD)


def downsample():
    out = []
    for y in range(1024):
        r0, r1 = buf[2 * y], buf[2 * y + 1]
        row = bytearray(1024 * 3)
        for x in range(1024):
            i, j = 6 * x, 3 * x
            row[j] = (r0[i] + r0[i + 3] + r1[i] + r1[i + 3] + 2) >> 2
            row[j + 1] = (r0[i + 1] + r0[i + 4] + r1[i + 1] + r1[i + 4] + 2) >> 2
            row[j + 2] = (r0[i + 2] + r0[i + 5] + r1[i + 2] + r1[i + 5] + 2) >> 2
        out.append(bytes(row))
    return out


def write_png(path):
    rows = downsample()
    raw = b"".join(b"\x00" + r for r in rows)

    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", 1024, 1024, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(raw, 9))
           + chunk(b"IEND", b""))
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "wb") as fh:
        fh.write(png)


def main(argv):
    out = "/output/entry.png"
    if len(argv) > 1:
        out = argv[1]
        if os.path.isdir(out):
            out = os.path.join(out, "entry.png")
    draw()
    write_png(out)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
