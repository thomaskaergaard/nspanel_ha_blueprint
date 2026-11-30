"""Glass design of the EU pages other than home: layout, theme code and picture ids.

One description drives three things:
  * the page text exports (positions in `hmi/dev/nspanel_eu_code/*.txt` and the theme
    code at the end of each page's Preinitialize event) - `python pages.py --apply`
  * the shared pictures (render_pages.py)
  * the previews (preview.py)

Theme: the HMI global `swipex2` (0 = dark, 1 = light), as on the home page.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
CODE_DIR = HERE.parents[2] / "nspanel_eu_code"

# --- Pictures (ids in nspanel_eu.HMI) --------------------------------------------------------
HOME_PLAIN = {"dark": 82, "light": 83}   # home background without tiles (tiles come from 50/51)
PAGE = {"dark": 84, "light": 87}         # page background: header + card
OFF = {"dark": 85, "light": 88}          # PAGE + button tiles (off) + slider grooves
ON = {"dark": 86, "light": 89}           # PAGE + button tiles (on) + slider fills
WEATHER = {"dark": 90, "light": 105}     # 100x100 weather pictures 1-15 on the card colour
VSLIDER = {"dark": (120, 121), "light": (122, 123)}  # 85x235 vertical slider: track, fill
INVISIBLE_CURSOR = 18                    # 1x1 picture used as "no cursor" by the HMI

# --- Colours (all exact in RGB565, so solid components match the pictures) -----------------
RGB = {
    "dark": dict(BG=(0, 4, 8), CARD=(16, 20, 24), TEXT=(255, 255, 255), MUTED=(148, 156, 168), DIS=(56, 60, 68),
                 ACCENT=(255, 194, 90), POP=(24, 28, 40), KEY=(40, 44, 52), TRACK=(40, 44, 52)),
    "light": dict(BG=(214, 219, 231), CARD=(247, 247, 247), TEXT=(24, 36, 49), MUTED=(90, 100, 123), DIS=(196, 201, 212),
                  ACCENT=(222, 138, 0), POP=(222, 228, 238), KEY=(255, 255, 255), TRACK=(206, 211, 222)),
}


def rgb565(c):
    r, g, b = c
    return ((r >> 3) << 11) | ((g >> 2) << 5) | (b >> 3)


def expand565(v):
    r, g, b = (v >> 11) & 31, (v >> 5) & 63, v & 31
    return ((r << 3) | (r >> 2), (g << 2) | (g >> 4), (b << 3) | (b >> 2))


C565 = {t: {k: rgb565(v) for k, v in d.items()} for t, d in RGB.items()}
# Exact colours: what the panel shows for each RGB565 value
EXACT = {t: {k: expand565(v) for k, v in d.items()} for t, d in C565.items()}

# --- Geometry ----------------------------------------------------------------------------------
CARD_RECT = (8, 44, 442, 270)       # x, y, w, h (ends at y 314)
HEADER_FLAT = (0, 0, 480, 44)       # flat: solid labels and buttons sit here
BACK = (385, 2, 70, 40)
LABEL = (16, 4, 360, 36)
ICON = (12, 6, 36, 34)
ICON_LABEL = (50, 4, 300, 36)
PAGE_INDEX = (190, 288, 100, 22)  # bottom of the card, below the slider band

TILE_W, TILE_H = 80, 100
TILE_X = [17 + 86 * k for k in range(5)]
TILE_Y = [52, 156]
TILES = [(x, y, TILE_W, TILE_H) for y in TILE_Y for x in TILE_X]   # button01..10

# Slider band below the tiles: two grooves, drawn in OFF (track) and ON (fill)
BAND_X, BAND_W = 76, 320
BAND_Y = [260, 287]
BAND_H = 26
GROOVE_H = 8

# --- Pages -------------------------------------------------------------------------------------
# Each page: geometry overrides, runtime attributes per theme and theme independent.
# Values in `set`: str tokens BG/CARD/TEXT/MUTED/ACCENT/POP/KEY/TRACK (colours), PAGE/OFF/ON
# (pictures), ints are written as-is.

def _buttonpage():
    lay = {"page_label": LABEL, "page_index": PAGE_INDEX, "button_back": BACK}
    for i, (x, y, w, h) in enumerate(TILES, 1):
        n = f"button{i:02d}"
        lay[n + "pic"] = (x, y, w, h)
        lay[n] = (x, y, w, h)
        lay[n + "icon"] = (x + 2, y + 8, 40, 36)
        lay[n + "bri"] = (x + 41, y + 15, 38, 22)
        lay[n + "text"] = (x + 2, y + 58, w - 4, 36)
    st = {"page_label": dict(bco="BG", pco="TEXT"), "page_index": dict(bco="CARD", pco="MUTED"),
          "button_back": dict(bco="BG", bco2="BG", pco="MUTED", pco2="TEXT")}
    # Every crop component uses OFF: outside the tiles it is identical to PAGE
    return dict(layout=lay, set=st, crop="OFF")


def _entitypage():
    lay = {"page_label": LABEL, "page_index": PAGE_INDEX, "button_back": BACK}
    for i in range(8):
        y = 50 + 29 * i
        n = f"value{i + 1:02d}"
        lay[n + "_icon"] = (18, y, 28, 28)
        lay[n + "_label"] = (52, y, 254, 28)
        lay[n] = (308, y, 136, 28)
    st = {"button_back": dict(pco="MUTED"), "page_index": dict(pco="MUTED")}
    st.update({f"value{i:02d}": dict(xcen=2) for i in range(1, 9)})
    return dict(layout=lay, set=st)


def _weatherpage():
    lay = {"page_index": PAGE_INDEX, "button_back": BACK, "weather_icon": (20, 54, 100, 100),
           "day": (136, 52, 306, 36), "date": (136, 88, 306, 30), "temperature": (136, 120, 306, 40)}
    cells = [(20, 170), (236, 170), (20, 206), (236, 206), (20, 242)]
    for i, (x, y) in enumerate(cells, 1):
        lay[f"value{i:02d}_icon"] = (x, y + 2, 26, 26)
        lay[f"value{i:02d}"] = (x + 32, y, 172, 30)
    st = {"button_back": dict(pco="MUTED"), "page_index": dict(pco="MUTED"),
          "day": dict(xcen=0), "date": dict(xcen=0, pco="MUTED"), "temperature": dict(xcen=0, font=4)}
    st.update({f"value{i:02d}": dict(xcen=0, ycen=1) for i in range(1, 6)})
    st.update({f"value{i:02d}_icon": dict(pco="MUTED") for i in range(1, 6)})
    return dict(layout=lay, set=st, weather=True)


# Calendar (page 35, built by tools/build_calendar_page.py): header = day, one row per event.
# Solid header label, page dots and back button like the button pages; the rest crops PAGE.
CAL_ROWS = 7
CAL_ROW_Y0, CAL_ROW_PITCH, CAL_ROW_H = 50, 33, 32
CAL_ICON_X, CAL_TIME_X, CAL_TITLE_X = 16, 50, 166
CAL_ICON_W, CAL_TIME_W, CAL_TITLE_W = 30, 112, 276   # the title ends at x 442 (bezel)
CAL_EMPTY_ICON = (16, 104, 426, 52)
CAL_EMPTY = (16, 160, 426, 36)


def _calendarpage():
    lay = {"page_label": LABEL, "page_index": PAGE_INDEX, "button_back": BACK,
           "empty_icon": CAL_EMPTY_ICON, "empty": CAL_EMPTY}
    for i in range(1, CAL_ROWS + 1):
        y = CAL_ROW_Y0 + CAL_ROW_PITCH * (i - 1)
        lay[f"row{i}_icon"] = (CAL_ICON_X, y, CAL_ICON_W, CAL_ROW_H)
        lay[f"row{i}_time"] = (CAL_TIME_X, y, CAL_TIME_W, CAL_ROW_H)
        lay[f"row{i}"] = (CAL_TITLE_X, y, CAL_TITLE_W, CAL_ROW_H)
    st = {"page_label": dict(bco="BG", pco="TEXT"), "page_index": dict(bco="CARD", pco="MUTED"),
          "button_back": dict(bco="BG", bco2="BG", pco="MUTED", pco2="TEXT"),
          "empty": dict(pco="MUTED"), "empty_icon": dict(pco="MUTED")}
    st.update({f"row{i}_time": dict(pco="MUTED") for i in range(1, CAL_ROWS + 1)})
    return dict(layout=lay, set=st)


PAGES = {}
for _n in range(1, 9):
    PAGES[f"buttonpage{_n:02d}"] = _buttonpage()
for _n in range(1, 5):
    PAGES[f"entitypage{_n:02d}"] = _entitypage()
for _n in range(1, 6):
    PAGES[f"weather{_n:02d}"] = _weatherpage()

PAGES["calendar"] = _calendarpage()

PAGES["notification"] = dict(
    layout={"notifi_label": (16, 4, 360, 36), "button_back": BACK, "notifi_text01": (20, 54, 418, 172),
            "bt_accept": (104, 236, 110, 66), "bt_clear": (244, 236, 110, 66)},
    set={"button_back": dict(pco="MUTED"), "bt_accept": dict(pco="ACCENT", pco2="TEXT"),
         "bt_clear": dict(pco="MUTED", pco2="TEXT")})

PAGES["qrcode"] = dict(layout={"qrcode_label": (16, 4, 360, 36), "button_back": BACK},
                       set={"button_back": dict(pco="MUTED")})

PAGES["settings"] = dict(
    layout={"button_back": BACK,
            "lbl_reboot": (20, 56, 340, 44), "bt_reboot": (370, 56, 70, 44),
            "lbl_sleep": (20, 104, 340, 44), "bt_sleep": (370, 104, 70, 44),
            "lbl_brightness": (20, 222, 300, 30),
            "lbl_bright": (20, BAND_Y[0], 54, BAND_H), "brightslider": (BAND_X, BAND_Y[0], BAND_W, BAND_H),
            "bright_text": (398, BAND_Y[0], 46, BAND_H),
            "lbl_dim": (20, BAND_Y[1], 54, BAND_H), "dimslider": (BAND_X, BAND_Y[1], BAND_W, BAND_H),
            "dim_text": (398, BAND_Y[1], 46, BAND_H),
            "bt_bright_down": (20, BAND_Y[0], 54, BAND_H), "bt_bright_up": (398, BAND_Y[0], 46, BAND_H),
            "bt_dim_down": (20, BAND_Y[1], 54, BAND_H), "bt_dim_up": (398, BAND_Y[1], 46, BAND_H)},
    set={"button_back": dict(pco="MUTED"),
         "lbl_reboot": dict(bco="CARD", pco="TEXT"), "lbl_sleep": dict(bco="CARD", pco="TEXT"),
         "bt_reboot": dict(bco="CARD", bco2="CARD", pco="MUTED", pco2="ACCENT"),
         "bt_sleep": dict(bco="CARD", bco2="CARD", pco="MUTED", pco2="ACCENT"),
         "lbl_brightness": dict(xcen=0, pco="MUTED"),
         "lbl_bright": dict(ycen=1), "lbl_dim": dict(ycen=1),
         "bright_text": dict(xcen=2, ycen=1), "dim_text": dict(xcen=2, ycen=1),
         "brightslider": dict(picc="OFF", picc1="ON", pic2=INVISIBLE_CURSOR),
         "dimslider": dict(picc="OFF", picc1="ON", pic2=INVISIBLE_CURSOR)})

PAGES["climate"] = dict(
    layout={"page_label": (16, 4, 360, 36), "button_back": BACK,
            "button08": (16, 50, 45, 45), "button09": (397, 50, 45, 45),
            "current_temp": (66, 48, 326, 56),
            **{f"value{k + 1:02d}_icon": (18 + 106 * k, 110, 30, 30) for k in range(4)},
            **{f"value{k + 1:02d}": (50 + 106 * k, 112, 72, 28) for k in range(4)},
            "target_low": (20, 146, 150, 40), "target_icon": (214, 151, 30, 30), "target_high": (288, 146, 150, 40),
            **{f"button{k + 1:02d}": (22 + 60 * k, 198, 45, 45) for k in range(7)},
            "climateslider": (BAND_X, BAND_Y[0], BAND_W, BAND_H),
            "slider_high": (BAND_X, BAND_Y[0], BAND_W, BAND_H), "slider_low": (BAND_X, BAND_Y[1], BAND_W, BAND_H),
            "decrease_temp": (16, BAND_Y[0], 58, 2 * BAND_H + 1), "increase_temp": (400, BAND_Y[0], 46, 2 * BAND_H + 1)},
    set={"button_back": dict(pco="MUTED"),
         **{f"value{k:02d}_icon": dict(pco="MUTED") for k in range(1, 5)},
         **{n: dict(picc="OFF", picc1="ON", pic2=INVISIBLE_CURSOR) for n in ("climateslider", "slider_high", "slider_low")}})


def _utilities():
    """Utilities: the original layout squeezed into the card."""
    return dict(transform=lambda x, y, w, h: (round(14 + (x - 4) * 0.968), round(48 + (y - 40) * 1.0), w if w <= 4 else round(w * 0.968), h),
                layout={"title_icon": ICON, "title": ICON_LABEL, "button_back": BACK},
                set={"button_back": dict(pco="MUTED"),
                     **{n: dict(bco="TRACK", bco1="TRACK", pco="MUTED") for n in
                        ["home_line"] + [f"group{k:02d}_line" for k in range(1, 7)]}})


PAGES["utilities"] = _utilities()

PAGES["cover"] = dict(
    layout={"icon_state": ICON, "page_label": ICON_LABEL, "button_back": BACK,
            "coverslider": (186, 52, 85, 235), "cover_value": (176, 288, 105, 24),
            "cover_open": (318, 64, 100, 66), "cover_stop": (318, 138, 100, 66), "cover_close": (318, 212, 100, 66),
            "battery_icon": (40, 130, 35, 35), "battery_value": (76, 132, 80, 30)},
    set={"button_back": dict(pco="MUTED"), "battery_icon": dict(pco="MUTED"),
         "cover_value": dict(pco="MUTED"),
         "cover_open": dict(pco2="ACCENT"), "cover_stop": dict(pco2="ACCENT"), "cover_close": dict(pco2="ACCENT"),
         "coverslider": dict(pic="VFILL", pic1="VTRACK")})

PAGES["fan"] = dict(
    layout={"icon_state": ICON, "page_label": ICON_LABEL, "button_back": BACK,
            "fanslider": (186, 52, 85, 235), "fan_value": (176, 288, 105, 24),
            "button_up": (318, 64, 100, 66), "button_down": (318, 212, 100, 66),
            "bt_oscillate": (44, 64, 90, 66), "power_button": (44, 212, 90, 66)},
    set={"button_back": dict(pco="MUTED"), "fan_value": dict(pco="MUTED"),
         "bt_oscillate": dict(bco="CARD", pco="TEXT"),
         "fanslider": dict(pic="VTRACK", pic1="VFILL")},
    # The page's own code paints the up/down buttons enabled/disabled: use the theme colours
    # (sys1 = text colour from the theme code, swipey2 = disabled colour; swipey2 is unused otherwise)
    replace=[("pco=59164", "pco=sys1"), ("pco=10597", "pco=swipey2")],
    globals={"swipey2": "DIS"})

PAGES["media_player"] = dict(
    layout={"icon_state": ICON, "page_label": ICON_LABEL, "button_back": BACK,
            "track": (18, 48, 424, 46), "artist": (18, 94, 424, 32),
            "time_current": (18, 136, 70, 24), "time_total": (372, 136, 70, 24),
            "time_progress": (18, 162, 424, 6),
            "bt_on_off": (22, 180, 56, 56), "bt_prev": (140, 180, 56, 56), "bt_play_pause": (202, 180, 56, 56),
            "bt_next": (264, 180, 56, 56),
            "vol_text": (124, 242, 210, 20),
            "bt_mute": (18, 262, 50, 44), "bt_vol_down": (72, 262, 50, 44), "vol_slider": (126, 274, 206, 20),
            "bt_vol_up": (336, 262, 50, 44)},
    set={"button_back": dict(pco="MUTED"), "artist": dict(pco="MUTED"),
         "time_current": dict(pco="MUTED"), "time_total": dict(pco="MUTED"), "vol_text": dict(pco="MUTED"),
         "time_progress": dict(bco="TRACK", pco="ACCENT"),
         "vol_slider": dict(bco="TRACK", bco1="ACCENT", pco="TEXT")})

PAGES["confirm"] = dict(
    layout={},
    loop=False,
    set={"t0": dict(bco="POP"), "title": dict(bco="POP", pco="TEXT"), "body": dict(bco="POP", pco="TEXT"),
         "bclose": dict(bco="POP", bco2="POP", pco="MUTED", pco2="TEXT"),
         "bt_accept": dict(bco="POP", bco2="POP", pco="ACCENT", pco2="TEXT"),
         "bt_clear": dict(bco="POP", bco2="POP", pco="MUTED", pco2="TEXT")})

PAGES["keyb_num"] = dict(
    layout={},
    loop=False,
    set={"t0": dict(bco="POP"), "pin": dict(bco="KEY", pco="TEXT"),
         **{f"b{k}": dict(bco="KEY", bco2="ACCENT", pco="TEXT", pco2="POP") for k in range(10)},
         "bclear": dict(bco="KEY", bco2="ACCENT", pco="TEXT", pco2="POP"),
         "benter": dict(bco="KEY", bco2="ACCENT", pco="ACCENT", pco2="POP"),
         "bclose": dict(bco="POP", bco2="POP", pco="MUTED", pco2="TEXT"),
         "bview": dict(bco="POP", bco2="POP", pco="MUTED", pco2="TEXT")})

PICTURE_TOKENS = {"PAGE", "OFF", "ON", "VFILL", "VTRACK"}


# --- Text export handling ---------------------------------------------------------------------
HEADER_RE = re.compile(r"^(Page|Text|Button|Dual-state Button|Hotspot|Slider|Picture|Number|Progress Bar|TouchCap|Timer|"
                       r"Variable \(\w+\)|QRcode|Gauge|Waveform|Scrolling Text|Checkbox|Radio|Crop)\s+(\S+)$")


def parse_export(path: Path):
    """Return the export lines and {name: dict(type, start, end, attrs{key: line index})}."""
    lines = path.read_text(encoding="utf-8").split("\n")
    objs = {}
    order = []
    cur = None
    for i, line in enumerate(lines):
        m = HEADER_RE.match(line)
        if m:
            cur = dict(type=m.group(1), start=i, attrs={}, name=m.group(2))
            objs[m.group(2)] = cur
            order.append(cur)
            continue
        if cur is not None and line.startswith("        ") and not line.startswith("         ") and ":" in line \
                and not line.strip().endswith("Event"):
            key = line.split(":", 1)[0].strip()
            cur["attrs"].setdefault(key, i)
    for o, nxt in zip(order, order[1:] + [None]):
        o["end"] = nxt["start"] if nxt else len(lines)
    return lines, objs, order


def attr_value(lines, objs, name, key):
    i = objs[name]["attrs"].get(key)
    return None if i is None else lines[i].split(":", 1)[1].strip()


def set_attr(lines, objs, name, key, value):
    i = objs[name]["attrs"][key]
    head = lines[i].split(":", 1)[0]
    lines[i] = f"{head}: {value}"


def crop_components(objs, order):
    """Text and Button components (the caller keeps those with a crop image fill)."""
    return [o for o in order if o["type"] in ("Text", "Button")]


def page_layout(name):
    """Geometry {component: (x, y, w, h)} as written in the page's text export."""
    lines, objs, order = parse_export(CODE_DIR / f"{name}.txt")
    return {o["name"]: tuple(int(attr_value(lines, objs, o["name"], k))
                             for k in ("x coordinate", "y coordinate", "Width", "Height"))
            for o in order if "x coordinate" in o["attrs"]}


