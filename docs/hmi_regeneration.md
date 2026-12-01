# Regenerating `.HMI` Files

This repository now includes a helper for keeping the shipped `.HMI` files in sync with the tracked Nextion page text exports under `hmi/dev/*_code/`.

## What the tool does

The tool updates the existing `.HMI` variants in place by:

- reading the current `.HMI` container
- finding the live page blocks already present in that file
- copying supported layout values and event code from the tracked text exports
- keeping each page block at its original size
- recalculating the page checksum

It is designed for the workflow used in this repository, where the `.HMI` files already contain the required pages and components.

## Location

Tool:

- `/home/runner/work/nspanel_ha_blueprint/nspanel_ha_blueprint/tools/nextion_hmi_sync.py`

Tracked page text sources:

- `/home/runner/work/nspanel_ha_blueprint/nspanel_ha_blueprint/hmi/dev/nspanel_eu_code/`
- `/home/runner/work/nspanel_ha_blueprint/nspanel_ha_blueprint/hmi/dev/nspanel_us_code/`
- `/home/runner/work/nspanel_ha_blueprint/nspanel_ha_blueprint/hmi/dev/nspanel_us_land_code/`
- `/home/runner/work/nspanel_ha_blueprint/nspanel_ha_blueprint/hmi/dev/nspanel_CJK_eu_code/`
- `/home/runner/work/nspanel_ha_blueprint/nspanel_ha_blueprint/hmi/dev/nspanel_CJK_us_code/`
- `/home/runner/work/nspanel_ha_blueprint/nspanel_ha_blueprint/hmi/dev/nspanel_CJK_us_land_code/`

## Supported workflow

1. Edit the tracked page text files in `hmi/dev/*_code/`.
2. Run the sync tool to update the matching `.HMI` file(s).
3. Open the updated `.HMI` in Nextion Editor.
4. Compile a new `.tft`.

## Commands

List the supported variants:

```bash
python tools/nextion_hmi_sync.py --list-variants
```

Check whether a variant needs to be rebuilt (add `-v` to list each changed page, event and field):

```bash
python tools/nextion_hmi_sync.py --check --variant nspanel_eu
python tools/nextion_hmi_sync.py --check --all -v
```

Sync one variant:

```bash
python tools/nextion_hmi_sync.py --variant nspanel_eu
```

Sync all known variants:

```bash
python tools/nextion_hmi_sync.py --all
```

## What is currently synchronized

The tool currently synchronizes these existing page object fields from the tracked text exports:

- `x coordinate`
- `y coordinate`
- `Width`
- `Height`
- `Max. Text Size`

When the target object exposes `endx` and `endy` in the page block, those are recomputed automatically from the new position and size.

It also synchronizes the **event code** of existing objects (Preinitialize, Postinitialize, Touch Press, Touch Release, Touch Move, Timer and Page Exit events). Edit the code in the text export, run the tool, and the `.HMI` compiles without manual edits in Nextion Editor. How the text exports map onto the `.HMI`:

- the exports indent 4 spaces per level, while the `.HMI` stores 2
- raw bytes are written as `\xNN` in the exports (for example `\xe2\x97\x8f` for `●`)
- Nextion escapes such as `\r` are kept literally, exactly as typed in Nextion Editor
- blank lines and trailing whitespace are ignored

## Pictures

Pictures live in `hmi/dev/ui/<model>/pics/<picture id>.png` (or `.jpg`): `eu` for `nspanel_eu` and `nspanel_CJK_eu`, `us` for the two US portrait variants, `us_land` for the two US landscape ones. The sync tool compares their pixels with the pictures in the `.HMI` and lists the ones that differ; importing them needs Nextion Editor (see "Structural changes need Nextion Editor").

### Button page backgrounds

Buttons on the button pages are drawn by cropping picture 46 (off) or 47 (on) behind each button component, so those pictures must have a rounded rectangle exactly where each `buttonNNpic` sits. After changing the button layout, regenerate them from the text exports, then sync:

```bash
python tools/render_button_backgrounds.py --all
```

Then run the **Edit HMI structure** workflow with `replace_pictures: 46 47` for the affected variants.

The render script draws the rectangles on top of the page background (picture 0), using the style of the original pictures: 85% opaque, 3 px narrower and 4 px shorter than the component, 16 px corner radius. All eight button pages must share one layout.

## Page block size

The checksum of a page block can only be recomputed for block sizes that already exist, so the tool always writes a page back at its original size:

- if the code got shorter, a comment line `//hmi_sync pad---…` is added to the page's Page Exit event (comments are not compiled into the TFT)
- if the code got longer, the pad line shrinks first, then leading indentation is trimmed from code lines, starting with the last event of the page (Nextion ignores indentation)

Pad lines are never written to the text exports, and indentation differences are ignored when comparing. A page without any indentation left (for example `debug`) can only take changes that don't make it longer. Make such a change size-neutral (for example, shorten a label by the bytes you add) or the tool stops with an error for that page.

## Important limitations

This tool does **not** rebuild the entire Nextion container from scratch. In practice that means:

- it can update existing components, their event code and existing pictures
- it cannot add or remove pages, objects, events, fonts, or pictures
- it cannot rewrite the `.HMI` directory structure or `Program.s`
- it stops with an error if a page cannot be kept at its original size

