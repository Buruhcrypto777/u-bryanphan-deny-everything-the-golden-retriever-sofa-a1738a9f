#!/usr/bin/env python3
"""
Deny Everything: The Golden Retriever Sofa Cushion Contest
============================================================

A single editorial cartoon, drawn entirely by code.

The scene: a golden retriever sits bolt upright and supremely proud in
the exact centre of a teal sofa whose middle cushion has well and truly
exploded.  A jagged white blast of stuffing radiates behind the dog,
torn fabric flaps peel outward along a ripped, dashed seam, and drifts
of white fluff hang in the air, pile up on the sofa arms, spill across
the floor -- and sit, unnoticed, on top of the dog's own head and ear.
The dog's half-lidded eyes slide sideways with the unshakeable calm of
an animal certain that nothing whatsoever has happened.  A picture
frame on the wall hangs crooked.  No caption: the burst seam, the
drift of fluff, the chosen seat and the face tell the whole joke.

Rendering
---------
Pure Python standard library only (``zlib`` + ``struct`` + ``math`` +
``os``).  No Pillow, no numpy, no image assets, no fonts.

The cartoon is rasterised by a tiny scanline polygon filler onto a
2x supersampled RGB buffer (2048x2048 logical pixels), which is then
box-downsampled to the final 1024x1024 image for clean anti-aliased
edges, and encoded as a PNG by hand: signature, IHDR, a single IDAT of
zlib-compressed filter-0 scanlines, IEND, with CRC-32 chunk checksums.

Every shape is an explicit, hand-placed primitive (ellipses, rotated
ellipses, rounded rectangles, starbursts, thick polylines, cloud
clusters of circles), so the output is fully deterministic: two runs
produce byte-identical files.

Output
------
Writes ``$OUTPUT_DIR/entry.png`` (``OUTPUT_DIR`` defaults to
``/output``), creating the directory if needed.  The result is a
1024x1024 PNG well under the 1 MiB gate.
"""

import math
import os
import struct
import zlib

# --------------------------------------------------------------------------
# Palette -- warm cream room, deep teal sofa, golden dog, white fluff.
# The teal/gold complementary pairing makes both the dog and the white
# stuffing read instantly against the sofa.
# --------------------------------------------------------------------------
INK = (43, 36, 32)            # warm near-black outline
WALL = (247, 231, 199)        # cream wall
WALL_SHADE = (238, 216, 178)
FLOOR = (196, 141, 96)        # warm wood
FLOOR_LINE = (168, 114, 72)
RUG = (176, 74, 60)           # rust rug
RUG_RING = (146, 56, 46)
SOFA_DARK = (16, 84, 90)      # deep teal
SOFA = (22, 110, 116)
SOFA_LIGHT = (35, 138, 142)
SOFA_PALE = (84, 170, 168)
GOLD = (232, 164, 62)         # retriever coat
GOLD_LIGHT = (247, 196, 102)
GOLD_DARK = (196, 122, 38)    # ears / shading
CREAM = (252, 238, 205)       # chest, muzzle, paws
FLUFF = (255, 253, 248)       # cushion stuffing
FLUFF_SHADE = (214, 224, 228)
NOSE = (56, 38, 34)
WHITE = (255, 255, 255)

SIZE = 1024                   # final image is SIZE x SIZE
SS = 2                        # supersampling factor while drawing


