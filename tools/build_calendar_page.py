#!/usr/bin/env python3
"""Build the `calendar` page of nspanel_eu.HMI: today's events plus the next 4 days.

Nextion Editor adds the page: the Edit HMI structure workflow copies `buttonpage01`
(61 objects) to the end of the page list, so the copy gets page id 35 and the
existing ids stay the same. This tool then rebuilds the copy in place, like
build_floorplan_page.py does for the floor plan:

  * header label (the day), seven event rows (calendar icon, time, title), an empty
    state (icon + "Ingen aftaler" from Home Assistant), page dots and the back button
  * a number variable `day` (0 = today ... 4) that a swipe changes, wrapping around
    like the weather pages; the `refresh` timer then redraws the page dots, clears the
    rows and sends `calendar,day,<n>` to ESPHome, which forwards it to Home Assistant as
    an `esphome.nspanel_ha_blueprint` event (type button_click, page calendar,
    event day, component <n>)
  * opening the page sends the usual page_changed event (sendme), so Home Assistant
    fills day 0

Geometry and colours come from hmi/dev/ui/eu/glass/pages.py (PAGES["calendar"]).
The tool then adds the glass theme code to the text export (pages.apply) and syncs it
into the .HMI (nextion_hmi_sync), so one run leaves the page ready to compile:

    python tools/build_calendar_page.py

The Edit HMI structure workflow runs it right after copying the page (`run_after`):
the raw copy doesn't compile, as its code still names buttonpage01.

The page keeps the copied page's object count (spare variables fill the gap) and
block size (see nextion_hmi_sync.py).
"""

from __future__ import annotations

import copy
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import nextion_hmi_sync as hmi  # noqa: E402
from build_floorplan_page import attrs, read_pages, set_attr, set_events, set_geometry  # noqa: E402

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "hmi" / "dev" / "ui" / "eu" / "glass"))
import pages as G  # noqa: E402

VARIANTS = ("nspanel_eu",)
PAGE = "calendar"
TEMPLATE = "buttonpage01"  # the page the structure workflow copies
DAYS = 5
DOT_ON, DOT_OFF = "\\xe2\\x97\\x8f", "\\xe2\\x97\\x8b"  # ● ○ in the text export notation
REFRESH = "refresh"
FONT_TEXT, FONT_SMALL, FONT_ICON, FONT_ICON_BIG = 3, 2, 7, 10


def known_pages() -> set:
    """Page names the firmware knows (pages.h) apart from the calendar itself."""
    text = (REPO / "components" / "nspanel_ha_blueprint" / "pages.h").read_text()
    body = text.split("page_names[] = {", 1)[1].split("};", 1)[0]
    names = {part.split('"')[1] for part in body.split(",") if '"' in part}
    return names - {PAGE}


def source_page(pages: dict) -> str:
    if PAGE in pages:
        return PAGE  # rebuild
    new = [name for name in pages if name not in known_pages()]
    if len(new) != 1:
        raise SystemExit(f"expected one new page (the copy of {TEMPLATE}), found {new or 'none'}; "
                         f"run the Edit HMI structure workflow with copy_page: {TEMPLATE}")
    return new[0]


def page_load() -> list[str]:
    return ["dim=brightness", "if(api==0)", "{", "    page home_page_id", "}", "sendme"]


def swipe_release() -> list[str]:
    return [
        "swipestore.en=0",
        "if(tch0==0)",
        "{",
        "    swipec=swipex-tch2",
        "    // From left to right: the day before",
        "    if(swipec>swipedx)",
        "    {",
        "        day.val-=1",
        "        if(day.val<0)",
        "        {",
        f"            day.val={DAYS - 1}",
        "        }",
        f"        {REFRESH}.en=1",
        "    }",
        "    // Right to left: the next day",
        "    swipec2=0-swipedx",
        "    if(swipec<swipec2)",
        "    {",
        "        day.val+=1",
        f"        if(day.val>{DAYS - 1})",
        "        {",
        "            day.val=0",
        "        }",
        f"        {REFRESH}.en=1",
        "    }",
        "}",
    ]


def refresh_code(first_row_id: int, last_row_id: int) -> list[str]:
    return [
        f"{REFRESH}.en=0",
        'page_index.txt=""',
        f"for(sys0=0;sys0<{DAYS};sys0++)",
        "{",
        "    if(sys0==day.val)",
        "    {",
        f'        page_index.txt+="{DOT_ON}"',
        "    }else",
        "    {",
        f'        page_index.txt+="{DOT_OFF}"',
        "    }",
        "}",
        'page_label.txt=""',
        f"for(sys0={first_row_id};sys0<={last_row_id};sys0++)",
        "{",
        '    b[sys0].txt=""',
        "}",
        "covx day.val,evt.txt,0,0",
        "printh 92",
        'prints "localevent",0',
        "printh 00",
        'prints "calendar,day,",0',
        "prints evt.txt,0",
        "printh 00",
        "printh FF FF FF",
    ]


