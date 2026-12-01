"""Preview the glass pages as the panel would draw them (both themes, 480x320 at 2x).

Every component is drawn at its position from the text exports, with the attributes the
.HMI gives it, the theme code from pages.py applied and sample content: crop components
show the matching part of their picture, solid ones their colour, texts use the panel's
fonts (Ubuntu and Material Design Icons at the Nextion font heights).

    python preview.py OUT_DIR [page ...]
"""
from __future__ import annotations

import html
import json
import os
import re
import subprocess
import sys
from pathlib import Path

import pages as G

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[4]
sys.path.insert(0, str(REPO / "tools"))
import nextion_hmi_sync as hmi  # noqa: E402

PICS = HERE.parent / "pics"
FONTS = {0: 16, 1: 18, 2: 22, 3: 26, 4: 36, 5: 48, 6: 72, 7: 24, 8: 32, 9: 16, 10: 48}
ICON_FONTS = {7, 8, 10}
MDI_CSS = HERE / "mdi" / "package" / "css" / "materialdesignicons.css"
UBUNTU = Path("/tmp/glass-pages/fonts/ub/package/files/ubuntu-latin-400-normal.woff2")


def mdi_codes():
    text = MDI_CSS.read_text()
    return {m.group(1): m.group(2) for m in re.finditer(r'\.mdi-([a-z0-9-]+)::before \{\s*content: "\\([0-9A-F]+)"', text)}


MDI = mdi_codes()


def icon(name):
    """A Nextion icon string for an MDI icon name."""
    return chr(int(MDI[name], 16) - 0xF0001 + 0xE000)


def hmi_objects():
    data = (REPO / "hmi" / "nspanel_eu.HMI").read_bytes()
    out = {}
    for e in hmi.editor_directory(data):
        if e.stale or not e.name.endswith(".pa"):
            continue
        block = data[e.off:e.off + e.size]
        if len(block) < 56 or hmi.read_u32(block, 8) != 56:
            continue
        name, _, objs = hmi.parse_page_block(block)
        comps = {}
        for items in objs:
            attrs = {i["key"]: i["value"] for i in items if i["kind"] == "attr"}
            comps[attrs.get("objname", name)] = attrs
        out[name] = comps
    # Objects of the text export that the .HMI doesn't have yet (e.g. new home tiles before the
    # editor added them): preview them as copies of the object they will be copied from.
    for page, comps in out.items():
        path = G.CODE_DIR / f"{page}.txt"
        if not path.exists():
            continue
        _, _, order = G.parse_export(path)
        for o in order:
            if o["name"] not in comps and o["name"] in PREVIEW_TEMPLATES:
                comps[o["name"]] = dict(comps[PREVIEW_TEMPLATES[o["name"]]], objname=o["name"], id=1000)
    return out


PREVIEW_TEMPLATES = {"button08": "button06", "button09": "button06", "button10": "button06"}
HMI = hmi_objects()


def color(v):
    r, g, b = G.expand565(v)
    return f"rgb({r},{g},{b})"


def runtime_home(theme):
    """The home page's own theme code (home.txt): plain background, tiles cropped from 50/51."""
    comps = HMI["home"]
    tiled = 50 if theme == "dark" else 51
    rt = {n: {} for n in comps}
    rt["home"]["pic"] = G.HOME_PLAIN[theme]
    for n, a in comps.items():
        if a.get("type") == 116:
            rt[n].update(picc=tiled, pco=G.C565[theme]["TEXT"])
    for n in ("outdoor_temp", "indr_temp"):
        rt[n].update(font=3, xcen=0)
    rt["indr_temp_icon"]["font"] = 7
    for n in ("bt_notific", "bt_qrcode", "bt_entities", "button07", "bt_utilities"):  # status bar icons
        rt[n]["font"] = 7
    rt["time"]["xcen"] = 0
    rt["date"]["xcen"] = 0
    return rt