class Canvas:
    """A minimal scanline rasteriser over an RGB bytearray.

    All public coordinates are in final-image (1024) space; internally
    everything is scaled by SS so edges anti-alias on downsampling.
    """

    def __init__(self, size=SIZE, ss=SS):
        self.size = size
        self.ss = ss
        self.w = size * ss
        self.buf = bytearray(self.w * self.w * 3)

    # -- low level ------------------------------------------------------
    def _span(self, y, x0, x1, color):
        """Fill one horizontal run of device pixels."""
        if y < 0 or y >= self.w:
            return
        x0 = max(0, x0)
        x1 = min(self.w, x1)
        if x1 <= x0:
            return
        start = (y * self.w + x0) * 3
        self.buf[start:start + (x1 - x0) * 3] = bytes(color) * (x1 - x0)

    def polygon(self, points, color):
        """Scanline-fill a polygon given in logical coordinates."""
        ss = self.ss
        pts = [(x * ss, y * ss) for x, y in points]
        ys = [p[1] for p in pts]
        y_lo = max(0, int(math.floor(min(ys))))
        y_hi = min(self.w - 1, int(math.ceil(max(ys))))
        n = len(pts)
        for y in range(y_lo, y_hi + 1):
            yc = y + 0.5
            nodes = []
            for i in range(n):
                x1, y1 = pts[i]
                x2, y2 = pts[(i + 1) % n]
                if (y1 <= yc < y2) or (y2 <= yc < y1):
                    nodes.append(x1 + (yc - y1) * (x2 - x1) / (y2 - y1))
            nodes.sort()
            for i in range(0, len(nodes) - 1, 2):
                self._span(y, int(math.ceil(nodes[i])),
                           int(math.ceil(nodes[i + 1])), color)

    # -- shapes ---------------------------------------------------------
    def rect(self, x, y, w, h, color):
        self.polygon([(x, y), (x + w, y), (x + w, y + h), (x, y + h)], color)

    def ellipse(self, cx, cy, rx, ry, color, rot=0.0, steps=72):
        """Filled ellipse, optionally rotated (degrees)."""
        a = math.radians(rot)
        ca, sa = math.cos(a), math.sin(a)
        pts = []
        for i in range(steps):
            t = 2.0 * math.pi * i / steps
            ex, ey = rx * math.cos(t), ry * math.sin(t)
            pts.append((cx + ex * ca - ey * sa, cy + ex * sa + ey * ca))
        self.polygon(pts, color)

    def circle(self, cx, cy, r, color):
        self.ellipse(cx, cy, r, r, color, steps=56)

    def outlined_ellipse(self, cx, cy, rx, ry, fill, line=INK, lw=5, rot=0.0):
        self.ellipse(cx, cy, rx + lw, ry + lw, line, rot=rot)
        self.ellipse(cx, cy, rx, ry, fill, rot=rot)

    def rounded_rect(self, x, y, w, h, r, color):
        ss = self.ss
        r = min(r, w / 2.0, h / 2.0)
        y_lo = int(math.floor(y * ss))
        y_hi = int(math.ceil((y + h) * ss))
        for dy in range(y_lo, y_hi):
            ly = (dy + 0.5) / ss
            if ly < y + r:
                t = (y + r) - ly
                inset = r - math.sqrt(max(0.0, r * r - t * t))
            elif ly > y + h - r:
                t = ly - (y + h - r)
                inset = r - math.sqrt(max(0.0, r * r - t * t))
            else:
                inset = 0.0
            self._span(dy, int(math.ceil((x + inset) * ss)),
                       int(math.ceil((x + w - inset) * ss)), color)

    def outlined_rounded_rect(self, x, y, w, h, r, fill, line=INK, lw=6):
        self.rounded_rect(x - lw, y - lw, w + 2 * lw, h + 2 * lw, r + lw, line)
        self.rounded_rect(x, y, w, h, r, fill)

    def line(self, p1, p2, width, color):
        """Thick line segment with round caps."""
        dx, dy = p2[0] - p1[0], p2[1] - p1[1]
        length = math.hypot(dx, dy) or 1.0
        nx, ny = -dy / length * width / 2.0, dx / length * width / 2.0
        self.polygon([(p1[0] + nx, p1[1] + ny), (p2[0] + nx, p2[1] + ny),
                      (p2[0] - nx, p2[1] - ny), (p1[0] - nx, p1[1] - ny)], color)
        self.circle(p1[0], p1[1], width / 2.0, color)
        self.circle(p2[0], p2[1], width / 2.0, color)

    def polyline(self, points, width, color):
        for a, b in zip(points, points[1:]):
            self.line(a, b, width, color)

    def arc(self, cx, cy, rx, ry, start_deg, end_deg, width, color, steps=40):
        pts = []
        for i in range(steps + 1):
            t = math.radians(start_deg + (end_deg - start_deg) * i / steps)
            pts.append((cx + rx * math.cos(t), cy + ry * math.sin(t)))
        self.polyline(pts, width, color)

    def rotated_rect(self, cx, cy, w, h, rot, color):
        a = math.radians(rot)
        ca, sa = math.cos(a), math.sin(a)
        pts = []
        for dx, dy in ((-w / 2, -h / 2), (w / 2, -h / 2),
                       (w / 2, h / 2), (-w / 2, h / 2)):
            pts.append((cx + dx * ca - dy * sa, cy + dx * sa + dy * ca))
        self.polygon(pts, color)
        return pts

    def starburst(self, cx, cy, rx, ry, color, spikes=26, inner=0.78, phase=0.0):
        """Jagged blast shape: alternating outer/inner radii with a
        deterministic wobble so the tear looks hand-ripped, not regular."""
        wobble = (1.0, 0.88, 1.06, 0.94, 1.12, 0.9, 1.02, 0.85,
                  1.08, 0.96, 1.0, 0.92, 1.1, 0.87)
        pts = []
        for i in range(spikes * 2):
            t = phase + math.pi * i / spikes
            f = wobble[i % len(wobble)] if i % 2 == 0 else inner
            pts.append((cx + rx * f * math.cos(t), cy + ry * f * math.sin(t)))
        self.polygon(pts, color)
        return pts

    def cloud(self, cx, cy, scale, fill=FLUFF, line=FLUFF_SHADE, lw=4):
        """A puff of stuffing: a cluster of overlapping circles drawn
        first in the shade colour (slightly larger) then in white, so
        the union gets a soft outline with no internal seams."""
        puffs = ((-1.15, 0.18, 0.62), (-0.55, -0.28, 0.78), (0.05, -0.42, 0.9),
                 (0.68, -0.25, 0.76), (1.2, 0.16, 0.58), (-0.5, 0.3, 0.7),
                 (0.45, 0.32, 0.72), (0.0, 0.05, 0.95))
        for dx, dy, r in puffs:
            self.circle(cx + dx * scale, cy + dy * scale, r * scale + lw, line)
        for dx, dy, r in puffs:
            self.circle(cx + dx * scale, cy + dy * scale, r * scale, fill)
        # Wispy inner shading so a puff reads as cotton stuffing,
        # not a cartoon sky-cloud.
        self.arc(cx - 0.35 * scale, cy + 0.1 * scale, 0.42 * scale,
                 0.3 * scale, 25, 150, max(3, scale * 0.09), line)
        self.arc(cx + 0.45 * scale, cy - 0.05 * scale, 0.36 * scale,
                 0.26 * scale, 30, 145, max(3, scale * 0.09), line)

    # -- output ---------------------------------------------------------
    def downsample(self):
        """Box-downsample the supersampled buffer to final size."""
        ss, w, out_w = self.ss, self.w, self.size
        src, dst = self.buf, bytearray(out_w * out_w * 3)
        area = ss * ss
        for y in range(out_w):
            base = y * ss * w * 3
            orow = y * out_w * 3
            for x in range(out_w):
                i = base + x * ss * 3
                r = g = b = 0
                for dy in range(ss):
                    j = i + dy * w * 3
                    for dx in range(ss):
                        k = j + dx * 3
                        r += src[k]
                        g += src[k + 1]
                        b += src[k + 2]
                o = orow + x * 3
                dst[o] = r // area
                dst[o + 1] = g // area
                dst[o + 2] = b // area
        return bytes(dst)


