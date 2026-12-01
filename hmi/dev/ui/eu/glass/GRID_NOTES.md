# Home 3x3 grid: progress notes (branch `home-grid`)

Working notes so a resumed run can continue. Not user documentation.

## Plan

1. Previews of the new home (both themes) -> /tmp/grid-previews (local only).
2. `tools/nextion_editor_structure.py --add-objects home:button06:button08,button09,button10`
   (copy/paste button06 in Nextion Editor, rename via the Attribute panel; repo-side rename
   fallback after the save). Same run: `grow_pages home:300`.
3. Layout + code through `hmi/dev/nspanel_eu_code/home.txt` + `tools/nextion_hmi_sync.py`.
4. Firmware: page_home.h ids, loops 1..10, menu icon fonts = chip font.
5. Blueprint: home_custom_button08..10 (+ _icon, _name), triggers, custom_buttons list.
6. Pictures 50/51 (tiled) and 82/83 (plain) re-rendered + dithered, replaced via the editor.
7. Build TFT, Build ESPHome (temporary ref), validate blueprint.

## Geometry

- Tile card x 232..450, y 44..272 (was 44..192 plus a nav card 200..272).
- Tiles 62x66 at x 240/310/380, y 52/125/198: button01-03, 04-06, 08-10 (row by row).
- Status bar (y 6, h 30, font 7): chips 25 wide from x 14 (relay1, relay2, climate,
  chip01-07 -> ends 264); value04 139..239 + value04_icon 239..264 (overlaps chips 03-07,
  as value04 overlapped chips 06/07 before); menu icons 25 wide: button07 265,
  bt_utilities 290, bt_qrcode 315, bt_entities 340, bt_notific 365; bt_icon 390 (26),
  wifi_icon 416 (28).
- Clock card, info card, pills unchanged -> weather pictures 52-81 stay valid.

## Status

- [x] previews (/tmp/grid-previews, preview.py samples home:grid, home:grid_all, home:grid_few; CHROME_SHELL)
- [x] editor tool + workflow input (9d43eaf)
- [ ] workflow run (objects added): run 46597773839 = add_objects home:button06:button08,button09,button10,
      grow_pages home:300, replace_pictures 50 51 82 83. Commits were pushed during the run, so its push may
      fail: then take hmi/nspanel_eu.HMI from the structure-debug artifact.
- [ ] home.txt layout/code + sync
- [x] firmware (112af08)
- [x] blueprint (d58e5e7, yamllint OK)
- [ ] pictures (rendered + dithered in 86378ac; import in the run above)
- [ ] builds
