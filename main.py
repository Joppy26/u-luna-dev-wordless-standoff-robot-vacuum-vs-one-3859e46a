#!/usr/bin/env python3
"""Wordless western standoff: robot vacuum vs. one stubborn sock.

Deterministic pure-stdlib renderer. Draws a flat cartoon at 2x, box
downsamples to exactly 1024x1024, and writes a hand-encoded PNG.
No text, letters, or numbers appear anywhere in the picture.
"""

import binascii
import math
import os
import struct
import zlib

S = 2                      # supersample factor
DW = DH = 1024             # design / output size
W = DW * S
H = DH * S

# Palette
DARK = (43, 32, 28)
WALL = (243, 216, 167)
WALL_DOT = (232, 199, 145)
CREAM = (255, 247, 230)
FLOOR = (178, 116, 62)
FLOOR_LINE = (146, 90, 45)
WOOD = (122, 76, 42)
SKY = (255, 233, 168)
SUN = (255, 183, 3)
MESA = (176, 96, 74)
MESA_DARK = (140, 72, 58)
CURTAIN = (166, 61, 64)
SOFA = (47, 111, 106)
SOFA_LIGHT = (58, 133, 126)
SOFA_DARK = (35, 86, 82)
MUSTARD = (233, 170, 60)
RUG = (166, 61, 64)
RUG_DARK = (138, 47, 52)
TEAL = (38, 140, 140)
RED = (196, 48, 49)
SLATE = (55, 65, 81)
SLATE_LIGHT = (86, 99, 117)
SLATE_DARK = (38, 45, 58)
ORANGE = (240, 120, 40)
HAT = (139, 90, 43)
HAT_DARK = (110, 68, 32)
YELLOW = (250, 204, 21)
PINK = (244, 172, 160)
BLUE = (96, 180, 230)
GREEN = (74, 140, 84)
GREEN_DARK = (52, 106, 62)
TERRA = (190, 96, 58)
DUST = (226, 214, 196)
DUST_LINE = (176, 160, 140)
SHADOW = (70, 38, 30)
BEAM = (255, 238, 170)
WHITE = (255, 255, 255)
BLACK = (24, 20, 20)
SOCK_SHADE = (238, 226, 205)