def text(template: list, name: str, rect, font: int, xcen: int, ycen: int, maxl: int, pco: int,
         solid_bco: int | None = None, txt: str = "") -> list:
    items = copy.deepcopy(template)
    set_attr(items, "objname", name)
    set_attr(items, "vscope", 0)
    set_attr(items, "sendkey", 0)
    set_geometry(items, *rect)
    set_attr(items, "font", font)
    set_attr(items, "xcen", xcen)
    set_attr(items, "ycen", ycen)
    set_attr(items, "txt_maxl", maxl)
    set_attr(items, "pco", pco)
    set_attr(items, "isbr", 0)
    if solid_bco is None:
        set_attr(items, "sta", 0)  # crop image (the theme code sets picc)
        set_attr(items, "picc", G.PAGE["dark"])
    else:
        set_attr(items, "sta", 1)
        set_attr(items, "bco", solid_bco)
    set_attr(items, "txt", hmi.encode_code_line(txt).decode("latin1"))
    set_events(items, {"codesdown": [], "codesup": []})
    return items


def build_objects(source: str, src_objects: list, by_name: dict) -> list:
    dark = G.C565["dark"]
    lay = G.PAGES[PAGE]["layout"]

    page = copy.deepcopy(by_name["page"])
    set_attr(page, "objname", PAGE)
    set_attr(page, "sta", 2)
    set_attr(page, "pic", G.PAGE["dark"])
    set_events(page, {"codesload": page_load(), "codesloadend": [], "codesdown": [], "codesup": [], "codesunload": []})

    swipe = copy.deepcopy(by_name["swipe"])
    set_events(swipe, {"codesdown": ["swipestore.en=1"], "codesup": swipe_release()})
    swipestore = copy.deepcopy(by_name["swipestore"])

    day = copy.deepcopy(by_name["confirm"])  # number variable
    set_attr(day, "objname", "day")
    set_attr(day, "val", 0)

    evt = copy.deepcopy(by_name["lastclick"])  # string variable
    set_attr(evt, "objname", "evt")
    set_attr(evt, "txt_maxl", 4)

    label = text(by_name["page_label"], "page_label", lay["page_label"], FONT_TEXT, 0, 1, 48, dark["TEXT"],
                 solid_bco=dark["BG"])
    dots = text(by_name["page_index"], "page_index", lay["page_index"], 9, 1, 1, 16, dark["MUTED"],
                solid_bco=dark["CARD"], txt=DOT_ON + DOT_OFF * (DAYS - 1))
    crop = by_name["button01text"]
    empty_icon = text(crop, "empty_icon", lay["empty_icon"], FONT_ICON_BIG, 1, 1, 4, dark["MUTED"])
    empty = text(crop, "empty", lay["empty"], FONT_TEXT, 1, 1, 40, dark["MUTED"])
    rows = []
    for i in range(1, G.CAL_ROWS + 1):
        rows.append(text(crop, f"row{i}_icon", lay[f"row{i}_icon"], FONT_ICON, 1, 1, 4, dark["TEXT"]))
        rows.append(text(crop, f"row{i}_time", lay[f"row{i}_time"], FONT_SMALL, 0, 1, 16, dark["MUTED"]))
        rows.append(text(crop, f"row{i}", lay[f"row{i}"], FONT_TEXT, 0, 1, 64, dark["TEXT"]))

    back = copy.deepcopy(by_name["button_back"])
    set_geometry(back, *lay["button_back"])
    set_events(back, {"codesdown": ["page home_page_id"], "codesup": []})

    refresh = copy.deepcopy(by_name["click_timer"])
    set_attr(refresh, "objname", REFRESH)
    set_attr(refresh, "tim", 50)
    set_attr(refresh, "en", 0)

    # ids: the cleared texts (page_label .. last row) must be consecutive for the b[] loop
    objects = [page, swipe, swipestore, day, evt, dots, label, empty_icon, empty, *rows, back, refresh]
    first_row = objects.index(empty_icon)
    last_row = objects.index(rows[-1])
    set_events(refresh, {"codestimer": refresh_code(first_row, last_row)})

    if len(objects) > len(src_objects):
        raise SystemExit(f"{len(objects)} objects don't fit the page's {len(src_objects)}")
    for number in range(1, len(src_objects) - len(objects) + 1):
        spare = copy.deepcopy(by_name["lastclick"])
        set_attr(spare, "objname", f"spare{number}")
        set_attr(spare, "txt_maxl", 1)  # display RAM is reserved per string variable
        objects.append(spare)
    for index, items in enumerate(objects):
        set_attr(items, "id", index)
    return objects