def _value(token, theme, base_reg="sys2"):
    if isinstance(token, int):
        return str(token)
    if token == "PAGE":
        return base_reg
    if token == "OFF":
        return base_reg + "+1"
    if token == "ON":
        return base_reg + "+2"
    return str(C565[theme][token])


def theme_code(name):
    """Nextion code (list of (indent level, line)) appended to the page's Preinitialize event."""
    spec = PAGES[name]
    lines, objs, order = parse_export(CODE_DIR / f"{name}.txt")
    out = []

    def add(level, text):
        out.append((level, text))

    uses_pictures = spec.get("loop", True)
    if uses_pictures:
        add(0, "if(swipex2==1)")
        add(0, "{")
        add(1, f"sys2={PAGE['light']}")
        add(1, f"sys1={C565['light']['TEXT']}")
        add(0, "}else")
        add(0, "{")
        add(1, f"sys2={PAGE['dark']}")
        add(1, f"sys1={C565['dark']['TEXT']}")
        add(0, "}")
        add(0, f"{name}.pic=sys2")
        skip = set(spec.get("crop_skip", []))
        ids = []
        for o in crop_components(objs, order):
            if o["name"] in skip:
                continue
            if attr_value(lines, objs, o["name"], "Fill") != "crop image":
                continue
            ids.append(int(attr_value(lines, objs, o["name"], "ID")))
        ids.sort()
        crop_reg = "sys2+1" if spec.get("crop") == "OFF" else "sys2"
        buttons = {int(attr_value(lines, objs, o["name"], "ID")) for o in order
                   if o["type"] in ("Button",) and attr_value(lines, objs, o["name"], "Fill") == "crop image"}
        # Consecutive ids share a loop; short runs get their own lines
        runs = []
        for i in ids:
            if runs and i == runs[-1][-1] + 1:
                runs[-1].append(i)
            else:
                runs.append([i])
        for run in runs:
            if len(run) >= 3:
                add(0, f"for(sys0={run[0]};sys0<={run[-1]};sys0++)")
                add(0, "{")
                add(1, f"b[sys0].picc={crop_reg}")
                add(1, "b[sys0].pco=sys1")
                add(0, "}")
            else:
                for i in run:
                    add(0, f"b[{i}].picc={crop_reg}")
                    add(0, f"b[{i}].pco=sys1")
        if ids:
            for bid in sorted(buttons):
                if bid in ids:
                    add(0, f"b[{bid}].picc2={crop_reg}")

    # Theme independent attributes (fonts, alignment, pictures relative to sys2)
    themed = {"dark": [], "light": []}
    for comp, attrs in spec.get("set", {}).items():
        for key, token in attrs.items():
            if key in ("xcen", "ycen", "font"):
                add(0, f"{comp}.{key}={token}")
            elif token in ("OFF", "ON", "PAGE"):
                add(0, f"{comp}.{key}={_value(token, None)}")
            elif isinstance(token, int):
                add(0, f"{comp}.{key}={token}")
            elif token in ("VFILL", "VTRACK"):
                for t in themed:
                    pid = VSLIDER[t][0 if token == "VTRACK" else 1]
                    themed[t].append(f"{comp}.{key}={pid}")
            else:
                for t in themed:
                    themed[t].append(f"{comp}.{key}={C565[t][token]}")
    for var, token in spec.get("globals", {}).items():
        for t in themed:
            themed[t].append(f"{var}={C565[t][token]}")
    if spec.get("weather"):
        # Weather pictures 1-15 from the blueprint become the themed set (the firmware maps new ones)
        for t in themed:
            base = WEATHER[t]
            other = WEATHER["light" if t == "dark" else "dark"]
            themed[t].append(f"if(weather_icon.pic<{min(WEATHER.values())})")
            themed[t].append("{")
            themed[t].append(f"    weather_icon.pic+={base - 1}")
            themed[t].append(f"}}else if(weather_icon.pic>={other}&&weather_icon.pic<{other + 15})")
            themed[t].append("{")
            delta = base - other
            themed[t].append(f"    weather_icon.pic{'+' if delta > 0 else '-'}={abs(delta)}")
            themed[t].append("}")
    if themed["dark"] or themed["light"]:
        add(0, "if(swipex2==1)")
        add(0, "{")
        for line in themed["light"]:
            add(1, line)
        add(0, "}else")
        add(0, "{")
        for line in themed["dark"]:
            add(1, line)
        add(0, "}")
    return out


