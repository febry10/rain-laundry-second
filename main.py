#!/usr/bin/env python3
"""One Image: Rain Starts the Second the Laundry Goes Out.

Pure-stdlib Python 3 rewrite (no Pillow, no third-party anything):
draws a single 1024x1024 cartoon frame with a small vector rasterizer
(filled ellipse/polygon, thick line, arc, gradient bands) on a 2048x2048
canvas, 2x2 box-downsamples to 1024x1024, and encodes the PNG by hand
with zlib. Deterministic: two runs write byte-identical files.

Scene: a sunny backyard where ONE small grumpy cloud parks directly
above the fresh laundry line and rains fat drops on it, while the rest
of the sky stays blue and sunny - and the owner in the doorway realises
the sky waited for exactly this moment.

Run:  python3 main.py        -> writes /output/entry.png
"""

import math
import os
import struct
import zlib

W = H = 1024
SS = 2  # supersample factor for smooth edges


def S(v):
    return v * SS


# ------------------------------------------------------------------ canvas
class Canvas:
    """An RGB framebuffer with small vector drawing helpers."""

    def __init__(self, w, h):
        self.w = w
        self.h = h
        self.px = bytearray(w * h * 3)

    def _off(self, x, y):
        return (y * self.w + x) * 3

    def put(self, x, y, c):
        if 0 <= x < self.w and 0 <= y < self.h:
            i = self._off(x, y)
            self.px[i] = c[0]
            self.px[i + 1] = c[1]
            self.px[i + 2] = c[2]

    def blend(self, x, y, c, a):
        """Alpha-blend one pixel; a in 0..255."""
        if 0 <= x < self.w and 0 <= y < self.h and a > 0:
            i = self._off(x, y)
            if a >= 255:
                self.px[i] = c[0]
                self.px[i + 1] = c[1]
                self.px[i + 2] = c[2]
            else:
                inv = 255 - a
                self.px[i] = (c[0] * a + self.px[i] * inv) // 255
                self.px[i + 1] = (c[1] * a + self.px[i + 1] * inv) // 255
                self.px[i + 2] = (c[2] * a + self.px[i + 2] * inv) // 255

    def row(self, y, x0, x1, c):
        """Opaque horizontal run, integer bounds, clipped."""
        if y < 0 or y >= self.h:
            return
        a = max(0, int(math.ceil(x0)))
        b = min(self.w - 1, int(math.floor(x1)))
        if a > b:
            return
        i = self._off(a, y)
        self.px[i:i + (b - a + 1) * 3] = bytes(c) * (b - a + 1)

    def row_blend(self, y, x0, x1, c, a):
        if y < 0 or y >= self.h or a <= 0:
            return
        xa = max(0, int(math.ceil(x0)))
        xb = min(self.w - 1, int(math.floor(x1)))
        if a >= 255:
            self.row(y, x0, x1, c)
            return
        inv = 255 - a
        r, g, b = c
        for x in range(xa, xb + 1):
            i = self._off(x, y)
            self.px[i] = (r * a + self.px[i] * inv) // 255
            self.px[i + 1] = (g * a + self.px[i + 1] * inv) // 255
            self.px[i + 2] = (b * a + self.px[i + 2] * inv) // 255

    def span(self, y, x0, x1, c, a=255):
        """Horizontal span with fractional edge coverage (anti-aliased)."""
        if y < 0 or y >= self.h or x1 <= x0:
            return
        xl = math.floor(x0)
        xr = math.floor(x1)
        if xl == xr:
            self.blend(xl, y, c, int(a * (x1 - x0)))
            return
        self.blend(xl, y, c, int(a * (1.0 - (x0 - xl))))
        self.blend(xr, y, c, int(a * (x1 - xr)))
        if a >= 255:
            self.row(y, xl + 1, xr - 1, c)
        else:
            self.row_blend(y, xl + 1, xr - 1, c, a)

    def rect(self, x0, y0, x1, y1, c):
        """Filled rectangle, half-open bounds [x0,x1) x [y0,y1)."""
        ya = max(0, int(math.ceil(y0)))
        yb = min(self.h, int(math.ceil(y1)))
        for y in range(ya, yb):
            self.row(y, x0, x1 - 1, c)

    def disc(self, cx, cy, r, c, a=255):
        self.ellipse(cx, cy, r, r, c, a)

    def ellipse(self, cx, cy, rx, ry, c, a=255):
        if rx <= 0 or ry <= 0:
            return
        y0 = max(0, int(math.floor(cy - ry)))
        y1 = min(self.h - 1, int(math.ceil(cy + ry)))
        for y in range(y0, y1 + 1):
            dy = (y + 0.5 - cy) / ry
            if abs(dy) >= 1.0:
                continue
            hw = rx * math.sqrt(1.0 - dy * dy)
            self.span(y, cx - hw, cx + hw, c, a)

    def ellipse_poly(self, cx, cy, rx, ry, rot_deg=0.0, n=64):
        """Sampled (possibly rotated) ellipse as a point list."""
        rot = math.radians(rot_deg)
        cr, sr = math.cos(rot), math.sin(rot)
        out = []
        for i in range(n):
            t = 2.0 * math.pi * i / n
            x = rx * math.cos(t)
            y = ry * math.sin(t)
            out.append((cx + x * cr - y * sr, cy + x * sr + y * cr))
        return out

    def poly(self, pts, c, a=255):
        """Filled polygon (scanline, even-odd via sorted crossings)."""
        if len(pts) < 3:
            return
        ys = [p[1] for p in pts]
        y0 = max(0, int(math.floor(min(ys))))
        y1 = min(self.h - 1, int(math.ceil(max(ys))))
        n = len(pts)
        for y in range(y0, y1 + 1):
            yc = y + 0.5
            xs = []
            for i in range(n):
                x1, y1p = pts[i]
                x2, y2p = pts[(i + 1) % n]
                if (y1p <= yc < y2p) or (y2p <= yc < y1p):
                    t = (yc - y1p) / (y2p - y1p)
                    xs.append(x1 + t * (x2 - x1))
            xs.sort()
            for k in range(0, len(xs) - 1, 2):
                self.span(y, xs[k], xs[k + 1], c, a)

    def poly_outline(self, pts, w, c, a=255):
        """Closed polyline outline around a polygon."""
        self.polyline(pts + [pts[0]], w, c, a)

    def rrect(self, x0, y0, x1, y1, r, c, a=255):
        """Filled rounded rectangle (analytic row spans)."""
        r = min(r, (x1 - x0) / 2.0, (y1 - y0) / 2.0)
        ya = max(0, int(math.floor(y0)))
        yb = min(self.h - 1, int(math.ceil(y1)))
        for y in range(ya, yb + 1):
            yc = y + 0.5
            inset = 0.0
            if yc < y0 + r:
                dy = (y0 + r) - yc
                inset = r - math.sqrt(max(0.0, r * r - dy * dy))
            elif yc > y1 - r:
                dy = yc - (y1 - r)
                inset = r - math.sqrt(max(0.0, r * r - dy * dy))
            self.span(y, x0 + inset, x1 - inset, c, a)

    def thick_seg(self, x0, y0, x1, y1, w, c, a=255):
        """Round-capped thick segment (capsule)."""
        dx, dy = x1 - x0, y1 - y0
        ln = math.hypot(dx, dy)
        if ln < 1e-6:
            self.disc(x0, y0, w / 2.0, c, a)
            return
        nx, ny = -dy / ln * w / 2.0, dx / ln * w / 2.0
        self.poly([(x0 + nx, y0 + ny), (x1 + nx, y1 + ny),
                   (x1 - nx, y1 - ny), (x0 - nx, y0 - ny)], c, a)
        self.disc(x0, y0, w / 2.0, c, a)
        self.disc(x1, y1, w / 2.0, c, a)

    def polyline(self, points, w, c, a=255):
        for i in range(len(points) - 1):
            self.thick_seg(points[i][0], points[i][1],
                           points[i + 1][0], points[i + 1][1], w, c, a)

    def arc_e(self, cx, cy, rx, ry, a0_deg, a1_deg, w, c, a=255, n=48):
        """Elliptical arc polyline; angles in degrees, y down, clockwise
        from 3 o'clock (same convention as PIL's ImageDraw.arc)."""
        pts = []
        for i in range(n + 1):
            t = math.radians(a0_deg + (a1_deg - a0_deg) * i / n)
            pts.append((cx + rx * math.cos(t), cy + ry * math.sin(t)))
        self.polyline(pts, w, c, a)

    def pieslice(self, cx, cy, rx, ry, a0_deg, a1_deg, c, a=255, n=48):
        """Filled pie slice (arc + centre)."""
        pts = [(cx, cy)]
        for i in range(n + 1):
            t = math.radians(a0_deg + (a1_deg - a0_deg) * i / n)
            pts.append((cx + rx * math.cos(t), cy + ry * math.sin(t)))
        self.poly(pts, c, a)


