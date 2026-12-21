#!/usr/bin/env python3
"""One Image: Rain Starts the Second the Laundry Goes Out.

Draws a single 1024x1024 cartoon frame with PIL vector shapes only:
a sunny backyard where ONE small grumpy cloud parks directly above the
fresh laundry line and rains fat drops on it, while the rest of the sky
stays blue and sunny - and the owner in the doorway realises the sky
waited for exactly this moment.

Run:  python3 main.py        -> writes /output/entry.png
No network, no external assets, deterministic output.
"""

import math
import os

from PIL import Image, ImageDraw

W = H = 1024
SS = 2  # supersample factor for smooth edges


def S(v):
    return v * SS


def main():
    img = Image.new("RGB", (W * SS, H * SS), (255, 255, 255))
    d = ImageDraw.Draw(img)

    # ---------- palette ----------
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

    # ---------- sky gradient ----------
    horizon = 760
    for y in range(0, horizon + 1, 4):
        t = y / horizon
        c = tuple(int(sky_top[i] + (sky_bot[i] - sky_top[i]) * t) for i in range(3))
        d.rectangle([0, S(y), S(W), S(y + 4)], fill=c)

    # distant happy little clouds (far from the laundry - sunny side)
    for cx, cy, r in [(880, 120, 46), (930, 150, 34), (80, 252, 38)]:
        for dx, dy, rr in [(-r, 6, r * 0.7), (0, -6, r), (r, 8, r * 0.65)]:
            d.ellipse([S(cx + dx - rr), S(cy + dy - rr),
                       S(cx + dx + rr), S(cy + dy + rr)], fill=white)

    # ---------- smiling sun, top-left ----------
    sx, sy, sr = 138, 128, 72
    for k in range(12):
        a = math.radians(k * 30 + 12)
        x1 = sx + math.cos(a) * (sr + 12)
        y1 = sy + math.sin(a) * (sr + 12)
        x2 = sx + math.cos(a) * (sr + 42)
        y2 = sy + math.sin(a) * (sr + 42)
        d.line([S(x1), S(y1), S(x2), S(y2)], fill=sun_orange, width=S(11))
    d.ellipse([S(sx - sr), S(sy - sr), S(sx + sr), S(sy + sr)], fill=sun_yellow,
              outline=sun_orange, width=S(5))
    # happy closed eyes + big smug smile
    d.arc([S(sx - 42), S(sy - 28), S(sx - 12), S(sy + 2)], 200, 340,
          fill=(120, 70, 0), width=S(6))
    d.arc([S(sx + 12), S(sy - 28), S(sx + 42), S(sy + 2)], 200, 340,
          fill=(120, 70, 0), width=S(6))
    d.arc([S(sx - 34), S(sy - 2), S(sx + 34), S(sy + 46)], 15, 165,
          fill=(120, 70, 0), width=S(7))
    # rosy cheeks
    d.ellipse([S(sx - 58), S(sy + 6), S(sx - 36), S(sy + 24)], fill=(255, 150, 120))
    d.ellipse([S(sx + 36), S(sy + 6), S(sx + 58), S(sy + 24)], fill=(255, 150, 120))

    # ---------- bird, far right, still enjoying the sun ----------
    bx, by = 880, 210
    d.arc([S(bx - 34), S(by - 14), S(bx), S(by + 14)], 200, 340, fill=(60, 60, 70), width=S(6))
    d.arc([S(bx), S(by - 14), S(bx + 34), S(by + 14)], 200, 340, fill=(60, 60, 70), width=S(6))

    # ---------- lawn ----------
    d.rectangle([0, S(horizon), S(W), S(H)], fill=grass_light)
    for y in range(horizon, H, 26):
        t = (y - horizon) / (H - horizon)
        c = tuple(int(grass_light[i] + (grass_dark[i] - grass_light[i]) * t)
                  for i in range(3))
        d.rectangle([0, S(y), S(W), S(y + 26)], fill=c)
    # grass tufts
    for gx, gy in [(330, 900), (430, 960), (700, 920), (950, 880), (300, 800),
                   (560, 990), (880, 990), (980, 800), (1020, 950)]:
        for dx in (-10, 0, 10):
            d.line([S(gx + dx), S(gy), S(gx + dx + 4), S(gy - 22)],
                   fill=grass_dark, width=S(5))

    # ---------- house wall + roof, left side ----------
    d.rectangle([0, S(330), S(272), S(horizon)], fill=wall)
    d.rectangle([0, S(330), S(272), S(352)], fill=wall_shadow)
    # roof slab
    d.polygon([(S(-10), S(352)), (S(290), S(352)), (S(262), S(300)), (S(18), S(300))],
              fill=roof)
    d.polygon([(S(-10), S(352)), (S(290), S(352)), (S(262), S(300)), (S(18), S(300))],
              outline=(150, 58, 40))
    # window on the wall
    d.rectangle([S(196), S(400), S(258), S(486)], fill=(120, 190, 230),
                outline=white, width=S(8))
    d.line([S(227), S(400), S(227), S(486)], fill=white, width=S(6))
    d.line([S(196), S(443), S(258), S(443)], fill=white, width=S(6))

    # ---------- back door, open, dark inside ----------
    d.rectangle([S(56), S(452), S(196), S(horizon)], fill=(120, 78, 44))
    d.rectangle([S(66), S(462), S(186), S(horizon)], fill=door_dark)
    # door swung open (edge-on panel)
    d.polygon([(S(186), S(462)), (S(214), S(486)), (S(214), S(horizon)),
               (S(186), S(horizon))], fill=(96, 60, 34))

    # ---------- the owner in the doorway ----------
    ox, oy = 126, 0  # head centre x; body from y ~540 down
    # legs (pants) - standing in doorway
    d.rectangle([S(ox - 26), S(700), S(ox - 4), S(horizon)], fill=pants_blue)
    d.rectangle([S(ox + 4), S(700), S(ox + 26), S(horizon)], fill=pants_blue)
    # shoes
    d.ellipse([S(ox - 32), S(752), S(ox - 2), S(770)], fill=(40, 32, 28))
    d.ellipse([S(ox + 2), S(752), S(ox + 32), S(770)], fill=(40, 32, 28))
    # torso - red shirt
    d.rounded_rectangle([S(ox - 44), S(596), S(ox + 44), S(712)], radius=S(18),
                        fill=shirt_red)
    # left arm: raised, hand slapped on head
    d.line([S(ox - 40), S(620), S(ox - 62), S(560)], fill=shirt_red, width=S(26))
    d.line([S(ox - 62), S(560), S(ox - 44), S(516)], fill=skin, width=S(20))
    d.ellipse([S(ox - 60), S(498), S(ox - 28), S(530)], fill=skin)  # hand on head
    # right arm: down, holding the empty basket
    d.line([S(ox + 40), S(620), S(ox + 66), S(676)], fill=shirt_red, width=S(26))
    d.line([S(ox + 66), S(676), S(ox + 72), S(716)], fill=skin, width=S(20))
    # empty laundry basket in right hand (tilted, clearly empty)
    d.polygon([(S(ox + 46), S(712)), (S(ox + 104), S(700)),
               (S(ox + 94), S(756)), (S(ox + 56), S(764))], fill=(196, 138, 60))
    d.polygon([(S(ox + 46), S(712)), (S(ox + 104), S(700)),
               (S(ox + 94), S(756)), (S(ox + 56), S(764))],
              outline=(140, 92, 32), width=S(4))
    d.line([S(ox + 52), S(728), S(ox + 98), S(718)], fill=(140, 92, 32), width=S(4))
    d.line([S(ox + 54), S(744), S(ox + 96), S(736)], fill=(140, 92, 32), width=S(4))
    # one sock still clutched in the basket hand - clearly dangling
    d.polygon([(S(ox + 92), S(706)), (S(ox + 118), S(700)),
               (S(ox + 122), S(736)), (S(ox + 104), S(742))], fill=white,
              outline=sheet_shade, width=S(3))
    d.ellipse([S(ox + 100), S(736), S(ox + 132), S(764)], fill=white,
              outline=sheet_shade, width=S(3))


    # head - horrified
    d.ellipse([S(ox - 46), S(486), S(ox + 46), S(578)], fill=skin)
    # hair
    d.pieslice([S(ox - 48), S(478), S(ox + 48), S(556)], 180, 360, fill=hair)
    d.ellipse([S(ox - 48), S(512), S(ox - 26), S(540)], fill=hair)
    d.ellipse([S(ox + 26), S(512), S(ox + 48), S(540)], fill=hair)
    # wide eyes (white + tiny pupils = shock)
    d.ellipse([S(ox - 34), S(520), S(ox - 8), S(548)], fill=white)
    d.ellipse([S(ox + 8), S(520), S(ox + 34), S(548)], fill=white)
    d.ellipse([S(ox - 24), S(530), S(ox - 14), S(540)], fill=(20, 20, 20))
    d.ellipse([S(ox + 14), S(530), S(ox + 24), S(540)], fill=(20, 20, 20))
    # raised eyebrows
    d.line([S(ox - 36), S(508), S(ox - 8), S(500)], fill=hair, width=S(6))
    d.line([S(ox + 8), S(500), S(ox + 36), S(508)], fill=hair, width=S(6))
    # open mouth, disbelief
    d.ellipse([S(ox - 13), S(554), S(ox + 13), S(574)], fill=(90, 20, 20))
    d.ellipse([S(ox - 7), S(562), S(ox + 7), S(572)], fill=(180, 60, 60))

    # ---------- washing-line poles ----------
    d.rectangle([S(306), S(430), S(322), S(horizon)], fill=wood)
    d.rectangle([S(958), S(420), S(974), S(horizon)], fill=wood)
    d.ellipse([S(300), S(420), S(328), S(440)], fill=wood_dark)
    d.ellipse([S(952), S(410), S(980), S(430)], fill=wood_dark)

    # ---------- the grumpy rain cloud, parked over the line ONLY ----------
    cx, cy = 640, 218
    for dx, dy, r, col in [(-95, 18, 58, cloud_dark), (-40, -8, 72, cloud_dark),
                           (30, -14, 78, cloud_dark), (95, 10, 62, cloud_dark),
                           (-60, 34, 52, cloud_darker), (10, 36, 60, cloud_darker),
                           (70, 34, 54, cloud_darker)]:
        d.ellipse([S(cx + dx - r), S(cy + dy - r),
                   S(cx + dx + r), S(cy + dy + r)], fill=col)
    # grumpy face: angled eyebrows + frown
    d.line([S(cx - 62), S(cy - 6), S(cx - 18), S(cy + 12)], fill=(30, 32, 44), width=S(9))
    d.line([S(cx + 62), S(cy - 6), S(cx + 18), S(cy + 12)], fill=(30, 32, 44), width=S(9))
    d.ellipse([S(cx - 52), S(cy + 12), S(cx - 32), S(cy + 32)], fill=white)
    d.ellipse([S(cx + 32), S(cy + 12), S(cx + 52), S(cy + 32)], fill=white)
    d.ellipse([S(cx - 45), S(cy + 19), S(cx - 35), S(cy + 29)], fill=(20, 20, 26))
    d.ellipse([S(cx + 35), S(cy + 19), S(cx + 45), S(cy + 29)], fill=(20, 20, 26))
    d.arc([S(cx - 22), S(cy + 34), S(cx + 22), S(cy + 62)], 200, 340,
          fill=(30, 32, 44), width=S(7))

    # ---------- washing line (sagging) ----------
    pts = []
    for t in range(0, 101):
        x = 314 + (966 - 314) * t / 100
        y = 448 + 26 * math.sin(math.pi * t / 100) - 8 * t / 100
        pts.append((S(x), S(y)))
    d.line(pts, fill=(60, 50, 40), width=S(5))

    def line_y(x):
        t = (x - 314) / (966 - 314)
        return 448 + 26 * math.sin(math.pi * t) - 8 * t

    def peg(x, y):
        d.rectangle([S(x - 6), S(y - 14), S(x + 6), S(y + 6)], fill=(255, 120, 120))
        d.rectangle([S(x - 6), S(y - 14), S(x + 6), S(y - 4)], fill=(220, 80, 80))

    # ---------- fresh white laundry on the line ----------
    # big sheet, left of centre - bright white, crisp
    d.polygon([(S(352), S(line_y(352))), (S(560), S(line_y(560))),
               (S(560), S(648)), (S(352), S(648))], fill=sheet_white,
              outline=sheet_shade, width=S(3))
    # fold shading on the sheet
    d.line([S(410), S(line_y(410) + 8), S(410), S(644)], fill=sheet_shade, width=S(5))
    d.line([S(500), S(line_y(500) + 8), S(500), S(644)], fill=sheet_shade, width=S(5))
    peg(372, line_y(372))
    peg(540, line_y(540))

    # t-shirt, centre-right - directly under the cloud
    d.polygon([(S(600), S(line_y(600))), (S(742), S(line_y(742))),
               (S(742), S(500)), (S(768), S(528)), (S(736), S(556)),
               (S(736), S(606)), (S(606), S(606)), (S(606), S(556)),
               (S(574), S(528)), (S(600), S(500))], fill=sheet_white,
              outline=sheet_shade, width=S(3))
    peg(624, line_y(624))
    peg(716, line_y(716))

    # towel, right end
    d.polygon([(S(820), S(line_y(820))), (S(912), S(line_y(912))),
               (S(912), S(560)), (S(820), S(560))], fill=(250, 250, 252),
              outline=sheet_shade, width=S(3))
    d.line([S(820), S(540), S(912), S(540)], fill=(255, 120, 120), width=S(8))
    peg(840, line_y(840))
    peg(892, line_y(892))

    # ---------- the first fat raindrops: a column ONLY over the laundry ----------
    def drop(x, y, s):
        d.ellipse([S(x - s), S(y - s), S(x + s), S(y + s)], fill=rain_blue)
        d.polygon([(S(x), S(y - s * 2.1)), (S(x - s * 0.85), S(y - s * 0.2)),
                   (S(x + s * 0.85), S(y - s * 0.2))], fill=rain_blue)
        d.ellipse([S(x - s * 0.5), S(y - s * 0.5), S(x - s * 0.1), S(y - s * 0.1)],
                  fill=rain_light)

    drops = [(520, 330, 15), (610, 300, 17), (700, 340, 15), (790, 310, 16),
             (560, 400, 15), (660, 380, 17), (760, 410, 15), (830, 380, 14),
             (540, 470, 13), (640, 450, 15), (730, 480, 13), (800, 460, 13),
             (600, 540, 12), (700, 530, 12), (780, 540, 11)]
    for x, y, s in drops:
        drop(x, y, s)

    # splashes where drops hit the sheet / shirt
    def splash(x, y, r):
        d.arc([S(x - r), S(y - r // 2), S(x + r), S(y + r // 2)], 180, 360,
              fill=rain_blue, width=S(6))
        for dx in (-r, 0, r):
            d.ellipse([S(x + dx - 4), S(y - r - 8), S(x + dx + 4), S(y - r)],
                      fill=rain_blue)
    splash(560, 648, 26)

    # wet spots already on the white sheet (the joke: it was JUST hung out)
    for wx, wy, wr in [(430, 580, 16), (470, 610, 11), (660, 560, 14),
                       (700, 585, 9), (860, 520, 12)]:
        d.ellipse([S(wx - wr), S(wy - wr * 0.7), S(wx + wr), S(wy + wr * 0.7)],
                  fill=(170, 205, 235))

    # one sheet corner sagging wet + a drip falling off it
    d.polygon([(S(540), S(648)), (S(560), S(648)), (S(556), S(676)),
               (S(544), S(676))], fill=(225, 232, 240))
    drop(550, 700, 11)

    # ---------- one sock blown off the line, mid-air ----------
    # tilted L-shaped sock, clearly flying right off the towel end
    d.polygon([(S(884), S(424)), (S(916), S(404)), (S(934), S(436)),
               (S(912), S(462)), (S(948), S(478)), (S(958), S(500)),
               (S(928), S(514)), (S(888), S(486))], fill=white,
              outline=sheet_shade, width=S(3))
    d.line([S(898), S(440), S(922), S(424)], fill=sheet_shade, width=S(4))
    # motion lines behind the flying sock
    for my in (420, 440, 460):
        d.line([S(824), S(my), S(864), S(my)], fill=(255, 255, 255), width=S(7))

    # ---------- puddle + splashes on the lawn under the line ----------
    d.ellipse([S(520), S(800), S(860), S(846)], fill=(120, 190, 235))
    d.ellipse([S(560), S(812), S(820), S(836)], fill=(150, 205, 240))
    for px, py, pr in [(580, 790, 16), (700, 800, 20), (800, 788, 14)]:
        d.arc([S(px - pr), S(py - pr // 2), S(px + pr), S(py + pr // 2)], 180, 360,
              fill=rain_blue, width=S(5))

    # ---------- frame: thin sunny border to hold the thumbnail together ----------
    d.rectangle([S(6), S(6), S(W - 6), S(H - 6)], outline=(255, 255, 255), width=S(10))

    img = img.resize((W, H), Image.LANCZOS)
    out = "/output/entry.png"
    os.makedirs(os.path.dirname(out), exist_ok=True)
    img.save(out, "PNG", optimize=True)
    print("wrote", out, os.path.getsize(out), "bytes")


if __name__ == "__main__":
    main()