KINDS = {121: "Page", 116: "Text", 98: "Button", 51: "Timer", 5: "TouchCap"}
ALIGN_X = {0: "left", 1: "center", 2: "right"}
ALIGN_Y = {0: "top", 1: "center", 2: "bottom"}


def export_text(objects: list) -> str:
    """Text export in the format nextion_hmi_sync.py, pages.py and preview.py read."""
    events = {mark: label for label, mark in hmi.SOURCE_EVENTS.items()}
    out = []
    for items in objects:
        a = attrs(items)
        name = hmi.object_name(items, PAGE)
        kind = a["type"]["value"]
        if kind == 52:
            header = "Variable (int32)" if a["sta"]["value"] == 0 else "Variable (string)"
        else:
            header = KINDS[kind]
        out.append(f"{header} {name}")
        out.append("    Attributes")
        rows = [("ID", a["id"]["value"]), ("Scope", "global" if a["vscope"]["value"] else "local")]
        if "x" in a:
            rows += [("x coordinate", a["x"]["value"]), ("y coordinate", a["y"]["value"]),
                     ("Width", a["w"]["value"]), ("Height", a["h"]["value"])]
        if kind == 121:
            rows.append(("Fill", "picture"))
        if kind in (116, 98):
            rows.append(("Fill", "crop image" if a["sta"]["value"] == 0 else "solid color"))
            rows += [("Font ID", a["font"]["value"]),
                     ("Horizontal Alignment", ALIGN_X[a["xcen"]["value"]]),
                     ("Vertical Alignment", ALIGN_Y[a["ycen"]["value"]])]
        if kind == 51:
            rows += [("Period (ms)", a["tim"]["value"]), ("Enabled", "yes" if a["en"]["value"] else "no")]
        if kind in (116, 98) or (kind == 52 and a["sta"]["value"] == 1):
            txt = a["txt"]["raw"].rstrip(b"\0")
            shown = "".join(chr(c) if 32 <= c < 127 else f"\\x{c:02x}" for c in txt)
            rows += [("Text", shown), ("Max. Text Size", a["txt_maxl"]["value"])]
        width = max(len(label) for label, _ in rows)
        for label, value in rows:
            out.append(f"        {label:<{width}} : {value}".rstrip())
        code = []
        for mark_index, event, count in hmi.split_events(items):
            lines = [
                item["raw"]
                for item in items[mark_index + 1 : mark_index + 1 + count]
                if item["kind"] == "code" and not hmi.is_pad(item["raw"])
            ]
            if lines and event in events:
                code.append(f"        {events[event]}")
                for raw in lines:
                    line = raw.decode("utf-8")
                    line = "".join(ch if ord(ch) < 128 else "".join(f"\\x{b:02x}" for b in ch.encode()) for ch in line)
                    stripped = line.lstrip(" ")
                    code.append(" " * (12 + 2 * (len(line) - len(stripped))) + stripped)
                code.append("")
        if code:
            out.append("")
            out.append("    Events")
            out.extend(code)
        out.append("")
    return "\n".join(out)


def build_variant(variant: str) -> None:
    hmi_path = REPO / "hmi" / f"{variant}.HMI"
    export = REPO / "hmi" / "dev" / f"{variant}_code" / f"{PAGE}.txt"
    data = bytearray(hmi_path.read_bytes())
    pages = read_pages(data)
    source = source_page(pages)
    entry, original, header, src_objects = pages[source]
    template = pages[TEMPLATE][3]  # the copy's original objects may already be rebuilt
    by_name = {hmi.object_name(items, TEMPLATE): items for items in template}
    by_name["page"] = by_name[TEMPLATE]
    objects = build_objects(source, src_objects, by_name)
    hmi.balance_length(PAGE, header, objects, entry.size)
    block = hmi.build_page_block(PAGE, header, objects)
    if len(block) != entry.size:
        raise SystemExit(f"{variant}: page size {len(block)} != {entry.size}")
    hmi.reseal(block, original)
    data[entry.off : entry.off + entry.size] = block
    hmi_path.write_bytes(data)
    export.write_text(export_text(objects), encoding="utf-8")
    print(f"{hmi_path.name}: {PAGE} rebuilt from {source} ({len(objects)} objects, {entry.size} bytes)")


def main() -> int:
    for variant in VARIANTS:
        build_variant(variant)
        G.apply(PAGE)  # glass theme code at the end of Preinitialize
        print(hmi.sync_variant(variant, check_only=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