def encode_png(rgb, size=SIZE):
    """Encode raw RGB bytes as a PNG using only zlib + struct."""
    stride = size * 3
    raw = bytearray()
    for y in range(size):
        raw.append(0)  # filter type: none
        raw += rgb[y * stride:(y + 1) * stride]

    def chunk(kind, data):
        return (struct.pack(">I", len(data)) + kind + data
                + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF))

    ihdr = struct.pack(">IIBBBBB", size, size, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n"
            + chunk(b"IHDR", ihdr)
            + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
            + chunk(b"IEND", b""))


# --------------------------------------------------------------------------
# Scene.  Drawn back to front: room, sofa, the explosion, the dog, then
# the fluff that has landed on everything (including the dog).
# --------------------------------------------------------------------------
def draw_room(c):
    c.rect(0, 0, SIZE, 726, WALL)
    c.rect(0, 690, SIZE, 36, WALL_SHADE)                 # skirting shadow
    c.rect(0, 726, SIZE, SIZE - 726, FLOOR)
    for y in (776, 832, 894, 962):                       # floorboards
        c.line((0, y), (SIZE, y), 5, FLOOR_LINE)
    for x, y in ((180, 776), (640, 832), (330, 894), (820, 962), (90, 894)):
        c.line((x, y), (x, y + 52), 5, FLOOR_LINE)
    # Rug under the sofa.
    c.ellipse(512, 928, 452, 88, RUG_RING)
    c.ellipse(512, 924, 432, 80, RUG)
    c.ellipse(512, 924, 372, 62, RUG_RING)
    c.ellipse(512, 924, 352, 55, RUG)

    # A picture frame knocked crooked by the blast -- the room itself
    # is a witness, even if the dog is not talking.
    c.rotated_rect(196, 208, 196, 152, -9, INK)
    c.rotated_rect(196, 208, 196, 152, -9, (122, 82, 48))
    c.rotated_rect(196, 208, 164, 120, -9, (206, 232, 226))
    a = math.radians(-9)
    def in_frame(dx, dy):
        return (196 + dx * math.cos(a) - dy * math.sin(a),
                208 + dx * math.sin(a) + dy * math.cos(a))
    sx, sy = in_frame(-42, -26)
    c.circle(sx, sy, 22, (244, 183, 64))                 # painted sun
    hill = [in_frame(-82, 60), in_frame(-30, 6), in_frame(18, 34),
            in_frame(52, 2), in_frame(82, 60)]
    c.polygon(hill, (94, 150, 104))                      # painted hills

    # Small round wall clock on the other side, also tilted.
    c.outlined_ellipse(838, 196, 58, 58, WHITE, lw=7)
    c.line((838, 196), (838, 158), 7, INK)
    c.line((838, 196), (866, 210), 7, INK)
    c.circle(838, 196, 7, INK)