def mix(c1, c2, t):
    """Blend two RGB colours; t=0 -> c1, t=1 -> c2."""
    return (round(c1[0] + (c2[0] - c1[0]) * t),
            round(c1[1] + (c2[1] - c1[1]) * t),
            round(c1[2] + (c2[2] - c1[2]) * t))


# -------------------------------------------------------------- PNG writer
def downsample(cv):
    """2x2 box average of a 2048 canvas -> 1024x1024 RGB bytes."""
    w2, h2 = cv.w // 2, cv.h // 2
    out = bytearray(w2 * h2 * 3)
    src = cv.px
    sw = cv.w
    for y in range(h2):
        r0 = (2 * y) * sw * 3
        r1 = (2 * y + 1) * sw * 3
        for x in range(w2):
            i00 = r0 + (2 * x) * 3
            i01 = i00 + 3
            i10 = r1 + (2 * x) * 3
            i11 = i10 + 3
            o = (y * w2 + x) * 3
            out[o] = (src[i00] + src[i01] + src[i10] + src[i11] + 2) // 4
            out[o + 1] = (src[i00 + 1] + src[i01 + 1] + src[i10 + 1]
                          + src[i11 + 1] + 2) // 4
            out[o + 2] = (src[i00 + 2] + src[i01 + 2] + src[i10 + 2]
                          + src[i11 + 2] + 2) // 4
    return bytes(out)


