"""Render the shared glass pictures of the EU pages (see pages.py and README.md).

Writes ../pics/<id>.png for the page backgrounds, button/slider pictures, the 100x100
weather pictures and the vertical slider pictures. Areas where solid colour components
sit (header label area and card interior) are forced to the exact RGB565 colours.
"""
import json
import urllib.parse
from pathlib import Path

from PIL import Image, ImageDraw
from playwright.sync_api import sync_playwright

import pages as G

HERE = Path(__file__).resolve().parent
PICS = HERE.parent / "pics"

WEATHER_COLORS = {
    "dark": {"sun": "#ffd36b", "cloud": "#c8ccd6", "rain": "#5cc8ff", "snow": "#bfe6ff", "bolt": "#ffc45c"},
    "light": {"sun": "#e9a21a", "cloud": "#5a6478", "rain": "#2a7bd6", "snow": "#3a8fd0", "bolt": "#e08a00"},
}
WEATHER_KIND = ["cloud", "sun", "cloud", "rain", "rain", "snow", "snow", "cloud", "cloud", "bolt", "sun", "sun",
                "bolt", "bolt", "sun"]


def shoot(page, spec, path, size):
    q = urllib.parse.quote(json.dumps(spec))
    page.set_viewport_size({"width": size[0], "height": size[1]})
    page.goto(f"file://{HERE}/pages_bg.html?spec={q}")
    page.evaluate("document.fonts.ready")
    page.wait_for_timeout(200)
    page.screenshot(path=str(path), clip={"x": 0, "y": 0, "width": size[0], "height": size[1]})


def flatten(path, theme, tiles, grooves):
    """Force the areas used by solid colour components to exact colours."""
    im = Image.open(path).convert("RGB")
    d = ImageDraw.Draw(im)
    x, y, w, h = G.HEADER_FLAT
    bg = G.EXACT[theme]["BG"]
    worst = max(max(abs(a - b) for a, b in zip(im.getpixel((px, py)), bg))
                for px in range(x, x + w) for py in range(y, y + h - 2))
    assert worst <= 8, f"{path.name}: the glow reaches the flat header area ({worst})"
    d.rectangle([x, y, x + w - 1, y + h - 1], fill=G.EXACT[theme]["BG"])
    # Card interior (inside its 1 px border), then the tiles and grooves again on top
    cx, cy, cw, ch = G.CARD_RECT
    card = Image.open(path).convert("RGB")
    mask = Image.new("L", im.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle([cx + 2, cy + 2, cx + cw - 3, cy + ch - 3], radius=16, fill=255)
    keep = Image.new("L", im.size, 0)
    kd = ImageDraw.Draw(keep)
    for tx, ty, tw, th in tiles:
        kd.rounded_rectangle([tx, ty, tx + tw - 1, ty + th - 1], radius=15, fill=255)
    for gx, gy, gw, gh in grooves:
        kd.rectangle([gx, gy, gx + gw - 1, gy + gh - 1], fill=255)
    flat = Image.new("RGB", im.size, G.EXACT[theme]["CARD"])
    im.paste(flat, (0, 0), Image.composite(Image.new("L", im.size, 0), mask, keep))
    im.paste(card, (0, 0), keep)
    im.save(path)


def main():
    weather = json.loads((HERE / "weather.json").read_text())
    grooves = [(G.BAND_X, y, G.BAND_W, G.BAND_H) for y in G.BAND_Y]
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page(device_scale_factor=1)
        for theme in ("dark", "light"):
            colors = G.EXACT[theme]
            base = dict(theme=theme, colors=colors, w=480, h=320, kind="page", card=G.CARD_RECT,
                        groove=G.GROOVE_H)
            for pid, tiles, grv, on in ((G.PAGE[theme], [], [], False), (G.OFF[theme], G.TILES, grooves, False),
                                        (G.ON[theme], G.TILES, grooves, True)):
                path = PICS / f"{pid}.png"
                shoot(page, dict(base, tiles=tiles, grooves=grv, on=on), path, (480, 320))
                flatten(path, theme, tiles, grv)
            for i, (name, glyph) in enumerate(weather, 1):
                color = WEATHER_COLORS[theme][WEATHER_KIND[i - 1]]
                shoot(page, dict(theme=theme, colors=colors, w=100, h=100, kind="weather", glyph=glyph, color=color),
                      PICS / f"{G.WEATHER[theme] + i - 1}.png", (100, 100))
            for pid, fill in zip(G.VSLIDER[theme], (False, True)):
                shoot(page, dict(theme=theme, colors=colors, w=85, h=235, kind="vslider", fill=fill),
                      PICS / f"{pid}.png", (85, 235))
        browser.close()
    for p in sorted(PICS.glob("*.png"), key=lambda p: int(p.stem) if p.stem.isdigit() else 0):
        if p.stem.isdigit() and int(p.stem) >= 83:
            Image.open(p).convert("RGB").save(p)


if __name__ == "__main__":
    main()
