#!/usr/bin/env python3
"""Deny Everything: The Cat on the Keyboard.

Pure-stdlib procedural painting of a 1024x1024 PNG (entry.png) into
$MAKEFUN_OUTPUT_DIR (default /output, falling back to the current
directory when /output is not writable).

Scene: a close-up orange cat caught sitting ON a computer keyboard,
staring straight at the viewer with wide innocent eyes, ears tipped
slightly back, a tiny "o" mouth, and one paw planted firmly on the keys.
Behind it a glowing monitor shows the gibberish it has just typed,
rendered as abstract glyph blocks (no readable text).

The picture is painted on a bytearray canvas at 2x supersampling for
anti-aliasing, box-downsampled to 1024x1024, and encoded as PNG with
zlib. Fully deterministic: no randomness, no external assets.
"""
import os
import struct
import zlib
from pathlib import Path

SIZE = 1024
SS = 2                      # supersampling factor
W = SIZE * SS
canvas = bytearray(W * W * 3)


def _set(x, y, rgb):
    i = (y * W + x) * 3
    canvas[i:i + 3] = bytes(rgb)


def _span(y, x0, x1, rgb):
    """Fill a horizontal span on supersampled row y (1024-space x range)."""
    yy = int(y * SS)
    if yy < 0 or yy >= W:
        return
    xa = max(0, int(x0 * SS))
    xb = min(W - 1, int(x1 * SS))
    if xb < xa:
        return
    row = yy * W * 3
    canvas[row + xa * 3:row + (xb + 1) * 3] = bytes(rgb) * (xb - xa + 1)


def fill_rect(x0, y0, x1, y1, rgb):
    for yy in range(int(y0 * SS), int(y1 * SS)):
        _span(yy / SS, x0, x1, rgb)


def rounded_rect(x0, y0, x1, y1, radius, rgb):
    r = radius
    for yi in range(int(y0 * SS), int(y1 * SS)):
        y = yi / SS
        if y < y0 + r:
            dy = (y0 + r) - y
        elif y > y1 - r:
            dy = y - (y1 - r)
        else:
            dy = 0.0
        inset = r - (max(0.0, r * r - dy * dy) ** 0.5) if dy else 0.0
        _span(y, x0 + inset, x1 - inset, rgb)


def ellipse(cx, cy, rx, ry, rgb):
    for yi in range(int((cy - ry) * SS), int((cy + ry) * SS) + 1):
        y = yi / SS
        t = (y - cy) / ry
        if abs(t) > 1:
            continue
        half = rx * (1 - t * t) ** 0.5
        _span(y, cx - half, cx + half, rgb)


def polygon(points, rgb):
    """Scanline polygon fill (points in 1024-space)."""
    ys = [p[1] for p in points]
    for yi in range(int(min(ys) * SS), int(max(ys) * SS) + 1):
        y = yi / SS
        nodes = []
        for (x1, y1), (x2, y2) in zip(points, points[1:] + points[:1]):
            if (y1 <= y < y2) or (y2 <= y < y1):
                nodes.append(x1 + (y - y1) * (x2 - x1) / (y2 - y1))
        nodes.sort()
        for i in range(0, len(nodes) - 1, 2):
            _span(y, nodes[i], nodes[i + 1], rgb)


def capsule(x1, y1, x2, y2, radius, rgb):
    """Thick line segment with round caps."""
    lo_x, hi_x = min(x1, x2) - radius, max(x1, x2) + radius
    lo_y, hi_y = min(y1, y2) - radius, max(y1, y2) + radius
    dx, dy = x2 - x1, y2 - y1
    length2 = dx * dx + dy * dy or 1.0
    for yi in range(int(lo_y * SS), int(hi_y * SS) + 1):
        y = yi / SS
        # Horizontal extent of the capsule on this row, found by sampling
        # the distance field across the bounding box at half-pixel steps.
        run_start = None
        xi = int(lo_x * SS)
        while xi <= int(hi_x * SS):
            x = xi / SS
            t = max(0.0, min(1.0, ((x - x1) * dx + (y - y1) * dy) / length2))
            px, py = x1 + t * dx, y1 + t * dy
            inside = (x - px) ** 2 + (y - py) ** 2 <= radius * radius
            if inside and run_start is None:
                run_start = x
            elif not inside and run_start is not None:
                _span(y, run_start, x, rgb)
                run_start = None
            xi += 1
        if run_start is not None:
            _span(y, run_start, hi_x, rgb)