def runtime(page, theme):
    """Attributes after the theme code of pages.py: {component: {attr: value}}."""
    if page == "home":
        return runtime_home(theme)
    spec = G.PAGES[page]
    comps = HMI[page]
    lines, objs, order = G.parse_export(G.CODE_DIR / f"{page}.txt")
    rt = {n: {} for n in comps}
    base = G.PAGE[theme]
    rt[page]["pic"] = base
    if spec.get("loop", True):
        crop_pic = base + 1 if spec.get("crop") == "OFF" else base
        for o in order:
            if o["type"] in ("Text", "Button") and G.attr_value(lines, objs, o["name"], "Fill") == "crop image":
                rt[o["name"]].update(picc=crop_pic, pco=G.C565[theme]["TEXT"])
                if o["type"] == "Button":
                    rt[o["name"]]["picc2"] = crop_pic
    for comp, attrs in spec.get("set", {}).items():
        for key, token in attrs.items():
            if isinstance(token, int):
                rt[comp][key] = token
            elif token in ("PAGE", "OFF", "ON"):
                rt[comp][key] = {"PAGE": base, "OFF": base + 1, "ON": base + 2}[token]
            elif token in ("VFILL", "VTRACK"):
                rt[comp][key] = G.VSLIDER[theme][0 if token == "VTRACK" else 1]
            else:
                rt[comp][key] = G.C565[theme][token]
    return rt


def theme_color(v, theme):
    """The firmware's theme_color() (theme.cpp) for colours sent to themed pages."""
    if theme == "dark":
        return G.C565["dark"]["CARD"] if v == 0 else v
    if v == 0:
        return G.C565["light"]["CARD"]
    r, g, b = G.expand565(v)
    mx, mn = max(r, g, b), min(r, g, b)
    if mx - mn < 48:
        if mx >= 150:
            return G.C565["light"]["TEXT"]
        if mx >= 90:
            return G.C565["light"]["MUTED"]
        return v
    if mx > 200:
        r, g, b = r * 7 // 10, g * 7 // 10, b * 7 // 10
    return G.rgb565((r, g, b))


