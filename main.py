#!/usr/bin/env python3
"""The Cat Is Innocent -- one single-frame picture, drawn from scratch.

A ginger cat sits for its portrait in a navy bow tie: chin up, eyes
serenely shut, front paws pressed together like a saint. The one clue
that ruins the alibi is the string of sausages it has dragged in --
the whole chain still hooked, link by link, on the tip of its tail.

Pure standard library. Renders at 2x and box-downsamples for clean
edges, then writes a 1024x1024 PNG to /output/entry.png.
"""
import math
import os
import struct
import zlib

W = H = 1024
SS = 2
RW, RH = W * SS, H * SS


def C(hexcode):
    return tuple(int(hexcode[i:i + 2], 16) for i in (1, 3, 5))


TEAL = C("#0e4a56")
TEAL_DARK = C("#0a3842")
SUN = C("#f2c14e")
SUN_RING = C("#e09a2b")
FLOOR = C("#f6e7c8")
FLOOR_LINE = C("#e3cda0")
RUG = C("#c8553d")
RUG_IN = C("#e07a52")
GINGER = C("#e8833a")
GINGER_DARK = C("#c4641f")
GINGER_DEEP = C("#a34e14")
CREAM = C("#fff3dd")
PINK = C("#f2a0a8")
INK = C("#33231a")
NAVY = C("#22355e")
NAVY_LT = C("#35508c")
SAUSAGE = C("#a63d2a")
SAUSAGE_DK = C("#7e2a1c")
SAUSAGE_HI = C("#d97b5a")
STRING = C("#e8dcc0")
SHADOW = C("#d9bd8d")


class Canvas:
    def __init__(self):
        self.px = bytearray(RW * RH * 3)

    def _span(self, y, x0, x1, col):
        if y < 0 or y >= RH:
            return
        x0 = max(0, int(math.ceil(x0)))
        x1 = min(RW - 1, int(math.floor(x1)))
        if x1 < x0:
            return
        row = y * RW * 3
        seg = bytes(col) * (x1 - x0 + 1)
        self.px[row + x0 * 3: row + (x1 + 1) * 3] = seg

    def fill(self, col):
        self.px[:] = bytes(col) * (RW * RH)

    def rect(self, x, y, w, h, col):
        for yy in range(int(y * SS), int((y + h) * SS)):
            self._span(yy, x * SS, (x + w) * SS - 1, col)

    def ellipse(self, cx, cy, rx, ry, col, rot=0.0):
        cx, cy, rx, ry = cx * SS, cy * SS, rx * SS, ry * SS
        ca, sa = math.cos(rot), math.sin(rot)
        # half-height of the rotated ellipse's bounding box
        ext_y = math.sqrt((rx * sa) ** 2 + (ry * ca) ** 2)
        for yy in range(int(cy - ext_y), int(cy + ext_y) + 1):
            dy = yy - cy
            # solve ((dx*ca + dy*sa)/rx)^2 + ((-dx*sa + dy*ca)/ry)^2 = 1
            a = (ca / rx) ** 2 + (sa / ry) ** 2
            b = 2 * dy * sa * ca * (1 / rx ** 2 - 1 / ry ** 2)
            c = (dy * sa / rx) ** 2 + (dy * ca / ry) ** 2 - 1
            disc = b * b - 4 * a * c
            if disc < 0:
                continue
            sq = math.sqrt(disc)
            self._span(yy, cx + (-b - sq) / (2 * a),
                       cx + (-b + sq) / (2 * a), col)

    def polygon(self, pts, col):
        pts = [(x * SS, y * SS) for x, y in pts]
        ys = [p[1] for p in pts]
        for yy in range(int(min(ys)), int(max(ys)) + 1):
            xs = []
            n = len(pts)
            for i in range(n):
                x1, y1 = pts[i]
                x2, y2 = pts[(i + 1) % n]
                if (y1 <= yy < y2) or (y2 <= yy < y1):
                    xs.append(x1 + (yy - y1) * (x2 - x1) / (y2 - y1))
            xs.sort()
            for i in range(0, len(xs) - 1, 2):
                self._span(yy, xs[i], xs[i + 1], col)

    def capsule(self, x1, y1, x2, y2, r, col):
        x1, y1, x2, y2, r = x1 * SS, y1 * SS, x2 * SS, y2 * SS, r * SS
        dx, dy = x2 - x1, y2 - y1
        length2 = dx * dx + dy * dy or 1.0
        for yy in range(int(min(y1, y2) - r), int(max(y1, y2) + r) + 1):
            if yy < 0 or yy >= RH:
                continue
            for xx in range(int(min(x1, x2) - r), int(max(x1, x2) + r) + 1):
                if xx < 0 or xx >= RW:
                    continue
                t = max(0.0, min(1.0, ((xx - x1) * dx + (yy - y1) * dy)
                                   / length2))
                ex, ey = x1 + t * dx - xx, y1 + t * dy - yy
                if ex * ex + ey * ey <= r * r:
                    i = (yy * RW + xx) * 3
                    self.px[i:i + 3] = bytes(col)

    def polyline(self, pts, r, col):
        for (x1, y1), (x2, y2) in zip(pts, pts[1:]):
            self.capsule(x1, y1, x2, y2, r, col)
        for x, y in pts:
            self.ellipse(x, y, r, r, col)

    def arc(self, cx, cy, rx, ry, a0, a1, r, col, steps=40):
        pts = [(cx + rx * math.cos(a0 + (a1 - a0) * i / steps),
                cy + ry * math.sin(a0 + (a1 - a0) * i / steps))
               for i in range(steps + 1)]
        self.polyline(pts, r, col)

    def curve(self, p0, p1, p2, p3, r, col, steps=48):
        pts = []
        for i in range(steps + 1):
            t = i / steps
            mt = 1 - t
            x = (mt ** 3 * p0[0] + 3 * mt * mt * t * p1[0]
                 + 3 * mt * t * t * p2[0] + t ** 3 * p3[0])
            y = (mt ** 3 * p0[1] + 3 * mt * mt * t * p1[1]
                 + 3 * mt * t * t * p2[1] + t ** 3 * p3[1])
            pts.append((x, y))
        self.polyline(pts, r, col)
        return pts


