"""GIMP 3.0 rendering, using actual text layer sizes and separate outlines."""

import math
import re

import gi

gi.require_version("Gimp", "3.0")
gi.require_version("Gegl", "0.4")
from gi.repository import Gegl, Gimp
from serif_core import (
    LayoutError,
    Rect,
    panel_size,
    place_panels,
    require_finite,
    rounded_radius,
    validate_text,
    wrap_text,
)
from serif_i18n import tr


class Style:
    def __init__(self, config: Gimp.ProcedureConfig, prefix: str) -> None:
        self.prefix = prefix
        self.config = config

    def get(self, key: str):
        value = self.config.get_property(f"{self.prefix}-{key}")
        if key.endswith("-color"):
            if not isinstance(value, str) or not re.fullmatch(r"#[0-9a-fA-F]{6}", value):
                raise LayoutError("error.color")
            return Gegl.Color.new(value)
        return value

    @property
    def outline(self) -> int:
        return self.get("inner-width") + self.get("outer-width")

    @property
    def edge(self) -> int:
        return self.get("padding") + self.outline


def _measure(text: str, style: Style) -> int:
    font = style.get("font")
    if font is None:
        raise LayoutError("error.font")
    if not text:
        return 0
    success, width, _height, _ascent, _descent = Gimp.text_get_extents_font(
        text, style.get("font-size"), font
    )
    if not success:
        raise LayoutError("error.font")
    return width


def _wrapped_text(text: str, style: Style, width: int) -> str:
    return wrap_text(text, width, lambda line: _measure(line, style))


def _text(
    image: Gimp.Image, group: Gimp.GroupLayer, text: str, style: Style, width: int
) -> Gimp.TextLayer:
    layer = Gimp.TextLayer.new(
        image,
        _wrapped_text(text, style, width),
        style.get("font"),
        style.get("font-size"),
        Gimp.Unit.pixel(),
    )
    if layer is None:
        raise LayoutError("error.font")
    image.insert_layer(layer, group, 0)
    layer.set_color(style.get("text-color"))
    layer.set_name(tr("layer.text"))
    return layer


def _blank(image: Gimp.Image, group: Gimp.GroupLayer, rect: Rect, name: str) -> Gimp.Layer:
    layer_type = (
        Gimp.ImageType.RGBA_IMAGE
        if image.get_base_type() == Gimp.ImageBaseType.RGB
        else Gimp.ImageType.GRAYA_IMAGE
    )
    layer = Gimp.Layer.new(
        image, name, rect.width, rect.height, layer_type, 100, Gimp.LayerMode.NORMAL
    )
    image.insert_layer(layer, group, len(group.get_children()))
    layer.set_offsets(rect.x, rect.y)
    layer.fill(Gimp.FillType.TRANSPARENT)
    return layer


def _shape(image: Gimp.Image, rect: Rect, style: Style) -> None:
    radius = rounded_radius(rect.width, rect.height, style.get("roundness"))
    if radius:
        image.select_round_rectangle(
            Gimp.ChannelOps.REPLACE, rect.x, rect.y, rect.width, rect.height, radius, radius
        )
    else:
        image.select_rectangle(Gimp.ChannelOps.REPLACE, rect.x, rect.y, rect.width, rect.height)


def _background(image: Gimp.Image, group: Gimp.GroupLayer, rect: Rect, style: Style) -> None:
    Gimp.Selection.none(image)
    if style.get("use-image"):
        file = style.get("background-image")
        if file is None:
            raise LayoutError("error.image_required")
        try:
            layer = Gimp.file_load_layer(Gimp.RunMode.NONINTERACTIVE, image, file)
            if layer is None:
                raise ValueError("no layer")
        except Exception as error:
            raise LayoutError("error.image", path=file.get_parse_name()) from error
        image.insert_layer(layer, group, len(group.get_children()))
        layer.add_alpha()
        layer.scale(rect.width, rect.height, False)
        layer.set_offsets(rect.x, rect.y)
        layer.set_name(tr("layer.background"))
        _shape(image, rect, style)
        layer.add_mask(layer.create_mask(Gimp.AddMaskType.SELECTION))
    else:
        layer = _blank(image, group, rect, tr("layer.background"))
        _shape(image, rect, style)
        Gimp.context_set_foreground(style.get("background-color"))
        layer.edit_fill(Gimp.FillType.FOREGROUND)
    layer.set_opacity(style.get("opacity"))


