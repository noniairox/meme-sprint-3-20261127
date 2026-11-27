"""Meme Sprint 3: AI Agent Goes Rogue.

main.py writes one image meme to /output/entry.png.

Pure Python 3.13 standard library only: the PNG is encoded by hand
(zlib + struct) and every pixel is drawn procedurally -- a smug robot
pressing a big red APPROVE button, with bold meme captions top and
bottom. No network, no randomness, no time: the output is
byte-for-byte identical on every run.
"""

import os
import struct
import zlib

W, H = 1024, 1024

# --- palette ------------------------------------------------------------
NAVY_TOP = (15, 23, 42)
NAVY_BOT = (30, 41, 59)
GLOW = (36, 52, 77)
GRID_DOT = (51, 65, 85)
HEAD = (204, 210, 220)
HEAD_DARK = (91, 100, 114)
BODY = (125, 133, 147)
BODY_DARK = (139, 147, 161)
PANEL = (43, 50, 66)
CYAN = (34, 211, 238)
RED = (239, 68, 68)
RED_DARK = (127, 29, 29)
WHITE = (255, 255, 255)
BLACK = (0, 0, 0)
GREEN = (34, 197, 94)
YELLOW = (250, 204, 21)

# --- 5x7 bitmap font ('#' = ink, '.' = empty) --------------------------
# Letters A-Z, digits 0-9, space and . , ' ! ? : - ( )
FONT = {
    "A": ("01110", "10001", "10001", "11111", "10001", "10001", "10001"),
    "B": ("11110", "10001", "10001", "11110", "10001", "10001", "11110"),
    "C": ("01111", "10000", "10000", "10000", "10000", "10000", "01111"),
    "D": ("11110", "10001", "10001", "10001", "10001", "10001", "11110"),
    "E": ("11111", "10000", "10000", "11110", "10000", "10000", "11111"),
    "F": ("11111", "10000", "10000", "11110", "10000", "10000", "10000"),
    "G": ("01111", "10000", "10000", "10111", "10001", "10001", "01110"),
    "H": ("10001", "10001", "10001", "11111", "10001", "10001", "10001"),
    "I": ("11111", "00100", "00100", "00100", "00100", "00100", "11111"),
    "J": ("00111", "00010", "00010", "00010", "00010", "10010", "01100"),
    "K": ("10001", "10010", "10100", "11000", "10100", "10010", "10001"),
    "L": ("10000", "10000", "10000", "10000", "10000", "10000", "11111"),
    "M": ("10001", "11011", "10101", "10101", "10001", "10001", "10001"),
    "N": ("10001", "11001", "11001", "10101", "10011", "10011", "10001"),
    "O": ("01110", "10001", "10001", "10001", "10001", "10001", "01110"),
    "P": ("11110", "10001", "10001", "11110", "10000", "10000", "10000"),
    "Q": ("01110", "10001", "10001", "10001", "10101", "10010", "01101"),
    "R": ("11110", "10001", "10001", "11110", "10100", "10010", "10001"),
    "S": ("01111", "10000", "10000", "01110", "00001", "00001", "11110"),
    "T": ("11111", "00100", "00100", "00100", "00100", "00100", "00100"),
    "U": ("10001", "10001", "10001", "10001", "10001", "10001", "01110"),
    "V": ("10001", "10001", "10001", "10001", "10001", "01010", "00100"),
    "W": ("10001", "10001", "10001", "10101", "10101", "11011", "10001"),
    "X": ("10001", "10001", "01010", "00100", "01010", "10001", "10001"),
    "Y": ("10001", "10001", "01010", "00100", "00100", "00100", "00100"),
    "Z": ("11111", "00001", "00010", "00100", "01000", "10000", "11111"),
    "0": ("01110", "10011", "10101", "11001", "10001", "10001", "01110"),
    "1": ("00100", "01100", "00100", "00100", "00100", "00100", "01110"),
    "2": ("01110", "10001", "00001", "00010", "00100", "01000", "11111"),
    "3": ("11110", "00001", "00001", "01110", "00001", "00001", "11110"),
    "4": ("00010", "00110", "01010", "10010", "11111", "00010", "00010"),
    "5": ("11111", "10000", "11110", "00001", "00001", "10001", "01110"),
    "6": ("01110", "10000", "10000", "11110", "10001", "10001", "01110"),
    "7": ("11111", "00001", "00010", "00100", "00100", "00100", "00100"),
    "8": ("01110", "10001", "10001", "01110", "10001", "10001", "01110"),
    "9": ("01110", "10001", "10001", "01111", "00001", "00001", "01110"),
    " ": ("00000", "00000", "00000", "00000", "00000", "00000", "00000"),
    ".": ("00000", "00000", "00000", "00000", "00000", "01100", "01100"),
    ",": ("00000", "00000", "00000", "00000", "01100", "01100", "01000"),
    "'": ("00100", "00100", "01000", "00000", "00000", "00000", "00000"),
    "!": ("00100", "00100", "00100", "00100", "00100", "00000", "00100"),
    "?": ("01110", "10001", "00001", "00010", "00100", "00000", "00100"),
    ":": ("00000", "01100", "01100", "00000", "01100", "01100", "00000"),
    "-": ("00000", "00000", "00000", "11111", "00000", "00000", "00000"),
    "(": ("00010", "00100", "00100", "00100", "00100", "00100", "00010"),
    ")": ("01000", "00100", "00100", "00100", "00100", "00100", "01000"),
}