def render_page(page, theme, sample):
    comps = HMI[page]
    lay = G.page_layout(page)
    rt = runtime(page, theme)
    pg = dict(comps[page], **rt[page])
    hidden = set(sample.get("hidden", []))
    divs = []
    def pic_url(pid):
        return f"file://{PICS}/{pid}.png"
    if page in ("confirm", "keyb_num"):
        under = sample.get("under", "entitypage01")
        divs.append(f'<img src="file://{OUT}/{under}_{theme}.png" style="position:absolute;left:0;top:0;width:480px;height:320px">')
    elif pg.get("sta") == 2:
        divs.append(f'<img src="{pic_url(pg["pic"])}" style="position:absolute;left:0;top:0">')
    else:
        divs.append(f'<div style="position:absolute;inset:0;background:{color(pg.get("bco", 0))}"></div>')
    ordered = sorted((a for n, a in comps.items() if n != page and "x" in a), key=lambda a: a["id"])
    for a in ordered:
        name = a["objname"]
        if name in hidden or a.get("type") in (109, 51, 52, 5):  # hotspot, timer, variable, touch cap
            continue
        a = dict(a, **rt.get(name, {}))
        s = sample.get(name, {})
        if isinstance(s, str):
            s = {"txt": s}
        a.update({k: v for k, v in s.items() if k not in ("txt", "val", "color", "on")})
        x, y, w, h = lay.get(name, (a["x"], a["y"], a["w"], a["h"]))
        t = a["type"]
        style = f"position:absolute;left:{x}px;top:{y}px;width:{w}px;height:{h}px;overflow:hidden;"
        bg = ""
        if t in (116, 98, 53):  # text, button, dual-state button
            if "on" in s and name.startswith("button"):
                a["picc"] = G.PAGE[theme] + (2 if s["on"] else 1)
            sta = a.get("sta")
            if sta == 0:
                bg = f"background:url({pic_url(a['picc'])}) -{x}px -{y}px;"
            elif sta == 1:
                bg = f"background:{color(a['bco'])};"
            txt = s.get("txt", None)
            if txt is None:
                txt = a.get("txt", "") if t != 116 or name in sample.get("keep_text", []) else ""
                txt = txt.encode("latin1").decode("utf-8", errors="replace")
            col = s.get("color")
            pco = theme_color(col, theme) if col is not None else a.get("pco", 65535)
            if t == 53 and a.get("val"):
                pco = a.get("pco2", pco)
            font = a.get("font", 0)
            size = FONTS.get(font, 16)
            fam = "mdi" if font in ICON_FONTS else "Ubuntu"
            fs = size if font in ICON_FONTS else round(size * 0.8)
            just = ["flex-start", "center", "flex-end"][a.get("xcen", 0)]
            alig = ["flex-start", "center", "flex-end"][a.get("ycen", 0)]
            talign = ["left", "center", "right"][a.get("xcen", 0)]
            wrap = "normal" if a.get("isbr") else "pre"
            if font in ICON_FONTS:  # Nextion icon fonts keep MDI glyphs at U+E000 + (code - 0xF0001)
                txt = "".join(chr(ord(ch) - 0xE000 + 0xF0001) if 0xE000 <= ord(ch) <= 0xF8FF else ch for ch in txt)
            body = html.escape(txt).replace("\r", "<br>").replace("\n", "<br>")
            divs.append(f'<div style="{style}{bg}display:flex;justify-content:{just};align-items:{alig};">'
                        f'<div style="font-family:{fam};font-size:{fs}px;line-height:{size}px;color:{color(pco)};'
                        f'text-align:{talign};white-space:{wrap};width:{w}px">{body}</div></div>')
        elif t == 112:  # picture
            pid = s.get("pic", a["pic"])
            divs.append(f'<img src="{pic_url(pid)}" style="position:absolute;left:{x}px;top:{y}px">')
        elif t == 1:  # slider
            val = s.get("val", a.get("val", 0))
            frac = (val - a["minval"]) / max(1, a["maxval"] - a["minval"])
            if a["mode"] == 0:  # horizontal: slided part from the left
                cut = round(w * frac)
                if a["sta"] == 0:
                    divs.append(f'<div style="{style}background:url({pic_url(a["picc"])}) -{x}px -{y}px"></div>')
                    divs.append(f'<div style="position:absolute;left:{x}px;top:{y}px;width:{cut}px;height:{h}px;'
                                f'background:url({pic_url(a["picc1"])}) -{x}px -{y}px"></div>')
                else:
                    divs.append(f'<div style="{style}background:{color(a["bco"])}"></div>')
                    divs.append(f'<div style="position:absolute;left:{x}px;top:{y}px;width:{cut}px;height:{h}px;background:{color(a["bco1"])}"></div>')
                    if a.get("psta") == 0 and a.get("wid", 255) != 255:
                        divs.append(f'<div style="position:absolute;left:{x + cut - a["wid"] // 2}px;top:{y}px;width:{a["wid"]}px;height:{h}px;background:{color(a["pco"])}"></div>')
            else:  # vertical, image fill: slided part from the bottom
                cut = round(h * frac)
                if a["sta"] == 2:
                    divs.append(f'<img src="{pic_url(a["pic"])}" style="position:absolute;left:{x}px;top:{y}px;clip-path:inset(0 0 {cut}px 0)">')
                    divs.append(f'<img src="{pic_url(a["pic1"])}" style="position:absolute;left:{x}px;top:{y}px;clip-path:inset({h - cut}px 0 0 0)">')
                else:
                    divs.append(f'<div style="{style}background:{color(a["bco"])}"></div>')
        elif t == 106:  # progress bar
            val = s.get("val", a.get("val", 0))
            divs.append(f'<div style="{style}background:{color(a["bco"])}"></div>')
            divs.append(f'<div style="position:absolute;left:{x}px;top:{y}px;width:{round(w * val / 100)}px;height:{h}px;background:{color(a["pco"])}"></div>')
    for extra in sample.get("extra", []):
        divs.append(extra)
    return "\n".join(divs)


