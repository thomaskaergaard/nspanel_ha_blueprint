#!/usr/bin/env python3
"""Make structural .HMI changes by driving Nextion Editor's GUI (Windows only).

The .HMI container keeps a checksummed copy of its resource directory that only
Nextion Editor can write, so adding pages or pictures has to go through the
editor. This script opens a project, applies the requested steps and saves it:

  --copy-page NAME   copy page NAME and move the copy to the end of the page list
  --add-picture PNG  import a picture; it gets the next free picture id
  --replace-picture ID  replace picture ID with hmi/dev/ui/<model>/pics/<ID>.png
  --grow-page NAME:BYTES  append about BYTES of comment lines to the page's Preinitialize
                     event, so the page block gets room for more code (the sync tool
                     replaces the comment with the code from the text export)
  --add-objects PAGE:SOURCE:NEW1,NEW2,...  copy object SOURCE of page PAGE and paste it once
                     per new name, then rename each copy (Attribute panel `objname`). The
                     copies keep the source's attributes and event code; set their layout and
                     code through the text export and the sync tool afterwards. After the save
                     the repo parser checks the page; copies the editor didn't rename are
                     renamed in the page block (same size, resealed).

Every step leaves a screenshot in --debug-dir. Coordinates assume the 1024x768
desktop of the GitHub Windows runner and the editor's default window layout.
"""

from __future__ import annotations

import argparse
import subprocess
import sys
import time
from pathlib import Path

from pywinauto import Desktop, keyboard, mouse
from pywinauto.application import Application

sys.path.insert(0, str(Path(__file__).resolve().parent))
import nextion_compile_tft as compile_tft  # noqa: E402
import nextion_hmi_sync as hmi  # noqa: E402

PAGE_LIST_FIRST_ROW = (900, 178)  # row "0 boot" in the Page panel
PAGE_COPY_BUTTON = (970, 157)
PAGE_DOWN_BUTTON = (941, 157)
PICTURE_ADD_BUTTON = (18, 441)
PICTURE_REPLACE_BUTTON = (75, 441)
PICTURE_LIST_FIRST = (95, 520)  # first thumbnail; Down moves the selection one picture
EVENT_CODE_BOX = (650, 645)  # code box of the Event panel (shows the selected page's Preinitialize)
ATTRIBUTE_COMBO = (910, 446)  # object selector at the top of the Attribute panel ("home(Page)")
ATTRIBUTE_VALUE_X = 950  # value column of the Attribute grid
ATTRIBUTE_OBJNAME_ROW_Y = 550  # third row (type, id, objname) of a Text object
CANVAS_ORIGIN = (274, 122)  # screen position of page pixel (0, 0) in the Display panel (home: scrolled ~16 px)
PASTE_BUTTON = (538, 67)  # main part of the Paste split button
GROW_LINE = "//" + "-" * 98  # comment line used to grow a page block


def page_names(hmi_path: Path) -> list[str]:
    data = hmi_path.read_bytes()
    live = hmi.live_entries(data)
    main = live["main.HMI"]
    block = data[main.off : main.off + main.size]
    start, count = hmi.read_u32(block, 24), hmi.read_u32(block, 28)
    names = []
    for index in range(count):
        record = block[start + index * 16 : start + index * 16 + 16]
        if record[:8].rstrip(b"\0") == b"pa":
            entry = live[record[8:].rstrip(b"\0").decode("latin1")]
            names.append(hmi.parse_page_block(data[entry.off : entry.off + entry.size])[0])
    return names


def shot(debug_dir: Path, name: str) -> None:
    compile_tft.screenshot(debug_dir, name)


def copy_page(main, name: str, pages: list[str], debug_dir: Path) -> None:
    main.set_focus()
    mouse.click(coords=PAGE_LIST_FIRST_ROW)
    time.sleep(1)
    for _ in range(pages.index(name)):
        keyboard.send_keys("{DOWN}")
        time.sleep(0.2)
    time.sleep(1)
    shot(debug_dir, f"selected_{name}")
    mouse.click(coords=PAGE_COPY_BUTTON)
    time.sleep(3)
    shot(debug_dir, "copied")
    # Move the copy to the end so the existing page ids stay the same.
    for _ in range(len(pages)):
        mouse.click(coords=PAGE_DOWN_BUTTON)
        time.sleep(0.5)
    shot(debug_dir, "copy_moved_to_end")


def set_clipboard(text: str) -> None:
    import win32clipboard  # pywin32, installed with pywinauto

    win32clipboard.OpenClipboard()
    try:
        win32clipboard.EmptyClipboard()
        win32clipboard.SetClipboardText(text, win32clipboard.CF_UNICODETEXT)
    finally:
        win32clipboard.CloseClipboard()