# Palette -----------------------------------------------------------------
NAVY_TOP = (27, 34, 64)
NAVY_BOT = (13, 17, 36)
SCREEN = (178, 231, 250)
SCREEN_DEEP = (120, 200, 235)
GLYPH = (38, 84, 124)
GLYPH_ALT = (240, 113, 90)
FRAME = (24, 28, 44)
KB_SLAB = (43, 49, 72)
KEY = (233, 228, 216)
KEY_SHADE = (196, 190, 174)
KEY_CORAL = (240, 113, 90)
KEY_TEAL = (64, 190, 178)
CAT = (243, 156, 60)
CAT_DARK = (205, 110, 30)
CAT_LIGHT = (252, 191, 105)
CREAM = (255, 241, 220)
PINK = (244, 140, 160)
NOSE = (226, 92, 118)
INK = (38, 30, 34)
WHITE = (255, 255, 255)
IRIS = (64, 160, 110)


def paint_background():
    for yi in range(W):
        t = yi / W
        rgb = tuple(int(NAVY_TOP[i] + (NAVY_BOT[i] - NAVY_TOP[i]) * t)
                    for i in range(3))
        _span(yi / SS, 0, SIZE, rgb)
    # Soft glow halo behind the monitor.
    ellipse(512, 330, 520, 330, (38, 52, 92))
    ellipse(512, 330, 470, 295, (46, 64, 108))


def paint_monitor():
    # Stand and frame.
    polygon([(462, 560), (562, 560), (592, 660), (432, 660)], FRAME)
    rounded_rect(392, 648, 632, 678, 14, FRAME)
    rounded_rect(96, 52, 928, 578, 34, FRAME)
    # Screen gradient bands (paler at the top, deeper at the bottom),
    # layered so the horizon between them is one straight edge.
    rounded_rect(122, 78, 902, 540, 22, SCREEN_DEEP)
    fill_rect(122, 110, 902, 345, SCREEN)
    rounded_rect(122, 78, 902, 220, 22, SCREEN)
    # Gibberish: rows of abstract glyph blocks the cat has "typed".
    # (x, y, width, colour) — deliberately unreadable blocks, varied like
    # a cat walked across the home row.
    glyph_rows = [
        (158, 118, [46, 30, 62, 24, 52, 38, 70, 28, 44, 58, 34, 48]),
        (158, 158, [34, 66, 26, 54, 40, 30, 72, 44, 26, 60, 38, 52]),
        (158, 198, [58, 28, 44, 76, 32, 50, 26, 64, 42, 30, 56, 36]),
        (158, 238, [26, 48, 70, 36, 28, 58, 44, 32, 66, 40, 30, 54]),
    ]
    for x_start, y, widths in glyph_rows:
        x = x_start
        for i, w in enumerate(widths):
            colour = GLYPH_ALT if (i + y) % 7 == 3 else GLYPH
            rounded_rect(x, y, x + w, y + 20, 6, colour)
            x += w + 14
    # A blinking-cursor block and a couple of stray glyphs lower down,
    # peeking out either side of the cat's head.
    rounded_rect(158, 292, 176, 322, 4, GLYPH)
    for x, y, w in [(158, 348, 52), (224, 348, 30), (158, 388, 38),
                    (770, 348, 44), (828, 348, 34), (792, 388, 58),
                    (158, 428, 64), (806, 428, 46)]:
        rounded_rect(x, y, x + w, y + 20, 6, GLYPH)
    # Power dot.
    ellipse(884, 560, 7, 7, KEY_TEAL)