def sausage_link(cv, cx, cy, rot):
    """One plump link: dark casing, body, a glossy highlight, tied ends."""
    cv.ellipse(cx, cy + 5, 62, 34, SAUSAGE_DK, rot)
    cv.ellipse(cx, cy, 62, 34, SAUSAGE, rot)
    hx = cx - 18 * math.cos(rot) + 10 * math.sin(rot)
    hy = cy - 18 * math.sin(rot) - 10 * math.cos(rot)
    cv.ellipse(hx, hy, 34, 11, SAUSAGE_HI, rot)
    for s in (-1, 1):
        ex = cx + s * 62 * math.cos(rot)
        ey = cy + s * 62 * math.sin(rot)
        cv.ellipse(ex, ey, 9, 9, SAUSAGE_DK)


def draw():
    cv = Canvas()
    # --- room: teal wall, mustard portrait sun, cream floor -----------
    cv.fill(TEAL)
    cv.rect(0, 742, W, H - 742, FLOOR)
    cv.rect(0, 730, W, 14, TEAL_DARK)
    for x in range(60, W, 128):
        cv.rect(x, 760, 5, H - 760, FLOOR_LINE)
    cv.ellipse(438, 408, 348, 348, SUN_RING)
    cv.ellipse(438, 408, 326, 326, SUN)
    # faint wallpaper dots away from the sun
    for gx in range(52, W, 104):
        for gy in range(52, 720, 104):
            if math.hypot(gx - 438, gy - 408) > 385:
                cv.ellipse(gx, gy, 7, 7, TEAL_DARK)

    # --- rug ------------------------------------------------------------
    cv.ellipse(486, 878, 402, 104, SHADOW)
    cv.ellipse(478, 866, 402, 104, RUG)
    cv.ellipse(478, 866, 330, 80, RUG_IN)
    cv.ellipse(478, 866, 252, 58, RUG)

    # --- the tail, curling round the front and up at the tip -----------
    # drawn before the body so its root hides behind the haunch; the
    # raised tip on the right is where the evidence hangs.
    cv.curve((560, 800), (720, 852), (806, 800), (792, 688), 34, GINGER)
    cv.curve((792, 688), (786, 622), (742, 588), (700, 606), 30, GINGER)
    # tail stripes
    for (x, y, a) in [(668, 838, 0.5), (742, 820, 0.9), (788, 752, 1.4),
                      (772, 650, 1.9)]:
        cv.capsule(x - 26 * math.cos(a), y - 26 * math.sin(a),
                   x + 26 * math.cos(a), y + 26 * math.sin(a),
                   11, GINGER_DARK)
    cv.ellipse(706, 610, 27, 27, GINGER_DARK)  # darker tail tip

    # --- body: a prim pear, haunches, belly -----------------------------
    cv.ellipse(438, 672, 218, 238, GINGER)
    cv.ellipse(268, 792, 104, 122, GINGER, 0.35)
    cv.ellipse(608, 792, 104, 122, GINGER, -0.35)
    cv.ellipse(438, 716, 128, 172, CREAM)
    # flank stripes
    for (x, y, a) in [(262, 640, 0.4), (252, 712, 0.2),
                      (614, 640, -0.4), (624, 712, -0.2)]:
        cv.capsule(x - 30 * math.cos(a), y - 30 * math.sin(a),
                   x + 30 * math.cos(a), y + 30 * math.sin(a),
                   10, GINGER_DARK)
    # hind paws peeking out
    cv.ellipse(288, 902, 62, 30, CREAM)
    cv.ellipse(588, 902, 62, 30, CREAM)
    for px in (288, 588):
        for off in (-22, 22):
            cv.capsule(px + off, 890, px + off, 906, 4, GINGER_DARK)
    # front legs pressed together, paws touching -- the saint pose
    cv.capsule(404, 700, 408, 884, 40, GINGER)
    cv.capsule(472, 700, 468, 884, 40, GINGER)
    cv.ellipse(410, 896, 42, 28, CREAM)
    cv.ellipse(466, 896, 42, 28, CREAM)
    cv.capsule(438, 760, 438, 886, 4, GINGER_DARK)
    for px in (410, 466):
        for off in (-15, 15):
            cv.capsule(px + off, 886, px + off, 902, 4, GINGER_DARK)

    # --- head ------------------------------------------------------------
    # ears first
    cv.polygon([(292, 300), (268, 128), (404, 208)], GINGER)
    cv.polygon([(584, 300), (608, 128), (472, 208)], GINGER)
    cv.polygon([(300, 272), (288, 172), (372, 216)], PINK)
    cv.polygon([(576, 272), (588, 172), (504, 216)], PINK)
    cv.ellipse(438, 372, 196, 182, GINGER)
    # cheek fluff
    cv.ellipse(268, 452, 52, 74, GINGER, 0.4)
    cv.ellipse(608, 452, 52, 74, GINGER, -0.4)
    # forehead stripes
    for off, ln in [(-64, 44), (0, 56), (64, 44)]:
        cv.capsule(438 + off, 196, 438 + off, 196 + ln, 11, GINGER_DARK)
    for s in (-1, 1):
        cv.capsule(438 + s * 168, 356, 438 + s * 196, 368, 10, GINGER_DARK)
        cv.capsule(438 + s * 164, 404, 438 + s * 194, 410, 10, GINGER_DARK)
    # cream muzzle
    cv.ellipse(438, 470, 104, 72, CREAM)
    # serenely shut eyes -- two calm downward arcs
    cv.arc(356, 382, 44, 30, math.pi * 0.12, math.pi * 0.88, 8, INK)
    cv.arc(520, 382, 44, 30, math.pi * 0.12, math.pi * 0.88, 8, INK)
    # raised, blameless brows
    cv.arc(356, 344, 40, 22, math.pi * 1.15, math.pi * 1.85, 6, GINGER_DEEP)
    cv.arc(520, 344, 40, 22, math.pi * 1.15, math.pi * 1.85, 6, GINGER_DEEP)
    # nose and a tiny, satisfied mouth
    cv.polygon([(416, 448), (460, 448), (438, 472)], PINK)
    cv.capsule(438, 472, 438, 486, 5, INK)
    cv.arc(416, 486, 22, 16, 0, math.pi * 0.9, 5, INK)
    cv.arc(460, 486, 22, 16, math.pi * 0.1, math.pi, 5, INK)
    # whiskers, fanned wide and unbothered
    for s in (-1, 1):
        for dy, lift in [(-16, -26), (2, 0), (20, 30)]:
            cv.curve((438 + s * 62, 462 + dy), (438 + s * 150, 452 + dy),
                     (438 + s * 228, 448 + dy + lift),
                     (438 + s * 286, 444 + dy + lift * 1.6),
                     4, CREAM, steps=24)

    # --- bow tie: dressed for the portrait, above suspicion -------------
    cv.polygon([(438, 566), (338, 516), (338, 616)], NAVY)
    cv.polygon([(438, 566), (538, 516), (538, 616)], NAVY)
    cv.polygon([(438, 566), (352, 528), (352, 604)], NAVY_LT)
    cv.polygon([(438, 566), (524, 528), (524, 604)], NAVY_LT)
    for (x, y) in [(382, 548), (382, 588), (494, 548), (494, 588)]:
        cv.ellipse(x, y, 9, 9, SUN)
    cv.ellipse(438, 566, 30, 34, NAVY)
    cv.ellipse(438, 566, 17, 20, NAVY_LT)

    # --- THE clue: a whole string of sausages, still hooked on the tail -
    # the string loops right around the tail tip, then the chain
    # dangles, lands, and snakes across the floor in one unbroken line
    # of links, each touching the next, ending curled up at the right.
    cv.arc(702, 608, 40, 40, math.pi * 0.85, math.pi * 2.2, 10, STRING)
    cv.ellipse(714, 644, 15, 15, STRING)  # the knot, snug on the tail tip
    cv.curve((714, 648), (736, 686), (710, 706), (720, 722), 9, STRING)
    links = [
        (728, 776, 1.30),    # dangling from the tail tip
        (664, 878, 0.85),    # swinging down in front of the haunch
        (762, 934, 0.22),    # landing and snaking across the foreground
        (874, 926, -0.12),
        (960, 856, -0.78),   # last link curling up at the frame's edge
    ]
    pts = [(720, 722)] + [(x, y) for x, y, _ in links]
    cv.polyline(pts, 8, STRING)
    for x, y, rot in links:
        sausage_link(cv, x, y, rot)
    return cv


def write_png(cv, path):
    raw = bytearray()
    for y in range(H):
        raw.append(0)
        for x in range(W):
            r = g = b = 0
            for dy in range(SS):
                base = ((y * SS + dy) * RW + x * SS) * 3
                for dx in range(SS):
                    i = base + dx * 3
                    r += cv.px[i]
                    g += cv.px[i + 1]
                    b += cv.px[i + 2]
            n = SS * SS
            raw += bytes((r // n, g // n, b // n))

    def chunk(kind, data):
        return (struct.pack(">I", len(data)) + kind + data
                + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF))

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
           + chunk(b"IEND", b""))
    with open(path, "wb") as fh:
        fh.write(png)
    return len(png)


def main():
    out = os.environ.get("ENTRY_OUT", "/output/entry.png")
    os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
    size = write_png(draw(), out)
    print(f"wrote {out}: {W}x{H}, {size} bytes")


if __name__ == "__main__":
    main()
