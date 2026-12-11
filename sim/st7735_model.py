"""Model of the ST7735S screen as the test sees it on the SPI pins.

It handles the commands the firmware uses, keeps a 128 x 160 frame buffer
(the screen's power-on orientation), and records every command with the
timer value at that moment so the test can check the init sequence.
"""

import re
import struct
import zlib

WIDTH, HEIGHT = 128, 160

SWRESET, SLPOUT, DISPON = 0x01, 0x11, 0x29
CASET, RASET, RAMWR = 0x2A, 0x2B, 0x2C
MADCTL, COLMOD = 0x36, 0x3A

BLACK, WHITE, GREEN = 0x0000, 0xFFFF, 0x07E0


class ST7735:
    def __init__(self):
        self.fb = [[None] * WIDTH for _ in range(HEIGHT)]
        self.commands = []          # (command, [args], ms)
        self.errors = []
        self.cmd = None
        self.cols = (0, WIDTH - 1)
        self.rows = (0, HEIGHT - 1)
        self.x = self.y = 0
        self.half = None            # first byte of a pixel

    def byte(self, is_data, value, ms):
        if not is_data:
            self.cmd = value
            self.half = None
            self.commands.append((value, [], ms))
            if value == RAMWR:
                self.x, self.y = self.cols[0], self.rows[0]
            return
        if self.cmd is None:
            self.errors.append(f"data byte 0x{value:02x} before any command")
            return
        self.commands[-1][1].append(value)
        if self.cmd == RAMWR:
            self._pixel_byte(value)
        elif self.cmd in (CASET, RASET):
            args = self.commands[-1][1]
            if len(args) == 4:
                start, end = (args[0] << 8) | args[1], (args[2] << 8) | args[3]
                if self.cmd == CASET:
                    self.cols = (start, end)
                else:
                    self.rows = (start, end)

    def _pixel_byte(self, value):
        if self.half is None:
            self.half = value
            return
        color = (self.half << 8) | value
        self.half = None
        if 0 <= self.x < WIDTH and 0 <= self.y < HEIGHT:
            self.fb[self.y][self.x] = color
        else:
            self.errors.append(f"pixel outside the screen at ({self.x}, {self.y})")
        self.x += 1
        if self.x > self.cols[1]:
            self.x = self.cols[0]
            self.y += 1
            if self.y > self.rows[1]:
                self.y = self.rows[0]

    def save_png(self, path):
        save_png(path, self.fb)


def load_font(path):
    """Read the 5x7 glyph table from firmware/font.c."""
    with open(path) as f:
        text = f.read()
    body = text[text.index("font5x7[37][5] = {"):]
    rows = re.findall(r"\{\s*(0x[0-9A-Fa-f]{2}(?:\s*,\s*0x[0-9A-Fa-f]{2}){4})\s*\}", body)
    glyphs = [[int(v, 16) for v in r.split(",")] for r in rows[:37]]
    assert len(glyphs) == 37, f"expected 37 glyphs in {path}, found {len(glyphs)}"
    return glyphs


def glyph(font, ch):
    if "0" <= ch <= "9":
        return font[1 + ord(ch) - ord("0")]
    if "A" <= ch <= "Z":
        return font[11 + ord(ch) - ord("A")]
    return font[0]


def render(font, texts, background=BLACK):
    """Expected screen: background plus (text, x, y, color) at 2x size, 12 x 16 cells."""
    fb = [[background] * WIDTH for _ in range(HEIGHT)]
    for text, x0, y0, color in texts:
        for i, ch in enumerate(text):
            g = glyph(font, ch)
            for row in range(16):
                for col in range(12):
                    gc, gr = col // 2, row // 2
                    on = gc < 5 and gr < 7 and (g[gc] >> gr) & 1
                    fb[y0 + row][x0 + 12 * i + col] = color if on else background
    return fb


def save_png(path, fb):
    """Write an RGB565 frame buffer as a PNG (unwritten pixels show as magenta)."""
    raw = bytearray()
    for row in fb:
        raw.append(0)
        for c in row:
            if c is None:
                raw += b"\xff\x00\xff"
            else:
                r, g, b = (c >> 11) & 0x1F, (c >> 5) & 0x3F, c & 0x1F
                raw += bytes(((r * 255) // 31, (g * 255) // 63, (b * 255) // 31))

    def chunk(kind, data):
        out = struct.pack(">I", len(data)) + kind + data
        return out + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)

    with open(path, "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n")
        f.write(chunk(b"IHDR", struct.pack(">IIBBBBB", len(fb[0]), len(fb), 8, 2, 0, 0, 0)))
        f.write(chunk(b"IDAT", zlib.compress(bytes(raw), 9)))
        f.write(chunk(b"IEND", b""))