def paint_keyboard():
    # Slab in slight perspective, filling the bottom of the frame.
    polygon([(66, 748), (958, 748), (1010, 1024), (14, 1024)], KB_SLAB)
    polygon([(66, 748), (958, 748), (966, 786), (58, 786)], (58, 66, 94))
    # Key rows: wider and taller toward the viewer.
    rows = [
        # (y_top, key_h, x_start, key_w, gap, count)
        (792, 40, 96, 58, 10, 12),
        (844, 48, 82, 62, 11, 12),
        (904, 56, 66, 67, 12, 12),
        (972, 52, 50, 72, 13, 12),
    ]
    accents = {(0, 0): KEY_CORAL, (0, 11): KEY_TEAL, (1, 5): KEY_TEAL,
               (2, 2): KEY_CORAL, (3, 9): KEY_CORAL}
    for r, (y, h, x0, w, gap, count) in enumerate(rows):
        for i in range(count):
            x = x0 + i * (w + gap)
            colour = accents.get((r, i), KEY)
            rounded_rect(x, y + 5, x + w, y + h, 9, KEY_SHADE)
            rounded_rect(x, y, x + w, y + h - 6, 9, colour)
            # Key legend: a tiny abstract dash, not a letter.
            if colour is KEY:
                rounded_rect(x + w / 2 - 9, y + h / 2 - 9,
                             x + w / 2 + 9, y + h / 2 - 3, 3, (150, 144, 128))


def paint_cat():
    # Tail curling across the keys on the left, striped tip up.
    capsule(300, 880, 168, 930, 34, CAT)
    capsule(168, 930, 128, 852, 32, CAT)
    capsule(150, 892, 118, 868, 13, CAT_DARK)
    capsule(136, 848, 112, 830, 12, CAT_DARK)
    ellipse(128, 838, 34, 38, CAT)
    ellipse(122, 812, 22, 24, CREAM)

    # Body sitting on the keyboard, haunches spread over the keys.
    ellipse(512, 768, 292, 218, CAT)
    ellipse(300, 858, 128, 96, CAT)          # left haunch
    ellipse(724, 858, 128, 96, CAT)          # right haunch
    ellipse(512, 806, 168, 150, CREAM)       # belly
    # Haunch stripes.
    capsule(238, 806, 292, 842, 11, CAT_DARK)
    capsule(786, 806, 732, 842, 11, CAT_DARK)

    # Ears tipped slightly back/outward (the "who, me?" giveaway),
    # drawn before the head so their bases tuck behind it.
    polygon([(318, 330), (196, 168), (452, 218)], CAT)     # left ear
    polygon([(706, 330), (828, 168), (572, 218)], CAT)     # right ear
    polygon([(322, 300), (248, 212), (416, 240)], PINK)    # inner left
    polygon([(702, 300), (776, 212), (608, 240)], PINK)    # inner right

    # The big head — close-up, fills the middle of the frame.
    ellipse(512, 442, 272, 238, CAT)
    ellipse(512, 352, 238, 168, CAT_LIGHT)   # forehead light
    ellipse(512, 442, 272, 238, CAT)         # (repaint base, keep rim)
    ellipse(512, 338, 220, 140, CAT_LIGHT)
    # Cheek fluff.
    polygon([(252, 470), (196, 540), (268, 556)], CAT)
    polygon([(772, 470), (828, 540), (756, 556)], CAT)
    # Forehead tabby stripes.
    capsule(512, 232, 512, 300, 13, CAT_DARK)
    capsule(438, 244, 452, 306, 12, CAT_DARK)
    capsule(586, 244, 572, 306, 12, CAT_DARK)
    # Side stripes.
    capsule(268, 420, 330, 438, 11, CAT_DARK)
    capsule(756, 420, 694, 438, 11, CAT_DARK)

    # Cream muzzle.
    ellipse(512, 566, 158, 96, CREAM)
    ellipse(448, 548, 74, 58, CREAM)
    ellipse(576, 548, 74, 58, CREAM)

    # Wide innocent eyes locked on the viewer: big whites, green iris
    # ring, huge dilated pupils, twin highlights.
    for cx in (402, 622):
        ellipse(cx, 438, 64, 76, WHITE)
        ellipse(cx, 444, 46, 58, IRIS)
        ellipse(cx, 448, 36, 48, INK)
        ellipse(cx - 14, 424, 13, 16, WHITE)
        ellipse(cx + 16, 472, 7, 9, WHITE)
    # Raised, worried eyebrows sell the denial (angled up toward the
    # middle, kept clear of the forehead stripes above them).
    capsule(346, 352, 448, 330, 9, CAT_DARK)
    capsule(678, 352, 576, 330, 9, CAT_DARK)

    # Pink nose and the tiny "o" mouth.
    polygon([(482, 528), (542, 528), (512, 560)], NOSE)
    ellipse(512, 534, 30, 14, NOSE)
    ellipse(512, 596, 19, 25, INK)
    ellipse(512, 602, 11, 15, (150, 52, 66))

    # Whiskers.
    for (x1, y1, x2, y2) in [(392, 548, 238, 522), (392, 576, 246, 584),
                             (632, 548, 786, 522), (632, 576, 778, 584)]:
        capsule(x1, y1, x2, y2, 5, WHITE)

    # One guilty sweat drop, clear of the cheek so it reads at thumbnail
    # size against the glowing screen.
    polygon([(860, 258), (833, 320), (887, 320)], (66, 148, 228))
    ellipse(860, 328, 28, 30, (66, 148, 228))
    ellipse(850, 319, 9, 12, WHITE)

    # The planted paw: foreleg reaching down, paw pressed flat on the
    # keys at lower right, toes spread. Drawn last, over the keyboard.
    capsule(648, 690, 726, 852, 56, CAT)
    capsule(672, 742, 716, 812, 12, CAT_DARK)   # leg stripe
    ellipse(742, 884, 104, 66, CAT)
    ellipse(742, 896, 88, 52, CREAM)
    # Toe separations.
    for tx in (688, 742, 796):
        capsule(tx, 862, tx, 912, 6, CAT_DARK)
    # Pressed-key glow and little glyph blocks bursting from under the paw.
    rounded_rect(838, 838, 906, 884, 10, KEY_CORAL)
    for x, y, w, colour in [(858, 792, 40, GLYPH_ALT), (914, 824, 30, GLYPH),
                            (826, 756, 28, GLYPH)]:
        rounded_rect(x, y, x + w, y + 17, 5, colour)
    # The other front paw is held up against the chest in a "not me"
    # gesture, so exactly one paw is planted on the keys.
    capsule(392, 712, 356, 796, 48, CAT)
    ellipse(350, 812, 66, 56, CAT)
    ellipse(350, 824, 52, 42, CREAM)
    for tx in (324, 350, 376):
        capsule(tx, 796, tx, 842, 5, CAT_DARK)


