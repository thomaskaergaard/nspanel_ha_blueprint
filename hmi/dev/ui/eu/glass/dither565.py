"""Ordered (Bayer 8x8) dithering to RGB565 for the glass pictures.

Nextion Editor converts pictures to RGB565 by truncation, which turns the soft dark
gradients into visible bands. This writes each channel as an exact RGB565 level chosen
with a position-dependent threshold, so the editor's conversion is lossless and the
gradient is dithered instead of banded. Colours that are already exact RGB565 levels
(the status bar, see theme.h HIDDEN) stay unchanged.

Usage: dither565.py <png> [<x offset> <y offset>]   (offset = picture position on screen,
so crops of a background get the same pattern as the background itself)
"""
import sys
from PIL import Image

BAYER = [[0, 32, 8, 40, 2, 34, 10, 42], [48, 16, 56, 24, 50, 18, 58, 26],
         [12, 44, 4, 36, 14, 46, 6, 38], [60, 28, 52, 20, 62, 30, 54, 22],
         [3, 35, 11, 43, 1, 33, 9, 41], [51, 19, 59, 27, 49, 17, 57, 25],
         [15, 47, 7, 39, 13, 45, 5, 37], [63, 31, 55, 23, 61, 29, 53, 21]]


def expand(q, bits):
    return (q << (8 - bits)) | (q >> (2 * bits - 8))


def level(v, bits, t):
    """Exact RGB565 level for 8-bit value v: exact levels stay, others dither between neighbours."""
    top = (1 << bits) - 1
    lo = max(q for q in range(top + 1) if expand(q, bits) <= v)
    if expand(lo, bits) == v or lo == top:
        return expand(lo, bits)
    a, b = expand(lo, bits), expand(lo + 1, bits)
    return b if (v - a) / (b - a) > t else a


def dither(path, ox=0, oy=0):
    im = Image.open(path).convert('RGB')
    px = im.load()
    w, h = im.size
    for y in range(h):
        for x in range(w):
            t = (BAYER[(y + oy) % 8][(x + ox) % 8] + 0.5) / 64
            r, g, b = px[x, y]
            px[x, y] = (level(r, 5, t), level(g, 6, t), level(b, 5, t))
    im.save(path)


if __name__ == '__main__':
    ox, oy = (int(sys.argv[2]), int(sys.argv[3])) if len(sys.argv) > 3 else (0, 0)
    dither(sys.argv[1], ox, oy)