If you need a structural change such as:

- adding new resources
- changing object counts
- changing the packed page size
- rebuilding from a completely different base `.HMI`

then you still need a Nextion-Editor-based workflow for that step.

## Typical repository workflow

Example after editing the EU 320px button pages:

```bash
python tools/nextion_hmi_sync.py --variant nspanel_eu
python tools/nextion_hmi_sync.py --variant nspanel_CJK_eu
```

Then open these updated files in Nextion Editor and compile:

- `/home/runner/work/nspanel_ha_blueprint/nspanel_ha_blueprint/hmi/nspanel_eu.HMI`
- `/home/runner/work/nspanel_ha_blueprint/nspanel_ha_blueprint/hmi/nspanel_CJK_eu.HMI`

## Structural changes need Nextion Editor

An `.HMI` holds two copies of its resource directory. Nextion Editor reads the copy at offset
`0x80000`, which ends with a checksum the repo tools can't compute. So the tools can only change
blocks in place (same offset, same size). Adding a page, adding a picture or replacing one has to
go through the editor. The **Edit HMI structure** workflow (Actions → Run workflow) drives the
editor on a Windows runner (`tools/nextion_editor_structure.py`) and commits the saved `.HMI`:

- `copy_page`: copy a page to the end of the page list. The copy keeps the original's size and
  object count, so the tools can then rewrite its content in place.
- `add_pictures`: import PNGs as new pictures (next free ids).
- `replace_pictures`: picture ids to replace with `hmi/dev/ui/<model>/pics/<id>.png`.
- `add_objects`: `PAGE:SOURCE:NEW1,NEW2,...` copies object `SOURCE` of page `PAGE` and pastes one
  copy per new name, renamed through the Attribute panel's `objname`. The copies keep the
  source's attributes and events and are appended to the page (next free ids), so the ids of the
  existing objects stay. After the save the repo parser checks the page (object count, names);
  a copy the editor didn't rename is renamed in the page block. Then give the new objects their
  own section in the text export (position, size, event code) and run the sync tool.
- `variants`: one or more variants, edited one after another in a single run.

`nextion_hmi_sync.py` reports pictures in `hmi/dev/ui/<model>/pics` that differ from the `.HMI`,
but doesn't write them.

## Floor plan page (EU)

`tools/build_floorplan_page.py` fills page 34, `floorplan`, of `nspanel_eu.HMI`. Nextion Editor created it as a copy of
the alarm page, and imported pictures 48 (lights off) and 49 (all lit) from `hmi/dev/ui/eu/pics/`.
The tap areas come from `hmi/dev/floorplan_eu.json`. Those three files are generated from the 3D
renders by the Plantegning project (`floorplan/nspanel.py`). After regenerating them:

```bash
python tools/build_floorplan_page.py      # rebuilds the floorplan page and floorplan.txt
python tools/nextion_hmi_sync.py --variant nspanel_eu
```

Changed pictures 48/49 must be re-imported with the editor (`replace_pictures: 48 49`).

Each area is a global crop-image Text, so Home Assistant can light it from any page with
`floorplan.<area>.picc=49` (48 = dark). A tap sends `floorplan,toggle,<area>` and opening the page
sends `floorplan,opened`, both as `esphome.nspanel_ha_blueprint` events. The page is number 34, so
`components/nspanel_ha_blueprint/pages.h` lists it last.

Rules learned while rebuilding a page:

- **Keep the object count.** Nextion Editor refuses to open a page whose object count changed
  ("Version mismatch"). The tool fills up to the original count with spare variables.
- **Mind display RAM.** Every string variable reserves its `Max. Text Size` in RAM, and global
  components also add to the global memory of every page. The compile fails with
  `Memory overflow` above 3584 bytes per page.

## Calendar page (EU)

Page 35, `calendar`, of `nspanel_eu.HMI` shows the events of one day: today and the next 4 days,
swiped like the weather pages. Nextion Editor created it as a copy of `buttonpage01` (61 objects;
`copy_page: buttonpage01` in the Edit HMI structure workflow), and `tools/build_calendar_page.py`
rebuilt the copy in place:

```bash
python tools/build_calendar_page.py                 # rebuilds the page and calendar.txt
python hmi/dev/ui/eu/glass/pages.py --apply         # glass theme code (PAGES["calendar"])
python tools/nextion_hmi_sync.py --variant nspanel_eu
```

- Header `page_label` (the day), seven rows `rowN_icon` / `rowN_time` / `rowN` (calendar icon, time,
  title), an empty state `empty_icon` / `empty`, page dots and the back button. Unused objects
  are spare variables, so the object count stays 61.
- The number variable `day` (0-4) changes on a swipe and wraps around. The `refresh` timer then
  redraws the dots, clears the texts and sends `calendar,day,<n>`, which ESPHome forwards as an
  `esphome.nspanel_ha_blueprint` event (type `button_click`, page `calendar`, event `day`,
  component `<n>`). Opening the page sends the usual `page_changed` event.
- Tapping `home.date` opens the page (`esphome/nspanel_esphome_page_calendar.yaml`); a long press
  still opens the settings.
- Home Assistant fills the texts: `ha/packages/nspanel_kalender.yaml`.