def downsample():
    """Box-downsample the supersampled canvas to SIZE x SIZE RGB rows."""
    rows = []
    for y in range(SIZE):
        row = bytearray(SIZE * 3)
        for x in range(SIZE):
            acc = [0, 0, 0]
            for dy in range(SS):
                base = ((y * SS + dy) * W + x * SS) * 3
                for dx in range(SS):
                    i = base + dx * 3
                    acc[0] += canvas[i]
                    acc[1] += canvas[i + 1]
                    acc[2] += canvas[i + 2]
            j = x * 3
            n = SS * SS
            row[j] = acc[0] // n
            row[j + 1] = acc[1] // n
            row[j + 2] = acc[2] // n
        rows.append(bytes(row))
    return rows


def encode_png(rows):
    raw = b"".join(b"\x00" + row for row in rows)

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data
                + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    ihdr = struct.pack(">IIBBBBB", SIZE, SIZE, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
            + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))


def main():
    paint_background()
    paint_monitor()
    paint_keyboard()
    paint_cat()
    png = encode_png(downsample())
    out_dir = Path(os.environ.get("MAKEFUN_OUTPUT_DIR", "/output"))
    try:
        out_dir.mkdir(parents=True, exist_ok=True)
        target = out_dir / "entry.png"
        target.write_bytes(png)
    except OSError:
        target = Path.cwd() / "entry.png"
        target.write_bytes(png)
    print(f"wrote {target} ({len(png)} bytes, {SIZE}x{SIZE})")


if __name__ == "__main__":
    main()
