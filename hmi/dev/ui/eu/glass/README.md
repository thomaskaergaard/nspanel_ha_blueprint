# Glass themes (EU)

`render.py` draws the home page backgrounds and weather icons of the glass themes from
`bg.html` with Playwright (Chromium) and writes them to `../pics`:

| Picture | Content |
|---|---|
| 50 | home background, dark theme |
| 51 | home background, light theme |
| 52-66 | weather icons 1-15, dark theme (40x40, cropped from picture 50 at x 20, y 148) |
| 67-81 | weather icons 1-15, light theme (cropped from picture 51) |
| 82 / 83 | home background without the nine tiles, dark / light |

The home page uses 82/83 as its background (`home.pic=sys2+32`) while every home
component still crops 50/51. A tile therefore shows only while its button is visible:
the blueprint hides unused custom buttons (`vis 0`).

Home layout (3x3 grid): the tile card fills the right column from the status bar to the
hardware button pills, with nine 62x66 tiles: button01-03, button04-06 and button08-10
(button08-10 were added with the Edit HMI structure workflow's `add_objects` as copies of
button06, ids 48-50). The menu buttons (button07 = custom button 7, utilities, QR code,
entities, notifications) are 24 px icons in the status bar, left of the Bluetooth and
Wi-Fi icons; the firmware hides the notification, QR code and utilities icons when unused.

`python render.py --no-weather` renders the backgrounds only (the weather crops stay
valid while the clock card doesn't move); render.py dithers every picture itself.
With `CHROME_SHELL=<chrome-headless-shell>` render.py and preview.py use that binary's
`--screenshot` instead of Playwright.

`bg.html` needs the Material Design Icons webfont in `mdi/package/fonts/`
(`npm pack @mdi/font` and unpack it here). Weather icon order follows
`nextion.pic.weather` in the blueprint (1 = unknown ... 15 = clear night).

The status bar is a solid colour (dark 24,28,40 / light 246,247,249): the firmware
paints "hidden" home icons in that colour instead of black.
Theme selection: see `esphome/nspanel_esphome_page_home_theme.yaml`.

## Other pages

`pages.py` describes the glass design of the other EU pages: the position of every
component, the colours and the theme code each page runs at the end of its
Preinitialize event (it reads `swipex2` like the home page). `render_pages.py` draws the
shared pictures and `preview.py` renders what the panel shows, with sample content:

```bash
python render_pages.py            # pictures 84-123 in ../pics
python pages.py --apply           # positions + theme code into hmi/dev/nspanel_eu_code/*.txt
python ../../../../../tools/nextion_hmi_sync.py --variant nspanel_eu
python preview.py /tmp/previews   # PNGs per page and theme (needs the Ubuntu webfont, see preview.py)
```

| Picture | Content |
|---|---|
| 84 / 87 | page background (dark / light): flat header, one card from y 44 to 314 |
| 85 / 88 | 84 / 87 plus the ten button tiles (off) and two slider grooves |
| 86 / 89 | 84 / 87 plus the ten button tiles (on) and the two slider fills |
| 90-104 / 105-119 | 100x100 weather pictures 1-15 on the card colour (weather pages) |
| 120 / 121, 122 / 123 | 85x235 vertical slider track / fill (cover, fan), dark / light |

So the light picture is always the dark one + 3 (84-86 / 87-89), and the firmware picks
the tile pictures with `theme_button_picture()`. The slider band (y 260-313) of 85/88
and 86/89 is shared by the settings and climate sliders: they crop the groove from the
"off" picture and the fill from the "on" picture. Header labels and the card interior are
exact RGB565 colours, so solid colour components (labels, popups, page dots on the
button pages) blend in. The colours are in `pages.RGB`.

Themed pages: button pages, entity pages, weather pages, calendar, notification, qrcode,
settings, utilities, climate, cover, fan, media_player, confirm and keyb_num. The
firmware maps colours sent to these pages (`theme_page()` in theme.cpp). Not themed:
boot, debug, home_smpl, screensaver, floorplan, light and alarm (their solid
components and pictures with black corners need their own light versions).

Most pages had no room for the theme code: the Edit HMI structure workflow's
`grow_pages` input (`PAGE:BYTES ...`) makes Nextion Editor append comment lines to a
page, which the sync tool then replaces with the code.

The calendar page (35) uses the plain page background 84 / 87; its layout is
`PAGES["calendar"]` and it is built by `tools/build_calendar_page.py` (see
`docs/hmi_regeneration.md`). `python preview.py OUT calendar calendar:empty calendar:busy`
renders it with sample days.