PAGE_HTML = """<!doctype html><html><head><meta charset="utf-8"><style>
@font-face{{font-family:mdi;src:url(file://{mdi})}}
@font-face{{font-family:Ubuntu;src:url(file://{ubuntu})}}
*{{box-sizing:border-box;margin:0}} html,body{{width:480px;height:320px;overflow:hidden;background:#000}}
</style></head><body><div style="position:relative;width:480px;height:320px;overflow:hidden">{body}</div></body></html>"""


def samples():
    S = {}
    I = icon
    btn = [("Stue", "lightbulb-group", (255, 196, 92), True, "80%"), ("Køkken", "ceiling-light", (255, 255, 255), False, ""),
           ("Spisebord", "lamp", (255, 196, 92), True, "45%"), ("Entré", "lightbulb", (255, 255, 255), False, ""),
           ("Kontor", "desk-lamp", (255, 255, 255), False, ""), ("Gardiner", "blinds", (255, 255, 255), False, ""),
           ("TV", "television", (92, 200, 255), True, ""), ("Vaske-\rmaskine", "washing-machine", (255, 255, 255), False, ""),
           ("Robot-\rstøvsuger", "robot-vacuum", (255, 255, 255), False, ""), ("Udendørs", "outdoor-lamp", (255, 196, 92), True, "100%")]
    bp = {"page_label": "Lys", "page_index": "●○○"}
    for i, (label, ic, col, on, bri) in enumerate(btn, 1):
        n = f"button{i:02d}"
        bp[n + "pic"] = {"txt": "", "on": on}
        bp[n + "text"] = {"txt": label, "color": 65535, "on": on}
        bp[n + "icon"] = {"txt": I(ic), "color": G.rgb565(col), "on": on, "font": 8}
        bp[n + "bri"] = {"txt": bri, "color": 65535, "on": on}
    S["buttonpage01"] = bp

    rows = [("thermometer", "Stue temperatur", "21.4 °C"), ("water-percent", "Luftfugtighed", "48 %"),
            ("flash", "Strømpris nu", "1,82 kr"), ("solar-power", "Solceller", "1.2 kW"),
            ("car-electric", "XPENG batteri", "78 %"), ("washing-machine", "Vaskemaskine", "Færdig 14:20"),
            ("door", "Hoveddør", "Lukket"), ("trash-can", "Skraldespand", "Tirsdag")]
    ep = {"page_label": "Overblik", "page_index": "●○"}
    for i, (ic, label, val) in enumerate(rows, 1):
        ep[f"value{i:02d}_icon"] = {"txt": I(ic), "color": 65535}
        ep[f"value{i:02d}_label"] = label
        ep[f"value{i:02d}"] = val
    S["entitypage01"] = ep

    wp = {"day": "Mandag", "date": "30. november", "temperature": "2° / 6°", "weather_icon": {"pic": 0},
          "page_index": "●○○○○"}
    for i, (ic, val) in enumerate([("weather-sunny", "1.5 h"), ("weather-lightning", "5 %"), ("weather-rainy", "2.4 mm - 70%"),
                                    ("weather-windy", "6.2 m/s"), ("water-percent", "86 %")], 1):
        wp[f"value{i:02d}_icon"] = {"txt": I(ic)}
        wp[f"value{i:02d}"] = val
    S["weather01"] = wp

    S["notification"] = {"notifi_label": "Vaskemaskine",
                         "notifi_text01": "Vasken er færdig. Husk at tømme maskinen, før tøjet begynder at lugte."}
    S["qrcode"] = {"qrcode_label": "Gæste-Wi-Fi", "extra": [
        f'<img src="file://{OUT}/.qr_sample.png" style="position:absolute;left:{(470 - 222) // 2}px;top:{(320 - 222) // 2}px;width:222px;height:222px;image-rendering:pixelated">']}
    S["settings"] = {"lbl_reboot": "Genstart", "lbl_sleep": "Dvaletilstand", "lbl_brightness": "Lysstyrke",
                     "lbl_bright": "Lys", "lbl_dim": "Dæmp", "bright_text": "80%", "dim_text": "20%",
                     "brightslider": {"val": 80}, "dimslider": {"val": 20}, "keep_text": ["bt_reboot", "bt_sleep"]}
    S["climate"] = {"page_label": "Stue termostat", "current_temp": "21.5°",
                    "value01_icon": {"txt": I("thermometer")}, "value01": "21.4°",
                    "value02_icon": {"txt": I("water-percent")}, "value02": "48%",
                    "value03_icon": {"txt": I("fire")}, "value03": "Varmer",
                    "value04_icon": {"txt": I("fan")}, "value04": "Auto",
                    "target_icon": {"txt": I("thermometer"), "color": G.rgb565((255, 140, 0))},
                    "target_high": "22.0°",
                    "button01": {"color": G.rgb565((255, 140, 0))}, "button02": {"color": 33808},
                    "button03": {"color": 33808}, "button04": {"color": 33808}, "button05": {"color": 33808},
                    "button06": {"color": 33808}, "button07": {"color": 65535},
                    "button08": "", "button09": "",
                    "climateslider": {"val": 220},
                    "hidden": ["slider_high", "slider_low", "target_low"],
                    "keep_text": [f"button0{k}" for k in range(1, 8)]}
    S["utilities"] = {"title_icon": {"txt": I("transmission-tower")}, "title": "Energi",
                      "grid_label": "Net", "grid": "1.2 kW", "gridb": "0.4 kr",
                      "home_label": "Hus", "home": "2.1 kW", "homeb": "",
                      "group01_label": "Sol", "group01": "1.4 kW", "group01b": "",
                      "group02_label": "Bil", "group02": "0 kW", "group02b": "",
                      "group03_label": "Varme", "group03": "0.6 kW", "group03b": "",
                      "group04_label": "Køkken", "group04": "0.2 kW", "group04b": "",
                      "group05_label": "Vask", "group05": "0.0 kW", "group05b": "",
                      "group06_label": "Kontor", "group06": "0.1 kW", "group06b": "",
                      "home_icon": {"txt": I("home"), "color": 65535}, "grid_icon": {"txt": I("transmission-tower")},
                      **{f"group0{k}_icon": {"txt": I(n)} for k, n in enumerate(
                          ["solar-power", "car-electric", "radiator", "stove", "washing-machine", "desk"], 1)},
                      "home_line": {"val": 50, "bco": G.rgb565((92, 200, 255)), "bco1": G.rgb565((92, 200, 255))},
                      "group01_line": {"val": 100, "bco1": G.rgb565((255, 196, 92))},
                      "group03_line": {"val": 100, "bco1": G.rgb565((92, 200, 255))}}
    S["cover"] = {"icon_state": {"txt": I("blinds")}, "page_label": "Stue gardiner", "cover_value": "65%",
                  "battery_icon": {"txt": I("battery-80")}, "battery_value": "80%", "coverslider": {"val": 65}}
    S["fan"] = {"icon_state": {"txt": I("fan")}, "page_label": "Ventilator", "fan_value": "50%",
                "fanslider": {"val": 2}, "keep_text": ["bt_oscillate", "power_button"],
                "power_button": {"color": G.rgb565((255, 196, 92))}}
    S["media_player"] = {"icon_state": {"txt": I("speaker")}, "page_label": "Stue højttaler",
                         "track": "Bohemian Rhapsody", "artist": "Queen · A Night at the Opera",
                         "time_current": "2:14", "time_total": "5:55", "time_progress": {"val": 38},
                         "vol_text": "Lydstyrke 35%", "vol_slider": {"val": 35},
                         "bt_play_pause": {"txt": I("pause")},
                         "bt_on_off": {"color": G.rgb565((255, 196, 92))},
                         "keep_text": ["bt_prev", "bt_next", "bt_mute", "bt_vol_down", "bt_vol_up", "bt_on_off"]}
    S["confirm"] = {"title": "Bekræft", "body": "Vil du låse\rhoveddøren?", "under": "buttonpage01"}
    # Entre's real home: only custom button 1 (floor plan), no menu row icons
    S["home"] = {"time": "14:32", "date": "søn. 29. november", "outdoor_temp": "4.5°C", "indr_temp": "21.3°C",
                 "indr_temp_icon": {"txt": I("home-thermometer")},
                 "value01_icon": {"txt": I("flash"), "color": G.rgb565((255, 196, 92))}, "value01": "1,82 kr/kWh",
                 "value02_icon": {"txt": I("washing-machine")}, "value02": "Vask 0:42",
                 "wifi_icon": {"txt": I("wifi")}, "chip01": {"txt": I("lightbulb-group"), "color": G.rgb565((255, 196, 92))},
                 "button01": {"txt": I("floor-plan")},
                 "left_bt_text": "Lys", "right_bt_text": "Gardiner",
                 "hidden": ["button02", "button03", "button04", "button05", "button06", "button07", "bt_notific",
                            "bt_qrcode", "bt_entities", "bt_utilities", "value03", "value03_icon", "bt_icon",
                            "value04", "value04_icon", "meridiem"]}
    S["keyb_num"] = {"pin": "•••", "under": "entitypage01"}
    # 3x3 grid: nine custom buttons (amber = on), notification icon in the status bar
    amber = G.rgb565((255, 193, 7))
    grid = [("floor-plan", False), ("ceiling-light", True), ("lightbulb-group", False), ("outdoor-lamp", True),
            ("robot-vacuum", False), ("lamp", False), ("television", True), ("fan", False), ("blinds", False)]
    S["home:grid"] = dict(S["home"], hidden=["value03", "value03_icon", "bt_icon", "value04", "value04_icon", "meridiem",
                                             "bt_qrcode", "bt_entities", "bt_utilities", "button07"],
                          bt_notific={"txt": I("bell-ring"), "color": amber})
    for name, (ic, on) in zip(["button01", "button02", "button03", "button04", "button05", "button06", "button08",
                               "button09", "button10"], grid):
        S["home:grid"][name] = {"txt": I(ic), "color": amber if on else 65535}
    S["home:grid_all"] = dict(S["home:grid"], hidden=["value03", "value03_icon", "meridiem", "value04", "value04_icon"],
                              bt_qrcode={"txt": I("qrcode")}, bt_entities={"txt": I("format-list-bulleted")},
                              bt_utilities={"txt": I("chart-bar")}, button07={"txt": I("shield-home")},
                              bt_icon={"txt": I("bluetooth")})
    S["home:grid_few"] = dict(S["home:grid"], hidden=S["home:grid"]["hidden"] + ["button05", "button06", "button08",
                                                                                 "button09", "button10"])

    # Calendar (ha/packages/nspanel_kalender.yaml): today, an empty day and a busy day
    def cal(label, rows, dots, more=0):
        c = {"page_label": label, "page_index": dots}
        for i, (ic, col, tid, titel) in enumerate(rows, 1):
            c[f"row{i}_icon"] = {"txt": I(ic), "color": G.rgb565(col)}
            c[f"row{i}_time"] = tid
            c[f"row{i}"] = titel
        if more:
            c[f"row{G.CAL_ROWS}"] = {"txt": f"+{more} flere", "color": G.rgb565((148, 156, 168))}
        if not rows:
            c["empty_icon"] = {"txt": I("calendar-check-outline")}
            c["empty"] = "Ingen aftaler"
        return c
    waste, family = (96, 200, 120), (92, 170, 255)
    S["calendar"] = cal("Onsdag 2. december", [("trash-can-outline", waste, "07:00-15:00", "Restaffald")],
                        "○○●○○")
    S["calendar:empty"] = cal("I dag · mandag 30. november", [], "●○○○○")
    S["calendar:busy"] = cal("Torsdag 3. december", [
        ("account-group", family, "Hele dagen", "Juleferie for børnene"),
        ("account-group", family, "Til 02:00", "Natarbejde"),
        ("trash-can-outline", waste, "07:00-15:00", "Restaffald"),
        ("account-group", family, "08:15-09:00", "Tandlæge med Nohr - h..."),
        ("account-group", family, "12:00", "Ring til mor"),
        ("account-group", family, "16:30-17:30", "Fodbold")], "○○○●○", more=3)
    return S