def apply(name):
    """Write geometry and theme code into the page's text export."""
    spec = PAGES[name]
    path = CODE_DIR / f"{name}.txt"
    lines, objs, order = parse_export(path)
    tf = spec.get("transform")
    for o in order:
        if "x coordinate" not in o["attrs"]:
            continue
        cur = tuple(int(attr_value(lines, objs, o["name"], k)) for k in ("x coordinate", "y coordinate", "Width", "Height"))
        new = spec.get("layout", {}).get(o["name"])
        if new is None and tf is not None:
            new = tf(*ORIGINAL[name][o["name"]])
        if new is None:
            continue
        for k, v in zip(("x coordinate", "y coordinate", "Width", "Height"), new):
            set_attr(lines, objs, o["name"], k, v)

    for old, new in spec.get("replace", []):
        lines = [l.replace(old, new) if l.startswith("            ") else l for l in lines]

    # Theme code: replace an earlier copy, then insert before the final `sendme` of Preinitialize
    page = order[0]
    start = None
    for i in range(page["start"], page["end"]):
        if lines[i].strip() == "Preinitialize Event":
            start = i
            break
    end = start + 1
    while end < page["end"] and (lines[end].startswith("            ") or lines[end].strip() == ""):
        end += 1
    body = lines[start + 1:end]
    while body and body[-1].strip() == "":
        body.pop()
    trailing = lines[start + 1 + len(body):end]
    try:
        cut = next(i for i, l in enumerate(body) if l.strip() == "if(swipex2==1)")
        body = body[:cut] + [body[-1]]
    except StopIteration:
        pass
    assert body[-1].strip() == "sendme", (name, body[-1])
    code = [" " * (12 + 4 * lvl) + text for lvl, text in theme_code(name)]
    body = body[:-1] + code + [body[-1]]
    lines[start + 1:end] = body + trailing
    path.write_text("\n".join(lines), encoding="utf-8")


