"""Executed inside GIMP's python-fu-eval process by tools/run-gimp-tests.py."""

import os
import sys
import time
from pathlib import Path

import gi

gi.require_version("Gimp", "3.0")
gi.require_version("Gegl", "0.4")
from gi.repository import Gegl, Gimp, Gio

ROOT = Path(os.environ["SERIF_TEST_ROOT"])
PLUGINS = Path(os.environ.get("SERIF_PLUGIN_ROOT", str(ROOT / "plug-ins")))
sys.path.insert(0, str(PLUGINS / "serif-dialogue"))

from serif_core import LayoutError
from serif_render import render

procedure = Gimp.get_pdb().lookup_procedure("plug-in-serif-dialogue")
assert procedure is not None, "Plug-in was not registered"
print("REGISTERED", Gimp.version())
image = Gimp.Image.new(1280, 720, Gimp.ImageBaseType.RGB)
config = procedure.create_config()
config.set_property("run-mode", Gimp.RunMode.NONINTERACTIVE)
config.set_property("image", image)
result = procedure.run(config)
assert result.index(0) == Gimp.PDBStatusType.SUCCESS, str(result.index(1))
root = image.get_layers()[0]
assert len(root.get_children()) == 2
assert root.get_children()[0].get_children()[0].get_text() == "キャラクターA"
for group in root.get_children():
    children = group.get_children()
    assert len(children) == 3, [layer.get_name() for layer in children]
    assert isinstance(children[0], Gimp.TextLayer)
    assert isinstance(children[1], Gimp.GroupLayer)
    assert len(children[1].get_children()) == 2
    background = children[-1]
    pixel = background.get_pixel(
        background.get_width() // 2, background.get_height() // 2
    ).get_rgba()
    assert pixel[1] > 0.3, pixel
    assert abs(background.get_opacity() - 100) < 0.01
print("DEFAULT_RENDER_OK")
thumb = image.get_thumbnail(1024, 576, Gimp.PixbufTransparency.SMALL_CHECKS)
thumb.savev(str(ROOT / ".artifacts" / "default.png"), "png", [], [])
root.get_thumbnail(1024, 300, Gimp.PixbufTransparency.SMALL_CHECKS).savev(
    str(ROOT / ".artifacts" / "preview.png"), "png", [], []
)

# The user's current selection and painting context must survive both success and failure.
image.select_rectangle(Gimp.ChannelOps.REPLACE, 10, 20, 100, 80)
selection_before = Gimp.Selection.bounds(image)
Gimp.context_set_foreground(Gegl.Color.new("#ff0000"))
Gimp.context_set_opacity(37)
config.set_property("dialogue-text", "長い日本語のセリフを折り返して表示します。" * 4)
config.set_property("body-width", 800)
group = render(image, config)
body_group = group.get_children()[1]
text = body_group.get_children()[0]
assert "\n" in text.get_text()
assert Gimp.Selection.bounds(image) == selection_before
assert abs(Gimp.context_get_opacity() - 37) < 0.01
assert Gimp.context_get_foreground().get_rgba()[0] > 0.99
count_before = len(image.get_layers())
config.set_property("body-height", 10)
try:
    render(image, config)
    raise AssertionError("Undersized panel accepted")
except LayoutError:
    pass
assert len(image.get_layers()) == count_before
assert Gimp.Selection.bounds(image) == selection_before
assert abs(Gimp.context_get_opacity() - 37) < 0.01
print("WRAP_SELECTION_CONTEXT_ROLLBACK_OK")

# Transparent and opaque background images, independent coordinates, no outlines, square corners.
import struct
import zlib


def make_png(path, alpha):
    def chunk(kind, data):
        return (
            struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))
        )

    pixels = bytes([0, 255, 0, 0, alpha, 0, 0, 255, 255])
    path.write_bytes(
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", struct.pack(">IIBBBBB", 2, 1, 8, 6, 0, 0, 0))
        + chunk(b"IDAT", zlib.compress(pixels))
        + chunk(b"IEND", b"")
    )


