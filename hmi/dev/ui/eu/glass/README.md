# Glass theme pictures (EU home page)

`render.py` draws the home page backgrounds and weather icons of the glass themes from
`bg.html` with Playwright (Chromium) and writes them to `../pics`:

| Picture | Content |
|---|---|
| 50 | home background, dark theme |
| 51 | home background, light theme |
| 52-66 | weather icons 1-15, dark theme (40x40, cropped from picture 50 at x 20, y 148) |
| 67-81 | weather icons 1-15, light theme (cropped from picture 51) |

`bg.html` needs the Material Design Icons webfont in `mdi/package/fonts/`
(`npm pack @mdi/font` and unpack it here). Weather icon order follows
`nextion.pic.weather` in the blueprint (1 = unknown ... 15 = clear night).

The status bar is a solid colour (dark 24,28,40 / light 246,247,249): the firmware
paints "hidden" home icons in that colour instead of black.
Theme selection: see `esphome/nspanel_esphome_page_home_theme.yaml`.