def select_page(main, name: str, pages: list[str]) -> None:
    main.set_focus()
    mouse.click(coords=PAGE_LIST_FIRST_ROW)  # the top visible row: the list may be scrolled
    time.sleep(1)
    for _ in range(len(pages) + 2):
        keyboard.send_keys("{UP}")  # Up stops at page 0
        time.sleep(0.05)
    for _ in range(pages.index(name)):
        keyboard.send_keys("{DOWN}")
        time.sleep(0.2)
    time.sleep(2)


def grow_page(main, name: str, size: int, pages: list[str], debug_dir: Path) -> None:
    """Append comment lines (about `size` bytes in the page block) to the page's Preinitialize event."""
    select_page(main, name, pages)
    shot(debug_dir, f"grow_selected_{name}")
    mouse.click(coords=EVENT_CODE_BOX)
    time.sleep(0.5)
    keyboard.send_keys("^{END}")
    time.sleep(0.3)
    count = max(1, -(-size // (len(GROW_LINE) + 4)))  # every code line is stored with a 4 byte length
    set_clipboard("\r\n" + "\r\n".join([GROW_LINE] * count))
    keyboard.send_keys("^v")
    time.sleep(2)
    shot(debug_dir, f"grow_pasted_{name}")


def page_objects(hmi_path: Path, page: str) -> list[dict]:
    """[{attr: value}] of every object of a page, in page block order (the repo parser)."""
    data = hmi_path.read_bytes()
    for entry in hmi.editor_directory(data):
        if entry.stale or not entry.name.endswith(".pa"):
            continue
        block = data[entry.off : entry.off + entry.size]
        if len(block) < 56 or hmi.read_u32(block, 8) != 56:
            continue
        name, _, objects = hmi.parse_page_block(block)
        if name == page:
            return [{i["key"]: i["value"] for i in items if i["kind"] == "attr"} for items in objects]
    raise SystemExit(f"page {page} not found in {hmi_path.name}")


def attribute_combo(main):
    """The object selector of the Attribute panel (UI Automation), or None."""
    x, y = ATTRIBUTE_COMBO
    for combo in main.descendants(control_type="ComboBox"):
        rect = combo.rectangle()
        if rect.left <= x <= rect.right and rect.top <= y <= rect.bottom:
            return combo
    return None


def selected_object(main) -> str:
    combo = attribute_combo(main)
    if combo is None:
        return "?"
    try:
        return combo.window_text() or (combo.selected_text() if hasattr(combo, "selected_text") else "")
    except Exception as exc:  # the combo is a custom control on some editor versions
        return f"? ({exc!r})"


def select_object(main, page: str, name: str, geometry: dict, debug_dir: Path) -> None:
    """Select object `name` of the current page by clicking it on the canvas.

    (The Attribute panel's selector is not used: selecting in it sent the keys to the page list.)
    """
    x = CANVAS_ORIGIN[0] + geometry["x"] + geometry["w"] // 2
    y = CANVAS_ORIGIN[1] + geometry["y"] + geometry["h"] // 2
    print(f"selecting {name} on the canvas at {x},{y}")
    mouse.click(coords=(x, y))
    time.sleep(2)
    shot(debug_dir, f"object_selected_{page}_{name}")
    current = selected_object(main)
    print(f"selected: {current!r}")
    if current.split("(")[0] != name:
        raise SystemExit(f"could not select {page}.{name} (Attribute panel shows {current!r})")


def press_toolbar(main, title: str, coords) -> None:
    """Press a main toolbar button (Copy, Paste) through UI Automation, else click it."""
    for button in main.descendants(title=title):
        rect = button.rectangle()
        if rect.top > 100:  # the main toolbar only
            continue
        print(f"{title}: {button.friendly_class_name()} {rect}")
        try:
            button.invoke()
        except Exception:
            mouse.click(coords=(rect.left + 15, (rect.top + rect.bottom) // 2))
        return
    print(f"{title} not found via UIA; clicking {coords}")
    mouse.click(coords=coords)


def rename_selected(main, new_name: str, debug_dir: Path) -> None:
    """Set objname of the selected object in the Attribute panel."""
    rows = [r for r in main.descendants(title="objname") if r.is_visible()]
    if rows:
        rect = rows[0].rectangle()
        print(f"objname row: {rows[0].friendly_class_name()} {rect}")
        try:  # .NET property grid rows expose the Value pattern
            rows[0].iface_value.SetValue(new_name)
            time.sleep(1)
            if selected_object(main).startswith(new_name + "("):
                return
        except Exception as exc:
            print(f"objname via Value pattern failed: {exc!r}")
        target = (ATTRIBUTE_VALUE_X, (rect.top + rect.bottom) // 2)
    else:
        target = (ATTRIBUTE_VALUE_X, ATTRIBUTE_OBJNAME_ROW_Y)
    mouse.double_click(coords=target)
    time.sleep(1)
    shot(debug_dir, f"objname_edit_{new_name}")
    keyboard.send_keys("{HOME}+{END}")  # select the old name inside the cell editor
    keyboard.send_keys(new_name)
    time.sleep(0.5)
    keyboard.send_keys("{ENTER}")
    time.sleep(1.5)


def parse_object_spec(spec: str) -> tuple[str, str, list[str]]:
    """"PAGE:SOURCE:NEW1,NEW2" -> (page, source, [new names])."""
    page, source, names = spec.split(":")
    return page, source, [n for n in names.split(",") if n]


def paste_objects(main, page: str, source: str, new_names: list[str], pages: list[str], geometry: dict,
                  existing: list[str], debug_dir: Path) -> None:
    select_page(main, page, pages)
    shot(debug_dir, f"objects_page_{page}")
    select_object(main, page, source, geometry, debug_dir)
    press_toolbar(main, "Copy", (430, 67))
    time.sleep(1)
    taken = set(existing)
    for new_name in new_names:
        press_toolbar(main, "Paste", PASTE_BUTTON)
        time.sleep(2)
        shot(debug_dir, f"pasted_for_{new_name}")
        pasted = selected_object(main)
        print(f"after paste: {pasted!r}")
        if pasted.split("(")[0] in taken:
            # Don't rename an existing object: the paste didn't select a new copy.
            raise SystemExit(f"paste did not select a new object (Attribute panel shows {pasted!r})")
        try:
            rename_selected(main, new_name, debug_dir)
        except Exception as exc:  # the page block fallback renames it after the save
            print(f"renaming in the editor failed: {exc!r}")
        taken.add(selected_object(main).split("(")[0])
        shot(debug_dir, f"renamed_{new_name}")
        print(f"after rename: {selected_object(main)!r}")


def rename_in_block(hmi_path: Path, page: str, renames: dict[int, str]) -> None:
    """Rename objects (by index in the page block) in place: same block size, resealed."""
    data = bytearray(hmi_path.read_bytes())
    for entry in hmi.editor_directory(data):
        if entry.stale or not entry.name.endswith(".pa"):
            continue
        original = bytes(data[entry.off : entry.off + entry.size])
        if len(original) < 56 or hmi.read_u32(original, 8) != 56:
            continue
        name, header, objects = hmi.parse_page_block(original)
        if name != page:
            continue
        for index, new_name in renames.items():
            for item in objects[index]:
                if item["kind"] == "attr" and item["key"] == "objname":
                    print(f"renaming {page}.{item['value']} -> {new_name} in the page block")
                    item["raw"] = new_name.encode("latin1")
                    item["value"] = new_name
        hmi.balance_length(page, header, objects, entry.size)
        rebuilt = hmi.build_page_block(page, header, objects)
        if len(rebuilt) != entry.size:
            raise SystemExit(f"{page} changed size {entry.size}->{len(rebuilt)}")
        hmi.reseal(rebuilt, original)
        data[entry.off : entry.off + entry.size] = rebuilt
        hmi_path.write_bytes(data)
        return
    raise SystemExit(f"page {page} not found")


def check_added_objects(hmi_path: Path, page: str, source: str, before: list[str], new_names: list[str]) -> None:
    """Verify the saved page with the repo parser; rename copies the editor left with other names."""
    objects = page_objects(hmi_path, page)
    names = [o.get("objname", page) for o in objects]
    print(f"{page}: {len(before)} -> {len(objects)} objects; new: "
          + ", ".join(f"{o.get('objname')} (id {o.get('id')})" for o in objects[len(before):]))
    if len(objects) != len(before) + len(new_names):
        raise SystemExit(f"{page} has {len(objects)} objects, expected {len(before) + len(new_names)}")
    if names[: len(before)] != before:
        raise SystemExit(f"the existing objects of {page} changed order or names")
    renames = {len(before) + i: n for i, n in enumerate(new_names) if names[len(before) + i] != n}
    if renames:
        rename_in_block(hmi_path, page, renames)
        objects = page_objects(hmi_path, page)
    src = next(o for o in objects if o.get("objname") == source)
    for obj in objects[len(before):]:
        same = {k: v for k, v in obj.items() if k not in ("id", "objname", "x", "y", "endx", "endy")}
        differs = [k for k, v in same.items() if src.get(k) != v]
        print(f"  {obj['objname']}: id {obj['id']}, type {obj.get('type')}, differs from {source} in {differs}")
    final = [o.get("objname") for o in objects[len(before):]]
    if final != new_names:
        raise SystemExit(f"new objects are {final}, expected {new_names}")


def wait_file_dialog(pid: int, timeout: float = 20):
    """The common Open dialog of the editor process (window class #32770)."""
    deadline = time.time() + timeout
    while time.time() < deadline:
        for win in Desktop(backend="win32").windows(process=pid, class_name="#32770", visible_only=True):
            return win
        time.sleep(0.5)
    return None


def list_windows(pid: int) -> None:
    for backend in ("win32", "uia"):
        for win in Desktop(backend=backend).windows(process=pid):
            try:
                print(f"  [{backend}] {win.window_text()!r} class={win.class_name()} visible={win.is_visible()}")
            except Exception:
                pass


def click_picture_button(main, coords) -> bool:
    """Click a Picture panel toolbar button through UI Automation (plain clicks only show the tooltip)."""
    x, y = coords
    for button in main.descendants(control_type="Button"):
        rect = button.rectangle()
        if rect.left <= x <= rect.right and rect.top <= y <= rect.bottom:
            print(f"Picture add button: {button.window_text()!r} {rect}")
            try:
                button.invoke()
            except Exception:
                button.click_input()
            return True
    return False


def add_picture(app, main, pid: int, png: Path, debug_dir: Path) -> None:
    main.set_focus()
    if not click_picture_button(main, PICTURE_ADD_BUTTON):
        print("Picture add button not found via UIA; pressing it with the mouse")
        mouse.press(coords=PICTURE_ADD_BUTTON)
        time.sleep(0.2)
        mouse.release(coords=PICTURE_ADD_BUTTON)
    dialog = wait_file_dialog(pid)
    shot(debug_dir, f"picture_dialog_{png.stem}")
    if dialog is None:
        print("windows after clicking add picture:")
        list_windows(pid)
        raise SystemExit("no file dialog after clicking add picture")
    print(f"file dialog: {dialog.window_text()!r}")
    dialog.set_focus()
    time.sleep(1)
    keyboard.send_keys(str(png.resolve()), with_spaces=True)  # the file name box has the focus
    time.sleep(1)
    keyboard.send_keys("{ENTER}")
    time.sleep(6)
    shot(debug_dir, f"picture_added_{png.stem}")
    # Confirm "Import successfully 1 pieces".
    keyboard.send_keys("{ENTER}")
    time.sleep(3)
    shot(debug_dir, f"picture_confirmed_{png.stem}")


def find_picture_file(hmi_path: Path, picture_id: int) -> Path:
    folder = hmi.picture_dir(hmi_path.stem)
    for suffix in (".png", ".jpg"):
        if (folder / f"{picture_id}{suffix}").exists():
            return folder / f"{picture_id}{suffix}"
    raise SystemExit(f"no {folder}/{picture_id}.png")


def replace_picture(main, pid: int, picture_id: int, image: Path, debug_dir: Path, picture_count: int) -> None:
    main.set_focus()
    mouse.click(coords=PICTURE_LIST_FIRST)  # any thumbnail: the list may be scrolled
    time.sleep(1)
    for _ in range(picture_count + 5):
        keyboard.send_keys("{UP}")  # Up stops at picture 0
        time.sleep(0.05)
    for _ in range(picture_id):
        keyboard.send_keys("{DOWN}")
        time.sleep(0.1)
    time.sleep(1)
    shot(debug_dir, f"selected_picture_{picture_id}")
    if not click_picture_button(main, PICTURE_REPLACE_BUTTON):
        raise SystemExit("Picture replace button not found")
    dialog = wait_file_dialog(pid)
    shot(debug_dir, f"replace_dialog_{picture_id}")
    if dialog is None:
        list_windows(pid)
        raise SystemExit(f"no file dialog after clicking replace for picture {picture_id}")
    dialog.set_focus()
    time.sleep(1)
    keyboard.send_keys(str(image.resolve()), with_spaces=True)
    time.sleep(1)
    keyboard.send_keys("{ENTER}")
    time.sleep(6)
    shot(debug_dir, f"picture_replaced_{picture_id}")
    keyboard.send_keys("{ENTER}")  # confirm the import message
    time.sleep(3)
    shot(debug_dir, f"picture_replace_confirmed_{picture_id}")


def wait_saved(hmi_path: Path, timeout: float = 600) -> None:
    """Wait until the editor has finished writing the project (large saves take minutes)."""
    time.sleep(20)
    deadline = time.time() + timeout
    last = None
    stable_since = time.time()
    while time.time() < deadline:
        try:
            stat = hmi_path.stat()
            state = (stat.st_size, stat.st_mtime)
        except OSError:
            state = None
        if state != last:
            last = state
            stable_since = time.time()
        elif time.time() - stable_since >= 30:
            return  # unchanged for 30 s: the editor has finished writing
        time.sleep(3)
    print("warning: the saved project did not settle in time")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("hmi", type=Path)
    parser.add_argument("--editor-dir", type=Path, required=True)
    parser.add_argument("--debug-dir", type=Path, required=True)
    parser.add_argument("--copy-page")
    parser.add_argument("--add-picture", type=Path, action="append", default=[])
    parser.add_argument("--replace-picture", type=int, action="append", default=[],
                        help="picture id to replace with hmi/dev/ui/<model>/pics/<id>.png")
    parser.add_argument("--grow-page", action="append", default=[],
                        help="NAME:BYTES - add room for about BYTES of code to page NAME")
    parser.add_argument("--add-objects", action="append", default=[],
                        help="PAGE:SOURCE:NEW1,NEW2,... - paste copies of object SOURCE, named NEW1, NEW2, ...")
    args = parser.parse_args()

    hmi_path = args.hmi.resolve()
    debug_dir = args.debug_dir / f"{hmi_path.stem}_structure"
    debug_dir.mkdir(parents=True, exist_ok=True)
    pages = page_names(hmi_path)
    # Count before the editor opens the file (Windows then blocks reading it).
    picture_count = len(hmi.picture_names(hmi_path.read_bytes())) + len(args.add_picture)
    print(f"{len(pages)} pages: {', '.join(pages)}")
    object_steps = []
    for spec in args.add_objects:
        page, source, new_names = parse_object_spec(spec)
        objects = page_objects(hmi_path, page)
        before = [o.get("objname", page) for o in objects]
        if source not in before:
            raise SystemExit(f"{page} has no object {source}")
        clash = [n for n in new_names if n in before]
        if clash:
            raise SystemExit(f"{page} already has {clash}")
        geometry = next(o for o in objects if o.get("objname") == source)
        object_steps.append((page, source, new_names, before, geometry))
        print(f"{page}: {len(before)} objects; adding {new_names} as copies of {source}")

    exe = args.editor_dir.resolve() / "Nextion Editor.exe"
    proc = subprocess.Popen([str(exe), str(hmi_path)], cwd=str(exe.parent))
    app = Application(backend="uia").connect(process=proc.pid, timeout=120)
    main = None
    deadline = time.time() + 300
    while time.time() < deadline and main is None:
        for win in compile_tft.process_windows(proc.pid):
            if hmi_path.stem.lower() in win.window_text().lower():
                main = app.window(handle=win.handle)
        time.sleep(3)
    if main is None:
        shot(debug_dir, "no_project_window")
        raise SystemExit("Project window did not appear")
    time.sleep(10)
    shot(debug_dir, "loaded")

    if args.copy_page:
        copy_page(main, args.copy_page, pages, debug_dir)
    for spec in args.grow_page:
        name, size = spec.split(":")
        grow_page(main, name, int(size), pages, debug_dir)
    for page, source, new_names, before, geometry in object_steps:
        paste_objects(main, page, source, new_names, pages, geometry, before, debug_dir)
    for png in args.add_picture:
        add_picture(app, main, proc.pid, png, debug_dir)
    for picture_id in args.replace_picture:
        replace_picture(main, proc.pid, picture_id, find_picture_file(hmi_path, picture_id), debug_dir, picture_count)

    main.set_focus()
    saved = False
    for button in main.descendants(title="Save", control_type="Button"):
        print(f"Save button: {button.rectangle()}")
        try:
            button.invoke()
        except Exception:
            button.click_input()
        saved = True
        break
    if not saved:
        print("Save button not found; pressing Ctrl+S")
        keyboard.send_keys("^s")
    wait_saved(hmi_path)
    shot(debug_dir, "saved")
    compile_tft.dismiss_dialogs(proc.pid, main.handle, debug_dir)
    proc.kill()
    time.sleep(3)

    try:
        after = page_names(hmi_path)
        print(f"after save: {len(after)} pages, last: {after[-1]}")
    except Exception as exc:  # the editor saved, but the repo parser can't read the result
        print(f"warning: can't read the saved project with the repo tools: {exc!r}")
    for page, source, new_names, before, _ in object_steps:
        check_added_objects(hmi_path, page, source, before, new_names)
    return 0


if __name__ == "__main__":
    sys.exit(main())
