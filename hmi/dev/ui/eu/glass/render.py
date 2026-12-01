"""Render the home backgrounds (50/51 tiled, 82/83 plain) and the weather icons (52-81).

    python render.py              # everything
    python render.py --no-weather # backgrounds only (the weather crops stay valid while the
                                  # clock card doesn't move)

Every picture is dithered to exact RGB565 levels (dither565.py) after rendering.
Set CHROME_SHELL to a chrome-headless-shell binary to render with its --screenshot
command line instead of Playwright (where Playwright's launch() hangs).
"""
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image

from dither565 import dither

HERE = Path(__file__).resolve().parent
PICS = HERE.parent / 'pics'
# Status bar interiors are forced to exact RGB565 colours, so icons "hidden" in that
# colour (theme.h HIDDEN) match the bar pixel for pixel.
BAR = {'dark': (16, 20, 24), 'light': (247, 247, 247)}
WEATHER_POS = (20, 148)  # home.weather


def fill_bar(path, t):
    im = Image.open(path).convert('RGB')
    im.paste(BAR[t], (22, 8, 437, 35))
    im.save(path)


class Shooter:
    """Screenshots of bg.html at 480x320, 1x."""

    def __init__(self):
        self.shell = os.environ.get('CHROME_SHELL')
        if not self.shell:
            from playwright.sync_api import sync_playwright
            self.pw = sync_playwright().start()
            self.browser = self.pw.chromium.launch()
            self.page = self.browser.new_page(viewport={'width': 480, 'height': 320}, device_scale_factor=1)

    def shot(self, query, out, clip=None):
        url = f'file://{HERE}/bg.html?{query}'
        if self.shell:
            with tempfile.TemporaryDirectory() as tmp:
                full = Path(tmp) / 'shot.png'
                subprocess.run([self.shell, '--no-sandbox', '--disable-dev-shm-usage', '--hide-scrollbars',
                                '--window-size=480,320', '--virtual-time-budget=3000', f'--screenshot={full}', url],
                               check=True, capture_output=True, timeout=120)
                im = Image.open(full).convert('RGB')
                if clip:
                    x, y, w, h = clip
                    im = im.crop((x, y, x + w, y + h))
                im.save(out)
        else:
            self.page.goto(url)
            self.page.evaluate('document.fonts.ready')
            self.page.wait_for_timeout(300)
            kw = {'clip': dict(zip(('x', 'y', 'width', 'height'), clip))} if clip else {}
            self.page.screenshot(path=str(out), **kw)

    def close(self):
        if not self.shell:
            self.browser.close()
            self.pw.stop()


def main():
    weather = '--no-weather' not in sys.argv
    W = json.load(open(HERE / 'weather.json'))
    col = {'dark': {'sun': '#ffd36b', 'cloud': '#c8ccd6', 'rain': '#5cc8ff', 'snow': '#bfe6ff', 'bolt': '#ffc45c'},
           'light': {'sun': '#e9a21a', 'cloud': '#5a6478', 'rain': '#2a7bd6', 'snow': '#3a8fd0', 'bolt': '#e08a00'}}
    kind = ['cloud', 'sun', 'cloud', 'rain', 'rain', 'snow', 'snow', 'cloud', 'cloud', 'bolt', 'sun', 'sun', 'bolt',
            'bolt', 'sun']
    s = Shooter()
    for t in ('dark', 'light'):
        for query, pid in ((f't={t}', 50 if t == 'dark' else 51), (f't={t}&plain=1', 82 if t == 'dark' else 83)):
            out = PICS / f'{pid}.png'
            s.shot(query, out)
            fill_bar(out, t)
            dither(out)
        if weather:
            for i, (name, cp) in enumerate(W, 1):
                c = col[t][kind[i - 1]].replace('#', '%23')
                out = PICS / f'{(51 if t == "dark" else 66) + i}.png'
                s.shot(f't={t}&w={cp}&c={c}', out, clip=(*WEATHER_POS, 40, 40))
                dither(out, *WEATHER_POS)
    s.close()


if __name__ == '__main__':
    main()