def draw_sofa(c):
    # Legs first, behind the base.
    for x in (196, 796):
        c.rect(x, 856, 30, 52, (92, 58, 36))
    # Backrest with three back cushions; the middle one is mostly
    # hidden behind the explosion and the dog.
    c.outlined_rounded_rect(118, 356, 788, 384, 74, SOFA, lw=7)
    c.outlined_rounded_rect(150, 390, 216, 282, 48, SOFA_LIGHT, lw=5)
    c.outlined_rounded_rect(658, 390, 216, 282, 48, SOFA_LIGHT, lw=5)
    c.outlined_rounded_rect(382, 390, 260, 282, 48, SOFA_LIGHT, lw=5)
    for cx in (258, 766):                                # tufting buttons
        for cy in (478, 584):
            c.circle(cx, cy, 9, SOFA_DARK)
    # Seat cushions: intact left and right, torn in the middle.
    c.outlined_rounded_rect(196, 662, 224, 122, 36, SOFA_LIGHT, lw=6)
    c.outlined_rounded_rect(604, 662, 224, 122, 36, SOFA_LIGHT, lw=6)
    c.outlined_rounded_rect(404, 662, 216, 122, 36, SOFA, lw=6)
    # Sofa base / front rail.
    c.outlined_rounded_rect(146, 772, 732, 98, 30, SOFA_DARK, lw=7)
    c.line((196, 821), (828, 821), 5, SOFA)
    # Big rolled arms, drawn over the seat ends.
    c.outlined_rounded_rect(58, 528, 162, 320, 66, SOFA, lw=7)
    c.outlined_rounded_rect(804, 528, 162, 320, 66, SOFA, lw=7)
    c.ellipse(139, 596, 58, 42, SOFA_LIGHT)              # arm-top sheen
    c.ellipse(885, 596, 58, 42, SOFA_LIGHT)
    c.arc(139, 640, 52, 120, 100, 260, 5, SOFA_DARK)     # arm front seam
    c.arc(885, 640, 52, 120, 280, 80, 5, SOFA_DARK)


