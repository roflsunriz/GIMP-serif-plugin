#!/usr/bin/env python3
"""Independently installable GIMP 3.x text outline plug-in."""

import sys
from pathlib import Path

import gi

gi.require_version("Gimp", "3.0")
gi.require_version("Gegl", "0.4")
from gi.repository import Gegl, Gimp, GLib, GObject

sys.path.insert(0, str(Path(__file__).resolve().parent))

from outline_engine import OutlineError, update_outlines
from outline_i18n import tr

PROCEDURE = "plug-in-serif-text-outline"
FIELDS = ("inner-width", "inner-color", "outer-width", "outer-color")


def create_dialog(procedure, config):
    gi.require_version("GimpUi", "3.0")
    from gi.repository import GimpUi

    GimpUi.init("serif-text-outline")
    dialog = GimpUi.ProcedureDialog.new(procedure, config, tr("title"))
    dialog.get_label("help", tr("help"), False, False).set_line_wrap(True)
    for field in FIELDS:
        dialog.set_sensitive(field, True, config, "reuse-settings", True)
    dialog.fill(["help", "reuse-settings", *FIELDS])
    dialog.set_default_size(520, -1)
    return dialog


def run(procedure, run_mode, image, drawables, config, run_data):
    dialog = None
    try:
        if not drawables or any(not isinstance(layer, Gimp.TextLayer) for layer in drawables):
            raise OutlineError(tr("error.text"))
        if run_mode == Gimp.RunMode.INTERACTIVE:
            dialog = create_dialog(procedure, config)
            if not dialog.run():
                return procedure.new_return_values(Gimp.PDBStatusType.CANCEL, None)
        update_outlines(image, list(drawables), config)
        Gimp.displays_flush()
        return procedure.new_return_values(Gimp.PDBStatusType.SUCCESS, None)
    except OutlineError as error:
        return procedure.new_return_values(
            Gimp.PDBStatusType.CALLING_ERROR,
            GLib.Error.new_literal(Gimp.PlugIn.error_quark(), str(error), 0),
        )
    except Exception as error:  # noqa: BLE001 - report any failure at the plug-in boundary
        return procedure.new_return_values(
            Gimp.PDBStatusType.EXECUTION_ERROR,
            GLib.Error.new_literal(
                Gimp.PlugIn.error_quark(), tr("error.render", detail=str(error)), 0
            ),
        )
    finally:
        if dialog is not None:
            dialog.destroy()


class SerifTextOutline(Gimp.PlugIn):
    def do_query_procedures(self):
        return [PROCEDURE]

    def do_set_i18n(self, name):
        return False, None, None

    def do_create_procedure(self, name):
        if name != PROCEDURE:
            return None
        Gegl.init(None)
        procedure = Gimp.ImageProcedure.new(self, name, Gimp.PDBProcType.PLUGIN, run, None)
        procedure.set_image_types("RGB*, GRAY*")
        procedure.set_sensitivity_mask(
            Gimp.ProcedureSensitivityMask.DRAWABLE | Gimp.ProcedureSensitivityMask.DRAWABLES
        )
        procedure.set_menu_label(tr("menu"))
        procedure.add_menu_path("<Image>/Filters/Decor")
        procedure.set_documentation(tr("description"), tr("description"), name)
        procedure.set_attribution(
            "GIMP-serif-plugin contributors", "GIMP-serif-plugin contributors", "2026"
        )
        flags = GObject.ParamFlags.READWRITE
        procedure.add_boolean_argument(
            "reuse-settings", tr("reuse-settings"), tr("help"), True, flags
        )
        for key, default in (("inner-width", 3), ("outer-width", 1)):
            procedure.add_int_argument(key, tr(key), None, 0, 100, default, flags)
        for key, default in (("inner-color", "white"), ("outer-color", "black")):
            procedure.add_string_argument(
                key, tr(key), "#RRGGBB", "#ffffff" if default == "white" else "#000000", flags
            )
        return procedure


if __name__ == "__main__":
    Gimp.main(SerifTextOutline.__gtype__, sys.argv)