class Canvas:
    def __init__(self):
        self.buf = bytearray(W * H * 3)

    def _span(self, y, x0, x1, color):
        if y < 0 or y >= H:
            return
        x0 = max(0, x0)
        x1 = min(W - 1, x1)
        if x1 < x0:
            return
        start = (y * W + x0) * 3
        self.buf[start:(y * W + x1 + 1) * 3] = bytes(color) * (x1 - x0 + 1)

    def _blend_span(self, y, x0, x1, color, alpha):
        if y < 0 or y >= H:
            return
        x0 = max(0, x0)
        x1 = min(W - 1, x1)
        inv = 255 - alpha
        r, g, b = color
        buf = self.buf
        i = (y * W + x0) * 3
        for _ in range(x0, x1 + 1):
            buf[i] = (r * alpha + buf[i] * inv) // 255
            buf[i + 1] = (g * alpha + buf[i + 1] * inv) // 255
            buf[i + 2] = (b * alpha + buf[i + 2] * inv) // 255
            i += 3

    def rect(self, x, y, w, h, color):
        x0, y0 = round(x * S), round(y * S)
        x1, y1 = round((x + w) * S) - 1, round((y + h) * S) - 1
        for yy in range(y0, y1 + 1):
            self._span(yy, x0, x1, color)

    def ellipse(self, cx, cy, rx, ry, color):
        cx, cy, rx, ry = cx * S, cy * S, rx * S, ry * S
        for yy in range(int(cy - ry), int(cy + ry) + 1):
            dy = (yy - cy) / ry
            if abs(dy) > 1:
                continue
            dx = rx * math.sqrt(1.0 - dy * dy)
            self._span(yy, round(cx - dx), round(cx + dx), color)

    def circle(self, cx, cy, r, color):
        self.ellipse(cx, cy, r, r, color)

    def ellipse_ring(self, cx, cy, rx, ry, thick, color):
        cx, cy, rx, ry = cx * S, cy * S, rx * S, ry * S
        irx, iry = rx - thick * S, ry - thick * S
        for yy in range(int(cy - ry), int(cy + ry) + 1):
            dy = (yy - cy) / ry
            if abs(dy) > 1:
                continue
            dx = rx * math.sqrt(1.0 - dy * dy)
            idy = (yy - cy) / iry if iry > 0 else 2
            if abs(idy) < 1:
                idx = irx * math.sqrt(1.0 - idy * idy)
                self._span(yy, round(cx - dx), round(cx - idx), color)
                self._span(yy, round(cx + idx), round(cx + dx), color)
            else:
                self._span(yy, round(cx - dx), round(cx + dx), color)

    def blend_ellipse(self, cx, cy, rx, ry, color, alpha):
        cx, cy, rx, ry = cx * S, cy * S, rx * S, ry * S
        for yy in range(int(cy - ry), int(cy + ry) + 1):
            dy = (yy - cy) / ry
            if abs(dy) > 1:
                continue
            dx = rx * math.sqrt(1.0 - dy * dy)
            self._blend_span(yy, round(cx - dx), round(cx + dx), color, alpha)

    def _poly_spans(self, points):
        pts = [(x * S, y * S) for x, y in points]
        ys = [p[1] for p in pts]
        n = len(pts)
        for yy in range(int(min(ys)), int(max(ys)) + 1):
            xs = []
            for i in range(n):
                x1, y1 = pts[i]
                x2, y2 = pts[(i + 1) % n]
                if (y1 <= yy < y2) or (y2 <= yy < y1):
                    xs.append(x1 + (yy - y1) * (x2 - x1) / (y2 - y1))
            xs.sort()
            for i in range(0, len(xs) - 1, 2):
                yield yy, round(xs[i]), round(xs[i + 1])

    def poly(self, points, color):
        for yy, x0, x1 in self._poly_spans(points):
            self._span(yy, x0, x1, color)

    def blend_poly(self, points, color, alpha):
        for yy, x0, x1 in self._poly_spans(points):
            self._blend_span(yy, x0, x1, color, alpha)

    def line(self, x1, y1, x2, y2, width, color):
        dx, dy = x2 - x1, y2 - y1
        length = math.hypot(dx, dy) or 1.0
        px, py = -dy / length * width / 2, dx / length * width / 2
        self.poly([(x1 + px, y1 + py), (x2 + px, y2 + py),
                   (x2 - px, y2 - py), (x1 - px, y1 - py)], color)
        self.circle(x1, y1, width / 2, color)
        self.circle(x2, y2, width / 2, color)

    def polyline(self, points, width, color, closed=False):
        seq = list(points) + ([points[0]] if closed else [])
        for (x1, y1), (x2, y2) in zip(seq, seq[1:]):
            self.line(x1, y1, x2, y2, width, color)

    def arc_ellipse(self, cx, cy, rx, ry, a0, a1, width, color):
        steps = max(8, int(abs(a1 - a0) * max(rx, ry) / 6))
        for i in range(steps + 1):
            a = math.radians(a0 + (a1 - a0) * i / steps)
            self.circle(cx + rx * math.cos(a), cy + ry * math.sin(a),
                        width / 2, color)

    def arc(self, cx, cy, r, a0, a1, width, color):
        self.arc_ellipse(cx, cy, r, r, a0, a1, width, color)

    def diamond(self, cx, cy, r, color):
        self.poly([(cx, cy - r), (cx + r, cy), (cx, cy + r), (cx - r, cy)], color)