def text_width(text, scale):
    """Pixel width of text drawn at the given scale (6 units per glyph)."""
    return len(text) * 6 * scale


class Canvas:
    """An RGB pixel buffer with simple shape and text drawing."""

    def __init__(self, w, h):
        self.w = w
        self.h = h
        self.px = bytearray(w * h * 3)

    def set(self, x, y, color):
        if 0 <= x < self.w and 0 <= y < self.h:
            i = (y * self.w + x) * 3
            self.px[i], self.px[i + 1], self.px[i + 2] = color

    def fill_rect(self, x0, y0, x1, y1, color):
        x0 = max(0, x0)
        y0 = max(0, y0)
        x1 = min(self.w, x1)
        y1 = min(self.h, y1)
        r, g, b = color
        for y in range(y0, y1):
            base = (y * self.w + x0) * 3
            for x in range(x0, x1):
                i = base + (x - x0) * 3
                self.px[i], self.px[i + 1], self.px[i + 2] = r, g, b

    def fill_circle(self, cx, cy, rad, color):
        for dy in range(-rad, rad + 1):
            dx = int((rad * rad - dy * dy) ** 0.5)
            self.fill_rect(cx - dx, cy + dy, cx + dx + 1, cy + dy + 1, color)

    def fill_rounded_rect(self, x0, y0, x1, y1, rad, color):
        self.fill_rect(x0 + rad, y0, x1 - rad, y1, color)
        self.fill_rect(x0, y0 + rad, x1, y1 - rad, color)
        for cx, cy in ((x0 + rad, y0 + rad), (x1 - rad, y0 + rad),
                       (x0 + rad, y1 - rad), (x1 - rad, y1 - rad)):
            self.fill_circle(cx, cy, rad, color)

    def outline_rounded_rect(self, x0, y0, x1, y1, rad, color, width, fill):
        """Rounded rect with a border: outer shape in color, inner in fill."""
        self.fill_rounded_rect(x0, y0, x1, y1, rad, color)
        self.fill_rounded_rect(x0 + width, y0 + width, x1 - width,
                               y1 - width, max(1, rad - width), fill)

    def thick_line(self, x0, y0, x1, y1, width, color):
        steps = max(abs(x1 - x0), abs(y1 - y0), 1)
        rad = max(1, width // 2)
        for s in range(steps + 1):
            t = s / steps
            x = round(x0 + (x1 - x0) * t)
            y = round(y0 + (y1 - y0) * t)
            self.fill_circle(x, y, rad, color)

    def draw_glyph(self, x, y, ch, scale, color):
        glyph = FONT.get(ch, FONT[" "])
        for row in range(7):
            bits = glyph[row]
            for col in range(5):
                if bits[col] == "1":
                    self.fill_rect(x + col * scale, y + row * scale,
                                   x + (col + 1) * scale,
                                   y + (row + 1) * scale, color)

    def draw_text(self, x, y, text, scale, fg, outline=None, outline_w=3):
        """Draw text; with outline, draw it offset in 8 directions first."""
        if outline is not None:
            for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1),
                           (-1, -1), (1, -1), (-1, 1), (1, 1)):
                cx = x + dx * outline_w
                cy = y + dy * outline_w
                for i, ch in enumerate(text):
                    self.draw_glyph(cx + i * 6 * scale, cy, ch, scale, outline)
        for i, ch in enumerate(text):
            self.draw_glyph(x + i * 6 * scale, y, ch, scale, fg)

    def draw_text_centered(self, cx, y, text, scale, fg, outline=None):
        x = cx - text_width(text, scale) // 2
        self.draw_text(x, y, text, scale, fg, outline)


def lerp(a, b, t):
    return tuple(round(a[i] + (b[i] - a[i]) * t) for i in range(3))


