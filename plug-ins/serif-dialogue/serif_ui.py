"""GIMP-native, keyboard-accessible settings pages."""

import gi

gi.require_version("GimpUi", "3.0")
gi.require_version("Gtk", "3.0")
from gi.repository import Gimp, GimpUi, Gtk
from serif_i18n import tr
from serif_settings import POSITION_FIELDS, STYLE_FIELDS, nick


def create_dialog(
    procedure: Gimp.Procedure, config: Gimp.ProcedureConfig
) -> GimpUi.ProcedureDialog:
    GimpUi.init("serif-dialogue")
    dialog = GimpUi.ProcedureDialog.new(procedure, config, tr("title"))
    dialog.set_default_size(620, 660)
    label = dialog.get_label("dialogue-label", nick("dialogue-text"), False, True)
    label.set_xalign(0)
    view = dialog.get_widget("dialogue-text", Gtk.TextView.__gtype__)
    label.set_mnemonic_widget(view)
    view.set_wrap_mode(Gtk.WrapMode.WORD_CHAR)
    view.set_accepts_tab(False)
    view.set_margin_start(8)
    view.set_margin_end(8)
    scroll = dialog.fill_scrolled_window("dialogue-scroll", "dialogue-text")
    scroll.set_min_content_height(140)
    scroll.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.AUTOMATIC)
    dialog.get_label("layout-help", tr("layout-help"), False, False).set_line_wrap(True)
    dialog.fill_box("input-page", ["name-text", "dialogue-label", "dialogue-scroll", "layout-help"])
    for prefix in ("body", "name"):
        dialog.fill_box(f"{prefix}-style", [f"{prefix}-{key}" for key in STYLE_FIELDS])
        page = dialog.fill_scrolled_window(f"{prefix}-page", f"{prefix}-style")
        page.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        page.set_propagate_natural_height(False)
        page.set_min_content_height(380)
        page.set_vexpand(True)
        dialog.set_sensitive(
            f"{prefix}-background-image", True, config, f"{prefix}-use-image", False
        )
    position_keys = ["margin", "inset"]
    for prefix in ("body", "name"):
        label = f"{prefix}-position-label"
        dialog.get_label(label, tr(f"tab.{prefix}"), False, False)
        position_keys.extend([label, *(f"{prefix}-{key}" for key in POSITION_FIELDS)])
    dialog.fill_box("position-box", position_keys)
    dialog.fill_scrolled_window("position-page", "position-box")
    for key in ("input", "body", "name", "layout"):
        dialog.get_label(f"tab-{key}", tr(f"tab.{key}"), False, False)
    notebook = dialog.fill_notebook(
        "pages",
        [f"tab-{key}" for key in ("input", "body", "name", "layout")],
        ["input-page", "body-page", "name-page", "position-page"],
    )
    notebook.set_vexpand(True)
    dialog.fill(["pages"])
    return dialog