def draw_background(c):
    c.rect(0, 0, 1024, 1024, WALL)
    for gx in range(40, 1024, 80):
        for gy in range(36, 620, 80):
            c.circle(gx, gy, 4, WALL_DOT)
    # floor
    c.rect(0, 635, 1024, 389, FLOOR)
    for fy in (690, 755, 830, 915):
        c.line(0, fy, 1024, fy, 4, FLOOR_LINE)
    for top_x, bot_x in ((80, -140), (300, 90), (512, 512), (724, 934), (944, 1164)):
        c.line(top_x, 635, bot_x, 1024, 4, FLOOR_LINE)
    c.rect(0, 612, 1024, 26, CREAM)
    c.line(0, 612, 1024, 612, 5, WOOD)

    # window with high-noon sun and a little mesa view
    c.rect(378, 58, 268, 318, DARK)
    c.rect(390, 70, 244, 294, SKY)
    c.circle(568, 138, 44, SUN)
    c.circle(568, 138, 58, (255, 214, 90))
    c.circle(568, 138, 44, SUN)
    for ang in range(0, 360, 45):
        a = math.radians(ang)
        c.line(568 + 66 * math.cos(a), 138 + 66 * math.sin(a),
               568 + 84 * math.cos(a), 138 + 84 * math.sin(a), 7, SUN)
    c.poly([(390, 364), (390, 300), (470, 300), (500, 268), (590, 268),
            (620, 300), (634, 300), (634, 364)], MESA)
    c.poly([(390, 364), (390, 332), (634, 332), (634, 364)], MESA_DARK)
    c.rect(504, 70, 14, 294, WOOD)
    c.rect(390, 206, 244, 14, WOOD)
    c.poly([(378, 58), (430, 58), (414, 300), (378, 376)], CURTAIN)
    c.poly([(646, 58), (594, 58), (610, 300), (646, 376)], CURTAIN)
    c.rect(362, 376, 300, 16, WOOD)

    # wall clock, both hands straight up: high noon, no numerals
    c.circle(158, 168, 66, DARK)
    c.circle(158, 168, 58, CREAM)
    for ang in (0, 90, 180, 270):
        a = math.radians(ang)
        c.circle(158 + 46 * math.cos(a), 168 + 46 * math.sin(a), 5, WOOD)
    c.line(158, 168, 158, 122, 11, DARK)
    c.line(158, 168, 166, 132, 7, RED)
    c.circle(158, 168, 8, DARK)

    # framed desert picture, right wall
    c.rect(812, 96, 150, 188, DARK)
    c.rect(824, 108, 126, 164, SKY)
    c.circle(918, 146, 22, SUN)
    c.poly([(824, 272), (824, 222), (892, 222), (920, 196), (950, 222),
            (950, 272)], MESA)
    c.line(862, 252, 862, 208, 13, GREEN_DARK)
    c.line(862, 228, 842, 228, 10, GREEN_DARK)
    c.line(842, 228, 842, 212, 10, GREEN_DARK)

    # floor lamp, far right
    c.blend_ellipse(936, 400, 86, 86, BEAM, 60)
    c.line(936, 428, 936, 672, 10, DARK)
    c.ellipse(936, 678, 44, 12, DARK)
    c.poly([(892, 428), (980, 428), (958, 348), (914, 348)], DARK)
    c.poly([(900, 420), (972, 420), (954, 356), (918, 356)], MUSTARD)

    # potted cactus, far left: the living room is in on the joke
    c.line(66, 612, 66, 462, 34, DARK)
    c.line(66, 612, 66, 462, 24, GREEN)
    c.line(66, 532, 32, 532, 26, DARK)
    c.line(32, 532, 32, 492, 26, GREEN)
    c.line(66, 502, 100, 502, 26, DARK)
    c.line(100, 502, 100, 462, 26, GREEN)
    for sx, sy in ((58, 492), (74, 540), (58, 582), (32, 510), (100, 480)):
        c.circle(sx, sy, 4, GREEN_DARK)
    c.poly([(24, 612), (110, 612), (99, 692), (35, 692)], DARK)
    c.poly([(32, 618), (102, 618), (93, 684), (41, 684)], TERRA)
    c.rect(24, 606, 86, 18, TERRA)

    # sofa across the back
    c.rect(98, 442, 828, 214, DARK)
    c.rect(108, 452, 808, 194, SOFA_DARK)
    for i, cx in enumerate((250, 512, 774)):
        c.rect(cx - 122, 466, 244, 128, SOFA_LIGHT if i == 1 else SOFA)
        c.rect(cx - 122, 594, 244, 44, SOFA)
    c.ellipse(122, 568, 40, 88, DARK)
    c.ellipse(122, 564, 33, 80, SOFA)
    c.ellipse(902, 568, 40, 88, DARK)
    c.ellipse(902, 564, 33, 80, SOFA)
    c.poly([(168, 500), (238, 478), (256, 552), (186, 574)], MUSTARD)
    c.poly([(856, 500), (786, 478), (768, 552), (838, 574)], CURTAIN)
    c.rect(150, 646, 26, 34, WOOD)
    c.rect(848, 646, 26, 34, WOOD)