for alpha in (0, 255):
    fixture = ROOT / ".artifacts" / f"background-{alpha}.png"
    make_png(fixture, alpha)
    texture = procedure.create_config()
    texture.set_property("body-use-image", True)
    texture.set_property("name-use-image", True)
    for prefix in ("body", "name"):
        texture.set_property(f"{prefix}-background-image", Gio.File.new_for_path(str(fixture)))
        texture.set_property(f"{prefix}-roundness", 0)
        texture.set_property(f"{prefix}-inner-width", 0)
        texture.set_property(f"{prefix}-outer-width", 0)
        texture.set_property(f"{prefix}-opacity", 100)
    texture.set_property("body-x", 50)
    texture.set_property("body-y", 300)
    texture.set_property("name-x", 90)
    texture.set_property("name-y", 280)
    group = render(image, texture)
    for panel in group.get_children():
        children = panel.get_children()
        assert len(children) == 2
        background = children[1]
        assert background.get_mask() is not None
        pixel = background.get_pixel(0, background.get_height() // 2).get_rgba()
        assert abs(pixel[3] - alpha / 255) < 0.01, pixel
    image.remove_layer(group)
print("TRANSPARENT_OPAQUE_IMAGES_MANUAL_POSITION_OK")

# Missing files must fail atomically.
texture.set_property(
    "body-background-image", Gio.File.new_for_path(str(ROOT / ".artifacts" / "missing.png"))
)
count_before = len(image.get_layers())
try:
    render(image, texture)
    raise AssertionError("Missing image accepted")
except LayoutError as error:
    assert error.key == "error.image", error
assert len(image.get_layers()) == count_before
assert Gimp.Selection.bounds(image) == selection_before
print("MISSING_IMAGE_ROLLBACK_OK")

# Update the independent outline plug-in after changing both texts, retaining each style.
outline = Gimp.get_pdb().lookup_procedure("plug-in-serif-text-outline")
assert outline is not None
default_root = image.get_layers()[-1]
texts = [panel.get_children()[0] for panel in default_root.get_children()]
unrelated = Gimp.Layer.new(
    image, "User layer", 20, 20, Gimp.ImageType.RGBA_IMAGE, 100, Gimp.LayerMode.NORMAL
)
image.insert_layer(unrelated, None, 0)
unrelated.fill(Gimp.FillType.TRANSPARENT)
for index, text in enumerate(texts):
    text.set_text("キャラクターB" if index == 0 else "編集したセリフです。")
    text.set_offsets(200, 300 + index * 100)
    old = text.get_parent().get_children()[1]
    update = outline.create_config()
    update.set_property("run-mode", Gimp.RunMode.NONINTERACTIVE)
    update.set_property("image", image)
    update.set_core_object_array("drawables", [text])
    update.set_property("reuse-settings", False)
    update.set_property("inner-width", index + 2)
    result = outline.run(update)
    assert result.index(0) == Gimp.PDBStatusType.SUCCESS, str(result.index(1))
    assert not old.is_valid()
    assert len(text.get_parent().get_children()) == 3
    current = text.get_parent().get_children()[1]
    assert current.get_width() == text.get_width() + 2 * (index + 3)

image.set_selected_layers(texts)
selection_before = Gimp.Selection.bounds(image)
update.set_property("reuse-settings", True)
update.set_core_object_array("drawables", texts)
for text in texts:
    text.set_text(text.get_text() + "更新")
result = outline.run(update)
assert result.index(0) == Gimp.PDBStatusType.SUCCESS, str(result.index(1))
for index, text in enumerate(texts):
    assert len(text.get_parent().get_children()) == 3
    assert text.get_parent().get_children()[1].get_width() == text.get_width() + 2 * (index + 3)
assert unrelated.is_valid()
assert Gimp.Selection.bounds(image) == selection_before
assert set(image.get_selected_layers()) == set(texts)
assert abs(Gimp.context_get_opacity() - 37) < 0.01
print("EDIT_AND_MULTI_TEXT_OUTLINE_REPLACE_OK")

# Ownership and per-text settings must survive an XCF round trip.
xcf = Gio.File.new_for_path(str(ROOT / ".artifacts" / "roundtrip.xcf"))
assert Gimp.file_save(Gimp.RunMode.NONINTERACTIVE, image, xcf)
reloaded = Gimp.file_load(Gimp.RunMode.NONINTERACTIVE, xcf)
reloaded_text = reloaded.get_layers()[-1].get_children()[0].get_children()[0]
reloaded_text.set_text("保存後も縁取りを更新")
update.set_property("image", reloaded)
update.set_core_object_array("drawables", [reloaded_text])
result = outline.run(update)
assert result.index(0) == Gimp.PDBStatusType.SUCCESS, str(result.index(1))
assert len(reloaded_text.get_parent().get_children()) == 3
assert reloaded_text.get_parent().get_children()[1].get_width() == reloaded_text.get_width() + 6
reloaded.delete()
print("XCF_OUTLINE_OWNERSHIP_OK")

# Invalid inputs are reported through the registered entry point, with no layer changes.
update.set_property("image", image)
update.set_core_object_array("drawables", [unrelated])
count_before = len(image.get_layers())
result = outline.run(update)
assert result.index(0) == Gimp.PDBStatusType.CALLING_ERROR
assert len(image.get_layers()) == count_before
print("NON_TEXT_SELECTION_ERROR_OK")

# UI construction and config bindings are checked without showing a native window.
gi.require_version("Gtk", "3.0")
from gi.repository import GObject, Gtk
from serif_ui import create_dialog

ui_config = procedure.create_config()
dialog = create_dialog(procedure, ui_config)
notebook = dialog.get_widget("pages", GObject.TYPE_NONE)
assert notebook.get_n_pages() == 4
view = dialog.get_widget("dialogue-text", Gtk.TextView.__gtype__)
view.get_buffer().set_text("編集したセリフ\n二行目")
assert ui_config.get_property("dialogue-text") == "編集したセリフ\n二行目"
ui_config.set_property("body-use-image", True)
assert dialog.get_widget("body-background-image", GObject.TYPE_NONE).get_sensitive()
ui_config.set_property("body-use-image", False)
assert not dialog.get_widget("body-background-image", GObject.TYPE_NONE).get_sensitive()
for page in range(4):
    notebook.set_current_page(page)
    assert notebook.get_current_page() == page

# Render native GTK content into an offscreen window for visual inspection.
content = dialog.get_content_area()
content.get_parent().remove(content)
offscreen = Gtk.OffscreenWindow()
offscreen.set_default_size(640, 660)
offscreen.set_size_request(640, 660)
offscreen.add(content)
offscreen.show_all()
for page in range(4):
    notebook.set_current_page(page)
    while Gtk.events_pending():
        Gtk.main_iteration_do(False)
    time.sleep(0.1)
    while Gtk.events_pending():
        Gtk.main_iteration_do(False)
    snapshot = offscreen.get_pixbuf()
    assert snapshot is not None
    snapshot.savev(str(ROOT / ".artifacts" / f"dialog-tab-{page}.png"), "png", [], [])
offscreen.destroy()
dialog.destroy()
print("DIALOG_TABS_INPUT_IMAGE_TOGGLE_OK")

# Independent outline settings page and new-style controls.
import runpy

module = runpy.run_path(
    str(PLUGINS / "serif-text-outline" / "serif-text-outline.py"),
    run_name="outline_plugin_test",
)
outline_config = outline.create_config()
outline_dialog = module["create_dialog"](outline, outline_config)
assert not outline_dialog.get_widget("inner-width", GObject.TYPE_NONE).get_sensitive()
outline_config.set_property("reuse-settings", False)
assert outline_dialog.get_widget("inner-width", GObject.TYPE_NONE).get_sensitive()
outline_dialog.destroy()
print("OUTLINE_DIALOG_REUSE_TOGGLE_OK")

# Different aspect ratios, 4K, transparency settings and a too-small image.
for width, height in ((640, 480), (1024, 768), (720, 1280), (3840, 2160)):
    sample = Gimp.Image.new(width, height, Gimp.ImageBaseType.RGB)
    settings = procedure.create_config()
    settings.set_property("body-opacity", 35)
    group = render(sample, settings)
    body_background = group.get_children()[1].get_children()[-1]
    assert abs(body_background.get_opacity() - 35) < 0.01
    assert body_background.get_pixel(0, 0).get_rgba()[3] < 0.01
    if width == 640:
        sample.get_thumbnail(640, 480, Gimp.PixbufTransparency.SMALL_CHECKS).savev(
            str(ROOT / ".artifacts" / "small-canvas.png"), "png", [], []
        )
    sample.delete()
tiny = Gimp.Image.new(64, 64, Gimp.ImageBaseType.RGB)
try:
    render(tiny, procedure.create_config())
    raise AssertionError("Tiny image accepted")
except LayoutError:
    assert not tiny.get_layers()
tiny.delete()
print("ASPECT_RATIOS_4K_OPACITY_CORNERS_TINY_ERROR_OK")
image.delete()
print("SERIF_INTEGRATION_OK")