def _outlines(image: Gimp.Image, text: Gimp.TextLayer, style: Style) -> None:
    procedure = Gimp.get_pdb().lookup_procedure("plug-in-serif-text-outline")
    if procedure is None:
        raise LayoutError("error.outline_plugin")
    config = procedure.create_config()
    config.set_property("run-mode", Gimp.RunMode.NONINTERACTIVE)
    config.set_property("image", image)
    config.set_core_object_array("drawables", [text])
    config.set_property("reuse-settings", False)
    for key in ("inner-width", "outer-width", "inner-color", "outer-color"):
        config.set_property(key, style.config.get_property(f"{style.prefix}-{key}"))
    result = procedure.run(config)
    if result.index(0) != Gimp.PDBStatusType.SUCCESS:
        raise LayoutError("error.render", detail=str(result.index(1)))


def render(image: Gimp.Image, config: Gimp.ProcedureConfig) -> Gimp.GroupLayer:
    if image is None or image.get_base_type() == Gimp.ImageBaseType.INDEXED:
        raise LayoutError("error.rgb")
    for prop in config.list_properties():
        value = config.get_property(prop.name)
        if isinstance(value, float):
            require_finite(value)
    name_input = validate_text(config.get_property("name-text"))
    body_input = validate_text(config.get_property("dialogue-text"))
    body, name = Style(config, "body"), Style(config, "name")
    cw, ch = image.get_width(), image.get_height()
    margin, inset = config.get_property("margin"), config.get_property("inset")
    max_body = body.get("width") or cw - 2 * margin
    max_name = name.get("width") or max_body - inset - body.get("padding")
    if max_body < 1 or max_name < 1:
        raise LayoutError("error.width")
    selected_layers = image.get_selected_layers()
    selected_channels = image.get_selected_channels()
    root = None
    saved_selection = None
    success = False
    Gimp.context_push()
    image.undo_group_start()
    try:
        Gimp.context_set_defaults()
        if not Gimp.Selection.is_empty(image):
            saved_selection = Gimp.Selection.save(image)
        Gimp.Selection.none(image)
        root = Gimp.GroupLayer.new(image, tr("layer.group"))
        image.insert_layer(root, None, 0)
        body_group = Gimp.GroupLayer.new(image, tr("layer.body"))
        name_group = Gimp.GroupLayer.new(image, tr("layer.name"))
        image.insert_layer(body_group, root, 0)
        image.insert_layer(name_group, root, 0)
        name_text = _text(image, name_group, name_input, name, max_name - 2 * name.edge)
        name_size = panel_size(
            (name_text.get_width(), name_text.get_height()),
            name.get("padding"),
            name.outline,
            name.get("width"),
            name.get("height"),
        )
        natural_width = max(_measure(line, body) for line in body_input.split("\n")) + 2 * body.edge
        text_width = body.get("width") or min(
            max_body, max(natural_width, inset + name_size[0] + body.get("padding"))
        )
        body_text = _text(image, body_group, body_input, body, text_width - 2 * body.edge)
        # Reserve room beneath the half-overlapping name panel, including manual positioning.
        top_extra = math.ceil(name_size[1] / 2)
        body_size = panel_size(
            (body_text.get_width(), body_text.get_height()),
            body.get("padding"),
            body.outline,
            body.get("width"),
            body.get("height"),
            top_extra,
            min_width=inset + name_size[0] + body.get("padding"),
        )
        if body_size[0] > max_body:
            raise LayoutError("error.outside")
        layout = place_panels(
            (cw, ch),
            body_size,
            name_size,
            margin=margin,
            inset=inset,
            body_x=body.get("x"),
            body_y=body.get("y"),
            name_x=name.get("x"),
            name_y=name.get("y"),
            body_padding=body.get("padding"),
            name_padding=name.get("padding"),
            body_outline=body.outline,
            name_outline=name.outline,
            top_extra=top_extra,
        )
        body_text.set_offsets(*layout.body_text)
        name_text.set_offsets(*layout.name_text)
        for group, rect, text, style in (
            (body_group, layout.body, body_text, body),
            (name_group, layout.name, name_text, name),
        ):
            _background(image, group, rect, style)
            _outlines(image, text, style)
        success = True
        return root
    finally:
        try:
            if not success and root is not None:
                image.remove_layer(root)
            if saved_selection is not None:
                image.select_item(Gimp.ChannelOps.REPLACE, saved_selection)
                image.remove_channel(saved_selection)
            else:
                Gimp.Selection.none(image)
            image.set_selected_layers([root] if success else selected_layers)
            if selected_channels:
                image.set_selected_channels(selected_channels)
        finally:
            image.undo_group_end()
            Gimp.context_pop()