def draw_rug(c):
    c.poly([(170, 662), (854, 662), (968, 968), (56, 968)], DARK)
    c.poly([(182, 672), (842, 672), (950, 956), (74, 956)], RUG)
    c.poly([(226, 700), (798, 700), (888, 928), (136, 928)], RUG_DARK)
    c.poly([(248, 714), (776, 714), (856, 914), (168, 914)], RUG)
    for i in range(9):
        x = 250 + i * 66
        c.diamond(x, 686, 11, CREAM)
        c.diamond(196 + i * 79, 942, 12, CREAM)
    for i in range(4):
        c.diamond(160 + i * 8, 742 + i * 58, 11, TEAL)
        c.diamond(864 - i * 8, 742 + i * 58, 11, TEAL)
    # dueling ground: dashed centre line and centre ring
    for y in range(706, 930, 44):
        c.line(512, y, 512, y + 24, 9, CREAM)
    c.ellipse_ring(512, 828, 74, 34, 8, CREAM)
    # sunbeam spotlight pooling between the duelists
    c.blend_poly([(428, 380), (606, 380), (780, 940), (268, 940)], BEAM, 32)
    c.blend_ellipse(512, 838, 300, 104, BEAM, 34)
    # faint halos so both duelists pop off the sofa
    c.blend_ellipse(288, 712, 228, 196, BEAM, 24)
    c.blend_ellipse(738, 642, 168, 268, BEAM, 24)
    # long dramatic shadows reaching toward each other, nearly touching
    c.blend_poly([(140, 848), (420, 822), (592, 936), (238, 956)], SHADOW, 122)
    c.blend_poly([(806, 842), (646, 826), (444, 940), (730, 958)], SHADOW, 122)


def dust_puff(c, cx, cy, scale=1.0):
    for dx, dy, r in ((-34, 6, 24), (0, -8, 32), (36, 8, 25), (8, 14, 26)):
        c.circle(cx + dx * scale, cy + dy * scale, (r + 5) * scale, DUST_LINE)
    for dx, dy, r in ((-34, 6, 24), (0, -8, 32), (36, 8, 25), (8, 14, 26)):
        c.circle(cx + dx * scale, cy + dy * scale, r * scale, DUST)


def sweat_drop(c, cx, cy, scale=1.0):
    pts = [(cx, cy - 26 * scale), (cx + 15 * scale, cy + 8 * scale),
           (cx + 8 * scale, cy + 22 * scale), (cx - 8 * scale, cy + 22 * scale),
           (cx - 15 * scale, cy + 8 * scale)]
    c.poly(pts, DARK)
    inner = [(cx, cy - 19 * scale), (cx + 10 * scale, cy + 7 * scale),
             (cx + 5 * scale, cy + 17 * scale), (cx - 5 * scale, cy + 17 * scale),
             (cx - 10 * scale, cy + 7 * scale)]
    c.poly(inner, BLUE)
    c.circle(cx - 4 * scale, cy + 8 * scale, 3.5 * scale, WHITE)


