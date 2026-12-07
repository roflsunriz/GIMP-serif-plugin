#!/usr/bin/env python3
"""GIMP 3.x plug-in entry point."""

import sys
from pathlib import Path

import gi

gi.require_version("Gimp", "3.0")
gi.require_version("Gegl", "0.4")
from gi.repository import Gegl, Gimp, GLib

sys.path.insert(0, str(Path(__file__).resolve().parent))

from serif_core import LayoutError
from serif_i18n import tr
from serif_render import render
from serif_settings import register_arguments

PROCEDURE = "plug-in-serif-dialogue"


def _error(message: str) -> GLib.Error:
    return GLib.Error.new_literal(Gimp.PlugIn.error_quark(), message, 0)


def run(procedure, run_mode, image, drawables, config, run_data):
    dialog = None
    try:
        if run_mode == Gimp.RunMode.INTERACTIVE:
            from serif_ui import create_dialog

            dialog = create_dialog(procedure, config)
            while dialog.run():
                try:
                    render(image, config)
                    break
                except LayoutError as error:
                    Gimp.message(tr(error.key, **error.values))
            else:
                return procedure.new_return_values(Gimp.PDBStatusType.CANCEL, None)
        else:
            render(image, config)
        Gimp.displays_flush()
        return procedure.new_return_values(Gimp.PDBStatusType.SUCCESS, None)
    except LayoutError as error:
        return procedure.new_return_values(
            Gimp.PDBStatusType.CALLING_ERROR, _error(tr(error.key, **error.values))
        )
    except Exception as error:  # noqa: BLE001 - report any failure at the plug-in boundary
        return procedure.new_return_values(
            Gimp.PDBStatusType.EXECUTION_ERROR, _error(tr("error.render", detail=str(error)))
        )
    finally:
        if dialog is not None:
            dialog.destroy()


class SerifDialogue(Gimp.PlugIn):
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
            Gimp.ProcedureSensitivityMask.DRAWABLE
            | Gimp.ProcedureSensitivityMask.DRAWABLES
            | Gimp.ProcedureSensitivityMask.NO_DRAWABLES
        )
        procedure.set_menu_label(tr("menu"))
        procedure.add_menu_path("<Image>/Filters/Decor")
        procedure.set_documentation(tr("description"), tr("description"), name)
        procedure.set_attribution(
            "GIMP-serif-plugin contributors", "GIMP-serif-plugin contributors", "2026"
        )
        register_arguments(procedure)
        return procedure


if __name__ == "__main__":
    Gimp.main(SerifDialogue.__gtype__, sys.argv)
