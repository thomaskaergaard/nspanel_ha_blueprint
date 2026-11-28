from pathlib import Path
HERE = Path(__file__).resolve().parent
import json
from playwright.sync_api import sync_playwright
from PIL import Image
# Status bar interiors are forced to exact RGB565 colours, so icons "hidden" in that
# colour (theme.h HIDDEN) match the bar pixel for pixel.
BAR = {'dark': (16, 20, 24), 'light': (247, 247, 247)}

def fill_bar(path, t):
    im = Image.open(path).convert('RGB')
    im.paste(BAR[t], (22, 8, 437, 35))
    im.save(path)

W=json.load(open(HERE/'weather.json'))
col={'dark':{'sun':'#ffd36b','cloud':'#c8ccd6','rain':'#5cc8ff','snow':'#bfe6ff','bolt':'#ffc45c'},
     'light':{'sun':'#e9a21a','cloud':'#5a6478','rain':'#2a7bd6','snow':'#3a8fd0','bolt':'#e08a00'}}
kind=['cloud','sun','cloud','rain','rain','snow','snow','cloud','cloud','bolt','sun','sun','bolt','bolt','sun']
with sync_playwright() as pw:
    b=pw.chromium.launch(); p=b.new_page(viewport={'width':480,'height':320},device_scale_factor=1)
    for t in ('dark','light'):
        p.goto(f'file://{HERE}/bg.html?t={t}'); p.evaluate('document.fonts.ready'); p.wait_for_timeout(300)
        bg = str(HERE.parent/'pics'/f'{50 if t=="dark" else 51}.png')
        p.screenshot(path=bg)
        fill_bar(bg, t)
        p.goto(f'file://{HERE}/bg.html?t={t}&plain=1'); p.evaluate('document.fonts.ready'); p.wait_for_timeout(300)
        plain = str(HERE.parent/'pics'/f'{82 if t=="dark" else 83}.png')
        p.screenshot(path=plain)
        fill_bar(plain, t)
        for i,(name,cp) in enumerate(W,1):
            c=col[t][kind[i-1]].replace('#','%23')
            p.goto(f'file://{HERE}/bg.html?t={t}&w={cp}&c={c}'); p.evaluate('document.fonts.ready'); p.wait_for_timeout(150)
            p.screenshot(path=str(HERE.parent/'pics'/f'{(51 if t=="dark" else 66)+i}.png'),clip={'x':20,'y':148,'width':40,'height':40})
    b.close()