def draw_vacuum(c):
    dust_puff(c, 104, 838, 1.0)
    dust_puff(c, 196, 878, 0.8)
    # wheels
    c.ellipse(188, 848, 46, 22, DARK)
    c.ellipse(382, 848, 46, 22, DARK)
    # round body, three-quarter disc
    c.ellipse(285, 754, 192, 110, DARK)
    c.ellipse(285, 744, 186, 104, SLATE_DARK)
    c.ellipse(285, 714, 178, 96, DARK)
    c.ellipse(285, 710, 172, 91, SLATE)
    c.ellipse(268, 694, 138, 66, SLATE_LIGHT)
    # orange bumper along the front edge, facing the sock
    c.arc_ellipse(285, 744, 182, 100, 18, 162, 20, ORANGE)
    c.arc_ellipse(285, 744, 182, 100, 18, 162, 7, DARK)
    # vents and buttons
    for i in range(3):
        c.line(132, 700 + i * 20, 176, 692 + i * 20, 8, SLATE_DARK)
    c.circle(428, 676, 13, DARK)
    c.circle(428, 676, 9, RED)
    c.circle(402, 650, 10, DARK)
    c.circle(402, 650, 6, TEAL)
    # holster on its right flank
    c.poly([(424, 792), (474, 806), (464, 878), (418, 856)], DARK)
    c.poly([(432, 800), (466, 812), (458, 866), (426, 848)], HAT)
    c.poly([(432, 800), (466, 812), (462, 834), (430, 824)], HAT_DARK)
    c.circle(447, 846, 7, YELLOW)

    # face: squinting eyes locked on the sock, gritted teeth
    for ex in (252, 342):
        c.ellipse(ex, 702, 40, 46, DARK)
        c.ellipse(ex, 702, 34, 40, WHITE)
    c.circle(270, 708, 16, BLACK)
    c.circle(360, 708, 16, BLACK)
    c.circle(276, 702, 5, WHITE)
    c.circle(366, 702, 5, WHITE)
    # heavy lids for the squint
    c.poly([(214, 672), (290, 672), (290, 690), (214, 684)], SLATE)
    c.poly([(304, 672), (380, 672), (380, 684), (304, 690)], SLATE)
    # angry brows sloping down toward the middle
    c.line(212, 652, 292, 680, 16, DARK)
    c.line(384, 652, 304, 680, 16, DARK)
    # gritted teeth
    c.rect(252, 754, 104, 38, DARK)
    c.rect(258, 759, 92, 28, WHITE)
    for tx in (281, 304, 327):
        c.line(tx, 759, tx, 787, 5, DARK)
    c.line(258, 773, 350, 773, 5, DARK)
    # throbbing anger vein
    c.line(414, 706, 434, 726, 8, RED)
    c.line(434, 706, 414, 726, 8, RED)

    # cowboy hat, tilted low over the brows
    c.ellipse(278, 568, 94, 64, DARK)
    c.ellipse(278, 562, 88, 59, HAT)
    c.ellipse(278, 528, 50, 22, HAT_DARK)
    c.poly([(202, 580), (354, 580), (368, 614), (188, 614)], RED)
    c.ellipse(278, 620, 156, 36, DARK)
    c.ellipse(278, 614, 150, 31, HAT)
    c.arc_ellipse(278, 614, 150, 31, 8, 172, 6, HAT_DARK)
    c.circle(352, 596, 9, YELLOW)
    # sheriff badge pinned to the hat band
    c.diamond(278, 597, 14, YELLOW)
    c.circle(278, 597, 5, HAT_DARK)

    # side brush raised like a gunslinger hand hovering over the holster
    c.line(438, 776, 488, 798, 20, DARK)
    c.line(438, 776, 488, 798, 12, ORANGE)
    for ang, length in ((-72, 66), (-38, 78), (-4, 84), (30, 76), (62, 62)):
        a = math.radians(ang)
        ex, ey = 492 + length * math.cos(a), 800 + length * math.sin(a)
        c.line(492, 800, ex, ey, 15, DARK)
        c.line(492, 800, ex, ey, 9, YELLOW)
        c.circle(ex, ey, 8, ORANGE)
    c.circle(492, 800, 21, DARK)
    c.circle(492, 800, 15, ORANGE)
    c.circle(492, 800, 6, DARK)
    # twitchy motion arcs around the hovering brush
    c.arc(492, 800, 104, -58, -18, 7, DARK)
    c.arc(492, 800, 122, -52, -24, 7, DARK)
    # far-side brush, small, down by the wheel
    for ang in (120, 155, 190):
        a = math.radians(ang)
        c.line(128, 822, 128 + 44 * math.cos(a), 822 + 44 * math.sin(a), 9, YELLOW)
    sweat_drop(c, 448, 600, 1.0)
    sweat_drop(c, 116, 640, 0.8)