def draw_explosion(c):
    """The burst middle cushion: a jagged white blast behind the dog,
    torn teal fabric flaps peeling outward, and the ripped dashed seam
    still clinging to the hole's edge."""
    cx, cy = 512, 606
    c.starburst(cx, cy, 348, 262, FLUFF_SHADE, spikes=27, inner=0.8, phase=0.05)
    c.starburst(cx, cy, 336, 250, FLUFF, spikes=27, inner=0.8, phase=0.05)
    c.ellipse(cx, cy, 252, 188, FLUFF)
    # Soft inner shading so the blast has volume, not just silhouette.
    c.ellipse(cx - 150, cy + 92, 120, 62, FLUFF_SHADE)
    c.ellipse(cx + 158, cy + 86, 116, 60, FLUFF_SHADE)
    c.ellipse(cx - 150, cy + 82, 112, 54, FLUFF)
    c.ellipse(cx + 158, cy + 76, 108, 52, FLUFF)

    # Torn fabric flaps: teal triangles folded back over the stuffing.
    flaps = [
        [(268, 470), (196, 420), (300, 540)],
        [(756, 470), (828, 420), (724, 540)],
        [(300, 700), (222, 756), (352, 764)],
        [(724, 700), (802, 756), (672, 764)],
        [(402, 402), (356, 330), (470, 386)],
        [(622, 402), (668, 330), (554, 386)],
    ]
    for flap in flaps:
        grown = [(cx + (x - cx) * 1.045, cy + (y - cy) * 1.045) for x, y in flap]
        c.polygon(grown, INK)
        c.polygon(flap, SOFA_LIGHT)
        tip = flap[1]
        base_mid = ((flap[0][0] + flap[2][0]) / 2, (flap[0][1] + flap[2][1]) / 2)
        c.line(base_mid, tip, 4, SOFA_DARK)

    # The ripped seam: dashed stitching following the hole, visible on
    # both sides of the dog, with one loose thread curling away.
    for i in range(44):
        t0 = 2 * math.pi * i / 44
        t1 = t0 + 0.075
        p0 = (cx + 272 * math.cos(t0), cy + 202 * math.sin(t0))
        p1 = (cx + 272 * math.cos(t1), cy + 202 * math.sin(t1))
        if abs(p0[0] - cx) > 150:      # leave the dog's silhouette clear
            c.line(p0, p1, 6, (240, 214, 150))
    thread = [(762, 668), (806, 692), (838, 676), (852, 646), (838, 628)]
    c.polyline(thread, 5, (240, 214, 150))

    # Short ink burst ticks in the air around the blast.
    for (x, y, dx, dy) in ((196, 372, -34, -22), (828, 372, 34, -22),
                           (150, 560, -40, 0), (874, 560, 40, 0),
                           (300, 300, -24, -30), (724, 300, 24, -30)):
        c.line((x, y), (x + dx, y + dy), 8, INK)


