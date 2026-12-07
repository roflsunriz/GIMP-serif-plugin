"""Procedure arguments shared by the GUI and non-interactive entry point."""

from gi.repository import Gimp, GObject
from serif_i18n import tr

STYLE_FIELDS = (
    "font",
    "font-size",
    "text-color",
    "inner-width",
    "inner-color",
    "outer-width",
    "outer-color",
    "background-color",
    "opacity",
    "use-image",
    "background-image",
    "roundness",
    "padding",
)
POSITION_FIELDS = ("width", "height", "x", "y")
MNEMONICS = {
    "name-text": "N",
    "dialogue-text": "D",
    "margin": "M",
    "inset": "I",
    "font": "F",
    "font-size": "E",
    "text-color": "T",
    "inner-width": "I",
    "inner-color": "W",
    "outer-width": "J",
    "outer-color": "K",
    "background-color": "B",
    "opacity": "A",
    "use-image": "U",
    "background-image": "G",
    "roundness": "Q",
    "padding": "P",
    "width": "W",
    "height": "H",
    "x": "X",
    "y": "Y",
}


def nick(key: str, prefix: str = "") -> str:
    mnemonic = MNEMONICS[key]
    if prefix == "name" and key in POSITION_FIELDS:
        mnemonic = dict(zip(POSITION_FIELDS, "DEFG", strict=True))[key]
    return tr("nick", label=tr(key), key=mnemonic)


def register_arguments(procedure: Gimp.Procedure) -> None:
    flags = GObject.ParamFlags.READWRITE
    for key, default in (("name-text", "default.name"), ("dialogue-text", "default.dialogue")):
        procedure.add_string_argument(key, nick(key), None, tr(default), flags)
    procedure.add_int_argument("margin", nick("margin"), None, 0, 10000, 32, flags)
    procedure.add_int_argument("inset", nick("inset"), None, 0, 10000, 24, flags)
    for prefix in ("body", "name"):
        _register_style(procedure, prefix)


def _register_style(procedure: Gimp.Procedure, prefix: str) -> None:
    flags = GObject.ParamFlags.READWRITE

    def integer(key: str, low: int, high: int, default: int) -> None:
        procedure.add_int_argument(
            f"{prefix}-{key}", nick(key, prefix), None, low, high, default, flags
        )

    def color(key: str, default: str) -> None:
        procedure.add_string_argument(f"{prefix}-{key}", nick(key), "#RRGGBB", default, flags)

    procedure.add_font_argument(f"{prefix}-font", nick("font"), None, False, None, True, flags)
    integer("font-size", 1, 2000, 36 if prefix == "body" else 28)
    color("text-color", "#000000")
    integer("inner-width", 0, 100, 3)
    color("inner-color", "#ffffff")
    integer("outer-width", 0, 100, 1)
    color("outer-color", "#000000")
    color("background-color", "#a9a9a9" if prefix == "body" else "#00ff7f")
    procedure.add_double_argument(f"{prefix}-opacity", nick("opacity"), None, 0, 100, 100, flags)
    procedure.add_boolean_argument(f"{prefix}-use-image", nick("use-image"), None, False, flags)
    procedure.add_file_argument(
        f"{prefix}-background-image",
        nick("background-image"),
        tr("image-help"),
        Gimp.FileChooserAction.OPEN,
        True,
        None,
        flags,
    )
    procedure.add_double_argument(f"{prefix}-roundness", nick("roundness"), None, 0, 100, 30, flags)
    integer("padding", 0, 1000, 24 if prefix == "body" else 12)
    integer("width", 0, 100000, 0)
    integer("height", 0, 100000, 0)
    integer("x", -1, 100000, -1)
    integer("y", -1, 100000, -1)