def draw_sock(c):
    # arms akimbo, drawn first so the body covers the shoulders
    for sx, elbow_x, hand_x in ((686, 606, 688), (788, 866, 786)):
        c.line(sx, 618, elbow_x, 632, 19, DARK)
        c.line(elbow_x, 632, hand_x, 678, 19, DARK)
        c.line(sx, 618, elbow_x, 632, 11, CREAM)
        c.line(elbow_x, 632, hand_x, 678, 11, CREAM)
    # the one lone sock: tall leg, heel at back, toe planted toward the vacuum
    body = [(680, 436), (792, 436), (792, 712), (818, 758), (802, 832),
            (630, 852), (590, 828), (602, 776), (680, 750)]
    c.poly(body, CREAM)
    c.poly([(748, 436), (792, 436), (792, 712), (818, 758), (802, 832),
            (748, 840)], SOCK_SHADE)
    # striped cuff
    c.rect(682, 438, 108, 34, RED)
    c.rect(682, 482, 108, 22, TEAL)
    c.rect(682, 512, 108, 12, RED)
    for rib_x in (704, 728, 752, 776):
        c.line(rib_x, 440, rib_x, 522, 4, DUST_LINE)
    # heel patch and toe cap
    c.poly([(792, 712), (818, 758), (802, 832), (756, 836), (756, 748)], TEAL)
    c.poly([(590, 828), (602, 776), (658, 756), (670, 852), (630, 852)], RED)
    c.line(658, 756, 670, 852, 7, DARK)
    c.polyline(body, 10, DARK, closed=True)
    c.line(630, 852, 802, 832, 8, DARK)

    # neckerchief, knot at the side
    c.poly([(688, 652), (788, 652), (738, 720)], DARK)
    c.poly([(696, 656), (780, 656), (738, 710)], RED)
    c.circle(792, 658, 15, DARK)
    c.circle(792, 658, 10, RED)
    c.poly([(792, 668), (812, 700), (790, 706)], RED)

    # face: chin up, eyes cut sideways at the vacuum, stubborn smirk
    for ex in (714, 764):
        c.ellipse(ex, 578, 29, 37, DARK)
        c.ellipse(ex, 578, 24, 32, WHITE)
    c.circle(702, 570, 12, BLACK)
    c.circle(752, 570, 12, BLACK)
    c.circle(698, 565, 4, WHITE)
    c.circle(748, 565, 4, WHITE)
    c.line(684, 534, 736, 552, 13, DARK)
    c.line(792, 534, 740, 552, 13, DARK)
    c.ellipse(684, 618, 17, 11, PINK)
    c.ellipse(796, 618, 17, 11, PINK)
    c.polyline([(706, 630), (748, 644), (784, 624)], 9, DARK)
    c.arc_ellipse(742, 640, 30, 16, 25, 130, 6, DARK)

    # gloved hands planted on hips
    for hx in (688, 786):
        c.circle(hx, 678, 21, DARK)
        c.circle(hx, 678, 16, WHITE)
        c.line(hx - 8, 668, hx - 8, 686, 5, DARK)
        c.line(hx + 4, 666, hx + 4, 688, 5, DARK)

    # tiny cowboy hat perched on the cuff
    c.ellipse(738, 404, 58, 42, DARK)
    c.ellipse(738, 400, 52, 37, HAT)
    c.ellipse(738, 378, 30, 15, HAT_DARK)
    c.poly([(692, 416), (784, 416), (790, 438), (686, 438)], TEAL)
    c.ellipse(738, 440, 100, 25, DARK)
    c.ellipse(738, 435, 94, 21, HAT)
    c.diamond(738, 427, 10, YELLOW)
    c.circle(738, 427, 4, HAT_DARK)
    sweat_drop(c, 858, 500, 0.85)