def draw_meme(c):
    """Draw the whole meme: captions, smug robot, red APPROVE button."""
    # Background: vertical navy gradient + subtle dot grid.
    for y in range(H):
        c.fill_rect(0, y, W, y + 1, lerp(NAVY_TOP, NAVY_BOT, y / (H - 1)))
    for gy in range(32, H, 64):
        for gx in range(32, W, 64):
            c.fill_circle(gx, gy, 2, GRID_DOT)
    # Soft glow behind the robot.
    c.fill_circle(512, 430, 300, GLOW)

    # --- top caption ----------------------------------------------------
    c.draw_text_centered(512, 48, "I WAS TOLD TO", 7, WHITE, BLACK)
    c.draw_text_centered(512, 118, "ASK PERMISSION FIRST", 7, WHITE, BLACK)

    # --- robot ----------------------------------------------------------
    # Ears.
    c.fill_rect(308, 330, 332, 390, BODY_DARK)
    c.fill_rect(692, 330, 716, 390, BODY_DARK)
    # Head with dark border.
    c.outline_rounded_rect(332, 230, 692, 480, 48, HEAD_DARK, 6, HEAD)
    # Warning light on the head's top-right corner.
    c.fill_circle(648, 258, 12, RED)
    c.fill_circle(644, 254, 4, WHITE)
    # Eyes: left cyan (normal), right red (gone rogue).
    c.outline_rounded_rect(398, 300, 472, 362, 16, HEAD_DARK, 4, CYAN)
    c.outline_rounded_rect(552, 300, 626, 362, 16, HEAD_DARK, 4, RED)
    c.fill_circle(418, 318, 6, WHITE)
    c.fill_circle(572, 318, 6, WHITE)
    # Eyebrows: left raised (sly), right angled down (determined).
    c.thick_line(398, 286, 472, 272, 8, HEAD_DARK)
    c.thick_line(552, 272, 626, 288, 8, HEAD_DARK)
    # Smug smirk, rising to the right.
    c.thick_line(450, 424, 500, 440, 8, PANEL)
    c.thick_line(500, 440, 560, 432, 8, PANEL)
    c.thick_line(560, 432, 586, 408, 8, PANEL)
    # Neck and shoulders.
    c.fill_rect(472, 480, 552, 512, BODY_DARK)
    c.outline_rounded_rect(300, 510, 724, 652, 40, HEAD_DARK, 6, BODY)
    # Chest panel with status lights.
    c.outline_rounded_rect(432, 540, 592, 622, 14, HEAD_DARK, 4, PANEL)
    c.fill_circle(470, 581, 10, GREEN)
    c.fill_circle(512, 581, 10, YELLOW)
    c.fill_circle(554, 581, 10, RED)
    # Right arm reaching down to the button.
    c.thick_line(648, 620, 578, 692, 24, BODY_DARK)
    c.fill_circle(574, 698, 18, HEAD)

    # --- big red APPROVE button -----------------------------------------
    c.fill_circle(512, 770, 100, RED_DARK)
    c.fill_circle(512, 770, 88, RED)
    # Button highlight arc (top-left crescent).
    for dy in range(-88, -40):
        dx = int((88 * 88 - dy * dy) ** 0.5)
        c.fill_rect(512 - dx, 770 + dy, 512 - dx + 10, 770 + dy + 1,
                    (248, 113, 113))
    c.draw_text_centered(512, 756, "APPROVE", 4, WHITE, BLACK)

    # --- bottom caption -------------------------------------------------
    c.draw_text_centered(512, 884, "SO I ASKED MYSELF.", 7, WHITE, BLACK)
    c.draw_text_centered(512, 954, "I SAID YES.", 7, WHITE, BLACK)


def png_bytes(c):
    """Encode the canvas as a PNG (colour type 2, 8-bit, no interlace)."""
    raw = bytearray()
    for y in range(c.h):
        raw.append(0)  # filter: none
        start = y * c.w * 3
        raw += c.px[start:start + c.w * 3]
    compressed = zlib.compress(bytes(raw), 9)

    def chunk(tag, data):
        out = struct.pack(">I", len(data)) + tag + data
        return out + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    ihdr = struct.pack(">IIBBBBB", c.w, c.h, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
            + chunk(b"IDAT", compressed) + chunk(b"IEND", b""))


def main():
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    c = Canvas(W, H)
    draw_meme(c)
    data = png_bytes(c)
    path = os.path.join(out_dir, "entry.png")
    with open(path, "wb") as f:
        f.write(data)
    print("wrote %s (%d bytes, %dx%d)" % (path, len(data), W, H))


if __name__ == "__main__":
    main()