OUT = Path("/tmp/glass-pages/previews")


def render_all(names):
    if os.environ.get("CHROME_SHELL"):
        return render_all_shell(names)
    from playwright.sync_api import sync_playwright
    S = samples()
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        p = b.new_page(viewport={"width": 480, "height": 320}, device_scale_factor=2)
        for key in names:
            name = key.split(":")[0]  # "calendar:busy" = page calendar with the sample "calendar:busy"
            for theme in ("dark", "light"):
                sample = dict(S.get(key, {}))
                if name == "home":
                    sample["weather"] = {"pic": (52 if theme == "dark" else 67) + 10}
                if name.startswith("weather"):
                    sample["weather_icon"] = {"pic": G.WEATHER[theme] + 10}
                body = render_page(name, theme, sample)
                f = OUT / f".{key.replace(':', '_')}_{theme}.html"
                f.write_text(PAGE_HTML.format(body=body, mdi=HERE / "mdi/package/fonts/materialdesignicons-webfont.woff2",
                                              ubuntu=UBUNTU))
                p.goto(f"file://{f}")
                p.evaluate("document.fonts.ready")
                p.wait_for_timeout(250)
                p.screenshot(path=str(OUT / f"{key.replace(':', '_')}_{theme}.png"))
                f.unlink()
        b.close()