def encode_png_rgb(w, h, rgb):
    raw = bytearray()
    stride = w * 3
    for y in range(h):
        raw.append(0)  # filter: None
        raw += rgb[y * stride:(y + 1) * stride]
    comp = zlib.compress(bytes(raw), 9)

    def chunk(typ, data):
        out = struct.pack(">I", len(data)) + typ + data
        return out + struct.pack(">I", zlib.crc32(typ + data) & 0xFFFFFFFF)

    ihdr = struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
            + chunk(b"IDAT", comp) + chunk(b"IEND", b""))


# ------------------------------------------------------------------ palette
sky_top = (72, 164, 236)
sky_bot = (178, 224, 250)
sun_yellow = (255, 214, 64)
sun_orange = (255, 166, 0)
grass_light = (96, 200, 90)
grass_dark = (58, 168, 66)
wall = (246, 232, 200)
wall_shadow = (228, 208, 170)
roof = (198, 84, 60)
door_dark = (52, 38, 48)
wood = (146, 96, 52)
wood_dark = (116, 74, 38)
white = (255, 255, 255)
sheet_white = (250, 250, 252)
sheet_shade = (214, 222, 232)
cloud_dark = (88, 92, 108)
cloud_darker = (66, 70, 88)
rain_blue = (64, 164, 240)
rain_light = (150, 210, 250)
skin = (244, 196, 152)
hair = (52, 36, 28)
shirt_red = (226, 74, 74)
pants_blue = (52, 92, 160)

cv = Canvas(W * SS, H * SS)