ORIGINAL = {}


def load_original():
    """Upstream geometry of the pages that are transformed (see BASE_REF)."""
    import subprocess
    for name, spec in PAGES.items():
        if spec.get("transform") is None:
            continue
        rel = (CODE_DIR / f"{name}.txt").relative_to(HERE.parents[4])
        text = subprocess.run(["git", "show", f"{BASE_REF}:{rel}"], cwd=HERE, capture_output=True, text=True,
                              check=True).stdout
        tmp = HERE / f".{name}.orig"
        tmp.write_text(text, encoding="utf-8")
        lines, objs, order = parse_export(tmp)
        tmp.unlink()
        ORIGINAL[name] = {o["name"]: tuple(int(attr_value(lines, objs, o["name"], k)) for k in
                                           ("x coordinate", "y coordinate", "Width", "Height"))
                          for o in order if "x coordinate" in o["attrs"]}


# Utilities is squeezed from its upstream geometry, kept in this commit for reproducibility
BASE_REF = "93afade9"


if __name__ == "__main__":
    if "--apply" in sys.argv:
        load_original()
        for page in PAGES:
            if not (CODE_DIR / f"{page}.txt").exists():  # calendar: before build_calendar_page.py ran
                print("skipped", page, "(no text export yet)")
                continue
            apply(page)
            print("updated", page)
    elif "--code" in sys.argv:
        for lvl, t in theme_code(sys.argv[2]):
            print("    " * lvl + t)