def draw_foreground(c):
    # tumbleweed of dust rolling through the middle of the duel
    for dx in (-86, -64, -42):
        c.line(512 + dx, 884, 512 + dx + 26, 884, 7, DUST_LINE)
        c.line(512 + dx, 916, 512 + dx + 26, 916, 7, DUST_LINE)
    dust_puff(c, 512, 934, 0.75)
    for cx, cy, r in ((512, 898, 46), (492, 884, 34), (534, 886, 32),
                      (500, 916, 30), (528, 914, 28)):
        c.ellipse_ring(cx, cy, r, r * 0.86, 6, HAT_DARK)
    for a0, a1 in ((200, 330), (20, 150), (120, 250), (300, 60)):
        c.arc(512, 898, 36, a0, a1, 6, HAT)
    c.line(478, 872, 546, 924, 6, HAT_DARK)
    c.line(548, 876, 480, 922, 6, HAT_DARK)
    # tension ticks in the empty air between them
    for dx, dy in ((-34, -16), (0, -38), (34, -16)):
        c.line(512 + dx * 0.4, 502 + dy, 512 + dx, 456 + dy, 11, DARK)
    # pressure cracks under the sock's planted toe: it is not moving
    for x1, y1, x2, y2 in ((606, 866, 578, 890), (640, 870, 628, 898),
                           (676, 868, 684, 896)):
        c.line(x1, y1, x2, y2, 7, DARK)
    dust_puff(c, 724, 886, 0.65)
    dust_puff(c, 420, 892, 0.65)


def render():
    c = Canvas()
    draw_background(c)
    draw_rug(c)
    draw_vacuum(c)
    draw_sock(c)
    draw_foreground(c)
    # 2x box downsample to 1024x1024
    out = bytearray(DW * DH * 3)
    src = c.buf
    stride = W * 3
    for y in range(DH):
        row0 = y * 2 * stride
        row1 = row0 + stride
        orow = y * DW * 3
        for x in range(DW):
            i = row0 + x * 6
            j = row1 + x * 6
            o = orow + x * 3
            out[o] = (src[i] + src[i + 3] + src[j] + src[j + 3] + 2) // 4
            out[o + 1] = (src[i + 1] + src[i + 4] + src[j + 1] + src[j + 4] + 2) // 4
            out[o + 2] = (src[i + 2] + src[i + 5] + src[j + 2] + src[j + 5] + 2) // 4
    return bytes(out)


def encode_png(rgb):
    raw = bytearray()
    row = DW * 3
    for y in range(DH):
        raw.append(0)
        raw.extend(rgb[y * row:(y + 1) * row])

    def chunk(kind, data):
        return (struct.pack(">I", len(data)) + kind + data
                + struct.pack(">I", binascii.crc32(kind + data) & 0xFFFFFFFF))

    ihdr = struct.pack(">IIBBBBB", DW, DH, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
            + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
            + chunk(b"IEND", b""))


def main():
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR") or "/output"
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, "entry.png")
    with open(path, "wb") as fh:
        fh.write(encode_png(render()))
    print(path)


if __name__ == "__main__":
    main()