# ------------------------------------------------------------------- scene
def main():
    # ---------- sky gradient ----------
    horizon = 760
    for y in range(0, horizon + 1, 4):
        t = y / horizon
        c = tuple(int(sky_top[i] + (sky_bot[i] - sky_top[i]) * t)
                  for i in range(3))
        cv.rect(0, S(y), S(W), S(y + 4), c)

    # distant happy little clouds (far from the laundry - sunny side)
    for cx, cy, r in [(880, 120, 46), (930, 150, 34), (80, 252, 38)]:
        for dx, dy, rr in [(-r, 6, r * 0.7), (0, -6, r), (r, 8, r * 0.65)]:
            cv.ellipse(S(cx + dx), S(cy + dy), S(rr), S(rr), white)

    # ---------- smiling sun, top-left ----------
    sx, sy, sr = 138, 128, 72
    for k in range(12):
        a = math.radians(k * 30 + 12)
        x1 = sx + math.cos(a) * (sr + 12)
        y1 = sy + math.sin(a) * (sr + 12)
        x2 = sx + math.cos(a) * (sr + 42)
        y2 = sy + math.sin(a) * (sr + 42)
        cv.thick_seg(S(x1), S(y1), S(x2), S(y2), S(11), sun_orange)
    # orange ring (PIL outline, width 5, drawn inside the disc edge)
    cv.disc(S(sx), S(sy), S(sr), sun_orange)
    cv.disc(S(sx), S(sy), S(sr) - S(5), sun_yellow)
    # happy closed eyes + big smug smile
    cv.arc_e(S(sx - 27), S(sy - 13), S(15), S(15), 200, 340, S(6),
             (120, 70, 0))
    cv.arc_e(S(sx + 27), S(sy - 13), S(15), S(15), 200, 340, S(6),
             (120, 70, 0))
    cv.arc_e(S(sx), S(sy + 22), S(34), S(24), 15, 165, S(7), (120, 70, 0))
    # rosy cheeks
    cv.ellipse(S(sx - 47), S(sy + 15), S(11), S(9), (255, 150, 120))
    cv.ellipse(S(sx + 47), S(sy + 15), S(11), S(9), (255, 150, 120))

    # ---------- bird, far right, still enjoying the sun ----------
    bx, by = 880, 210
    cv.arc_e(S(bx - 17), S(by), S(17), S(14), 200, 340, S(6), (60, 60, 70))
    cv.arc_e(S(bx + 17), S(by), S(17), S(14), 200, 340, S(6), (60, 60, 70))

    # ---------- lawn ----------
    cv.rect(0, S(horizon), S(W), S(H), grass_light)
    for y in range(horizon, H, 26):
        t = (y - horizon) / (H - horizon)
        c = tuple(int(grass_light[i] + (grass_dark[i] - grass_light[i]) * t)
                  for i in range(3))
        cv.rect(0, S(y), S(W), S(y + 26), c)
    # grass tufts
    for gx, gy in [(330, 900), (430, 960), (700, 920), (950, 880), (300, 800),
                   (560, 990), (880, 990), (980, 800), (1020, 950)]:
        for dx in (-10, 0, 10):
            cv.thick_seg(S(gx + dx), S(gy), S(gx + dx + 4), S(gy - 22),
                         S(5), grass_dark)

    # ---------- house wall + roof, left side ----------
    cv.rect(0, S(330), S(272), S(horizon), wall)
    cv.rect(0, S(330), S(272), S(352), wall_shadow)
    # roof slab
    roof_pts = [(S(-10), S(352)), (S(290), S(352)), (S(262), S(300)),
                (S(18), S(300))]
    cv.poly(roof_pts, roof)
    cv.poly_outline(roof_pts, S(1), (150, 58, 40))
    # window on the wall
    cv.rect(S(196), S(400), S(258), S(486), white)
    cv.rect(S(196 + 8), S(400 + 8), S(258 - 8), S(486 - 8),
            (120, 190, 230))
    cv.thick_seg(S(227), S(400), S(227), S(486), S(6), white)
    cv.thick_seg(S(196), S(443), S(258), S(443), S(6), white)

    # ---------- back door, open, dark inside ----------
    cv.rect(S(56), S(452), S(196), S(horizon), (120, 78, 44))
    cv.rect(S(66), S(462), S(186), S(horizon), door_dark)
    # door swung open (edge-on panel)
    cv.poly([(S(186), S(462)), (S(214), S(486)), (S(214), S(horizon)),
             (S(186), S(horizon))], (96, 60, 34))

    # ---------- the owner in the doorway ----------
    ox = 126  # head centre x; body from y ~540 down
    # legs (pants) - standing in doorway
    cv.rect(S(ox - 26), S(700), S(ox - 4), S(horizon), pants_blue)
    cv.rect(S(ox + 4), S(700), S(ox + 26), S(horizon), pants_blue)
    # shoes
    cv.ellipse(S(ox - 17), S(761), S(15), S(9), (40, 32, 28))
    cv.ellipse(S(ox + 17), S(761), S(15), S(9), (40, 32, 28))
    # torso - red shirt
    cv.rrect(S(ox - 44), S(596), S(ox + 44), S(712), S(18), shirt_red)
    # left arm: raised, hand slapped on head
    cv.thick_seg(S(ox - 40), S(620), S(ox - 62), S(560), S(26), shirt_red)
    cv.thick_seg(S(ox - 62), S(560), S(ox - 44), S(516), S(20), skin)
    cv.ellipse(S(ox - 44), S(514), S(16), S(16), skin)  # hand on head
    # right arm: down, holding the empty basket
    cv.thick_seg(S(ox + 40), S(620), S(ox + 66), S(676), S(26), shirt_red)
    cv.thick_seg(S(ox + 66), S(676), S(ox + 72), S(716), S(20), skin)
    # empty laundry basket in right hand (tilted, clearly empty)
    basket = [(S(ox + 46), S(712)), (S(ox + 104), S(700)),
              (S(ox + 94), S(756)), (S(ox + 56), S(764))]
    cv.poly(basket, (196, 138, 60))
    cv.poly_outline(basket, S(4), (140, 92, 32))
    cv.thick_seg(S(ox + 52), S(728), S(ox + 98), S(718), S(4),
                 (140, 92, 32))
    cv.thick_seg(S(ox + 54), S(744), S(ox + 96), S(736), S(4),
                 (140, 92, 32))
    # one sock still clutched in the basket hand - clearly dangling
    sock1 = [(S(ox + 92), S(706)), (S(ox + 118), S(700)),
             (S(ox + 122), S(736)), (S(ox + 104), S(742))]
    cv.poly(sock1, white)
    cv.poly_outline(sock1, S(3), sheet_shade)
    cv.ellipse(S(ox + 116), S(750), S(16), S(14), sheet_shade)
    cv.ellipse(S(ox + 116), S(750), S(13), S(11), white)

    # head - horrified
    cv.ellipse(S(ox), S(532), S(46), S(46), skin)
    # hair
    cv.pieslice(S(ox), S(517), S(48), S(39), 180, 360, hair)
    cv.ellipse(S(ox - 37), S(526), S(11), S(14), hair)
    cv.ellipse(S(ox + 37), S(526), S(11), S(14), hair)
    # wide eyes (white + tiny pupils = shock)
    cv.ellipse(S(ox - 21), S(534), S(13), S(14), white)
    cv.ellipse(S(ox + 21), S(534), S(13), S(14), white)
    cv.ellipse(S(ox - 19), S(535), S(5), S(5), (20, 20, 20))
    cv.ellipse(S(ox + 19), S(535), S(5), S(5), (20, 20, 20))
    # raised eyebrows
    cv.thick_seg(S(ox - 36), S(508), S(ox - 8), S(500), S(6), hair)
    cv.thick_seg(S(ox + 8), S(500), S(ox + 36), S(508), S(6), hair)
    # open mouth, disbelief
    cv.ellipse(S(ox), S(564), S(13), S(10), (90, 20, 20))
    cv.ellipse(S(ox), S(567), S(7), S(5), (180, 60, 60))

    # ---------- washing-line poles ----------
    cv.rect(S(306), S(430), S(322), S(horizon), wood)
    cv.rect(S(958), S(420), S(974), S(horizon), wood)
    cv.ellipse(S(314), S(430), S(14), S(10), wood_dark)
    cv.ellipse(S(966), S(420), S(14), S(10), wood_dark)

    # ---------- the grumpy rain cloud, parked over the line ONLY ----------
    cx, cy = 640, 218
    for dx, dy, r, col in [(-95, 18, 58, cloud_dark), (-40, -8, 72, cloud_dark),
                           (30, -14, 78, cloud_dark), (95, 10, 62, cloud_dark),
                           (-60, 34, 52, cloud_darker), (10, 36, 60, cloud_darker),
                           (70, 34, 54, cloud_darker)]:
        cv.ellipse(S(cx + dx), S(cy + dy), S(r), S(r), col)
    # grumpy face: angled eyebrows + frown
    cv.thick_seg(S(cx - 62), S(cy - 6), S(cx - 18), S(cy + 12), S(9),
                 (30, 32, 44))
    cv.thick_seg(S(cx + 62), S(cy - 6), S(cx + 18), S(cy + 12), S(9),
                 (30, 32, 44))
    cv.ellipse(S(cx - 42), S(cy + 22), S(10), S(10), white)
    cv.ellipse(S(cx + 42), S(cy + 22), S(10), S(10), white)
    cv.ellipse(S(cx - 40), S(cy + 24), S(5), S(5), (20, 20, 26))
    cv.ellipse(S(cx + 40), S(cy + 24), S(5), S(5), (20, 20, 26))
    cv.arc_e(S(cx), S(cy + 48), S(22), S(14), 200, 340, S(7), (30, 32, 44))

    # ---------- washing line (sagging) ----------
    def line_y(x):
        t = (x - 314) / (966 - 314)
        return 448 + 26 * math.sin(math.pi * t) - 8 * t

    pts = []
    for t in range(0, 101):
        x = 314 + (966 - 314) * t / 100
        y = 448 + 26 * math.sin(math.pi * t / 100) - 8 * t / 100
        pts.append((S(x), S(y)))
    cv.polyline(pts, S(5), (60, 50, 40))

    def peg(x, y):
        cv.rect(S(x - 6), S(y - 14), S(x + 6), S(y + 6), (255, 120, 120))
        cv.rect(S(x - 6), S(y - 14), S(x + 6), S(y - 4), (220, 80, 80))

    # ---------- fresh white laundry on the line ----------
    # big sheet, left of centre - bright white, crisp
    sheet = [(S(352), S(line_y(352))), (S(560), S(line_y(560))),
             (S(560), S(648)), (S(352), S(648))]
    cv.poly(sheet, sheet_white)
    cv.poly_outline(sheet, S(3), sheet_shade)
    # fold shading on the sheet
    cv.thick_seg(S(410), S(line_y(410) + 8), S(410), S(644), S(5),
                 sheet_shade)
    cv.thick_seg(S(500), S(line_y(500) + 8), S(500), S(644), S(5),
                 sheet_shade)
    peg(372, line_y(372))
    peg(540, line_y(540))

    # t-shirt, centre-right - directly under the cloud
    shirt = [(S(600), S(line_y(600))), (S(742), S(line_y(742))),
             (S(742), S(500)), (S(768), S(528)), (S(736), S(556)),
             (S(736), S(606)), (S(606), S(606)), (S(606), S(556)),
             (S(574), S(528)), (S(600), S(500))]
    cv.poly(shirt, sheet_white)
    cv.poly_outline(shirt, S(3), sheet_shade)
    peg(624, line_y(624))
    peg(716, line_y(716))

    # towel, right end
    towel = [(S(820), S(line_y(820))), (S(912), S(line_y(912))),
             (S(912), S(560)), (S(820), S(560))]
    cv.poly(towel, (250, 250, 252))
    cv.poly_outline(towel, S(3), sheet_shade)
    cv.thick_seg(S(820), S(540), S(912), S(540), S(8), (255, 120, 120))
    peg(840, line_y(840))
    peg(892, line_y(892))

    # ---------- the first fat raindrops: a column ONLY over the laundry ----------
    def drop(x, y, s):
        cv.ellipse(S(x), S(y), S(s), S(s), rain_blue)
        cv.poly([(S(x), S(y - s * 2.1)), (S(x - s * 0.85), S(y - s * 0.2)),
                 (S(x + s * 0.85), S(y - s * 0.2))], rain_blue)
        cv.ellipse(S(x - s * 0.3), S(y - s * 0.3), S(0.2 * s), S(0.2 * s),
                   rain_light)

    drops = [(520, 330, 15), (610, 300, 17), (700, 340, 15), (790, 310, 16),
             (560, 400, 15), (660, 380, 17), (760, 410, 15), (830, 380, 14),
             (540, 470, 13), (640, 450, 15), (730, 480, 13), (800, 460, 13),
             (600, 540, 12), (700, 530, 12), (780, 540, 11)]
    for x, y, s in drops:
        drop(x, y, s)

    # splashes where drops hit the sheet / shirt
    def splash(x, y, r):
        cv.arc_e(S(x), S(y), S(r), S(r // 2), 180, 360, S(6), rain_blue)
        for dx in (-r, 0, r):
            cv.ellipse(S(x + dx), S(y - r - 4), S(4), S(4), rain_blue)
    splash(560, 648, 26)

    # wet spots already on the white sheet (the joke: it was JUST hung out)
    for wx, wy, wr in [(430, 580, 16), (470, 610, 11), (660, 560, 14),
                       (700, 585, 9), (860, 520, 12)]:
        cv.ellipse(S(wx), S(wy), S(wr), S(wr * 0.7), (170, 205, 235))

    # one sheet corner sagging wet + a drip falling off it
    cv.poly([(S(540), S(648)), (S(560), S(648)), (S(556), S(676)),
             (S(544), S(676))], (225, 232, 240))
    drop(550, 700, 11)

    # ---------- one sock blown off the line, mid-air ----------
    fly = [(S(884), S(424)), (S(916), S(404)), (S(934), S(436)),
           (S(912), S(462)), (S(948), S(478)), (S(958), S(500)),
           (S(928), S(514)), (S(888), S(486))]
    cv.poly(fly, white)
    cv.poly_outline(fly, S(3), sheet_shade)
    cv.thick_seg(S(898), S(440), S(922), S(424), S(4), sheet_shade)
    # motion lines behind the flying sock
    for my in (420, 440, 460):
        cv.thick_seg(S(824), S(my), S(864), S(my), S(7), white)

    # ---------- puddle + splashes on the lawn under the line ----------
    cv.ellipse(S(690), S(823), S(170), S(23), (120, 190, 235))
    cv.ellipse(S(690), S(824), S(130), S(12), (150, 205, 240))
    for px, py, pr in [(580, 790, 16), (700, 800, 20), (800, 788, 14)]:
        cv.arc_e(S(px), S(py), S(pr), S(pr // 2), 180, 360, S(5), rain_blue)

    # ---------- frame: thin sunny border to hold the thumbnail together ----------
    bw = S(10)
    cv.rect(S(6), S(6), S(W - 6), S(6) + bw, white)
    cv.rect(S(6), S(H - 6) - bw, S(W - 6), S(H - 6), white)
    cv.rect(S(6), S(6), S(6) + bw, S(H - 6), white)
    cv.rect(S(W - 6) - bw, S(6), S(W - 6), S(H - 6), white)

    data = encode_png_rgb(W, H, downsample(cv))
    out = "/output/entry.png"
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with open(out, "wb") as f:
        f.write(data)
    print("wrote", out, len(data), "bytes")


if __name__ == "__main__":
    main()