def draw_dog(c):
    """The retriever: bolt upright, chest out, front paws planted side
    by side in the crater of the cushion -- the posture of a dog posing
    for a portrait, not one who has just destroyed furniture."""
    # Plumed tail sweeping out to the right over the seat, cream tip.
    # Tapered segments so the tail feathers to a point like a plume,
    # rather than ending in a blunt paw-like stump.
    tail = [(636, 756), (724, 744), (800, 706), (852, 648), (876, 596)]
    widths = (84, 72, 56, 38)
    for (a, b), w in zip(zip(tail, tail[1:]), widths):
        c.line(a, b, w + 14, INK)
    for (a, b), w in zip(zip(tail, tail[1:]), widths):
        c.line(a, b, w, GOLD_DARK)
    for (a, b), w in zip(zip(tail[1:], tail[2:]), widths[1:]):
        c.line(a, b, w - 18, GOLD)
    c.line((800, 720), (856, 656), 16, CREAM)            # pale underside
    for p0, p1 in (((782, 700), (826, 676)), ((812, 664), (850, 634)),
                   ((742, 730), (790, 712))):
        c.line(p0, p1, 5, GOLD_DARK)                     # feather strokes

    # Haunches either side of the body.
    c.outlined_ellipse(356, 724, 104, 92, GOLD, lw=6, rot=-14)
    c.outlined_ellipse(668, 724, 104, 92, GOLD, lw=6, rot=14)
    c.ellipse(330, 700, 56, 44, GOLD_LIGHT, rot=-20)
    c.ellipse(694, 700, 56, 44, GOLD_LIGHT, rot=20)
    # Hind paws poking out at the front corners.
    c.outlined_ellipse(296, 794, 52, 27, CREAM, lw=5, rot=-10)
    c.outlined_ellipse(728, 794, 52, 27, CREAM, lw=5, rot=10)
    for x in (282, 310, 714, 742):
        c.line((x, 778), (x, 800), 5, INK)

    # Torso: a proud pear, wider at the seat, chest lifted.
    c.outlined_ellipse(512, 596, 168, 212, GOLD, lw=7)
    c.ellipse(512, 520, 138, 140, GOLD_LIGHT)            # lit upper chest
    # Cream chest ruff with a zigzag lower edge.
    c.ellipse(512, 612, 82, 152, CREAM)
    ruff = []
    for i in range(9):
        x = 428 + i * 21
        ruff.append((x, 716 if i % 2 == 0 else 752))
    c.polygon([(424, 640)] + ruff + [(600, 640)], CREAM)
    c.arc(512, 612, 82, 152, 24, 156, 5, GOLD_DARK)      # ruff shading

    # Front legs: straight columns, planted together, very formal.
    for x in (414, 534):
        c.outlined_rounded_rect(x, 628, 76, 176, 34, GOLD, lw=6)
        c.rounded_rect(x + 12, 640, 22, 140, 11, GOLD_LIGHT)
    for cx in (452, 572):                                # front paws
        c.outlined_ellipse(cx, 812, 52, 30, CREAM, lw=5)
        for dx in (-18, 0, 18):
            c.line((cx + dx, 792), (cx + dx, 818), 5, INK)

    # Floppy retriever ears, darker than the coat, framing the head.
    c.outlined_ellipse(364, 356, 66, 112, GOLD_DARK, lw=6, rot=14)
    c.outlined_ellipse(660, 356, 66, 112, GOLD_DARK, lw=6, rot=-14)
    c.ellipse(372, 372, 38, 80, GOLD, rot=14)
    c.ellipse(652, 372, 38, 80, GOLD, rot=-14)

    # Head: broad skull, cheek fluff, held high.
    c.circle(392, 392, 62, GOLD)
    c.circle(632, 392, 62, GOLD)
    c.outlined_ellipse(512, 308, 156, 132, GOLD, lw=7)
    c.ellipse(512, 262, 118, 82, GOLD_LIGHT)             # forehead light
    # Cheek zigzags where head meets ears.
    for sign in (-1, 1):
        pts = [(512 + sign * 128, 356), (512 + sign * 168, 392),
               (512 + sign * 130, 404), (512 + sign * 164, 438),
               (512 + sign * 122, 444)]
        c.polygon(pts, GOLD)

    # Muzzle: cream, broad, unhurried.
    c.outlined_ellipse(512, 392, 88, 64, CREAM, lw=5)
    c.outlined_ellipse(512, 360, 36, 26, NOSE, lw=4)     # nose
    c.ellipse(498, 350, 13, 8, (128, 102, 94), rot=-18)  # nose shine
    c.line((512, 384), (512, 406), 6, INK)               # philtrum
    # The smirk: mouth slides off to one side, deeply unbothered.
    c.arc(512, 398, 40, 26, 18, 96, 7, INK)
    c.arc(512, 398, 40, 26, 96, 158, 7, INK)
    c.line((548, 416), (564, 406), 7, INK)               # smirk hook
    for dx, dy in ((-58, 396), (-44, 410), (58, 396), (44, 410)):
        c.circle(512 + dx, dy, 3.5, GOLD_DARK)           # whisker dots

    # Eyes: half-lidded, sliding sideways.  The pupils look firmly
    # away from the wreckage; the lids say this is all beneath him.
    for cx, brow_lift in ((448, 0), (576, -14)):         # one brow raised
        c.outlined_ellipse(cx, 296, 31, 27, WHITE, lw=5)
        c.circle(cx + 13, 302, 13, INK)                  # pupil, averted
        c.circle(cx + 17, 297, 4.5, WHITE)
        # Heavy upper lid covering the top of the eye.
        lid = [(cx - 33, 296), (cx - 20, 268), (cx + 20, 268), (cx + 33, 296),
               (cx + 16, 288), (cx - 16, 288)]
        c.polygon(lid, GOLD)
        c.arc(cx, 296, 32, 28, 196, 344, 8, INK)         # lid line
        # Innocent eyebrow, arched high.
        c.arc(cx, 262 + brow_lift, 34, 20, 205, 335, 8, GOLD_DARK)

    # A dignified chin shadow under the muzzle.
    c.arc(512, 420, 70, 44, 30, 150, 5, GOLD_DARK)