def page_html(key, theme, S):
    name = key.split(":")[0]
    sample = dict(S.get(key, {}))
    if name == "home":
        sample["weather"] = {"pic": (52 if theme == "dark" else 67) + 10}
    if name.startswith("weather"):
        sample["weather_icon"] = {"pic": G.WEATHER[theme] + 10}
    body = render_page(name, theme, sample)
    return PAGE_HTML.format(body=body, mdi=HERE / "mdi/package/fonts/materialdesignicons-webfont.woff2", ubuntu=UBUNTU)


def render_all_shell(names):
    """Render at 1x with the chrome-headless-shell binary in CHROME_SHELL (no Playwright)."""
    S = samples()
    for key in names:
        for theme in ("dark", "light"):
            f = OUT / f".{key.replace(':', '_')}_{theme}.html"
            f.write_text(page_html(key, theme, S))
            subprocess.run([os.environ["CHROME_SHELL"], "--no-sandbox", "--disable-dev-shm-usage", "--hide-scrollbars",
                            "--window-size=480,320", "--virtual-time-budget=3000",
                            f"--screenshot={OUT / (key.replace(':', '_') + '_' + theme + '.png')}", f"file://{f}"],
                           check=True, capture_output=True, timeout=120)
            f.unlink()


if __name__ == "__main__":
    OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else OUT
    OUT.mkdir(parents=True, exist_ok=True)
    names = sys.argv[2:] or ["home", "buttonpage01", "entitypage01", "weather01", "notification", "qrcode", "settings",
                             "climate", "utilities", "cover", "fan", "media_player", "confirm", "keyb_num"]
    render_all(names)