def draw_fluff_everywhere(c):
    """Stuffing in the air, on the arms, across the floor -- and, the
    giveaway, settled on the dog's head and ear like a small hat."""
    # Airborne puffs drifting away from the blast.
    for cx, cy, s in ((214, 318, 27), (812, 300, 30), (300, 176, 23),
                      (724, 158, 25), (128, 470, 21), (898, 452, 22),
                      (420, 108, 18), (612, 96, 17), (168, 640, 20)):
        c.cloud(cx, cy, s)
    # Small single bits tumbling through the air.
    bits = ((258, 250, -24), (768, 228, 30), (356, 140, 14), (668, 120, -18),
            (108, 368, 40), (920, 356, -36), (206, 540, 18), (822, 528, -14),
            (470, 70, 26), (560, 64, -30), (140, 742, 22), (888, 736, -20),
            (316, 884, 16), (706, 892, -26), (512, 902, 10))
    for x, y, rot in bits:
        c.ellipse(x, y, 21, 12, FLUFF_SHADE, rot=rot)
        c.ellipse(x, y, 17, 9, FLUFF, rot=rot)
    # Piles on the sofa arms and the surviving seat cushions.
    c.cloud(140, 534, 34)
    c.cloud(886, 534, 34)
    c.cloud(262, 676, 30)
    c.cloud(764, 676, 30)
    # Drifts spilling onto the rug and floor.
    c.cloud(216, 906, 45)
    c.cloud(812, 912, 47)
    c.cloud(512, 950, 51)
    c.cloud(96, 838, 28)
    c.cloud(930, 842, 28)
    # The evidence he is ignoring: fluff on his head and right ear,
    # plus a wisp on his chest.
    c.cloud(496, 184, 34)
    c.cloud(664, 298, 22)
    c.cloud(560, 560, 19)


def render():
    c = Canvas()
    draw_room(c)
    draw_sofa(c)
    draw_explosion(c)
    draw_dog(c)
    draw_fluff_everywhere(c)
    return encode_png(c.downsample())


def main():
    out_dir = os.environ.get("OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, "entry.png")
    with open(path, "wb") as fh:
        fh.write(render())
    print("wrote", path)


if __name__ == "__main__":
    main()
